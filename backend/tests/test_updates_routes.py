"""UP2: the updates routes - state, settings, check, fetch with progress (a copy from a fake folder, a download from a
fake online release), a sha256 mismatch, a cancelled fetch, apply (dry run, and the helper mocked), skip, the message
the helper leaves and the cleanup of the previous version (docs/dev/contracts_up_mr.md §1)."""
import hashlib
import json
import os
import sys
import time
import types

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from app import prefs, updates  # noqa: E402
from app.main import app  # noqa: E402
from app.routes import system  # noqa: E402
from test_updates import ZIP, clean, online, wait_bg, zip_bytes  # noqa: E402,F401  (the fixtures)

client = TestClient(app)


def wait_job(jid, timeout=15.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get("/api/jobs/%s" % jid).json()
        if j["state"] != "running":
            return j
        time.sleep(0.05)
    raise AssertionError("the job did not end")


def auto_check():
    """POST /check as the page sends it after start: pending while the background scan runs, then its result."""
    r = client.post("/api/updates/check", json={}).json()
    if r["why"] == updates.PENDING:
        wait_bg()
        r = client.post("/api/updates/check", json={}).json()
    return r


def share(tmp_path, version="1.60.0", data=None):
    d = tmp_path / "share"
    d.mkdir(exist_ok=True)
    (d / (ZIP % version)).write_bytes(data or zip_bytes())
    return d


def test_state_shape():
    s = client.get("/api/updates/state").json()
    assert set(s) == {"kind", "version", "settings", "asked", "suggestedFolder", "onlineAllowed", "onlineReason",
                      "noUpdates", "noUpdatesReason", "offer", "skipped", "message", "lastCheck", "folderProblem",
                      "updating", "pending", "signature", "failures", "failuresWeekly", "nextCheck"}
    assert s["lastCheck"] is None and s["folderProblem"] is None and s["nextCheck"] is None and s["failures"] == 0
    assert s["kind"] == "windows-x64-portable" and s["version"] == "1.57.0"
    assert s["settings"] == {"mode": "folder", "folder": ""} and s["asked"] is False and s["offer"] is None


def test_about_names_the_places():
    """UG: Help ▸ About - where the app is installed and where it keeps settings and the update's log."""
    a = client.get("/api/updates/about").json()
    assert set(a) == {"appDir", "dataDir", "updateLog"}
    assert a["appDir"] == updates.app_dir() and a["dataDir"] == prefs.APP_DIR       # (the tests pretend a portable package)
    assert os.path.basename(a["updateLog"]) == "update.log"     # in SV_LOG_DIR, else ~/.signalviewer/logs



def test_about_from_source_names_the_checkout(monkeypatch):
    monkeypatch.setenv("SV_UPDATES_KIND", "source")
    assert client.get("/api/updates/about").json()["appDir"] == prefs._RUN_DIR


def test_settings_route(tmp_path):
    r = client.post("/api/updates/settings", json={"mode": "bogus"})
    assert r.status_code == 400
    s = client.post("/api/updates/settings", json={"mode": "folder", "folder": str(tmp_path), "asked": True}).json()
    assert s["settings"] == {"mode": "folder", "folder": str(tmp_path)} and s["asked"] is True
    saved = prefs.ui_settings()
    assert saved["updatesMode"] == "folder" and saved["updatesAsked"] is True and saved["updatesFolder"] == str(tmp_path)
    s = client.post("/api/updates/settings", json={"mode": "off"}).json()      # a subset keeps the rest
    assert s["settings"] == {"mode": "off", "folder": str(tmp_path)}


def test_folder_fetch_and_apply_dry_run(tmp_path, monkeypatch):
    data = zip_bytes(20)
    d = share(tmp_path, data=data)
    client.post("/api/updates/settings", json={"folder": str(d)})
    r = auto_check()
    assert r["offer"]["version"] == "1.60.0" and r["why"]["folder"] == "ok"
    assert client.get("/api/updates/state").json()["offer"]["version"] == "1.60.0"
    assert client.post("/api/updates/fetch", json={"version": "1.59.0"}).status_code == 409
    assert client.post("/api/updates/apply", json={"version": "1.60.0"}).status_code == 409    # not fetched yet
    job = client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()
    assert job["kind"] == "update-fetch"
    j = wait_job(job["id"])
    assert j["state"] == "done", j
    res = j["result"]
    assert res["version"] == "1.60.0" and res["size"] == len(data)
    assert res["path"] == os.path.join(updates.updates_dir(), "1.60.0", ZIP % "1.60.0")
    with open(res["path"], "rb") as f:
        assert f.read() == data
    assert (d / (ZIP % "1.60.0")).read_bytes() == data       # the folder is only read
    monkeypatch.setenv("SV_UPDATES_NO_APPLY", "1")
    assert client.post("/api/updates/apply", json={"version": "1.60.0"}).json() == \
        {"ok": True, "closing": "none", "dryRun": True}
    assert not updates.QUIT.is_set()


def test_apply_starts_the_helper_and_closes(tmp_path, monkeypatch):
    d = share(tmp_path)
    client.post("/api/updates/settings", json={"folder": str(d)})
    auto_check()
    assert wait_job(client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()["id"])["state"] == "done"
    calls = []
    helper = types.ModuleType("app.update_helper")

    class UpdateError(Exception):
        pass
    helper.UpdateError = UpdateError
    helper.launch = lambda *a, **k: calls.append(a)
    monkeypatch.setitem(sys.modules, "app.update_helper", helper)
    import app as app_pkg
    monkeypatch.setattr(app_pkg, "update_helper", helper, raising=False)
    monkeypatch.setattr(system, "CLOSE_WINDOW", [])
    r = client.post("/api/updates/apply", json={"version": "1.60.0"}).json()
    assert r == {"ok": True, "closing": "server", "dryRun": False}
    kind, package, app_dir, pid, cmd, version, from_version = calls[0]
    assert kind == "windows-x64-portable" and package.endswith(ZIP % "1.60.0") and pid == os.getpid()
    assert version == "1.60.0" and from_version == "1.57.0" and cmd[0].endswith("pythonw.exe")
    assert updates.QUIT.wait(3.0)
    # window mode: the window is closed (as /api/window/close does), not the server
    updates.QUIT.clear()
    closed = []
    monkeypatch.setattr(system, "CLOSE_WINDOW", [lambda: closed.append(1)])
    monkeypatch.setitem(system.WINDOW_STATE, "close_ok", False)
    assert client.post("/api/updates/apply", json={"version": "1.60.0"}).json()["closing"] == "window"
    t0 = time.time()
    while not closed and time.time() - t0 < 3:
        time.sleep(0.05)
    assert closed and system.WINDOW_STATE["close_ok"] is True and not updates.QUIT.is_set()

    def refuse(*a, **k):
        raise UpdateError("The app folder is in use: close the other copy and try again.")
    helper.launch = refuse
    r = client.post("/api/updates/apply", json={"version": "1.60.0"})
    assert r.status_code == 409 and "in use" in r.json()["detail"]


def test_pip_cannot_fetch_or_apply(tmp_path, monkeypatch):
    monkeypatch.setenv("SV_UPDATES_KIND", "pip")
    d = share(tmp_path)
    client.post("/api/updates/settings", json={"folder": str(d)})
    assert auto_check()["offer"]["pipCommand"]
    assert client.post("/api/updates/fetch", json={"version": "1.60.0"}).status_code == 409
    r = client.post("/api/updates/apply", json={"version": "1.60.0"})
    assert r.status_code == 409 and "pip install" in r.json()["detail"]


def test_online_download(online):
    data = zip_bytes(10)
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", data)
    client.post("/api/updates/settings", json={"mode": "folder+online", "folder": ""})
    assert auto_check()["offer"]["source"] == "online"
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.59.0"}).json()["id"])
    assert j["state"] == "done" and j["result"]["size"] == len(data)
    with open(j["result"]["path"], "rb") as f:
        assert hashlib.sha256(f.read()).hexdigest() == hashlib.sha256(data).hexdigest()


def test_online_sha256_mismatch_deletes(online):
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", zip_bytes(), sha256="0" * 64)
    client.post("/api/updates/settings", json={"mode": "folder+online", "folder": ""})
    auto_check()
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.59.0"}).json()["id"])
    assert j["state"] == "error" and "checksum" in j["error"]
    folder = os.path.join(updates.updates_dir(), "1.59.0")
    assert not os.listdir(folder)
    assert client.post("/api/updates/apply", json={"version": "1.59.0"}).status_code == 409


def test_online_size_mismatch_deletes(online):
    data = zip_bytes()
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", data)
    online.latest["packages"]["windows-x64-portable"]["size"] = len(data) + 5
    client.post("/api/updates/settings", json={"mode": "folder+online", "folder": ""})
    auto_check()
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.59.0"}).json()["id"])
    assert j["state"] == "error" and "incomplete" in j["error"]
    assert not os.listdir(os.path.join(updates.updates_dir(), "1.59.0"))


def test_cancelled_fetch_leaves_nothing(online, monkeypatch):
    monkeypatch.setattr(updates, "CHUNK", 4096)
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", os.urandom(400_000))
    online.slow = 0.02                   # ~2 s for the whole file
    client.post("/api/updates/settings", json={"mode": "folder+online", "folder": ""})
    auto_check()
    jid = client.post("/api/updates/fetch", json={"version": "1.59.0"}).json()["id"]
    t0 = time.time()
    while client.get("/api/jobs/%s" % jid).json()["progress"] <= 0 and time.time() - t0 < 5:
        time.sleep(0.02)
    j = client.get("/api/jobs/%s" % jid).json()
    assert j["phase"] == "download" and j["state"] == "running"
    assert client.post("/api/jobs/%s/cancel" % jid).json()["cancelled"] is True
    assert wait_job(jid)["state"] == "cancelled"
    assert not os.listdir(os.path.join(updates.updates_dir(), "1.59.0"))


def test_broken_copy_in_folder_is_not_kept(tmp_path):
    d = share(tmp_path)
    client.post("/api/updates/settings", json={"folder": str(d)})
    auto_check()
    (d / (ZIP % "1.60.0")).write_bytes(b"PK broken now")        # replaced between the check and Update now
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()["id"])
    assert j["state"] == "error"
    assert not os.listdir(os.path.join(updates.updates_dir(), "1.60.0"))


def test_skip_route(tmp_path):
    d = share(tmp_path)
    client.post("/api/updates/settings", json={"folder": str(d)})
    auto_check()
    s = client.post("/api/updates/skip", json={"version": "1.60.0"}).json()
    assert s["skipped"] == "1.60.0" and s["offer"]["skipped"] is True
    assert auto_check()["offer"] is None
    assert client.post("/api/updates/check", json={"manual": True}).json()["offer"]["skipped"] is True
    assert client.post("/api/updates/skip", json={"version": "soon"}).status_code == 400


def _message(ok, version):
    os.makedirs(updates.updates_dir(), exist_ok=True)
    with open(updates.message_path(), "w", encoding="utf-8") as f:
        json.dump({"ok": ok, "version": version, "from": "1.56.0", "kind": "windows-x64-portable",
                   "message": "Updated." if ok else "The update failed: the old version was put back.",
                   "log": None, "at": 1700000000.5}, f)


def test_message_shown_until_dismissed():
    _message(False, "1.58.0")
    m = client.get("/api/updates/state").json()["message"]
    assert m["ok"] is False and m["version"] == "1.58.0" and m["at"] == pytest.approx(1700000000.5)
    assert client.post("/api/updates/message/dismiss", json={}).json() == {"ok": True}
    assert client.get("/api/updates/state").json()["message"] is None
    assert client.post("/api/updates/message/dismiss", json={}).json() == {"ok": True}    # twice: no error


def test_old_folder_removed_after_a_good_update(tmp_path, monkeypatch):
    pkg = tmp_path / "SignalViewer"
    (pkg / "app").mkdir(parents=True)
    old = tmp_path / "SignalViewer.old"
    (old / "app").mkdir(parents=True)
    monkeypatch.setattr(prefs, "_RUN_DIR", str(pkg / "app"))
    _message(False, "1.57.0")
    updates.cleanup_old()
    assert old.is_dir()                  # a failed update: the old folder is not touched
    _message(True, "1.56.0")
    updates.cleanup_old()
    assert old.is_dir()                  # a message about another version
    _message(True, "1.57.0")
    monkeypatch.setattr(updates, "_cleanup_started", False)
    client.get("/api/updates/state")     # the first state of the process starts it in a thread
    t0 = time.time()
    while old.exists() and time.time() - t0 < 5:
        time.sleep(0.05)
    assert not old.exists() and pkg.is_dir()


# ------------------------------------------------------------------ UPp: old downloads are cleaned up

def _fresh_updates_dir():
    import shutil
    shutil.rmtree(updates.updates_dir(), ignore_errors=True)
    os.makedirs(updates.updates_dir())
    return updates.updates_dir()


def _put(path, data=b"x", age=0.0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    if age:
        t = time.time() - age
        os.utime(path, (t, t))


def test_cleanup_removes_old_packages_and_keeps_the_waiting_one(tmp_path):
    root = _fresh_updates_dir()
    for v in ("1.50.0", "1.57.0"):                              # not newer than this version (1.57.0): removed
        _put(os.path.join(root, v, ZIP % v))
    _put(os.path.join(root, "1.60.0", ZIP % "1.60.0"))          # fetched and waiting to be applied: kept
    _put(os.path.join(root, "1.60.0", "a.zip.part"), age=2 * 86400)   # left by a copy that never finished
    _put(os.path.join(root, "1.61.0", "b.zip.part"))            # a copy going on now (or minutes ago): kept
    _put(os.path.join(root, "notes", "keep.txt"))               # not a version: not ours to remove
    _put(os.path.join(root, "helper", "update.ps1"))
    outside = tmp_path / "outside"
    _put(str(outside / "precious.txt"))
    if hasattr(os, "symlink"):
        try:
            os.symlink(str(outside), os.path.join(root, "1.10.0"))       # a link named like an old version
        except OSError:
            pass
    _message(True, "1.57.0")
    updates.cleanup_downloads()
    left = sorted(os.listdir(root))
    assert "1.50.0" not in left and "1.57.0" not in left and "helper" not in left     # the helper is done (its message)
    assert os.listdir(os.path.join(root, "1.60.0")) == [ZIP % "1.60.0"]
    assert os.listdir(os.path.join(root, "1.61.0")) == ["b.zip.part"]
    assert os.path.isfile(os.path.join(root, "notes", "keep.txt"))
    assert (outside / "precious.txt").is_file()                 # never anything outside the updates folder
    assert os.path.isfile(updates.message_path())               # kept until dismissed


def test_cleanup_keeps_a_running_helper(tmp_path):
    root = _fresh_updates_dir()
    _put(os.path.join(root, "helper", "sv_update_helper.py"))    # no message yet: the helper may still be working
    updates.cleanup_downloads()
    assert os.path.isdir(os.path.join(root, "helper"))
    os.utime(os.path.join(root, "helper"), (time.time() - 2 * 3600,) * 2)    # ... or it was left long ago
    updates.cleanup_downloads()
    assert not os.path.exists(os.path.join(root, "helper"))


def test_cleanup_waits_for_the_helpers_message(monkeypatch):
    """The helper starts the new version and writes its message seconds later: the first state's cleanup waits for it
    and then removes the previous version's packages and the helper - at this start, not the next."""
    root = _fresh_updates_dir()
    monkeypatch.setattr(updates, "HELPER_WAIT", 5.0)
    _put(os.path.join(root, "helper", "sv_update_helper.py"))
    _put(os.path.join(root, "1.56.0", ZIP % "1.56.0"))
    _put(os.path.join(root, "1.57.0", ZIP % "1.57.0"))
    monkeypatch.setattr(updates, "_cleanup_started", False)
    client.get("/api/updates/state")
    time.sleep(0.6)
    assert os.path.isdir(os.path.join(root, "helper"))          # still waiting for the message
    _message(True, "1.57.0")
    t0 = time.time()
    while sorted(os.listdir(root)) != ["last-update.json"] and time.time() - t0 < 5:     # the end state, not "helper gone"
        time.sleep(0.05)
    assert sorted(os.listdir(root)) == ["last-update.json"]


def test_a_complete_earlier_copy_is_used_again(tmp_path, monkeypatch):
    _fresh_updates_dir()
    d = share(tmp_path, data=zip_bytes(20))
    client.post("/api/updates/settings", json={"folder": str(d)})
    auto_check()
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()["id"])
    assert j["state"] == "done"
    copies = []
    real = updates._copy
    monkeypatch.setattr(updates, "_copy", lambda *a: copies.append(1) or real(*a))
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()["id"])
    assert j["state"] == "done" and not copies                  # Update now again: not copied a second time
    with open(j["result"]["path"], "wb") as f:                  # damaged meanwhile (same size): copied again
        f.write(b"\0" * j["result"]["size"])
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()["id"])
    assert j["state"] == "done" and copies == [1]


def test_an_earlier_download_is_used_again_when_its_sha256_matches(online, monkeypatch):
    _fresh_updates_dir()
    data = zip_bytes(12)
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", data)
    client.post("/api/updates/settings", json={"mode": "folder+online", "folder": ""})
    auto_check()
    assert wait_job(client.post("/api/updates/fetch", json={"version": "1.59.0"}).json()["id"])["state"] == "done"
    n = len([c for c in online.calls if c.endswith(".zip")])
    assert wait_job(client.post("/api/updates/fetch", json={"version": "1.59.0"}).json()["id"])["state"] == "done"
    assert len([c for c in online.calls if c.endswith(".zip")]) == n           # not downloaded again


# ------------------------------------------------------------------ UPp: an install that cannot update itself

def test_an_install_for_all_users_says_so_at_the_offer(tmp_path, monkeypatch):
    import app.update_helper as uh
    monkeypatch.setenv("SV_UPDATES_KIND", "windows-x64-installer")
    monkeypatch.setattr(updates, "_pretended", lambda: False)
    appd = tmp_path / "Program Files" / "Signal Viewer"
    appd.mkdir(parents=True)
    monkeypatch.setattr(updates, "app_dir", lambda kind=None: str(appd))
    monkeypatch.setattr(uh, "writable", lambda folder: False)
    monkeypatch.setattr(updates, "_needs_admin", None)
    d = tmp_path / "share"
    d.mkdir()
    setup = d / "SignalViewer-Setup-1.60.0.exe"
    setup.write_bytes(b"MZ" + b"\0" * 100)
    client.post("/api/updates/settings", json={"folder": str(d)})
    updates._work_out_admin()                  # the background thread's work (the first state's, the automatic check's)
    o = auto_check()["offer"]
    assert o["version"] == "1.60.0" and o["needsAdmin"] is True and o["adminPath"] == str(setup)
    assert client.get("/api/updates/state").json()["offer"]["needsAdmin"] is True
    # UPl: Update now is offered all the same - Windows asks for an administrator's approval when the Setup runs
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()["id"])
    assert j["state"] == "done"


def test_a_writable_install_offers_update_now(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "_needs_admin", None)
    updates._work_out_admin()
    assert updates._needs_admin is False                         # SV_UPDATES_KIND pretends: its folder says nothing
    d = share(tmp_path)
    client.post("/api/updates/settings", json={"folder": str(d)})
    o = auto_check()["offer"]
    assert o["needsAdmin"] is False and o["adminPath"] is None
    monkeypatch.setenv("SV_UPDATES_NEEDS_ADMIN", "1")
    assert updates.needs_admin_now() is True
    monkeypatch.setenv("SV_UPDATES_KIND", "pip")
    assert updates.needs_admin_now() is False                    # pip / source never update themselves


def test_a_folder_gone_since_the_check_says_what_to_do(tmp_path):
    """UPp: the share went offline (or the file was removed) between the check and Update now."""
    d = share(tmp_path)
    client.post("/api/updates/settings", json={"folder": str(d)})
    auto_check()
    os.remove(d / (ZIP % "1.60.0"))
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()["id"])
    assert j["state"] == "error" and "could not be read in the updates folder" in j["error"] and "reachable" in j["error"]


def test_state_says_an_update_is_finishing():
    """UPp: the helper writes its message seconds after it started the new version - state says so, and the page
    reads it again to show *updated to …* at this start (not only at the next)."""
    root = _fresh_updates_dir()
    assert client.get("/api/updates/state").json()["updating"] is False
    _put(os.path.join(root, "helper", "sv_update_helper.py"))
    assert client.get("/api/updates/state").json()["updating"] is True
    _message(True, "1.57.0")
    s = client.get("/api/updates/state").json()
    assert s["updating"] is False and s["message"]["ok"] is True


# ------------------------------------------------------------------ UPl: no limitations left

def test_a_7z_works_for_the_windows_portable_and_the_zip_is_preferred(tmp_path):
    """UPl item 4: the app extracts the package itself, so the Windows portable kind takes the .7z too; with both of
    one version the .zip (Windows opens it without 7-Zip)."""
    py7zr = pytest.importorskip("py7zr")
    d = tmp_path / "share"
    d.mkdir()
    src = tmp_path / "src" / "SignalViewer"
    src.mkdir(parents=True)
    (src / "f.txt").write_bytes(b"x")
    with py7zr.SevenZipFile(d / "SignalViewer-1.61.0-Windows-x64-portable.7z", "w") as z:
        z.writeall(src, "SignalViewer")
    o, why = updates.scan_folder(str(d), "windows-x64-portable", "1.57.0", 0)
    assert why == "ok" and o["file"].endswith(".7z")
    (d / "SignalViewer-1.61.0-Windows-x64-portable.zip").write_bytes(zip_bytes())
    assert updates.scan_folder(str(d), "windows-x64-portable", "1.57.0", 0)[0]["file"].endswith(".zip")


def test_fetch_extracts_a_portable_package_beside_the_app(tmp_path, monkeypatch):
    """UPl item 4: fetch's last phase extracts the package to <app>.new (with its progress); apply gives the helper
    the extracted folder."""
    target = tmp_path / "SignalViewer.new"
    monkeypatch.setattr(updates, "_extract_to", lambda kind: str(target))
    d = share(tmp_path)
    client.post("/api/updates/settings", json={"folder": str(d)})
    auto_check()
    phases = []
    r = updates.fetch("1.60.0", lambda f, ph="": phases.append((round(f, 2), ph)))
    assert os.path.isfile(target / "f0.txt") and r["version"] == "1.60.0"
    ex = [f for f, ph in phases if ph == "extract"]
    assert ex and min(ex) >= 0.45 and max(ex) <= 1.0 and [ph for _f, ph in phases].index("extract") > 0
    calls = []
    import app.update_helper as uh
    monkeypatch.setattr(uh, "launch", lambda *a, **k: calls.append(k))
    monkeypatch.setattr(system, "CLOSE_WINDOW", [])
    assert updates.apply("1.60.0")["ok"]
    assert calls == [{"extracted": str(target)}]
    updates.QUIT.clear()


def _pending(version="1.60.0", tries=1, app_dir="SignalViewer", extracted=None, package=None):
    root = updates.updates_dir()
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "pending.json"), "w", encoding="utf-8") as f:
        json.dump({"version": version, "kind": "windows-x64-portable", "appDir": app_dir, "tries": tries,
                   "extracted": extracted, "package": package, "error": "the app's folder is in use", "at": 1.0}, f)


def test_a_pending_update_in_state_cancel_and_try_again(tmp_path):
    """UPl item 2: Settings ▸ Updates shows the waiting update (Cancel drops it with its files; Try again makes it the
    offer - fetch finds the kept file complete)."""
    root = _fresh_updates_dir()
    pkg = os.path.join(root, "1.60.0", ZIP % "1.60.0")
    _put(pkg, zip_bytes())
    _pending(package=pkg)
    p = client.get("/api/updates/state").json()["pending"]
    assert p == {"version": "1.60.0", "tries": 1, "maxTries": 3, "waiting": True, "error": "the app's folder is in use",
                 "at": 1.0}
    r = client.post("/api/updates/retry", json={"version": "1.60.0"}).json()
    assert r["offer"]["version"] == "1.60.0" and r["offer"]["source"] == "folder"
    assert client.get("/api/updates/state").json()["pending"] is None           # this try replaces the record
    j = wait_job(client.post("/api/updates/fetch", json={"version": "1.60.0"}).json()["id"])
    assert j["state"] == "done" and j["result"]["path"] == pkg                 # the kept file, not copied again
    _pending(package=pkg, tries=3)
    assert client.get("/api/updates/state").json()["pending"]["waiting"] is False
    s = client.post("/api/updates/pending/cancel", json={}).json()
    assert s["pending"] is None
    t0 = time.time()
    while os.path.exists(os.path.join(root, "1.60.0")) and time.time() - t0 < 5:
        time.sleep(0.05)
    assert not os.path.exists(os.path.join(root, "1.60.0"))
    r = client.post("/api/updates/retry", json={"version": "1.60.0"})
    assert r.status_code == 409 and "no longer kept" in r.json()["detail"]


def test_a_pending_update_is_tried_at_the_start(tmp_path, monkeypatch):
    """UPl item 2: run.py's start launches the helper for a pending update and ends - once per start (TRIED_ENV),
    never after MAX_TRIES, never while this user's app runs, and a record for another copy is dropped."""
    import app.update_helper as uh
    root = _fresh_updates_dir()
    appd = tmp_path / "SignalViewer"
    appd.mkdir()
    new = tmp_path / "SignalViewer.new"
    new.mkdir()
    monkeypatch.setattr(updates, "app_dir", lambda kind=None: str(appd))
    monkeypatch.setattr(updates, "_pretended", lambda: False)
    calls = []
    monkeypatch.setattr(uh, "launch", lambda *a, **k: calls.append((a, k)))
    _pending(app_dir=str(appd), extracted=str(new))
    monkeypatch.setenv(uh.TRIED_ENV, "1")
    assert updates.apply_pending_at_start() is False and uh.TRIED_ENV not in os.environ and not calls
    assert updates.apply_pending_at_start() is True
    (a, k), = calls
    assert a[0] == "windows-x64-portable" and a[2] == str(appd) and a[3] == os.getpid() and a[5] == "1.60.0"
    assert k == {"extracted": str(new)}
    from app import push
    with open(push.PUSH_FILE, "w", encoding="utf-8") as f:              # this user's app runs (a live process)
        json.dump({"pid": os.getppid(), "url": "http://127.0.0.1:1"}, f)
    try:
        assert updates.apply_pending_at_start() is False
    finally:
        os.remove(push.PUSH_FILE)
    _pending(app_dir=str(appd), extracted=str(new), tries=3)
    assert updates.apply_pending_at_start() is False and os.path.isfile(os.path.join(root, "pending.json"))
    _pending(app_dir=str(tmp_path / "elsewhere"), extracted=str(new))
    assert updates.apply_pending_at_start() is False and not os.path.exists(os.path.join(root, "pending.json"))
    assert len(calls) == 1


def test_a_failed_update_offers_try_again_and_its_package_goes(tmp_path):
    """UPl item 6: a failed update's package is kept for one Try again; dismissing the failure deletes it, and so do
    seven days; a pending update's package stays."""
    root = _fresh_updates_dir()
    _put(os.path.join(root, "1.60.0", ZIP % "1.60.0"), zip_bytes())
    _message(False, "1.60.0")
    m = client.get("/api/updates/state").json()["message"]
    assert m["canRetry"] is True and m["pending"] is False and m["path"] is None
    client.post("/api/updates/message/dismiss", json={})
    t0 = time.time()
    while os.path.exists(os.path.join(root, "1.60.0")) and time.time() - t0 < 5:
        time.sleep(0.05)
    assert not os.path.exists(os.path.join(root, "1.60.0"))
    _message(False, "1.60.0")
    assert client.get("/api/updates/state").json()["message"]["canRetry"] is False     # nothing kept: no Try again
    week = 8 * 86400
    _put(os.path.join(root, "1.61.0", ZIP % "1.61.0"), age=week)
    _put(os.path.join(root, "1.62.0", ZIP % "1.62.0"), age=week)
    _put(os.path.join(root, "1.63.0", ZIP % "1.63.0"))
    os.utime(os.path.join(root, "1.61.0"), (time.time() - week,) * 2)
    os.utime(os.path.join(root, "1.62.0"), (time.time() - week,) * 2)
    _pending(version="1.62.0")
    updates.cleanup_downloads()
    left = sorted(os.listdir(root))
    assert "1.61.0" not in left and "1.62.0" in left and "1.63.0" in left


def test_open_folder_only_for_the_updates_own_files(tmp_path, monkeypatch):
    """UPl item 7: Open folder beside Copy - only the folders of the update's own files (a fetched package, its log),
    through the app's one way of opening a folder."""
    from app.routes import updates as routes
    opened = []
    monkeypatch.setattr(routes, "reveal_folder", opened.append)
    root = _fresh_updates_dir()
    pkg = os.path.join(root, "1.60.0", ZIP % "1.60.0")
    _put(pkg)
    assert client.post("/api/updates/reveal", json={"path": pkg}).json() == {"folder": os.path.realpath(os.path.dirname(pkg))}
    r = client.post("/api/updates/reveal", json={"path": str(tmp_path)})
    assert r.status_code == 400 and "Only the folders" in r.json()["detail"]
    r = client.post("/api/updates/reveal", json={"path": os.path.join(root, "..", "ui_settings.json")})
    assert r.status_code == 400
    assert opened == [os.path.realpath(os.path.dirname(pkg))]


def test_an_unused_extracted_update_is_removed_at_the_next_start(tmp_path, monkeypatch):
    """UPl item 4: <app>.new left by an update that did not run (Cancel at the unsaved-work question) goes at the next
    start - not one a pending update waits with."""
    _fresh_updates_dir()
    appd = tmp_path / "SignalViewer"
    (tmp_path / "SignalViewer.new" / "x").mkdir(parents=True)
    monkeypatch.setattr(updates, "app_dir", lambda kind=None: str(appd))
    monkeypatch.setattr(updates, "_pretended", lambda: False)
    monkeypatch.setattr(updates, "_extracted", {})      # an earlier test's fetch may have left its record
    _pending(app_dir=str(appd), extracted=str(tmp_path / "SignalViewer.new"))
    updates.cleanup_new()
    assert (tmp_path / "SignalViewer.new").is_dir()
    os.remove(os.path.join(updates.updates_dir(), "pending.json"))
    updates.cleanup_new()
    assert sorted(os.listdir(tmp_path)) == []


def test_a_setup_to_run_by_hand_is_kept_when_the_message_is_closed():
    root = _fresh_updates_dir()
    pkg = os.path.join(root, "1.60.0", "SignalViewer-Setup-1.60.0.exe")
    _put(pkg, b"MZ")
    with open(updates.message_path(), "w", encoding="utf-8") as f:
        json.dump({"ok": False, "version": "1.60.0", "from": "1.57.0", "kind": "windows-x64-installer", "at": 1,
                   "message": "Windows did not get an administrator's approval", "log": None, "path": pkg}, f)
    assert client.get("/api/updates/state").json()["message"]["path"] == pkg
    client.post("/api/updates/message/dismiss", json={})
    time.sleep(0.3)
    assert os.path.isfile(pkg) and not os.path.exists(updates.message_path())
