"""U1 / U3 (the 1.58.1 -> 1.59.0 field case): while an update is being installed (a live journal), the previous
version's copy <app>.old is never removed by a start, a start that is not the updater's own says so and ends (its
files wait for the start the updater makes), and no second update is launched over the first."""
import json
import os
import subprocess
import sys
import time

import pytest

from app import prefs, update_helper as uh, updates

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


@pytest.fixture
def journal(tmp_path, monkeypatch):
    """A fake install: the app's folder with <app>.old beside it, a good message for this version, and a writer of the
    journal (live: a running process that is not this test's parent; dead: a process that has ended)."""
    pkg = tmp_path / "SignalViewer"
    (pkg / "app").mkdir(parents=True)
    old = tmp_path / "SignalViewer.old"
    (old / "app").mkdir(parents=True)
    monkeypatch.setattr(prefs, "_RUN_DIR", str(pkg / "app"))
    monkeypatch.setenv("SV_UPDATES_KIND", "windows-x64-portable")     # app_dir(): the folder above run.py's
    root = updates.updates_dir()
    os.makedirs(root, exist_ok=True)
    with open(updates.message_path(), "w", encoding="utf-8") as f:
        json.dump({"ok": True, "version": updates.__version__, "from": "1.0.0", "kind": "windows-x64-installer",
                   "message": "Updated.", "log": None, "at": 1}, f)
    procs = []

    def write(alive=True, pid=None):
        if pid is None:
            p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            procs.append(p)
            if not alive:
                p.kill()
                p.wait()
            pid = p.pid
        uh.write_journal(root, {"id": "x1", "kind": "windows-x64-installer", "appDir": str(pkg), "new": "C:\\Setup.exe",
                                "old": str(old), "version": "9.9.9", "from": updates.__version__, "pid": pid,
                                "at": time.time(), "phase": "install"})
    yield old, write
    for p in procs:
        p.kill()
        p.wait()
    uh.clear_journal(root)
    for f in (updates.message_path(), os.path.join(root, updates.OPENS_NAME)):
        if os.path.exists(f):
            os.remove(f)


def test_cleanup_old_waits_while_a_journal_is_there(journal):
    old, write = journal
    write(alive=True)
    updates.cleanup_old()
    assert old.is_dir()                  # U1: the update that still runs needs its copy
    write(alive=False)
    updates.cleanup_old()
    assert old.is_dir()                  # one an interruption left: its recovery needs it too
    uh.clear_journal(updates.updates_dir())
    updates.cleanup_old()
    assert not old.exists()              # no journal, a good update to this version: removed


def test_a_start_during_a_live_journal_is_not_the_apps(journal, monkeypatch):
    _, write = journal
    assert updates.update_in_progress() is False                     # no journal
    write(alive=False)
    assert updates.update_in_progress() is False                     # an abandoned one: settled by recover_at_start
    write(alive=True)
    assert updates.update_in_progress() is True
    monkeypatch.setenv(uh.STARTED_ENV, "1")                          # the updater's own start
    assert updates.update_in_progress() is False and uh.STARTED_ENV not in os.environ
    write(pid=os.getppid())                                          # started by an updater of an older version
    assert updates.update_in_progress() is False


def test_its_files_wait_for_the_next_start(journal, monkeypatch):
    shown = []
    monkeypatch.setattr(uh, "show_note", lambda text, lang="en": shown.append((text, lang)))
    a, b = os.path.abspath("run_1.csv"), os.path.abspath("run 2.bin")
    text = updates.tell_updating([a])
    assert shown == [(text, "en")] and "being installed" in text and "files you opened" in text
    updates.tell_updating([b, a])                                    # a second start: added, once each
    assert sorted(updates.take_opens()) == sorted([a, b])
    assert updates.take_opens() == []                                # taken once
    assert "files you opened" not in updates.tell_updating([])
    updates.queue_opens([a])
    with open(os.path.join(updates.updates_dir(), updates.OPENS_NAME), encoding="utf-8") as f:
        o = json.load(f)
    o["at"] = time.time() - updates.OPENS_AGE - 10
    with open(os.path.join(updates.updates_dir(), updates.OPENS_NAME), "w", encoding="utf-8") as f:
        json.dump(o, f)
    assert updates.take_opens() == []                                # too old: not opened out of the blue


def test_the_note_in_hebrew(journal, monkeypatch):
    monkeypatch.setattr(uh, "ui_lang", lambda: "he")
    monkeypatch.setattr(uh, "show_note", lambda text, lang="en": None)
    assert "מותקן" in updates.tell_updating(["/x.csv"]) and "הקבצים" in updates.busy_note(True)


def test_no_second_update_over_a_running_one(journal, tmp_path, monkeypatch):
    _, write = journal
    write(alive=True)
    monkeypatch.setattr(uh, "_home", lambda: prefs.APP_DIR)
    monkeypatch.setattr(uh, "_start_detached", lambda *a, **k: pytest.fail("a second updater was started"))
    app = tmp_path / "SignalViewer"
    setup = tmp_path / "SignalViewer-Setup-9.9.9.exe"
    setup.write_bytes(b"MZ")
    with pytest.raises(uh.UpdateError, match="being installed already"):
        uh.launch("windows-x64-installer", str(setup), str(app), 1, [str(app / "SignalViewer.exe")], "9.9.9", "1.0.0")
    assert os.path.exists(updates.message_path())                    # nothing was touched


def test_run_py_started_during_an_update_says_so_and_ends(tmp_path):
    """The whole start (run.py, its own home): a live journal -> the words, exit at once, the file kept for later."""
    home = tmp_path / "home"
    upd = home / ".signalviewer" / "updates"
    upd.mkdir(parents=True)
    writer = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        (upd / "swap.json").write_text(json.dumps({
            "id": "x1", "kind": "linux-x64-portable", "appDir": str(tmp_path / "SignalViewer"), "new": "n", "old": "o",
            "version": "9.9.9", "from": "1.0.0", "pid": writer.pid, "at": time.time(), "phase": "swap"}), encoding="utf-8")
        data = tmp_path / "flight.csv"
        data.write_text("t,x\n0,1\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k not in (uh.STARTED_ENV, "SV_LOG_DIR", "SV_CACHE_DIR")}
        env.update(HOME=str(home), USERPROFILE=str(home), PATH=os.path.dirname(sys.executable))   # no desktop note here
        t0 = time.time()
        r = subprocess.run([sys.executable, os.path.join(ROOT, "run.py"), "--no-build", "--no-open", str(data)],
                           env=env, capture_output=True, text=True, timeout=60, cwd=str(tmp_path))
        assert r.returncode == 0 and "is being installed" in r.stdout, (r.stdout, r.stderr)
        assert time.time() - t0 < 30
        kept = json.loads((upd / updates.OPENS_NAME).read_text(encoding="utf-8"))
        assert kept["paths"] == [str(data)]
    finally:
        writer.kill()
        writer.wait()
