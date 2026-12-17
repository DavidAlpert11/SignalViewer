"""EX (1.58.1): the packages carry every file the app reads, and an installed copy opens every example.

1.58.0's installed app (and the Linux / macOS packages) opened no recording at all: SignalViewer.spec listed the
backend's data files one by one and two svcore tables were missing (chain_names.json, read when any file opens;
chain_model_template.json, the GNC examples and Help > Name your signals). The tests ran from the source, where every
file is there, and the package's smoke test only asked the started app for its (empty) list of runs.

Here a bundle is made the way the spec makes it - the backend's modules and only the data tools/package_data.py
hands to PyInstaller, the examples without the recordings the app writes - read-only, and started from another
working folder with a home of its own and no SV_EXAMPLES; tools/package_smoke.py (build.yml runs the same on the
real packages) then opens every example of the welcome screen and Help > Examples through the app's routes."""
import os
import shutil
import socket
import stat
import subprocess
import sys
import time

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import package_data  # noqa: E402
import package_smoke  # noqa: E402
from svcore.example_data import GENERATED  # noqa: E402


def test_the_spec_takes_its_data_from_package_data():
    spec = open(os.path.join(ROOT, "SignalViewer.spec"), encoding="utf-8").read()
    assert "backend_data(ROOT)" in spec and "example_data(ROOT, GENERATED)" in spec
    got = {os.path.relpath(src, os.path.join(ROOT, "backend")).replace(os.sep, "/") for src, _ in package_data.backend_data(ROOT)}
    for rel in ("svcore/chain_names.json", "svcore/chain_model_template.json", "svcore/builtin_templates.json",
                "app/report_assets/viewer.js", "signalviewer/skills/signalviewer/SKILL.md"):
        assert rel in got, rel
    assert not any(r.endswith(".py") or "/tests/" in r or "__pycache__" in r for r in got)
    for src, dest in package_data.backend_data(ROOT):            # beside its module, where the code reads it
        assert os.path.dirname(os.path.relpath(src, os.path.join(ROOT, "backend"))) == dest
    ex = {os.path.relpath(src, os.path.join(ROOT, "examples")).replace(os.sep, "/") for src, _ in package_data.example_data(ROOT, GENERATED)}
    assert "copter_flight.bin" not in ex and "bench/checks.json" in ex


def _bundle(dst: str) -> None:
    """What PyInstaller puts in _internal for the backend: the packages' modules (collect_submodules) and the data."""
    backend = os.path.join(ROOT, "backend")
    for pkg in package_data.PACKAGES:
        for d, dirs, names in os.walk(os.path.join(backend, pkg)):
            dirs[:] = [x for x in dirs if x not in package_data.SKIP_DIRS]
            for n in names:
                if n.endswith(".py"):
                    out = os.path.join(dst, os.path.relpath(d, backend))
                    os.makedirs(out, exist_ok=True)
                    shutil.copy2(os.path.join(d, n), out)
    for src, rel in package_data.backend_data(ROOT) + package_data.example_data(ROOT, GENERATED):
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        shutil.copy2(src, os.path.join(dst, rel))


def _read_only(folder: str) -> None:
    for d, dirs, names in os.walk(folder, topdown=False):
        for n in names:
            os.chmod(os.path.join(d, n), stat.S_IREAD)
        os.chmod(d, stat.S_IREAD | stat.S_IEXEC)


def _writable(folder: str) -> None:
    for d, dirs, names in os.walk(folder):
        os.chmod(d, stat.S_IRWXU)
        for n in names:
            os.chmod(os.path.join(d, n), stat.S_IREAD | stat.S_IWRITE)


def _under(path, folder) -> bool:
    """Windows: a temporary folder may be named short (RUNNER~1) on one side and long on the other."""
    p, f = (os.path.normcase(os.path.realpath(str(x))) for x in (path, folder))
    return p.startswith(f.rstrip(os.sep) + os.sep)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_an_installed_copy_opens_every_example_and_the_files_it_carries(tmp_path):
    bundle, home, elsewhere = tmp_path / "Signal Viewer" / "_internal", tmp_path / "home", tmp_path / "elsewhere"
    _bundle(str(bundle))
    home.mkdir()
    elsewhere.mkdir()
    try:      # read-only made writable again whatever happens (Windows cannot delete read-only files: pytest's cleanup)
        _read_only(str(tmp_path / "Signal Viewer"))                  # Program Files: nothing is written beside the app
        port = _free_port()
        env = {k: v for k, v in os.environ.items() if k not in ("SV_EXAMPLES", "SV_DIST", "PYTHONPATH")}
        env.update(HOME=str(home), USERPROFILE=str(home), SV_NO_UPDATES="1")
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import uvicorn; from app.main import app; "
                "uvicorn.run(app, host='127.0.0.1', port=int(sys.argv[2]), log_level='warning')")
        log = open(tmp_path / "app.log", "w")
        proc = subprocess.Popen([sys.executable, "-c", code, str(bundle), str(port)], cwd=str(elsewhere), env=env,
                                stdout=log, stderr=subprocess.STDOUT)
        url = f"http://127.0.0.1:{port}"
        try:
            deadline = time.time() + 120
            while True:
                try:
                    package_smoke.call(url, "/api/runs", timeout=5)
                    break
                except (package_smoke.Failed, OSError):
                    assert proc.poll() is None and time.time() < deadline, open(tmp_path / "app.log").read()[-4000:]
                    time.sleep(0.5)
            want = package_smoke.expected()
            bad = package_smoke.check_all(url, want["examples"], want["cases"], str(tmp_path))
            assert bad == [], "\n".join(bad) + "\n" + open(tmp_path / "app.log").read()[-4000:]
            # the examples were found in the bundle (not the repository's) and written into the home, not beside the app
            assert (home / ".signalviewer" / "examples").is_dir()
            got = package_smoke.call(url, "/api/examples/ardupilot/prepare", {})
            assert all(_under(p, home) for p in got["paths"]), got["paths"]
            tw = package_smoke.call(url, "/api/examples/runEnvelope/prepare", {})       # opened from its own copy
            assert all(_under(p, home) for p in tw["paths"])
        finally:
            proc.kill()
            proc.wait(timeout=30)
            log.close()
    finally:
        _writable(str(tmp_path / "Signal Viewer"))
    # the command line of that bundle: the agents' skills and the examples it lists
    for args, want_key in ((["guide", "--json"], '"topics"'), (["examples", "--json"], '"examples"')):
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); from signalviewer.cli import main; "
                            "sys.exit(main(sys.argv[2:]))", str(bundle), *args], cwd=str(elsewhere), env=env,
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0 and want_key in r.stdout, r.stdout + r.stderr


@pytest.mark.parametrize("kind", ["pyinstaller", "pip", "portable"])
def test_the_examples_are_found_beside_the_code_in_every_kind_of_install(tmp_path, monkeypatch, kind):
    """svcore/example_data.shipped_dir: never from the working folder; an SV_EXAMPLES that names no folder (one
    inherited from another copy of the app) is passed over."""
    from svcore import example_data as ed
    layout = {"pyinstaller": ("_internal", "_internal"), "pip": ("signalviewer/_core", "signalviewer/_core"),
              "portable": ("app/backend", "app")}[kind]
    code, ex = tmp_path / layout[0] / "svcore" / "example_data", tmp_path / layout[1] / "examples"
    code.mkdir(parents=True)
    ex.mkdir(parents=True)
    monkeypatch.setattr(ed, "__file__", str(code / "__init__.py"))
    monkeypatch.setattr(ed, "REPO_EXAMPLES", str(tmp_path / "nowhere" / "examples") if kind != "portable" else str(ex))
    monkeypatch.setenv("SV_EXAMPLES", str(tmp_path / "gone" / "_MEI1234" / "examples"))
    monkeypatch.chdir(tmp_path)
    assert ed.shipped_dir() == str(ex)
    other = tmp_path / "lab"
    other.mkdir()
    monkeypatch.setenv("SV_EXAMPLES", str(other))
    assert ed.shipped_dir() == str(other)


def test_a_file_missing_from_the_installation_is_said_as_such(monkeypatch, tmp_path):
    """Not "check that this folder can be written" when the installation lacks a file of its own (1.58.0's message
    for the GNC examples): which file, and to reinstall."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.routes import fs
    from svcore import example_data
    client = TestClient(app, base_url="http://127.0.0.1")
    shipped = tmp_path / "bundle" / "examples"
    shipped.mkdir(parents=True)
    monkeypatch.setattr(fs, "EXAMPLES", str(shipped))
    monkeypatch.setattr(fs, "EXAMPLES_MADE", str(tmp_path / "home" / "examples"))
    table = str(tmp_path / "bundle" / "svcore" / "chain_model_template.json")

    def lacking(rels, root):
        raise FileNotFoundError(2, "No such file or directory", table)
    monkeypatch.setattr(example_data, "write", lacking)
    r = client.post("/api/examples/ardupilot/prepare")
    assert r.status_code == 500 and table in r.json()["detail"] and "Reinstall" in r.json()["detail"], r.text
    assert "can be written" not in r.json()["detail"]
    # a file neither shipped nor written here: named, with where it was looked for
    monkeypatch.setattr(example_data, "can_write", lambda rel: False)
    r = client.post("/api/examples/bench/prepare")
    assert r.status_code == 404 and "bench/pump_run_08.parquet" in r.json()["detail"] and str(shipped) in r.json()["detail"]
    assert client.post("/api/examples/nope/prepare").status_code == 404


def test_the_smoke_reads_the_same_examples_and_cases_as_the_app():
    """package_smoke reads them from the source with the standard library only (the wheel's check runs it with a Python
    that has none of the app's packages): the same ids, in order, as the modules hold."""
    from app.routes.fs import EXAMPLE_SETS
    from svcore.study_cases import CASES
    assert package_smoke.expected() == {"examples": [e["id"] for e in EXAMPLE_SETS], "cases": list(CASES)}
