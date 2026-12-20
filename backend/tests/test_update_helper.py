"""UP5: the updater (app/update_helper.py) - a fake portable folder updated from A to B through the helper's own command
line, and every failure puts A back and starts it (docs/dev/contracts_up_mr.md §1)."""
import json
import os
import subprocess
import sys
import threading
import time
import zipfile

import pytest

from app import update_helper as uh

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HELPER = os.path.join(ROOT, "backend", "app", "update_helper.py")

# the fake app: start.py says which version started (a file beside the app's folder) and exits with the code in
# exit.txt (a broken new version stops at once)
START = """import os, sys
here = os.path.dirname(os.path.abspath(__file__))
v = open(os.path.join(here, "VERSION")).read().strip()
open(os.path.join(os.path.dirname(here), "started-" + v), "w").write(" ".join(sys.argv[1:]))
code = os.path.join(here, "exit.txt")
sys.exit(int(open(code).read()) if os.path.exists(code) else 0)
"""


def _files(version, exit_code=None):
    out = {"start.py": START, "VERSION": version, "data/inside.txt": "v" + version}
    if exit_code is not None:
        out["exit.txt"] = str(exit_code)
    return out


def _make_app(d, version):
    for rel, text in _files(version).items():
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())
    (d / "lab").mkdir()
    (d / "lab" / "settings.json").write_bytes(b'{"lang": "he"}')


def _make_zip(path, version, exit_code=None, top="SignalViewer"):
    with zipfile.ZipFile(path, "w") as z:
        for rel, text in _files(version, exit_code).items():
            z.writestr(f"{top}/{rel}" if top else rel, text)
    return str(path)


def _dead_pid():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def _run(tmp_path, package, pid=None, via=None, version="1.2.0", restart=None):
    app = tmp_path / "SignalViewer"
    cmd = (via or [sys.executable, HELPER]) + uh.helper_args(
        "linux-x64-portable", str(package), str(app), pid or _dead_pid(),
        restart or [sys.executable, str(app / "start.py"), "--safe-graphics"], version, "1.1.0",
        str(tmp_path / "home" / "updates" / "last-update.json"), str(tmp_path / "home" / "logs" / "update.log"))
    env = dict(os.environ, SV_UPDATE_PROBE="2")
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=120)
    res = json.loads((tmp_path / "home" / "updates" / "last-update.json").read_text(encoding="utf-8"))
    return r, res, app


def _wait_for(path, seconds=20.0):
    deadline = time.time() + seconds
    while time.time() < deadline and not path.exists():
        time.sleep(0.1)
    return path.exists()


def _version(app):
    return (app / "VERSION").read_text().strip()


def test_updates_a_to_b_and_keeps_the_lab(tmp_path):
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    r, res, app = _run(tmp_path, _make_zip(tmp_path / "SignalViewer-1.2.0-Linux-x64-portable.zip", "1.2.0"))
    assert r.returncode == 0, r.stderr
    assert res["ok"] is True and res["version"] == "1.2.0" and res["from"] == "1.1.0"
    assert res["kind"] == "linux-x64-portable" and "1.2.0" in res["message"] and os.path.isfile(res["log"])
    assert isinstance(res["at"], float)
    assert _version(app) == "1.2.0" and (app / "data" / "inside.txt").read_text() == "v1.2.0"
    assert (app / "lab" / "settings.json").read_bytes() == b'{"lang": "he"}'     # the user's lab moved in
    assert _version(tmp_path / "SignalViewer.old") == "1.1.0"                       # W1 removes it at the next start
    assert not (tmp_path / "SignalViewer.new").exists() and not (tmp_path / "SignalViewer.new.part").exists()
    assert _wait_for(tmp_path / "started-1.2.0")
    assert (tmp_path / "started-1.2.0").read_text() == "--safe-graphics"           # the options went to the new start
    assert not (tmp_path / "started-1.1.0").exists()


def test_7z_package_keeps_the_executable_bit(tmp_path):
    py7zr = pytest.importorskip("py7zr")
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    src = tmp_path / "pkg" / "SignalViewer"
    for rel, text in _files("1.2.0").items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_bytes(text.encode())
    tool = src / "tool.sh"
    tool.write_bytes(b"#!/bin/sh\necho hi\n")
    os.chmod(tool, 0o755)
    pkg = tmp_path / "SignalViewer-1.2.0-Linux-x64-portable.7z"
    with py7zr.SevenZipFile(pkg, "w") as z:
        z.writeall(src, "SignalViewer")
    r, res, app = _run(tmp_path, pkg)
    assert res["ok"] is True, res
    assert _version(app) == "1.2.0" and (app / "lab").is_dir()
    if os.name != "nt":
        assert os.stat(app / "tool.sh").st_mode & 0o111


def test_a_damaged_package_leaves_a_and_starts_it(tmp_path):
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    bad = tmp_path / "SignalViewer-1.2.0-Linux-x64-portable.zip"
    good = _make_zip(tmp_path / "good.zip", "1.2.0")
    bad.write_bytes(open(good, "rb").read()[:200])          # cut short (a copy that broke off)
    r, res, app = _run(tmp_path, bad)
    assert r.returncode == 1
    assert res["ok"] is False and "damaged" in res["message"] and "1.1.0 was started again" in res["message"]
    assert _version(app) == "1.1.0" and (app / "lab" / "settings.json").exists()
    assert not any(p.name.startswith("SignalViewer.") for p in tmp_path.iterdir())   # no .new / .old / .part left
    assert _wait_for(tmp_path / "started-1.1.0")


def test_a_new_version_that_stops_at_once_is_rolled_back(tmp_path):
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    r, res, app = _run(tmp_path, _make_zip(tmp_path / "p.zip", "1.2.0", exit_code=3))
    assert res["ok"] is False and "stopped at once with code 3" in res["message"]
    assert _version(app) == "1.1.0"
    assert (app / "lab" / "settings.json").read_bytes() == b'{"lang": "he"}'     # the lab went back with A
    assert not (tmp_path / "SignalViewer.old").exists() and not (tmp_path / "SignalViewer.new").exists()
    assert (tmp_path / "started-1.2.0").exists() and _wait_for(tmp_path / "started-1.1.0")


def test_an_incomplete_package_is_not_swapped_in(tmp_path):
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    pkg = tmp_path / "p.zip"
    with zipfile.ZipFile(pkg, "w") as z:
        z.writestr("SignalViewer/VERSION", "1.2.0")         # no start.py
    r, res, app = _run(tmp_path, pkg)
    assert res["ok"] is False and "start.py missing" in res["message"]
    assert _version(app) == "1.1.0" and _wait_for(tmp_path / "started-1.1.0")


def test_a_package_without_a_top_folder_and_an_old_folder_left_over(tmp_path):
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    (tmp_path / "SignalViewer.old").mkdir()                 # an earlier update the app did not clean yet
    (tmp_path / "SignalViewer.old" / "junk").write_bytes(b"x")
    r, res, app = _run(tmp_path, _make_zip(tmp_path / "p.zip", "1.2.0", top=""))
    assert res["ok"] is True, res
    assert _version(app) == "1.2.0" and _version(tmp_path / "SignalViewer.old") == "1.1.0"


def test_waits_for_the_app_and_the_start_lock(tmp_path):
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    app_proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.5)"])
    lock = tmp_path / "home" / "starting.lock"
    lock.parent.mkdir(parents=True)
    lock.write_bytes(b"")
    threading.Timer(2.5, lambda: lock.unlink()).start()
    t0 = time.time()
    try:
        r, res, app = _run(tmp_path, _make_zip(tmp_path / "p.zip", "1.2.0"), pid=app_proc.pid)
    finally:
        app_proc.wait()
    assert res["ok"] is True and time.time() - t0 >= 2.4
    assert _version(app) == "1.2.0"


def test_run_py_update_helper_subcommand(tmp_path):
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    r, res, app = _run(tmp_path, _make_zip(tmp_path / "p.zip", "1.2.0"), via=[sys.executable, os.path.join(ROOT, "run.py"), "update-helper"])
    assert r.returncode == 0, r.stderr
    assert res["ok"] is True and _version(app) == "1.2.0"


def test_a_folder_the_app_extracted_is_swapped_in(tmp_path):
    """UPl item 4: the app extracted the package (a .7z on Windows too) to <app>.new - the helper only swaps folders
    (it is given no package it could read)."""
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    pkg = _make_zip(tmp_path / "SignalViewer-1.2.0-Windows-x64-portable.zip", "1.2.0")
    uh.extract(pkg, str(tmp_path / "SignalViewer.new"))
    os.remove(pkg)                                          # nothing to extract: the folder is used
    app = tmp_path / "SignalViewer"
    cmd = [sys.executable, HELPER] + uh.helper_args(
        "linux-x64-portable", pkg, str(app), _dead_pid(), [sys.executable, str(app / "start.py")], "1.2.0", "1.1.0",
        str(tmp_path / "home" / "updates" / "last-update.json"), str(tmp_path / "home" / "logs" / "update.log"),
        extracted=str(tmp_path / "SignalViewer.new"))
    assert cmd[-2:] == ["--extracted", str(tmp_path / "SignalViewer.new")]
    r = subprocess.run(cmd, env=dict(os.environ, SV_UPDATE_PROBE="2"), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert _version(app) == "1.2.0" and (app / "lab" / "settings.json").exists()
    assert "extracted by the app" in (tmp_path / "home" / "logs" / "update.log").read_text(encoding="utf-8")


def test_extract_reports_progress_and_a_7z_too(tmp_path):
    py7zr = pytest.importorskip("py7zr")
    src = tmp_path / "pkg" / "SignalViewer"
    for rel, text in _files("1.2.0").items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_bytes(text.encode())
    pkg = tmp_path / "SignalViewer-1.2.0-Windows-x64-portable.7z"
    with py7zr.SevenZipFile(pkg, "w") as z:
        z.writeall(src, "SignalViewer")
    seen = []
    uh.extract(str(pkg), str(tmp_path / "out"), seen.append)
    assert _version(tmp_path / "out") == "1.2.0" and seen and seen[-1] == pytest.approx(1.0)
    assert not (tmp_path / "out.part").exists()

    def stop(f):
        raise KeyboardInterrupt("stopped")                 # a job's Stop raises from its report
    with pytest.raises(KeyboardInterrupt):
        uh.extract(str(pkg), str(tmp_path / "out2"), stop)
    assert not (tmp_path / "out2").exists() and not (tmp_path / "out2.part").exists()


def _in_use(tmp_path, monkeypatch, tries_before=0):
    """The helper in this process with the app's folder held (os.rename of it fails as on Windows)."""
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    app = tmp_path / "SignalViewer"
    updates = tmp_path / "home" / "updates"
    updates.mkdir(parents=True, exist_ok=True)
    if tries_before:
        (updates / "pending.json").write_text(json.dumps({"version": "1.2.0", "kind": "linux-x64-portable",
                                                          "appDir": str(app), "tries": tries_before}), encoding="utf-8")
    real = os.rename

    def plain(p):                               # the helper renames in Windows' long-path form (\\?\C:\...): compare without it
        p = os.path.abspath(p)
        return os.path.normcase(p[4:] if p.startswith("\\\\?\\") else p)

    def held(a, b):
        if plain(a) == plain(str(app)):
            raise PermissionError(32, "The process cannot access the file because it is being used by another process")
        return real(a, b)
    monkeypatch.setattr(os, "rename", held)
    monkeypatch.setattr(uh, "_exchange", lambda a, b: False)   # Windows: no atomic exchange, a held folder refuses its rename
    monkeypatch.setattr(uh, "guard", lambda *a, **k: None)
    started = []
    monkeypatch.setattr(uh, "_start_detached", lambda cmd, cwd, extra_env=None: started.append(extra_env) or
                        subprocess.Popen([sys.executable, "-c", "pass"]))
    monkeypatch.setenv("SV_UPDATE_RENAME_WAIT", "0.3")
    pkg = _make_zip(tmp_path / "SignalViewer-1.2.0-Linux-x64-portable.zip", "1.2.0")
    code = uh.main(uh.helper_args("linux-x64-portable", pkg, str(app), _dead_pid(), [sys.executable, str(app / "start.py")],
                                  "1.2.0", "1.1.0", str(updates / "last-update.json"), str(tmp_path / "home" / "logs" / "u.log")))
    res = json.loads((updates / "last-update.json").read_text(encoding="utf-8"))
    return code, res, uh.read_pending(str(updates)), started, app


def test_a_folder_in_use_waits_for_the_next_start(tmp_path, monkeypatch):
    """UPl item 2: another user runs the same portable folder - the rename is tried for a short time, then A is left
    as it was and started, and the update waits in pending.json (with the extracted folder) - a calm message."""
    code, res, pend, started, app = _in_use(tmp_path, monkeypatch)
    assert code == 1 and res["ok"] is False and res["pending"] is True
    assert "next time Signal Viewer starts and nobody else is using this folder" in res["message"]
    assert _version(app) == "1.1.0" and (app / "lab" / "settings.json").exists()
    assert pend["version"] == "1.2.0" and pend["tries"] == 1 and pend["appDir"] == str(app)
    assert pend["extracted"] == str(tmp_path / "SignalViewer.new") and _version(tmp_path / "SignalViewer.new") == "1.2.0"
    # the old version starts and makes no second try itself (and is the updater's own start, U3)
    assert started == [{uh.TRIED_ENV: "1", uh.STARTED_ENV: "1"}]


def test_a_folder_in_use_three_times_stops_trying(tmp_path, monkeypatch):
    code, res, pend, started, app = _in_use(tmp_path, monkeypatch, tries_before=uh.MAX_TRIES - 1)
    assert pend["tries"] == uh.MAX_TRIES and res["pending"] is True
    assert "tried 3 times" in res["message"] and "Try again in Settings" in res["message"]


def test_a_good_update_and_another_failure_clear_the_pending_record(tmp_path):
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    pend = tmp_path / "home" / "updates" / "pending.json"
    pend.parent.mkdir(parents=True)
    pend.write_text('{"version": "1.2.0", "kind": "linux-x64-portable", "appDir": "x", "tries": 1}', encoding="utf-8")
    r, res, app = _run(tmp_path, _make_zip(tmp_path / "p.zip", "1.2.0"))
    assert res["ok"] is True and not pend.exists()
    pend.write_text('{"version": "1.3.0", "kind": "linux-x64-portable", "appDir": "x", "tries": 1}', encoding="utf-8")
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"PK broken")
    r, res, app = _run(tmp_path, bad, version="1.3.0")
    assert res["ok"] is False and not res.get("pending") and not pend.exists()     # not the folder: no automatic try


def test_the_windows_portable_helper_runs_from_the_new_packages_runtime(tmp_path, home, monkeypatch):
    """UPl item 5: a folder built by build.bat portable (PyInstaller, no runtime of its own, its update_helper inside
    the bundle) updates from the Windows portable package: the helper runs from the extracted package's runtime."""
    started = {}
    monkeypatch.setattr(uh, "_start_detached", lambda cmd, cwd: started.update(cmd=cmd, cwd=cwd))
    app = tmp_path / "SignalViewer"
    (app / "_internal").mkdir(parents=True)
    (app / "SignalViewer.exe").write_bytes(b"MZ")
    new = tmp_path / "SignalViewer.new"
    for rel in ("runtime/python.exe", "runtime/pythonw.exe", "runtime/python312.dll", "app/run.py",
                "app/backend/app/update_helper.py"):
        (new / rel).parent.mkdir(parents=True, exist_ok=True)
        (new / rel).write_bytes(b"new " + rel.encode())
    monkeypatch.setattr(uh, "__file__", str(app / "_internal" / "app" / "update_helper.pyc"))     # not on disk (frozen)
    restart = [str(app / "runtime" / "pythonw.exe"), str(app / "app" / "run.py")]
    uh.launch("windows-x64-portable", str(tmp_path / "gone.zip"), str(app), 4242, restart, "1.2.0", "1.1.0",
              extracted=str(new))
    helper = home / "updates" / "helper"
    assert sorted(os.listdir(helper)) == ["python.exe", "python312.dll", "pythonw.exe", "sv_update_helper.py"]
    assert (helper / "sv_update_helper.py").read_bytes() == b"new app/backend/app/update_helper.py"
    assert started["cmd"][-2:] == ["--extracted", str(new)]


def test_bad_restart_cmd_is_refused():
    with pytest.raises(SystemExit):
        uh.main(["--pid", "1", "--kind", "linux-x64-portable", "--package", "p", "--app-dir", "d", "--restart-cmd", "x",
                 "--version", "2", "--from-version", "1", "--result", "r", "--log", "l"])


# ------------------------------------------------------------------------------------------------ launch()
@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    monkeypatch.setattr(uh, "_home", lambda: str(h))
    monkeypatch.delenv("SV_LOG_DIR", raising=False)
    return h


def test_launch_starts_the_helper_detached_and_it_updates(tmp_path, home):
    """The whole path: launch() returns at once, the detached helper waits for the 'app' to end, then swaps."""
    _make_app(tmp_path / "SignalViewer", "1.1.0")
    (home / "updates").mkdir(parents=True)
    (home / "updates" / "last-update.json").write_bytes(b'{"ok": true, "version": "0.9.0"}')   # an old message goes
    app_proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1)"])
    app = tmp_path / "SignalViewer"
    uh.launch("linux-x64-portable", _make_zip(tmp_path / "p.zip", "1.2.0"), str(app), app_proc.pid,
              [sys.executable, str(app / "start.py")], "1.2.0", "1.1.0")
    assert not (home / "updates" / "last-update.json").exists()
    app_proc.wait()
    assert _wait_for(home / "updates" / "last-update.json", 60)
    time.sleep(0.3)
    res = json.loads((home / "updates" / "last-update.json").read_text(encoding="utf-8"))
    assert res["ok"] is True and res["log"] == str(home / "logs" / "update.log")
    assert _version(app) == "1.2.0"


def test_launch_windows_portable_copies_the_runtime(tmp_path, home, monkeypatch):
    started = {}
    monkeypatch.setattr(uh, "_start_detached", lambda cmd, cwd: started.update(cmd=cmd, cwd=cwd))
    app = tmp_path / "SignalViewer"
    for rel in ("runtime/python.exe", "runtime/pythonw.exe", "runtime/python312.dll", "runtime/python312._pth",
                "runtime/Lib/site-packages/numpy/x.py", "app/run.py"):
        (app / rel).parent.mkdir(parents=True, exist_ok=True)
        (app / rel).write_bytes(b"x")
    pkg = _make_zip(tmp_path / "SignalViewer-1.2.0-Windows-x64-portable.zip", "1.2.0")
    restart = [str(app / "runtime" / "pythonw.exe"), str(app / "app" / "run.py"), "--browser"]
    uh.launch("windows-x64-portable", pkg, str(app), 4242, restart, "1.2.0", "1.1.0")
    helper = home / "updates" / "helper"
    assert sorted(os.listdir(helper)) == ["python.exe", "python312._pth", "python312.dll", "pythonw.exe", "sv_update_helper.py"]
    assert started["cwd"] == str(helper)                    # never inside the app's folder (Windows locks it)
    cmd = started["cmd"]
    assert cmd[:2] == [str(helper / "pythonw.exe"), str(helper / "sv_update_helper.py")]
    a = dict(zip(cmd[2::2], cmd[3::2]))
    assert a["--pid"] == "4242" and a["--kind"] == "windows-x64-portable" and a["--app-dir"] == str(app)
    assert json.loads(a["--restart-cmd"]) == restart and a["--version"] == "1.2.0" and a["--from-version"] == "1.1.0"
    assert a["--result"] == str(home / "updates" / "last-update.json") and a["--log"] == str(home / "logs" / "update.log")


def test_launch_installer_writes_the_script(tmp_path, home, monkeypatch):
    started = {}
    monkeypatch.setattr(uh, "_start_detached", lambda cmd, cwd: started.update(cmd=cmd, cwd=cwd))
    app = tmp_path / "Signal Viewer"
    app.mkdir()
    (app / "SignalViewer.exe").write_bytes(b"x")
    setup = tmp_path / "SignalViewer-Setup-1.2.0.exe"
    setup.write_bytes(b"x")
    uh.launch("windows-x64-installer", str(setup), str(app), 77, [str(app / "SignalViewer.exe")], "1.2.0", "1.1.0")
    script = home / "updates" / "helper" / "update.ps1"
    assert started["cmd"][-2:] == ["-File", str(script)]
    text = script.read_text(encoding="utf-8-sig")
    assert "'/VERYSILENT /SUPPRESSMSGBOXES ' + $scope + ' /NORESTART /DIR=\"'" in text
    assert "'/ALLUSERS'" in text and "'/CURRENTUSER'" in text
    cfg = json.loads(text.split("@'\n", 1)[1].split("\n'@", 1)[0])
    assert cfg["pid"] == 77 and cfg["appDir"] == str(app) and cfg["package"] == str(setup)
    assert cfg["restart"] == [str(app / "SignalViewer.exe")] and cfg["lock"] == str(home / "starting.lock")
    # UPl items 1 / 3: the backup beside the folder, this user's install (not in Program Files), no elevation needed
    assert cfg["backup"] == str(app) + ".old" and cfg["allUsers"] is False and cfg["elevate"] is False
    assert cfg["script"] == str(script) and cfg["phaseFile"] == str(home / "updates" / "helper" / "phase.json")
    assert "__" not in text.replace("__CFG__", "")          # every placeholder filled


def test_launch_refuses_what_it_cannot_do(tmp_path, home):
    app = tmp_path / "SignalViewer"
    app.mkdir()
    pkg = _make_zip(tmp_path / "p.zip", "1.2.0")
    with pytest.raises(uh.UpdateError, match="cannot update itself"):
        uh.launch("pip", pkg, str(app), 1, ["x"], "1.2.0", "1.1.0")
    with pytest.raises(uh.UpdateError, match="update file is missing"):
        uh.launch("linux-x64-portable", str(tmp_path / "none.zip"), str(app), 1, ["x"], "1.2.0", "1.1.0")
    with pytest.raises(uh.UpdateError, match="folder was not found"):
        uh.launch("linux-x64-portable", pkg, str(tmp_path / "nope"), 1, ["x"], "1.2.0", "1.1.0")


def test_a_program_started_from_the_package_does_not_inherit_its_bundle_folders(monkeypatch, tmp_path):
    """EX (1.58.1): run.py points SV_DIST / SV_EXAMPLES at its own bundle - the version the update starts (or a one-file
    exe's next start, whose temporary folder is another) must look in its own, not in this one; a folder the user set
    elsewhere stays."""
    bundle = tmp_path / "SignalViewer" / "_internal"
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setenv("SV_DIST", str(bundle / "frontend" / "dist"))
    monkeypatch.setenv("SV_EXAMPLES", str(bundle / "examples"))
    env = uh._clean_env()
    assert "SV_DIST" not in env and "SV_EXAMPLES" not in env
    monkeypatch.setenv("SV_EXAMPLES", str(tmp_path / "lab_examples"))
    assert uh._clean_env()["SV_EXAMPLES"] == str(tmp_path / "lab_examples")
