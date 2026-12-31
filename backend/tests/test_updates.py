"""UP1: the updates module - install kind, versions from file names, the folder scan ("complete" files only),
latest.json, both sources with their order, timeouts and gating (docs/dev/contracts_up_mr.md §1)."""
import io
import json
import os
import shutil
import sys
import threading
import time
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import prefs, tiles, updates  # noqa: E402
sys.path.insert(0, os.path.dirname(__file__))
from fake_updates import BCJ2_7Z, FakeRelease  # noqa: E402

KEYS = ("updatesMode", "updatesFolder", "updatesAsked", "updatesSkip", "offlineOnly", "updatesLastCheck",
        "updatesLastOffer", "updatesFolderFails", "updatesFolderProblem", "updatesLastFor")


def fresh_process():
    """The module's state as a new process starts it (ui_settings.json stays)."""
    updates._last = None
    updates._why = None
    updates._restored = False
    updates._auto_ran = False
    updates._suggested = None
    updates._suggested_known = False
    updates._suggest_started = False
    updates._fetched.clear()


def wait_bg(timeout=10.0):
    bg = updates._bg
    if bg is not None:
        bg.join(timeout)
        assert not bg.is_alive(), "the background check did not end"


def auto_check():
    """The page's automatic check: pending while the background scan runs, then its kept result."""
    r = updates.check()
    if r["why"] == updates.PENDING:
        wait_bg()
        r = updates.check()
    return r


def zip_bytes(n: int = 3) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for i in range(n):
            z.writestr("SignalViewer/f%d.txt" % i, "x" * 100)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    prefs.update_ui_settings({k: None for k in KEYS})
    for v in ("SV_UPDATES_URL", "SV_UPDATES_DIR", "SV_NO_UPDATES", "SV_UPDATES_NO_APPLY", "SV_LAB_DIR"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("SV_UPDATES_SETTLE", "0")
    monkeypatch.setenv("SV_UPDATES_DELAY", "0")
    monkeypatch.setenv("SV_UPDATES_KIND", "windows-x64-portable")
    monkeypatch.setattr(updates, "__version__", "1.57.0")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    tiles._policy_cache.clear()
    wait_bg()
    fresh_process()
    updates.QUIT.clear()
    yield
    wait_bg()
    prefs.update_ui_settings({k: None for k in KEYS})
    tiles._policy_cache.clear()


@pytest.fixture
def online(monkeypatch):
    monkeypatch.delenv("SV_OFFLINE", raising=False)
    tiles._policy_cache.clear()
    fake = FakeRelease()
    monkeypatch.setenv("SV_UPDATES_URL", fake.url)
    yield fake
    fake.close()


# ------------------------------------------------------------------ versions and names

def test_versions_compare_as_numbers():
    assert updates.version_tuple("1.10.0") == (1, 10, 0)
    assert updates.newer("1.10.0", "1.9.0") and not updates.newer("1.9.0", "1.10.0")
    assert not updates.newer("1.57.0", "1.57.0")
    assert updates.version_tuple("1.58") is None and updates.version_tuple("1.58.0-beta") is None
    assert not updates.newer("dev", "1.0.0")


@pytest.mark.parametrize("kind,name,version", [
    ("windows-x64-installer", "SignalViewer-Setup-1.58.0.exe", "1.58.0"),
    ("windows-x64-installer", "signalviewer-setup-1.58.0.EXE", "1.58.0"),
    ("windows-x64-portable", "SignalViewer-1.58.0-Windows-x64-portable.zip", "1.58.0"),
    ("windows-x64-portable", "SignalViewer-1.58.0-Windows-x64-portable.7z", "1.58.0"),   # UPl: the app extracts it
    ("windows-x64-portable", "SignalViewer-Setup-1.58.0.exe", None),
    ("linux-x64-portable", "SignalViewer-1.58.0-Linux-x64-portable.7z", "1.58.0"),
    ("linux-x64-portable", "SignalViewer-1.58.0-macOS-arm64-portable.7z", None),
    ("macos-arm64-portable", "SignalViewer-1.58.0-macOS-arm64-portable.7z", "1.58.0"),
    ("pip", "SignalViewer-Setup-1.60.1.exe", "1.60.1"),
    ("pip", "SignalViewer-1.60.1-Linux-x64-portable.7z", "1.60.1"),
    ("source", "SignalViewer-Setup-1.58.0.exe", None),
    ("windows-x64-onefile", "SignalViewer-Setup-1.58.0.exe", "1.58.0"),         # UPl: offered, installed by hand
    ("windows-x64-onefile", "SignalViewer-1.58.0-Windows-x64-portable.7z", "1.58.0"),
    ("windows-x64-onefile", "SignalViewer-1.58.0-Linux-x64-portable.7z", None),
    ("windows-x64-installer", "SignalViewer-Setup-1.58.exe", None),
    ("windows-x64-installer", "SignalViewer-Setup-1.58.0.exe.part", None),
])
def test_version_from_file_name(kind, name, version):
    assert updates.version_of(kind, name) == version


def _tree(tmp_path, files):
    for f in files:
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"")
    return tmp_path


@pytest.mark.parametrize("frozen,platform,files,run_dir,kind", [
    (True, "win32", ["inst/SignalViewer.exe", "inst/unins000.exe"], "x", "windows-x64-installer"),
    # build.bat portable: a PyInstaller folder - updated from the Windows portable package (UPl)
    (True, "win32", ["inst/SignalViewer.exe", "inst/_internal/base_library.zip"], "x", "windows-x64-portable"),
    (False, "win32", ["pkg/runtime/python.exe", "pkg/app/run.py"], "pkg/app", "windows-x64-portable"),
    (True, "linux", ["inst/SignalViewer"], "x", "linux-x64-portable"),
    (True, "darwin", ["inst/SignalViewer"], "x", "macos-arm64-portable"),
    (False, "linux", ["site/app/__init__.py"], "site", "pip"),
    (False, "linux", ["src/run.py"], "src", "source"),
])
def test_install_kind(tmp_path, monkeypatch, frozen, platform, files, run_dir, kind):
    _tree(tmp_path, files)
    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    monkeypatch.setattr(sys, "platform", platform)
    exe = "SignalViewer.exe" if platform == "win32" else "SignalViewer"
    monkeypatch.setattr(sys, "executable", str(tmp_path / "inst" / exe))
    monkeypatch.setattr(prefs, "_RUN_DIR", str(tmp_path / run_dir))
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "inst" / "_internal") if frozen else None, raising=False)
    assert updates._detect_kind() == kind
    if kind == "windows-x64-portable" and not frozen:
        assert updates.app_dir(kind) == str(tmp_path / "pkg")
    elif kind.endswith("-installer") or kind.endswith("-portable"):
        assert updates.app_dir(kind) == str(tmp_path / "inst")


def test_kind_env_overrides():
    assert updates.install_kind() == "windows-x64-portable"


def test_a_one_file_exe_and_an_unknown_copy_still_check(tmp_path, monkeypatch):
    """UPl item 5: build.bat onefile unpacks itself to a temporary folder - its own kind, checked like the rest; an
    unknown copy looks for this system's package. Only a source checkout and SV_NO_UPDATES never check."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "dist" / "SignalViewer.exe"))
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "Temp" / "_MEI1234"), raising=False)
    assert updates._detect_kind() == "windows-x64-onefile"
    monkeypatch.setattr(sys, "platform", "linux")
    assert updates.manual_keys("unknown") == ["linux-x64-portable"]
    assert updates.manual_keys("windows-x64-onefile") == ["windows-x64-installer", "windows-x64-portable"]
    monkeypatch.setenv("SV_UPDATES_KIND", "windows-x64-onefile")
    assert updates.no_updates_reason() == ""
    d = tmp_path / "share"
    d.mkdir()
    (d / "SignalViewer-1.60.0-Windows-x64-portable.zip").write_bytes(zip_bytes())
    (d / "SignalViewer-Setup-1.60.0.exe").write_bytes(b"MZ" + b"\0" * 64)
    o, why = updates.scan_folder(str(d), "windows-x64-onefile", "1.57.0", 0)
    assert why == "ok" and o["file"] == "SignalViewer-Setup-1.60.0.exe"           # the Setup first: it then updates itself
    data = {"version": "1.60.0", "packages": {"windows-x64-installer": {"file": "SignalViewer-Setup-1.60.0.exe",
                                                                          "sha256": "a" * 64, "size": 5}}}
    assert updates.parse_latest(data, "windows-x64-onefile", "https://github.com/x/latest.json")["file"] == "SignalViewer-Setup-1.60.0.exe"


# ------------------------------------------------------------------ the folder

def test_folder_highest_complete_newer(tmp_path):
    (tmp_path / "SignalViewer-1.56.0-Windows-x64-portable.zip").write_bytes(zip_bytes())
    (tmp_path / "SignalViewer-1.58.0-Windows-x64-portable.zip").write_bytes(zip_bytes())
    (tmp_path / "SignalViewer-1.60.0-Windows-x64-portable.zip").write_bytes(zip_bytes(5))
    (tmp_path / "SignalViewer-Setup-1.70.0.exe").write_bytes(b"MZ" + b"\0" * 100)      # another kind
    (tmp_path / "notes.txt").write_bytes(b"hello")
    o, why = updates.scan_folder(str(tmp_path), "windows-x64-portable", "1.57.0", settle=0)
    assert why == "ok" and o["version"] == "1.60.0" and o["source"] == "folder"
    assert o["size"] == len(zip_bytes(5)) and not o["required"]


def test_folder_nothing_newer(tmp_path):
    (tmp_path / "SignalViewer-1.57.0-Windows-x64-portable.zip").write_bytes(zip_bytes())
    assert updates.scan_folder(str(tmp_path), "windows-x64-portable", "1.57.0", settle=0) == (None, "no newer file")
    assert updates.scan_folder("", "windows-x64-portable", settle=0) == (None, "no folder set")
    assert updates.scan_folder(str(tmp_path / "gone"), "windows-x64-portable", settle=0)[1] == "folder not found"


def test_folder_broken_archive_falls_back(tmp_path):
    good = zip_bytes()
    (tmp_path / "SignalViewer-1.58.0-Windows-x64-portable.zip").write_bytes(good)
    (tmp_path / "SignalViewer-1.59.0-Windows-x64-portable.zip").write_bytes(good[: len(good) // 2])   # cut short
    o, _ = updates.scan_folder(str(tmp_path), "windows-x64-portable", "1.57.0", settle=0)
    assert o["version"] == "1.58.0"


def test_folder_half_copied_not_offered(tmp_path):
    p = tmp_path / "SignalViewer-Setup-1.58.0.exe"
    p.write_bytes(b"MZ" + b"\0" * 1000)
    stop = threading.Event()

    def grow():                          # still being copied: the size changes during the settle wait
        while not stop.is_set():
            with open(p, "ab") as f:
                f.write(b"\0" * 100)
            time.sleep(0.05)
    t = threading.Thread(target=grow)
    t.start()
    try:
        o, why = updates.scan_folder(str(tmp_path), "windows-x64-installer", "1.57.0", settle=0.4)
    finally:
        stop.set()
        t.join()
    assert o is None and why == "no complete newer file"
    assert updates._problem(why) == "incomplete"          # said in Settings (a damaged copy is not ignored silently)
    o, why = updates.scan_folder(str(tmp_path), "windows-x64-installer", "1.57.0", settle=0.2)
    assert o and o["version"] == "1.58.0"


def test_folder_exe_must_be_a_program(tmp_path):
    (tmp_path / "SignalViewer-Setup-1.58.0.exe").write_bytes(b"not a program")
    assert updates.scan_folder(str(tmp_path), "windows-x64-installer", "1.57.0", settle=0)[0] is None


def test_folder_7z(tmp_path):
    py7zr = pytest.importorskip("py7zr")
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.txt").write_bytes(b"a" * 100)
    folder = tmp_path / "share"
    folder.mkdir()
    good = folder / "SignalViewer-1.58.0-Linux-x64-portable.7z"
    with py7zr.SevenZipFile(good, "w") as a:
        a.writeall(str(src), "SignalViewer")
    (folder / "SignalViewer-1.59.0-Linux-x64-portable.7z").write_bytes(good.read_bytes()[:20])
    o, _ = updates.scan_folder(str(folder), "linux-x64-portable", "1.57.0", settle=0)
    assert o["version"] == "1.58.0"


def test_folder_7z_with_an_unsupported_method_is_not_offered(tmp_path, caplog):
    py7zr = pytest.importorskip("py7zr")
    import base64
    folder = tmp_path / "share"
    folder.mkdir()
    bad = folder / "SignalViewer-1.59.0-Linux-x64-portable.7z"
    bad.write_bytes(base64.b64decode(BCJ2_7Z))
    with py7zr.SevenZipFile(bad) as a:
        assert "SignalViewer/a.txt" in a.getnames()            # lists: the old check passed it
    with pytest.raises(updates.Unusable, match="BCJ2"):
        updates.archive_problem(str(bad))
    with caplog.at_level("WARNING", logger=updates.log.name):
        o, why = updates.scan_folder(str(folder), "linux-x64-portable", "1.57.0", settle=0)
    assert o is None and why.startswith(updates.UNUSABLE) and bad.name in why and "BCJ2" in why
    assert "BCJ2" in caplog.text and updates._problem(why) == "unusable"
    src = tmp_path / "src"                                      # an older usable one beside it is still offered
    src.mkdir()
    (src / "a.txt").write_bytes(b"a" * 100)
    with py7zr.SevenZipFile(folder / "SignalViewer-1.58.0-Linux-x64-portable.7z", "w") as a:
        a.writeall(str(src), "SignalViewer")
    o, why = updates.scan_folder(str(folder), "linux-x64-portable", "1.57.0", settle=0)
    assert why == "ok" and o["version"] == "1.58.0"


def test_folder_problem_unusable_is_said_in_settings(tmp_path, monkeypatch):
    pytest.importorskip("py7zr")
    import base64
    monkeypatch.setenv("SV_UPDATES_KIND", "linux-x64-portable")
    d = tmp_path / "share"
    d.mkdir()
    (d / "SignalViewer-1.59.0-Linux-x64-portable.7z").write_bytes(base64.b64decode(BCJ2_7Z))
    prefs.update_ui_settings({"updatesFolder": str(d)})
    updates.check(manual=True)
    s = updates.state()
    assert s["offer"] is None and s["folderProblem"] == "unusable"
    assert "updatesFolderFails" not in prefs.ui_settings()           # not a folder failure: no back-off


def test_fetch_of_an_unusable_7z_says_so_and_keeps_nothing(tmp_path, monkeypatch):
    """The online route offers what latest.json names: a package the app cannot unpack is refused after the copy, with
    the reason (not "damaged, take a fresh copy" - a fresh copy is the same)."""
    pytest.importorskip("py7zr")
    import base64
    monkeypatch.setenv("SV_UPDATES_KIND", "linux-x64-portable")
    bad = tmp_path / "SignalViewer-1.59.0-Linux-x64-portable.7z"
    bad.write_bytes(base64.b64decode(BCJ2_7Z))
    updates._last = {"version": "1.59.0", "source": "folder", "file": bad.name, "size": bad.stat().st_size,
                     "required": False, "notes": None, "path": str(bad), "skipped": False}
    with pytest.raises(updates.UpdatesError, match="cannot unpack .*BCJ2.*cannot install it"):
        updates.fetch("1.59.0", lambda f, ph="": None)
    assert not os.listdir(os.path.join(updates.updates_dir(), "1.59.0"))


@pytest.mark.parametrize("where", ["online", "folder", "folder without latest.json"])
def test_a_windows_portable_updates_from_the_7z_the_release_lists(tmp_path, monkeypatch, online, where):
    """The release has no Windows .zip (owner, 2026-12-31): latest.json as the release job writes it names the .7z, and a portable copy takes it,
    checks it and unpacks it. The same steps passed on the code of 1.58.0, 1.58.1, 1.59.0, 1.60.0, 1.62.0 and 1.65.1 before the .zip went."""
    py7zr = pytest.importorskip("py7zr")
    monkeypatch.syspath_prepend(os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
    import make_latest_json
    name = "SignalViewer-1.60.0-Windows-x64-portable.7z"
    d, src = tmp_path / "share", tmp_path / "src" / "SignalViewer"
    d.mkdir()
    (src / "runtime").mkdir(parents=True)
    (src / "runtime" / "python.exe").write_bytes(b"MZ" + os.urandom(50000))
    (src / "Signal Viewer.bat").write_bytes(b"x")
    with py7zr.SevenZipFile(d / name, "w", filters=[{"id": py7zr.FILTER_LZMA2, "preset": 7}]) as z:
        z.writeall(str(src), "SignalViewer")
    listed = make_latest_json.latest(str(d), "1.60.0", partial=True)
    assert listed["packages"]["windows-x64-portable"]["file"] == name
    if where == "online":
        online.publish("1.60.0", "windows-x64-portable", name, (d / name).read_bytes())
        prefs.update_ui_settings({"updatesMode": "folder+online", "updatesFolder": str(tmp_path / "none")})
    else:
        prefs.update_ui_settings({"updatesFolder": str(d)})
        if where == "folder":
            (d / "latest.json").write_text(json.dumps(listed), encoding="utf-8")
    offer = updates.check(manual=True)["offer"]
    assert (offer["version"], offer["file"], offer["source"]) == ("1.60.0", name, where.split()[0])
    new = tmp_path / "app" / "SignalViewer.new"
    new.parent.mkdir()
    monkeypatch.setattr(updates, "_extract_to", lambda kind: str(new))
    shutil.rmtree(os.path.join(updates.updates_dir(), "1.60.0"), ignore_errors=True)      # (a copy that another test fetched)
    updates.fetch("1.60.0", lambda f, ph="": None)
    assert (new / "runtime" / "python.exe").read_bytes() == (src / "runtime" / "python.exe").read_bytes() and (new / "Signal Viewer.bat").is_file()
    shutil.rmtree(os.path.join(updates.updates_dir(), "1.60.0"), ignore_errors=True)


def test_folder_pip_takes_any_name(tmp_path):
    (tmp_path / "SignalViewer-1.59.0-macOS-arm64-portable.7z").write_bytes(b"whatever")
    o, _ = updates.scan_folder(str(tmp_path), "pip", "1.57.0", settle=0)
    assert o["version"] == "1.59.0"


# ------------------------------------------------------------------ latest.json

SHA = "ab" * 32


def test_latest_json_parsed():
    data = {"version": "1.58.0", "required": True, "notes": "https://github.com/x", "extra": 1,
            "packages": {"windows-x64-portable": {"file": "SignalViewer-1.58.0-Windows-x64-portable.zip",
                                                  "sha256": SHA, "size": 123}}}
    o = updates.parse_latest(data, "windows-x64-portable", "https://github.com/a/b/releases/latest/download/latest.json")
    assert o["version"] == "1.58.0" and o["required"] is True and o["size"] == 123 and o["sha256"] == SHA
    assert o["url"] == "https://github.com/a/b/releases/latest/download/SignalViewer-1.58.0-Windows-x64-portable.zip"
    assert updates.parse_latest({"version": "1.58.0"}, "pip", "https://x/latest.json")["file"] == ""


@pytest.mark.parametrize("data,why", [
    ([], "not an object"),
    ({"packages": {}}, "missing version"),
    ({"version": "1.58"}, "missing version"),
    ({"version": "1.58.0"}, "missing packages"),
    ({"version": "1.58.0", "packages": {}}, "no package"),
    ({"version": "1.58.0", "packages": {"windows-x64-portable": {"file": "../x.zip", "sha256": SHA, "size": 1}}}, "missing file"),
    ({"version": "1.58.0", "packages": {"windows-x64-portable": {"file": "SignalViewer-1.58.0-Windows-x64-portable.zip", "size": 1}}}, "missing sha256"),
    ({"version": "1.58.0", "packages": {"windows-x64-portable": {"file": "SignalViewer-1.58.0-Windows-x64-portable.zip", "sha256": SHA}}}, "missing size"),
    ({"version": "1.58.0", "packages": {"windows-x64-portable": {"file": "evil.zip", "sha256": SHA, "size": 1}}}, "is not a"),
])
def test_latest_json_broken(data, why):
    with pytest.raises(ValueError, match=why):
        updates.parse_latest(data, "windows-x64-portable", "https://x/latest.json")


# ------------------------------------------------------------------ the check: both sources, order, gating

ZIP = "SignalViewer-%s-Windows-x64-portable.zip"


def _folder(tmp_path, *versions):
    d = tmp_path / "share"
    d.mkdir(exist_ok=True)
    for v in versions:
        (d / (ZIP % v)).write_bytes(zip_bytes())
    prefs.update_ui_settings({"updatesFolder": str(d)})
    return d


def test_check_folder_higher_than_online(tmp_path, online):
    _folder(tmp_path, "1.60.0")
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", zip_bytes())
    prefs.update_ui_settings({"updatesMode": "folder+online"})
    r = updates.check(manual=True)
    assert r["offer"]["version"] == "1.60.0" and r["offer"]["source"] == "folder"
    assert r["why"] == {"folder": "ok", "online": "ok"}


def test_check_online_higher_than_folder(tmp_path, online):
    _folder(tmp_path, "1.58.0")
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", zip_bytes(), required=True)
    prefs.update_ui_settings({"updatesMode": "folder+online"})
    o = updates.check(manual=True)["offer"]
    assert o["version"] == "1.59.0" and o["source"] == "online" and o["required"] is True
    assert o["notes"].startswith("https://") and "url" not in o and "sha256" not in o


def test_check_broken_latest_json(tmp_path, online):
    _folder(tmp_path, "1.58.0")
    online.latest = b"{not json"
    prefs.update_ui_settings({"updatesMode": "folder+online"})
    r = updates.check(manual=True)
    assert r["offer"]["version"] == "1.58.0" and r["why"]["online"].startswith("latest.json")
    online.latest = {"version": "oops"}
    assert updates.check(manual=True)["why"]["online"] == "latest.json: missing version"


def test_check_online_timeout(tmp_path, online, monkeypatch):
    monkeypatch.setattr(updates, "TIMEOUT", 0.5)
    _folder(tmp_path, "1.58.0")
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", zip_bytes())
    online.delay = 3.0
    prefs.update_ui_settings({"updatesMode": "folder+online"})
    t0 = time.monotonic()
    r = updates.check(manual=True)
    assert time.monotonic() - t0 < 2.5
    assert r["offer"]["version"] == "1.58.0" and r["why"]["online"] == "timeout"


def test_online_not_asked_unless_chosen(tmp_path, online):
    _folder(tmp_path)
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", zip_bytes())
    r = updates.check(manual=True)                 # default mode: the folder only
    assert r["offer"] is None and r["why"]["online"] == "not chosen" and not online.calls


def test_online_gated_by_sv_offline(tmp_path, online, monkeypatch):
    monkeypatch.setenv("SV_OFFLINE", "1")
    prefs.update_ui_settings({"updatesMode": "folder+online"})
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", zip_bytes())
    r = updates.check(manual=True)
    assert r["offer"] is None and r["why"]["online"] == "offline" and not online.calls
    s = updates.state()
    assert not s["onlineAllowed"] and s["onlineReason"] == "offlineForced"


def test_online_gated_by_offline_only(tmp_path, online):
    prefs.update_ui_settings({"updatesMode": "folder+online", "offlineOnly": True})
    tiles._policy_cache.clear()
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", zip_bytes())
    assert updates.check(manual=True)["why"]["online"] == "offline" and not online.calls
    s = updates.state()
    assert not s["onlineAllowed"] and s["onlineReason"] == "offlineOnly"


def test_no_updates_env_and_kinds(tmp_path, monkeypatch):
    _folder(tmp_path, "1.60.0")
    monkeypatch.setenv("SV_NO_UPDATES", "1")
    assert updates.check(manual=True)["offer"] is None
    s = updates.state()
    assert s["noUpdates"] and s["noUpdatesReason"] == "env"
    monkeypatch.delenv("SV_NO_UPDATES")
    monkeypatch.setenv("SV_UPDATES_KIND", "source")
    assert updates.check(manual=True)["offer"] is None and updates.state()["noUpdatesReason"] == "source"
    for kind in ("unknown", "windows-x64-onefile"):                     # UPl: they check too (a manual install)
        monkeypatch.setenv("SV_UPDATES_KIND", kind)
        assert updates.state()["noUpdates"] is False


def test_mode_off(tmp_path):
    _folder(tmp_path, "1.60.0")
    prefs.update_ui_settings({"updatesMode": "off"})
    assert updates.check(manual=True) == {"offer": None, "why": {"folder": "off", "online": "off"}}


def test_skipped_version_only_when_manual(tmp_path):
    _folder(tmp_path, "1.60.0")
    updates.skip("1.60.0")
    assert auto_check()["offer"] is None
    o = updates.check(manual=True)["offer"]
    assert o["version"] == "1.60.0" and o["skipped"] is True
    _folder(tmp_path, "1.61.0")         # a newer one than the skipped is offered again
    assert updates.check(manual=True)["offer"]["version"] == "1.61.0"
    assert updates.check()["offer"]["version"] == "1.61.0"        # the automatic check: the kept result, no scan


def test_pip_offer_has_the_command(tmp_path, monkeypatch):
    monkeypatch.setenv("SV_UPDATES_KIND", "pip")
    _folder(tmp_path, "1.60.0")
    o = auto_check()["offer"]
    assert o["version"] == "1.60.0" and o["pipCommand"].startswith("pip install -U signalviewer")


# ------------------------------------------------------------------ the suggested folder and settings

def test_suggested_folder_order(tmp_path, monkeypatch):
    monkeypatch.setenv("SV_UPDATES_KIND", "windows-x64-installer")
    app = tmp_path / "app"
    app.mkdir()
    monkeypatch.setattr(sys, "executable", str(app / "SignalViewer.exe"))
    lab = tmp_path / "lab"
    (lab / "updates").mkdir(parents=True)
    monkeypatch.setenv("SV_LAB_DIR", str(lab))
    assert updates.suggested_folder() == str(lab / "updates")
    monkeypatch.setenv("SV_UPDATES_DIR", str(tmp_path / "env"))
    assert updates.suggested_folder() == str(tmp_path / "env")
    src = tmp_path / "share"
    src.mkdir()
    (app / "install.ini").write_bytes(("[Install]\r\nSource=%s\r\n" % src).encode())
    assert updates.suggested_folder() == str(tmp_path / "env")      # the Setup's folder holds no package any more
    (src / "SignalViewer-Setup-1.57.0.exe").write_bytes(b"MZ")
    assert updates.suggested_folder() == str(src)
    assert updates.suggested_now() == str(tmp_path / "env")           # not looked at yet: the env's
    updates._refresh_suggested()                                     # (in the background, from state or a check)
    assert updates.settings()["folder"] == str(src)                  # nothing saved yet: the suggestion
    updates.save_settings(folder="")
    assert updates.settings()["folder"] == ""                         # empty is a choice


def test_settings_validation_and_defaults():
    assert updates.settings()["mode"] == "folder"
    with pytest.raises(ValueError):
        updates.save_settings(mode="always")
    updates.save_settings(mode="folder+online", asked=True)
    s = updates.state()
    assert s["settings"]["mode"] == "folder+online" and s["asked"] is True
    prefs.update_ui_settings({"updatesMode": "nonsense"})             # a hand-edited file: the default
    assert updates.settings()["mode"] == "folder"


def test_restart_flags_keep_options_not_paths():
    assert updates.option_flags(["--browser", "C:/x/run.csv", "--port", "8765", "--safe-graphics"]) == \
        ["--browser", "--port", "8765", "--safe-graphics"]
    cmd = updates.restart_cmd("windows-x64-portable", "D")
    assert cmd[:2] == [os.path.join("D", "runtime", "pythonw.exe"), os.path.join("D", "app", "run.py")]
    assert updates.restart_cmd("linux-x64-portable", "D")[0] == os.path.join("D", "SignalViewer")
    assert updates.restart_cmd("windows-x64-installer", "D")[0] == os.path.join("D", "SignalViewer.exe")


# ------------------------------------------------------------------ UP2b: rare, bounded, never in a request's way

@pytest.fixture
def scans(monkeypatch):
    """Counts the real folder scans."""
    calls = []
    real = updates.scan_folder

    def counted(*a, **k):
        calls.append(a[0])
        return real(*a, **k)
    monkeypatch.setattr(updates, "scan_folder", counted)
    return calls


def test_state_never_touches_the_folder(tmp_path, monkeypatch):
    d = _folder(tmp_path, "1.60.0")
    lab = tmp_path / "lab"
    (lab / "updates").mkdir(parents=True)
    monkeypatch.setenv("SV_LAB_DIR", str(lab))
    prefs.update_ui_settings({"updatesFolder": None})          # the suggestion is looked for, in the background
    bad = []
    real = {"listdir": os.listdir, "isdir": os.path.isdir, "isfile": os.path.isfile}

    def guard(name):
        def f(p, *a, **k):
            if str(p).startswith(str(tmp_path)) and not threading.current_thread().name.startswith("updates-"):
                bad.append((name, str(p), threading.current_thread().name))
                raise OSError("a request looked at the folder")
            return real[name](p, *a, **k)
        return f
    monkeypatch.setattr(os, "listdir", guard("listdir"))
    monkeypatch.setattr(os.path, "isdir", guard("isdir"))
    monkeypatch.setattr(os.path, "isfile", guard("isfile"))
    s = updates.state()
    assert s["suggestedFolder"] in (None, str(lab / "updates"))      # found in the background, maybe already
    assert s["lastCheck"] is None and s["folderProblem"] is None
    assert updates.check()["why"] == updates.PENDING           # automatic: answers at once
    wait_bg()
    s = updates.state()
    assert s["suggestedFolder"] == str(lab / "updates") and s["lastCheck"] is not None
    from fastapi.testclient import TestClient
    from app.main import app
    TestClient(app).get("/api/updates/state")
    assert not bad, bad
    assert d.is_dir()


def test_hanging_folder_is_unreachable_within_the_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "TIMEOUT", 0.5)
    d = _folder(tmp_path, "1.60.0")
    release = threading.Event()
    real = os.listdir

    def hang(p="."):
        if str(p) == str(d):
            release.wait(20)            # a dead SMB share: no socket timeout covers this
        return real(p)
    monkeypatch.setattr(os, "listdir", hang)
    try:
        t0 = time.monotonic()
        r = updates.check(manual=True)
        assert time.monotonic() - t0 < 1.5
        assert r["offer"] is None and r["why"]["folder"] == "folder unreachable"
        s = updates.state()
        assert s["folderProblem"] == "unreachable" and s["lastCheck"] is not None
        assert prefs.ui_settings()["updatesFolderFails"] == 1
        # still hanging: unreachable again, and no second folder thread
        t0 = time.monotonic()
        assert updates.check(manual=True)["why"]["folder"] == "folder unreachable"
        assert time.monotonic() - t0 < 1.5
        assert sum(t.name == "updates-folder" and t.is_alive() for t in threading.enumerate()) == 1
        assert prefs.ui_settings()["updatesFolderFails"] == 2
    finally:
        release.set()
    t0 = time.monotonic()
    while updates._fdone is not None and not updates._fdone.is_set() and time.monotonic() - t0 < 5:
        time.sleep(0.02)
    r = updates.check(manual=True)      # the share is back: a success resets the failures
    assert r["offer"]["version"] == "1.60.0" and "updatesFolderFails" not in prefs.ui_settings()
    assert updates.state()["folderProblem"] is None


def test_once_a_day_and_the_kept_offer_after_a_restart(tmp_path, monkeypatch, scans):
    _folder(tmp_path, "1.60.0")
    assert auto_check()["offer"]["version"] == "1.60.0" and len(scans) == 1
    last = prefs.ui_settings()["updatesLastCheck"]
    assert abs(last - time.time()) < 60 and prefs.ui_settings()["updatesLastOffer"]["kind"] == "windows-x64-portable"
    # at most once per process, even when it is due again
    prefs.update_ui_settings({"updatesLastCheck": time.time() - updates.EVERY - 10})
    assert updates.check()["offer"]["version"] == "1.60.0" and len(scans) == 1
    prefs.update_ui_settings({"updatesLastCheck": last})
    # a restart within 24 h: the same offer at once, no scan
    fresh_process()
    assert updates.state()["offer"]["version"] == "1.60.0"
    r = updates.check()
    assert r["offer"]["version"] == "1.60.0" and r["why"] == {"folder": "cached", "online": "cached"}
    assert len(scans) == 1
    # Update now works from the kept offer (its path is kept too)
    assert updates.fetchable("1.60.0")["path"].endswith(ZIP % "1.60.0")
    # 24 h later: a new scan
    prefs.update_ui_settings({"updatesLastCheck": time.time() - updates.EVERY - 10})
    fresh_process()
    assert updates.check()["why"] == updates.PENDING
    wait_bg()
    assert len(scans) == 2


def test_kept_offer_not_shown_when_old_or_skipped(tmp_path, monkeypatch):
    _folder(tmp_path, "1.60.0")
    assert auto_check()["offer"]["version"] == "1.60.0"
    fresh_process()
    updates.skip("1.60.0")
    assert updates.check()["offer"] is None and updates.state()["offer"] is None
    prefs.update_ui_settings({"updatesSkip": None})
    monkeypatch.setattr(updates, "__version__", "1.60.0")      # updated meanwhile
    fresh_process()
    assert updates.check()["offer"] is None and updates.state()["offer"] is None
    monkeypatch.setenv("SV_UPDATES_KIND", "windows-x64-installer")      # another kind of install
    monkeypatch.setattr(updates, "__version__", "1.57.0")
    fresh_process()
    assert updates.state()["offer"] is None


def test_back_off_and_its_reset(tmp_path, scans):
    prefs.update_ui_settings({"updatesFolder": str(tmp_path / "gone")})
    assert auto_check()["offer"] is None
    ui = prefs.ui_settings()
    assert ui["updatesFolderFails"] == 1 and updates.state()["folderProblem"] == "missing"
    now = ui["updatesLastCheck"]
    assert not updates._auto_due(now + updates.EVERY - 10) and updates._auto_due(now + updates.EVERY + 10)
    updates.check(manual=True)
    updates.check(manual=True)
    now = prefs.ui_settings()["updatesLastCheck"]
    assert prefs.ui_settings()["updatesFolderFails"] == 3             # 3 in a row: once a week
    assert not updates._auto_due(now + updates.EVERY + 10)
    assert updates._auto_due(now + updates.EVERY_AFTER_FAILS + 10)
    st = updates.state()                                              # WB2: said in Settings ▸ Updates
    assert st["failures"] == 3 and st["nextCheck"] == pytest.approx(now + updates.EVERY_AFTER_FAILS)
    (tmp_path / "gone").mkdir()                                       # there, but no package in it: not a failure
    updates.check(manual=True)
    assert "updatesFolderFails" not in prefs.ui_settings() and updates.state()["folderProblem"] == "empty"
    st = updates.state()
    assert st["failures"] == 0 and st["nextCheck"] == pytest.approx(prefs.ui_settings()["updatesLastCheck"] + updates.EVERY)
    prefs.update_ui_settings({"updatesMode": "off"})
    assert updates.state()["nextCheck"] is None                       # not checking: no next check


def test_a_file_still_being_copied_with_the_settle_wait_on(tmp_path, monkeypatch, scans):
    """WB2: the real wait (SV_UPDATES_SETTLE, not settle=0): a Setup still growing is not offered and is said as
    "not complete"; once it keeps its size it is offered."""
    monkeypatch.setenv("SV_UPDATES_SETTLE", "0.4")
    monkeypatch.setenv("SV_UPDATES_KIND", "windows-x64-installer")
    p = tmp_path / "SignalViewer-Setup-1.60.0.exe"
    p.write_bytes(b"MZ" + b"\0" * 1000)
    prefs.update_ui_settings({"updatesMode": "folder", "updatesFolder": str(tmp_path), "updatesAsked": True})
    stop = threading.Event()

    def grow():
        while not stop.is_set():
            with open(p, "ab") as f:
                f.write(b"\0" * 100)
            time.sleep(0.05)
    t = threading.Thread(target=grow)
    t.start()
    try:
        r = updates.check(manual=True)
    finally:
        stop.set()
        t.join()
    assert r["offer"] is None and r["why"]["folder"] == "no complete newer file"
    assert updates.state()["folderProblem"] == "incomplete"
    r = updates.check(manual=True)
    assert r["offer"]["version"] == "1.60.0" and updates.state()["folderProblem"] is None
    # another folder (or mode) in Settings: the back-off and the kept result are forgotten, a check is due
    prefs.update_ui_settings({"updatesFolderFails": 3, "updatesLastCheck": time.time()})
    assert not updates._auto_due()
    updates.save_settings(folder=str(tmp_path / "other"))
    ui = prefs.ui_settings()
    assert not any(k in ui for k in ("updatesFolderFails", "updatesLastCheck", "updatesLastOffer"))
    assert updates._auto_due() and updates.check()["why"] == updates.PENDING
    wait_bg()
    updates.save_settings(folder=str(tmp_path / "other"))               # the same folder again: nothing reset
    assert "updatesLastCheck" in prefs.ui_settings()


def test_manual_check_always_scans(tmp_path, scans):
    _folder(tmp_path, "1.60.0")
    auto_check()
    assert len(scans) == 1 and not updates._auto_due()
    updates.check(manual=True)
    updates.check(manual=True)
    assert len(scans) == 3


def test_first_automatic_check_waits_after_the_start(tmp_path, monkeypatch, scans):
    _folder(tmp_path, "1.60.0")
    monkeypatch.setenv("SV_UPDATES_DELAY", "0.6")
    monkeypatch.setattr(updates, "_STARTED", time.monotonic())
    t0 = time.monotonic()
    assert updates.check()["why"] == updates.PENDING
    assert time.monotonic() - t0 < 0.3
    time.sleep(0.2)
    assert not scans
    wait_bg()
    assert len(scans) == 1 and updates.check()["offer"]["version"] == "1.60.0"


def test_a_portable_folder_without_write_rights_fetches_for_a_manual_install(tmp_path, monkeypatch):
    """UPl item 7: a portable copy in a folder this user cannot write to - Update now fetches the file (a real local
    file, also from online) and apply names it, instead of starting anything; nothing is extracted beside the app."""
    import app.update_helper as uh
    _folder(tmp_path, "1.60.0")
    assert auto_check()["offer"]["version"] == "1.60.0"
    monkeypatch.setattr(updates, "_pretended", lambda: False)
    monkeypatch.setattr(uh, "writable", lambda d: False)
    monkeypatch.setattr(updates, "app_dir", lambda kind=None: str(tmp_path / "pf" / "app"))
    (tmp_path / "pf" / "app").mkdir(parents=True)
    monkeypatch.setattr(updates, "_needs_admin", None)
    assert updates.fetchable("1.60.0")["version"] == "1.60.0"
    assert updates._extract_to("windows-x64-portable") is None
    r = updates.fetch("1.60.0", lambda f, ph="": None)
    a = updates.apply("1.60.0")
    assert a["manual"] == {"path": r["path"], "folder": os.path.dirname(r["path"])} and a["closing"] == "none"
    assert r["path"].startswith(updates.updates_dir()) and not (tmp_path / "pf" / "app.new").exists()


def test_the_installer_scope_and_elevation(tmp_path, monkeypatch):
    """UPl item 1: an install for all users runs the new Setup with /ALLUSERS (its uninstall key is under HKLM, or it
    is in Program Files), elevated through Windows' approval when its folder (or the backup beside it) is not
    writable."""
    import app.update_helper as uh
    pf = tmp_path / "Program Files"
    appd = pf / "Signal Viewer"
    appd.mkdir(parents=True)
    monkeypatch.setenv("ProgramFiles", str(pf))
    monkeypatch.setattr(uh, "_uninstall_locations", lambda: {})
    assert uh.installer_scope(str(appd)) == "all"
    user = tmp_path / "Local" / "Programs" / "Signal Viewer"
    user.mkdir(parents=True)
    assert uh.installer_scope(str(user)) == "user"
    monkeypatch.setattr(uh, "_uninstall_locations", lambda: {"all": str(user)})
    assert uh.installer_scope(str(user)) == "all"                     # the HKLM key names it
    monkeypatch.setattr(uh, "_uninstall_locations", lambda: {"user": str(appd), "all": str(tmp_path / "x")})
    assert uh.installer_scope(str(appd) + os.sep) == "user"
    monkeypatch.delenv("SV_UPDATES_NEEDS_ADMIN", raising=False)
    assert uh.needs_elevation(str(user)) is False
    monkeypatch.setattr(uh, "writable", lambda d: d != str(user.parent))   # the backup's folder is not writable
    assert uh.needs_elevation(str(user)) is True
    monkeypatch.setattr(uh, "writable", lambda d: True)
    monkeypatch.setenv("SV_UPDATES_NEEDS_ADMIN", "1")
    assert uh.needs_elevation(str(user)) is True


def test_a_folder_changed_during_a_scan_drops_its_result(tmp_path, monkeypatch):
    """UPp: the user picks another folder while the background scan of the old one runs - the old folder's offer and
    failure must not be kept for the new one."""
    old = _folder(tmp_path, "1.60.0")
    gate, entered = threading.Event(), threading.Event()
    real = updates.scan_folder

    def slow(*a, **k):
        entered.set()
        gate.wait(5)
        return real(*a, **k)
    monkeypatch.setattr(updates, "scan_folder", slow)
    box = {}
    t = threading.Thread(target=lambda: box.update(r=updates.check(manual=True)))
    t.start()
    assert entered.wait(5)
    updates.save_settings(folder=str(tmp_path / "elsewhere"))       # changed while the old folder is scanned
    gate.set()
    t.join(10)
    assert box["r"]["offer"] is None and box["r"]["why"]["folder"] == "settings changed"
    ui = prefs.ui_settings()
    assert ui.get("updatesLastOffer") is None and ui.get("updatesLastCheck") is None and not ui.get("updatesFolderFails")
    assert updates._last is None
    assert str(old) != updates.settings()["folder"]


def test_a_folder_changed_outside_the_app_forgets_the_kept_result(tmp_path):
    """UPp: a lab's settings.json (or a hand edit) moves the updates folder without POST /settings - the old folder's
    offer, problem and back-off are not carried over to the new one."""
    gone = str(tmp_path / "old-share")
    prefs.update_ui_settings({"updatesFolder": gone, "updatesAsked": True})
    for _ in range(3):                                   # three failures in a row: weekly back-off for this folder
        updates.check(manual=True)
    assert prefs.ui_settings()["updatesFolderFails"] == 3 and not updates._auto_due()
    new = _folder(tmp_path, "1.60.0")                    # the lab moved the share (written past the app)
    fresh_process()
    assert updates._auto_due()                           # a check is due at once for the new folder
    assert updates.state()["folderProblem"] is None
    r = auto_check()
    assert r["offer"]["version"] == "1.60.0" and not prefs.ui_settings().get("updatesFolderFails")
    assert prefs.ui_settings()["updatesLastFor"] == "folder|%s" % new
    prefs.update_ui_settings({"updatesFolder": gone})    # moved back: 1.60.0 from the other folder is not restored
    fresh_process()
    updates._restore()
    assert updates._last is None
