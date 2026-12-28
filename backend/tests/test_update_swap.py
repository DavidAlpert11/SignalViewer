"""SEC2: the portable update's folder swap survives an interruption at ANY point. The helper is stopped (as by the
computer being switched off) at each of its steps, on the real file system; then what the next start does
(update_helper.recover, the app's run.py start) must leave one complete version in the app's folder - the new one once
it was in place, else the old one - with the user's lab inside, nothing half-done beside it, and one message.
The moment between the fallback's two renames (Windows; a file system without an atomic exchange) is covered by the
logon guard: its recover.sh is run here for real; recover.ps1 is checked as text."""
import json
import os
import pathlib
import plistlib
import subprocess
import sys
import tempfile

import pytest

from app import update_helper as uh

sys.path.insert(0, os.path.dirname(__file__))
from test_update_helper import _dead_pid, _make_app, _make_zip, _version  # noqa: E402


class Stop:
    """Stops the helper at the n-th time it reaches step `name`."""

    def __init__(self, name, nth=1):
        self.name, self.nth, self.seen = name, nth, 0

    def __call__(self, step):
        if step == self.name:
            self.seen += 1
            if self.seen == self.nth:
                raise uh._Crash(step)


def _fake_exchange(a, b):
    t = a + ".x"
    os.rename(a, t)
    os.rename(b, a)
    os.rename(t, b)
    return True


RUNONCE = {}


def _fake_runonce(updates, j, on, prefer):
    if on:
        uh.recover_ps1(j, prefer)       # the script is still made (its text is checked below)
        RUNONCE[uh.GUARD] = prefer
    else:
        RUNONCE.pop(uh.GUARD, None)


def _setup(tmp_path, monkeypatch, exchange=True, exit_code=None):
    app = tmp_path / "SignalViewer"
    _make_app(app, "1.1.0")
    updates = tmp_path / "home" / "updates"
    updates.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(uh, "_start_detached", lambda cmd, cwd, extra_env=None: subprocess.Popen(
        [sys.executable, "-c", "import sys; sys.exit(%d)" % (exit_code or 0)]))
    monkeypatch.setenv("SV_UPDATE_PROBE", "0.5")
    guards = []
    if not exchange:
        monkeypatch.setattr(uh, "_exchange", lambda a, b: False)
    elif os.name == "nt":               # the POSIX path's states on Windows' CI too: an exchange faked by three renames
        monkeypatch.setattr(uh, "_exchange", _fake_exchange)
    if os.name == "nt":                 # RunOnce in a dict, never the runner's (or a developer's) registry
        monkeypatch.setattr(uh, "_guard_windows", _fake_runonce)
    real_guard = uh.guard
    monkeypatch.setattr(uh, "guard", lambda u, j, on, prefer="new": guards.append((on, prefer)) or real_guard(u, j, on, prefer))
    pkg = _make_zip(tmp_path / "SignalViewer-1.2.0-Linux-x64-portable.zip", "1.2.0")
    args = uh.helper_args("linux-x64-portable", pkg, str(app), _dead_pid(), [sys.executable, str(app / "start.py")],
                          "1.2.0", "1.1.0", str(updates / "last-update.json"), str(tmp_path / "home" / "logs" / "u.log"))
    return app, updates, args, guards


def _crash(monkeypatch, args, name, nth=1):
    monkeypatch.setattr(uh, "_step", Stop(name, nth))
    with pytest.raises(uh._Crash):
        uh.main(args)
    monkeypatch.setattr(uh, "_step", lambda step: None)


def _recovered(tmp_path, updates, want):
    """recover() as the next start runs it: the journal belongs to no live helper any more."""
    j = json.loads((updates / "swap.json").read_text(encoding="utf-8"))
    j["pid"] = _dead_pid()
    (updates / "swap.json").write_text(json.dumps(j), encoding="utf-8")
    m = uh.recover(str(updates))
    app = tmp_path / "SignalViewer"
    assert m is not None and m["ok"] is (want == "1.2.0"), m
    assert ("finished at this start" if want == "1.2.0" else "was kept as it was") in m["message"]
    assert json.loads((updates / "last-update.json").read_text(encoding="utf-8"))["message"] == m["message"]
    assert _version(app) == want
    assert (app / "lab" / "settings.json").read_bytes() == b'{"lang": "he"}'       # the lab is in the app's folder
    assert not (app / uh.MARK).exists() and not (updates / "swap.json").exists()
    assert not (tmp_path / "SignalViewer.new").exists()
    old = tmp_path / "SignalViewer.old"
    if want == "1.2.0":
        assert _version(old) == "1.1.0"            # removed by the app once it runs (cleanup_old)
    else:
        assert not old.exists() or _version(old) != "1.2.0"
    assert uh.recover(str(updates)) is None        # settled once
    return m


# every point of the swap, with the atomic exchange (Linux / macOS) and with two renames (Windows, the fallback)
@pytest.mark.parametrize("exchange,step,nth,want", [
    (True, "marked", 1, "1.1.0"),          # journal and markers written, nothing moved: the old version stays
    (True, "exchanged", 1, "1.2.0"),       # one atomic call made the new version the app's folder
    (True, "swapped", 1, "1.2.0"),         # ... the old one set aside, the lab not moved yet
    (True, "lab", 1, "1.2.0"),             # ... the lab moved, the new version not started or checked yet
    (True, "committed", 1, "1.2.0"),       # checked and committed, the clean-up not done
    (False, "marked", 1, "1.1.0"),
    (False, "gap", 1, "1.2.0"),            # between the two renames: the app's folder is absent
    (False, "swapped", 1, "1.2.0"),
    (False, "lab", 1, "1.2.0"),
    (False, "committed", 1, "1.2.0"),
])
def test_an_interrupted_update_is_settled_at_the_next_start(tmp_path, monkeypatch, exchange, step, nth, want):
    app, updates, args, guards = _setup(tmp_path, monkeypatch, exchange)
    _crash(monkeypatch, args, step, nth)
    if step == "gap":
        assert not app.exists() and guards == [(True, "new")]
    _recovered(tmp_path, updates, want)


@pytest.mark.parametrize("exchange,step,nth", [
    (True, "rollback", 1),                 # the new version stopped at once: the journal says "rollback", nothing moved yet
    (True, "exchanged", 2),                # the rollback's exchange done, the new folder not removed
    (True, "swapped", 2),
    (False, "rollback", 1),
    (False, "gap", 2),                     # the rollback's two renames: the app's folder absent - the OLD one goes back
    (False, "swapped", 2),
])
def test_an_interrupted_rollback_still_puts_the_old_version_back(tmp_path, monkeypatch, exchange, step, nth):
    app, updates, args, guards = _setup(tmp_path, monkeypatch, exchange, exit_code=3)
    _crash(monkeypatch, args, step, nth)
    if step == "gap":
        assert not app.exists() and guards[-1] == (True, "old")
    _recovered(tmp_path, updates, "1.1.0")


def test_a_second_interruption_while_settling_is_settled_too(tmp_path, monkeypatch):
    app, updates, args, guards = _setup(tmp_path, monkeypatch, exchange=False)
    _crash(monkeypatch, args, "gap")
    j = json.loads((updates / "swap.json").read_text(encoding="utf-8"))
    j["pid"] = _dead_pid()
    (updates / "swap.json").write_text(json.dumps(j), encoding="utf-8")
    monkeypatch.setattr(uh, "_step", Stop("swapped"))
    with pytest.raises(uh._Crash):
        uh.recover(str(updates))
    monkeypatch.setattr(uh, "_step", lambda step: None)
    _recovered(tmp_path, updates, "1.2.0")


def test_a_good_update_leaves_no_journal_marker_or_guard(tmp_path, monkeypatch):
    for exchange in (True, False):
        d = tmp_path / ("x" if exchange else "y")
        d.mkdir()
        app, updates, args, guards = _setup(d, monkeypatch, exchange)
        assert uh.main(args) == 0
        assert _version(app) == "1.2.0" and not (app / uh.MARK).exists() and not (updates / "swap.json").exists()
        assert guards == ([] if exchange else [(True, "new"), (False, "new")])
        assert not any(os.path.exists(e) for e in uh._autostart_entries()) and not RUNONCE   # nothing left at logon


def test_a_journal_a_helper_still_works_on_is_left_alone(tmp_path, monkeypatch):
    app, updates, args, guards = _setup(tmp_path, monkeypatch)
    _crash(monkeypatch, args, "swapped")
    assert uh.journal_alive(json.loads((updates / "swap.json").read_text()))     # this process wrote it
    assert uh.recover(str(updates)) is None and (updates / "swap.json").exists()
    j = json.loads((updates / "swap.json").read_text())
    j["at"] -= uh.JOURNAL_STALE + 1                 # a pid reused after a restart: the journal's age decides
    (updates / "swap.json").write_text(json.dumps(j))
    assert uh.recover(str(updates))["ok"] is True


@pytest.mark.skipif(os.name == "nt", reason="the POSIX guard")
@pytest.mark.parametrize("platform", ["linux", "darwin"])
def test_the_logon_guard_makes_the_folder_whole_by_itself(tmp_path, monkeypatch, platform):
    """The moment no process of the app can run (its folder absent): the logon entry's script, run by the system at
    the next login, renames the complete version into place; the app's start then finishes."""
    monkeypatch.setattr(uh.sys, "platform", platform)
    monkeypatch.setenv("HOME", str(tmp_path / "user's home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "user's home" / ".config"))
    app, updates, args, guards = _setup(tmp_path, monkeypatch, exchange=False)
    _crash(monkeypatch, args, "gap")
    entry, = uh._autostart_entries()
    assert os.path.isfile(entry)
    if platform == "darwin":
        argv = plistlib.loads(open(entry, "rb").read())["ProgramArguments"]
        assert plistlib.loads(open(entry, "rb").read())["RunAtLoad"] is True
    else:
        text = open(entry, encoding="utf-8").read()
        assert "Exec=/bin/sh \"" in text
        argv = ["/bin/sh", str(updates / "recover.sh")]
    assert argv == ["/bin/sh", str(updates / "recover.sh")]
    subprocess.run(argv, check=True, timeout=30)          # what the login runs
    assert _version(app) == "1.2.0" and not os.path.exists(entry)
    _recovered(tmp_path, updates, "1.2.0")


def test_the_windows_logon_script_carries_its_paths_as_json():
    j = {"appDir": "C:\\Users\\O'Brien\\אפליקציה\\Signal Viewer", "new": "C:\\x y\\SignalViewer.new",
         "old": "C:\\x y\\SignalViewer.old", "id": "ab12"}
    text = uh.recover_ps1(j, "old")
    cfg = json.loads(text.split("@'\n", 1)[1].split("\n'@", 1)[0])
    assert cfg == {"app": j["appDir"], "new": j["new"], "old": j["old"], "id": "ab12", "prefer": "old"}
    assert "\n'@" not in json.dumps(cfg)


class _Key:
    def __init__(self, reg):
        self.reg = reg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fake_winreg(reg):
    """The few winreg calls the RunOnce guard makes, on a dict - so every OS's CI runs the Windows code."""
    import types
    w = types.ModuleType("winreg")
    w.HKEY_CURRENT_USER, w.KEY_SET_VALUE, w.REG_SZ = "HKCU", 2, 1
    w.CreateKey = lambda hive, key: (reg.setdefault((hive, key), {}), _Key(reg))[1]
    w.OpenKey = lambda hive, key, res, access: _Key(reg)

    def set_value(k, name, res, typ, value):
        reg[("HKCU", RUN)][name] = value

    def delete_value(k, name):
        if name not in reg.get(("HKCU", RUN), {}):
            raise FileNotFoundError(name)
        del reg[("HKCU", RUN)][name]
    w.SetValueEx, w.DeleteValue = set_value, delete_value
    return w


RUN = r"Software\Microsoft\Windows\CurrentVersion\RunOnce"


def test_the_windows_runonce_guard_is_set_and_removed(monkeypatch):
    """Windows' guard on any OS: the value names recover.ps1 (written beside the journal) and goes away after."""
    with tempfile.TemporaryDirectory(prefix="sv") as short:      # (pytest's own folder is too long for RunOnce when several processes run the tests)
        _runonce_guard(pathlib.Path(short), monkeypatch)


def _runonce_guard(tmp_path, monkeypatch):
    reg = {}
    monkeypatch.setitem(sys.modules, "winreg", _fake_winreg(reg))
    monkeypatch.setattr(sys, "platform", "win32")
    j = {"appDir": str(tmp_path / "SignalViewer"), "new": str(tmp_path / "SignalViewer.new"),
         "old": str(tmp_path / "SignalViewer.old"), "id": "ab12"}
    uh._guard_windows(str(tmp_path), j, True, "new")
    cmd = reg[("HKCU", RUN)][uh.GUARD]
    assert "-File" in cmd and str(tmp_path / "recover.ps1") in cmd and len(cmd) <= 259
    assert '"prefer": "new"' in (tmp_path / "recover.ps1").read_text(encoding="utf-8-sig")
    uh._guard_windows(str(tmp_path), j, False, "new")
    assert reg[("HKCU", RUN)] == {}
    uh._guard_windows(str(tmp_path), j, False, "new")        # already gone: fine
    deep = tmp_path / ("d" * 240)
    deep.mkdir()
    with pytest.raises(OSError, match="too long for RunOnce"):
        uh._guard_windows(str(deep), j, True, "new")         # then guard() logs it; the next start settles


def test_the_installer_script_journals_and_recovers():
    cfg = {"pid": 1, "kind": "windows-x64-installer", "package": "C:\\u\\Setup.exe", "appDir": "C:\\P\\Signal Viewer",
           "restart": ["C:\\P\\Signal Viewer\\SignalViewer.exe"], "version": "1.2.0", "from": "1.1.0",
           "result": "C:\\u\\updates\\last-update.json", "log": "C:\\u\\l.log", "lock": "C:\\u\\starting.lock",
           "setupLog": "C:\\u\\s.log", "backup": "C:\\P\\Signal Viewer.old", "allUsers": True, "elevate": True,
           "script": "C:\\u\\updates\\helper\\update.ps1", "ps": "powershell.exe", "phaseFile": "C:\\u\\p.json",
           "journal": "C:\\u\\updates\\swap.json"}
    s = uh.installer_script(cfg)
    for part in ("JournalStart", "JournalEnd", "-Phase recover", "$Phase -eq 'recover'", "$Phase -eq 'settle'",
                 ".sv-backup-complete", ".sv-installed", "SignalViewerUpdateRecover", "Flush($true)"):
        assert part in s, part
    body = s.split("__CFG__")[0] if "__CFG__" in s else s
    assert body.count("{") == body.count("}") and body.count("(") == body.count(")")
    # the journal's order: written after the app closed, before the backup / Setup
    assert s.index("  WaitClosed\n  JournalStart") < s.index("$r = Elevated 'install'")


def test_the_app_start_settles_or_hands_over(tmp_path, monkeypatch):
    from app import updates
    root = updates.updates_dir()
    os.makedirs(root, exist_ok=True)
    app, upd, args, guards = _setup(tmp_path, monkeypatch)
    _crash(monkeypatch, args, "lab")
    j = json.loads((upd / "swap.json").read_text())
    j.update(pid=_dead_pid(), result=os.path.join(root, "last-update.json"))
    with open(os.path.join(root, "swap.json"), "w", encoding="utf-8") as f:
        json.dump(j, f)
    assert updates.recover_at_start() is False                 # a portable copy: settled here, the start goes on
    assert _version(app) == "1.2.0" and not os.path.exists(os.path.join(root, "swap.json"))
    assert updates.read_message()["ok"] is True
    os.remove(updates.message_path())
    # the installer: update.ps1 -Phase recover takes over and this start ends
    helper = os.path.join(root, "helper")
    os.makedirs(helper, exist_ok=True)
    script = os.path.join(helper, "update.ps1")
    open(script, "w").close()
    started = []
    monkeypatch.setattr(uh, "_start_detached", lambda cmd, cwd, extra_env=None: started.append(cmd))
    ji = dict(j, kind="windows-x64-installer", script=script, pid=_dead_pid())
    with open(os.path.join(root, "swap.json"), "w", encoding="utf-8") as f:
        json.dump(ji, f)
    assert updates.recover_at_start(may_exit=False) is False and not started     # files to open: not now
    assert updates.recover_at_start() is True and started[0][-3:] == [script, "-Phase", "recover"]
    ji["script"] = str(tmp_path / "elsewhere.ps1")                # a journal naming another script: not run
    open(ji["script"], "w").close()
    with open(os.path.join(root, "swap.json"), "w", encoding="utf-8") as f:
        json.dump(ji, f)
    assert updates.recover_at_start() is False
    os.remove(os.path.join(root, "swap.json"))
