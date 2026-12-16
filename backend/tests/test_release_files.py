"""UP6 / UP7: what the release side of the updates needs - latest.json from the release's own files
(tools/make_latest_json.py), the installer's record of the folder it ran from, and build.yml's update tests."""
import hashlib
import json
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_latest_json  # noqa: E402


def _release(folder, v):
    names = {}
    for i, (kind, pattern) in enumerate(make_latest_json.PACKAGES.items()):
        name = pattern.format(v=v)
        (folder / name).write_bytes(bytes([i]) * (100 + i))
        names[kind] = name
    return names


def test_latest_json_from_the_release_files(tmp_path):
    names = _release(tmp_path, "1.58.0")
    (tmp_path / "SignalViewer-1.58.0-Windows-x64-portable.7z").write_bytes(b"x")   # also uploaded, not offered
    assert make_latest_json.main([str(tmp_path), "--version", "1.58.0", "--notes", "https://example.invalid/v1.58.0"]) == 0
    doc = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert doc["version"] == "1.58.0" and doc["required"] is False and doc["notes"] == "https://example.invalid/v1.58.0"
    assert set(doc["packages"]) == {"windows-x64-installer", "windows-x64-portable", "linux-x64-portable", "macos-arm64-portable"}
    for kind, p in doc["packages"].items():
        data = (tmp_path / names[kind]).read_bytes()
        assert p == {"file": names[kind], "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    assert doc["packages"]["windows-x64-installer"]["file"] == "SignalViewer-Setup-1.58.0.exe"
    assert doc["packages"]["linux-x64-portable"]["file"] == "SignalViewer-1.58.0-Linux-x64-portable.7z"


def test_latest_json_refuses_a_release_without_every_package(tmp_path):
    _release(tmp_path, "1.58.0")
    os.remove(tmp_path / "SignalViewer-1.58.0-macOS-arm64-portable.7z")
    with pytest.raises(SystemExit, match="macOS-arm64-portable"):
        make_latest_json.main([str(tmp_path), "--version", "1.58.0"])
    assert not (tmp_path / "latest.json").exists()


def test_the_package_names_are_build_yml_s():
    """latest.json and the app's folder scan read the names build.yml writes (the spec: never rename an asset)."""
    yml = open(os.path.join(ROOT, ".github", "workflows", "build.yml"), encoding="utf-8").read()
    assert "PKG=SignalViewer-$V-${{ matrix.name }}-portable" in yml
    for name in ("Windows-x64", "Linux-x64", "macOS-arm64"):
        assert f"name: {name} }}" in yml
    assert 'OutputBaseFilename=SignalViewer-Setup-{#AppVersion}' in open(os.path.join(ROOT, "installer", "SignalViewer.iss"), encoding="utf-8-sig").read()
    assert "make_latest_json.py out --version" in yml


def test_build_yml_parses_and_runs_the_update_tests():
    yaml = pytest.importorskip("yaml")
    doc = yaml.safe_load(open(os.path.join(ROOT, ".github", "workflows", "build.yml"), encoding="utf-8"))
    steps = doc["jobs"]["build"]["steps"]
    names = [s.get("name", "") for s in steps]
    for want in ("Update test: B", "Update test: the portable package", "Update test: the installer"):
        assert any(n.startswith(want) for n in names), want
    runs = "\n".join(s.get("run", "") for s in steps)
    assert "tools/update_smoke.py" in runs and "--kind windows-x64-installer" in runs
    release = doc["jobs"]["release"]["steps"]
    assert release[0]["uses"].startswith("actions/checkout")        # the release job reads tools/


def test_installer_records_its_source_folder():
    iss = open(os.path.join(ROOT, "installer", "SignalViewer.iss"), "rb").read()
    assert iss.startswith(b"\xef\xbb\xbf")                           # Inno Setup reads it as ANSI without the BOM
    text = iss.decode("utf-8-sig")
    assert 'Filename: "{app}\\install.ini"; Section: "Install"; Key: "Source"; String: "{src}"' in text
    assert "Check: NotTheAppsOwnUpdate" in text and "function NotTheAppsOwnUpdate" in text
    assert ".signalviewer\\updates\\" in text                        # the app's own update keeps the record
    assert "RestartApplications=no" in text and "skipifsilent" in text   # the update script starts the app, once


def test_build_yml_proves_what_only_windows_and_macos_can(tmp_path):
    """UPl: the macOS / Linux update test checks the swapped folder against the package as built (executable bits,
    symlinks) and, on macOS, that nothing is quarantined; the installer's test checks the backup and /CURRENTUSER;
    an install for all users is upgraded elevated with /ALLUSERS (silent on a hosted runner)."""
    yml = open(os.path.join(ROOT, ".github", "workflows", "build.yml"), encoding="utf-8").read()
    assert "--expect-tree build/upd-dist/SignalViewer" in yml and '--no-quarantine' in yml and 'RUNNER_OS" = "macOS" ] && set -- "$@" --no-quarantine' in yml
    assert '--expect-gone "$RUNNER_TEMP/svinst.old"' in yml and '--expect-log "/CURRENTUSER"' in yml
    assert "/ALLUSERS /NORESTART" in yml and "--env SV_UPDATES_NEEDS_ADMIN=1" in yml and '--expect-log "/ALLUSERS"' in yml
    assert "timeout-minutes:" in yml


def test_update_smoke_compares_the_installed_folder(tmp_path):
    import update_smoke
    src, dst = tmp_path / "src", tmp_path / "dst"
    for d in (src, dst):
        (d / "lib").mkdir(parents=True)
        (d / "SignalViewer").write_bytes(b"#!/bin/sh\n")
        (d / "lib" / "a.so").write_bytes(b"x" * 10)
    os.chmod(src / "SignalViewer", 0o755)
    os.chmod(dst / "SignalViewer", 0o755)
    (dst / "lab").mkdir()                                    # what the app adds is not checked
    assert update_smoke.compare_tree(str(src), str(dst)) == []
    (dst / "lib" / "a.so").write_bytes(b"x")
    (src / "more.txt").write_bytes(b"m")
    bad = update_smoke.compare_tree(str(src), str(dst))
    assert any("a.so: 1 bytes, not 10" in b for b in bad) and any("more.txt: missing" in b for b in bad)
    if os.name != "nt" and hasattr(os, "symlink"):
        os.chmod(dst / "SignalViewer", 0o644)
        os.symlink("lib/a.so", src / "link.so")
        (dst / "link.so").write_bytes(b"x" * 10)            # a link that became a file (an archive without -snl)
        bad = update_smoke.compare_tree(str(src), str(dst))
        assert any("SignalViewer: lost its executable bit" in b for b in bad)
        assert any("link.so: not a symlink any more" in b for b in bad)


def test_every_7z_is_made_for_py7zr_and_checked(tmp_path):
    """BF: 1.57's .7z were packed with 7-Zip's default filters (BCJ2 for programs), which py7zr - the app's own reader
    - cannot unpack: every .7z build.yml or the portable builder makes has -mf=off, and build.yml checks each one with
    tools/check_7z.py right after making it."""
    import re
    yml = open(os.path.join(ROOT, ".github", "workflows", "build.yml"), encoding="utf-8").read()
    lines = yml.splitlines()
    made = [i for i, ln in enumerate(lines) if re.search(r'"\$Z" a -t7z|7z a -t7z', ln)]
    assert len(made) == 2
    for i in made:
        assert "-mf=off" in lines[i], lines[i]
        assert "tools/check_7z.py" in lines[i + 1], lines[i + 1]
    assert 'python tools/check_7z.py "dist/$PKG.7z"' in yml.split("make_windows_portable.py --out dist")[1].split("\n\n")[0]
    portable = open(os.path.join(ROOT, "tools", "make_windows_portable.py"), encoding="utf-8").read()
    assert '"-t7z", "-mx=7", "-m0=lzma2", "-mf=off"' in portable


def test_check_7z_refuses_what_the_app_cannot_unpack(tmp_path):
    py7zr = pytest.importorskip("py7zr")
    import base64
    import check_7z
    sys.path.insert(0, os.path.dirname(__file__))
    from fake_updates import BCJ2_7Z
    bad = tmp_path / "bad.7z"
    bad.write_bytes(base64.b64decode(BCJ2_7Z))
    src = tmp_path / "SignalViewer"
    src.mkdir()
    (src / "a.txt").write_bytes(b"a" * 100)
    good = tmp_path / "good.7z"
    with py7zr.SevenZipFile(good, "w") as a:
        a.writeall(str(src), "SignalViewer")
    assert check_7z.check(str(good)) == ""
    assert "BCJ2" in check_7z.check(str(bad))
    assert check_7z.main([str(good), str(bad)]) == 1 and check_7z.main([str(good)]) == 0
