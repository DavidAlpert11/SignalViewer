"""SEC (the 1.58.0 review of the self-update): what stops a file that is not the release's from being installed, an
archive from writing outside its folder, an online offer from being used offline, and the local API from being driven
by another web site. One test per attack or failure the review looked at."""
import errno
import hashlib
import io
import json
import os
import sys
import zipfile

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from app import prefs, tiles, updates  # noqa: E402
from app import update_helper as uh  # noqa: E402
from app.main import app  # noqa: E402
from test_updates import ZIP, clean, online, zip_bytes  # noqa: E402,F401  (the fixtures)
from test_updates_routes import _fresh_updates_dir, _pending, _put, wait_job  # noqa: E402

client = TestClient(app)


def share(tmp_path, version="1.60.0", data=None):
    d = tmp_path / "share"
    d.mkdir(exist_ok=True)
    (d / (ZIP % version)).write_bytes(data if data is not None else zip_bytes())
    prefs.update_ui_settings({"updatesFolder": str(d)})
    return d


def latest_beside(d, version, data, sha=None, size=None):
    name = ZIP % version
    (d / "latest.json").write_text(json.dumps({"version": version, "packages": {"windows-x64-portable": {
        "file": name, "sha256": sha or hashlib.sha256(data).hexdigest(), "size": len(data) if size is None else size}}}))


def fetch(version="1.60.0"):
    r = client.post("/api/updates/fetch", json={"version": version})
    return r if r.status_code != 200 else wait_job(r.json()["id"])


# ------------------------------------------------------------------ the download

@pytest.mark.parametrize("url,used", [
    ("https://mirror.example/latest.json", True),
    ("http://127.0.0.1:9/latest.json", True),
    ("http://localhost:9/latest.json", True),
    ("http://evil.example/latest.json", False),         # plain http to another machine: ignored, GitHub is used
    ("file:///etc/passwd", False),
])
def test_the_url_override_is_https_or_this_computer(monkeypatch, url, used):
    monkeypatch.setenv("SV_UPDATES_URL", url)
    assert updates.latest_url() == ((url, True) if used else (updates.LATEST_URL, False))
    assert updates._url_allowed("http://evil.example/SignalViewer-Setup-1.60.0.exe") is False


def test_latest_json_cannot_offer_an_older_file_under_a_newer_number():
    data = {"version": "1.60.0", "packages": {"windows-x64-portable": {
        "file": ZIP % "1.50.0", "sha256": "ab" * 32, "size": 1}}}
    with pytest.raises(ValueError, match="is not version 1.60.0"):
        updates.parse_latest(data, "windows-x64-portable", "https://github.com/x/latest.json")


def test_a_copy_never_takes_more_than_it_was_offered_with(tmp_path):
    src = io.BytesIO(b"x" * 5000)
    with pytest.raises(updates.UpdatesError, match="larger than"):
        updates._copy(src.read, str(tmp_path / "f.part"), 4000, lambda f, p: None, "download")
    src = io.BytesIO(b"x" * 4000)
    assert updates._copy(src.read, str(tmp_path / "g.part"), 4000, lambda f, p: None, "download")[0] == 4000


# ------------------------------------------------------------------ a folder's file: the release's latest.json beside it

def test_a_folder_file_that_latest_json_does_not_describe_is_not_offered(tmp_path):
    data = zip_bytes(5)
    d = share(tmp_path, data=data)
    latest_beside(d, "1.60.0", data, size=len(data) + 1)
    r = updates.check(manual=True)
    assert r["offer"] is None and r["why"]["folder"].startswith(updates.MISMATCH)
    assert updates.state()["folderProblem"] == "mismatch"


def test_a_folder_file_with_another_checksum_is_not_kept_or_run(tmp_path):
    _fresh_updates_dir()
    data = zip_bytes(5)
    d = share(tmp_path, data=data)
    latest_beside(d, "1.60.0", data, sha="cd" * 32)       # same size, another file (a planted one)
    assert updates.check(manual=True)["offer"]["version"] == "1.60.0"
    j = fetch()
    assert j["state"] == "error" and "checksum" in j["error"]
    assert not os.listdir(os.path.join(updates.updates_dir(), "1.60.0"))


def test_a_folder_file_that_matches_latest_json_installs(tmp_path):
    data = zip_bytes(5)
    d = share(tmp_path, data=data)
    latest_beside(d, "1.60.0", data)
    assert updates.check(manual=True)["offer"]["version"] == "1.60.0"
    j = fetch()
    assert j["state"] == "done" and j["result"]["size"] == len(data)
    latest_beside(d, "1.59.0", data, sha="cd" * 32)       # a latest.json of another version: not about this file
    assert updates.check(manual=True)["offer"]["version"] == "1.60.0"


def test_the_folder_file_must_be_githubs_when_both_have_the_version(tmp_path, online):
    real, planted = zip_bytes(5), zip_bytes(6)
    share(tmp_path, data=planted)
    online.publish("1.60.0", "windows-x64-portable", ZIP % "1.60.0", real)
    prefs.update_ui_settings({"updatesMode": "folder+online"})
    r = updates.check(manual=True)
    assert r["offer"]["source"] == "online" and r["why"]["folder"].startswith(updates.MISMATCH)
    share(tmp_path, data=real)
    r = updates.check(manual=True)
    assert r["offer"]["source"] == "folder" and updates._last["sha256"] == hashlib.sha256(real).hexdigest()


# ------------------------------------------------------------------ offline, turned off, kept values

def test_a_kept_online_offer_is_not_used_once_the_network_is_off(tmp_path, online):
    online.publish("1.60.0", "windows-x64-portable", ZIP % "1.60.0", zip_bytes())
    prefs.update_ui_settings({"updatesMode": "folder+online"})
    assert updates.check(manual=True)["offer"]["source"] == "online"
    prefs.update_ui_settings({"offlineOnly": True})
    tiles._policy_cache.clear()
    online.calls.clear()
    assert updates.state()["offer"] is None and updates.check()["offer"] is None
    r = client.post("/api/updates/fetch", json={"version": "1.60.0"})
    assert r.status_code == 409 and "network" in r.json()["detail"] and not online.calls
    prefs.update_ui_settings({"offlineOnly": None, "updatesMode": "folder"})     # only the folder chosen now
    tiles._policy_cache.clear()
    assert updates.state()["offer"] is None


def test_nothing_is_fetched_retried_or_run_when_updates_are_off(tmp_path, monkeypatch):
    share(tmp_path)
    assert updates.check(manual=True)["offer"]
    root = updates.updates_dir()
    _put(os.path.join(root, "1.60.0", ZIP % "1.60.0"), zip_bytes())
    monkeypatch.setenv("SV_NO_UPDATES", "1")
    for route in ("fetch", "apply", "retry"):
        r = client.post("/api/updates/" + route, json={"version": "1.60.0"})
        assert r.status_code == 409 and "SV_NO_UPDATES" in r.json()["detail"], route
    monkeypatch.delenv("SV_NO_UPDATES")
    prefs.update_ui_settings({"updatesMode": "off"})
    assert client.post("/api/updates/fetch", json={"version": "1.60.0"}).status_code == 409


def test_try_again_never_goes_back_to_an_older_version():
    root = _fresh_updates_dir()
    for v in ("1.50.0", "1.57.0"):
        _put(os.path.join(root, v, ZIP % v), zip_bytes())
        r = client.post("/api/updates/retry", json={"version": v})
        assert r.status_code == 409


def test_a_kept_offer_from_a_lab_or_naming_another_folder_is_not_restored(tmp_path, monkeypatch):
    d = share(tmp_path)
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / (ZIP % "1.60.0")).write_bytes(zip_bytes())
    offer = {"version": "1.60.0", "source": "folder", "file": ZIP % "1.60.0", "size": 1, "required": False,
             "notes": None, "path": str(other / (ZIP % "1.60.0")), "kind": "windows-x64-portable"}
    prefs.update_ui_settings({"updatesLastOffer": offer, "updatesLastCheck": 1e12})
    assert updates.state()["offer"] is None                 # a file outside the folder chosen now
    updates._restored = False
    prefs.update_ui_settings({"updatesLastOffer": dict(offer, path=str(d / (ZIP % "1.60.0")))})
    assert updates.state()["offer"]["version"] == "1.60.0"   # the app's own record of its own folder: kept
    updates._restored, updates._last = False, None
    prefs.update_ui_settings({"updatesLastOffer": None})
    lab = tmp_path / "lab"
    lab.mkdir()
    (lab / "settings.json").write_text(json.dumps({"updatesLastOffer": dict(offer, path=str(d / (ZIP % "1.60.0")))}))
    monkeypatch.setenv("SV_LAB_DIR", str(lab))
    assert updates.state()["offer"] is None                 # a lab gives defaults for choices, never an offer


def test_a_pending_record_naming_other_files_is_not_run(tmp_path, monkeypatch):
    root = _fresh_updates_dir()
    appd = tmp_path / "SignalViewer"
    appd.mkdir()
    evil = tmp_path / "evil"
    evil.mkdir()
    (evil / (ZIP % "1.60.0")).write_bytes(zip_bytes())
    monkeypatch.setattr(updates, "app_dir", lambda kind=None: str(appd))
    monkeypatch.setattr(updates, "_pretended", lambda: False)
    calls = []
    monkeypatch.setattr(uh, "launch", lambda *a, **k: calls.append((a, k)))
    _pending(app_dir=str(appd), extracted=str(evil), package=str(evil / (ZIP % "1.60.0")))
    assert updates.apply_pending_at_start() is False and not calls
    assert not os.path.exists(os.path.join(root, "pending.json"))
    kept = os.path.join(root, "1.60.0", ZIP % "1.60.0")
    _put(kept, zip_bytes())
    _pending(app_dir=str(appd), extracted=str(evil), package=kept)
    assert updates.apply_pending_at_start() is True
    (a, k), = calls
    assert a[1] == kept and k == {"extracted": None}


# ------------------------------------------------------------------ the local API

def test_plain_settings_cannot_write_the_updates_keys(tmp_path):
    r = client.put("/api/settings", json={"changes": {"updatesFolder": str(tmp_path), "updatesLastOffer": {"x": 1},
                                                      "lang": "en"}})
    assert r.status_code == 200
    s = prefs.ui_settings()
    assert "updatesFolder" not in s and "updatesLastOffer" not in s and s["lang"] == "en"


@pytest.mark.parametrize("headers", [{"Origin": "http://evil.example"}, {"Origin": "null"},
                                     {"Host": "evil.example"}, {"Host": "rebind.example:8765"}])
@pytest.mark.parametrize("route", ["settings", "check", "fetch", "apply", "retry", "reveal"])
def test_another_web_site_cannot_drive_the_updates(route, headers):
    r = client.post("/api/updates/" + route, json={"version": "1.60.0", "folder": "/tmp", "path": "/tmp"},
                    headers=headers)
    assert r.status_code == 403


# ------------------------------------------------------------------ extraction

def _zip(tmp_path, names, name="p.zip"):
    p = tmp_path / name
    with zipfile.ZipFile(p, "w") as z:
        for n in names:
            z.writestr(n, "x")
    return str(p)


@pytest.mark.parametrize("bad", ["SignalViewer/../../evil.txt", "/etc/evil", "C:/evil.txt", "..\\evil.txt"])
def test_an_archive_cannot_write_outside_its_folder(tmp_path, bad):
    pkg = _zip(tmp_path, ["SignalViewer/run.py", bad])
    with pytest.raises(uh.PackageError, match="outside its folder"):
        uh.extract(pkg, str(tmp_path / "out"))
    assert not (tmp_path / "out").exists() and not (tmp_path / "out.part").exists()
    assert not (tmp_path / "evil.txt").exists()


def test_a_huge_archive_or_a_full_disk_stops_before_writing(tmp_path, monkeypatch):
    pkg = _zip(tmp_path, ["SignalViewer/run.py", "SignalViewer/b.bin"])
    monkeypatch.setattr(uh, "MAX_UNPACKED", 1)
    with pytest.raises(uh.PackageError, match="unpacks to"):
        uh.extract(pkg, str(tmp_path / "out"))
    monkeypatch.setattr(uh, "MAX_UNPACKED", 8 << 30)
    monkeypatch.setattr(uh.shutil, "disk_usage", lambda p: type("U", (), {"free": 10})())
    with pytest.raises(OSError) as e:
        uh.extract(pkg, str(tmp_path / "out"))
    assert e.value.errno == errno.ENOSPC and not (tmp_path / "out.part").exists()


@pytest.mark.skipif(os.name == "nt", reason="symbolic links need rights on Windows")
def test_a_7z_cannot_link_or_write_out_of_its_folder(tmp_path):
    py7zr = pytest.importorskip("py7zr")
    src = tmp_path / "src" / "SignalViewer"
    src.mkdir(parents=True)
    (src / "run.py").write_text("x")
    (src / "inside").symlink_to("run.py")               # a link inside the package (macOS / Linux have them): fine
    ok = tmp_path / "ok.7z"
    with py7zr.SevenZipFile(ok, "w") as z:
        z.writeall(str(src), "SignalViewer")
    uh.extract(str(ok), str(tmp_path / "out"))
    assert os.path.islink(tmp_path / "out" / "inside")
    (src / "out").symlink_to("../../..")                # a link out of it, and a file written through it
    bad = tmp_path / "bad.7z"
    with py7zr.SevenZipFile(bad, "w") as z:
        z.writeall(str(src), "SignalViewer")
        z.writestr(b"pwned", "SignalViewer/out/pwned.txt")
    with pytest.raises(uh.PackageError, match="link"):
        uh.extract(str(bad), str(tmp_path / "out2"))
    assert not (tmp_path / "out2").exists() and not (tmp_path / "pwned.txt").exists()


@pytest.mark.skipif(os.name == "nt", reason="symbolic links need rights on Windows")
def test_a_link_out_of_the_extracted_folder_is_refused(tmp_path):
    stage = tmp_path / "stage"
    (stage / "SignalViewer").mkdir(parents=True)
    (stage / "SignalViewer" / "ok").symlink_to(".")
    uh.check_links(str(stage))
    (stage / "SignalViewer" / "etc").symlink_to("/etc")
    with pytest.raises(uh.PackageError, match="link out of its folder"):
        uh.check_links(str(stage))
