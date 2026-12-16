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
    assert "/VERYSILENT /SUPPRESSMSGBOXES /CURRENTUSER /NORESTART /DIR=" in text
    cfg = json.loads(text.split("@'\n", 1)[1].split("\n'@", 1)[0])
    assert cfg["pid"] == 77 and cfg["appDir"] == str(app) and cfg["package"] == str(setup)
    assert cfg["restart"] == [str(app / "SignalViewer.exe")] and cfg["lock"] == str(home / "starting.lock")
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
