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
sys.path.insert(0, os.path.dirname(__file__))
import build_workflow  # noqa: E402


def _release(folder, v):
    names = {}
    for i, (kind, pattern) in enumerate(make_latest_json.PACKAGES.items()):
        name = pattern.format(v=v)
        (folder / name).write_bytes(bytes([i]) * (100 + i))
        names[kind] = name
    return names


def test_latest_json_from_the_release_files(tmp_path):
    names = _release(tmp_path, "1.58.0")
    (tmp_path / "signalviewer-1.58.0-py3-none-any.whl").write_bytes(b"x")          # also uploaded, not offered
    assert make_latest_json.main([str(tmp_path), "--version", "1.58.0", "--notes", "https://example.invalid/v1.58.0"]) == 0
    doc = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert doc["version"] == "1.58.0" and doc["required"] is False and doc["notes"] == "https://example.invalid/v1.58.0"
    assert set(doc["packages"]) == {"windows-x64-installer", "windows-x64-portable", "linux-x64-portable", "macos-arm64-portable"}
    for kind, p in doc["packages"].items():
        data = (tmp_path / names[kind]).read_bytes()
        assert p == {"file": names[kind], "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    assert doc["packages"]["windows-x64-installer"]["file"] == "SignalViewer-Setup-1.58.0.exe"
    assert doc["packages"]["windows-x64-portable"]["file"] == "SignalViewer-1.58.0-Windows-x64-portable.7z"
    assert doc["packages"]["linux-x64-portable"]["file"] == "SignalViewer-1.58.0-Linux-x64-portable.7z"


def test_latest_json_refuses_a_release_without_every_package(tmp_path):
    _release(tmp_path, "1.58.0")
    os.remove(tmp_path / "SignalViewer-1.58.0-macOS-arm64-portable.7z")
    with pytest.raises(SystemExit, match="macOS-arm64-portable"):
        make_latest_json.main([str(tmp_path), "--version", "1.58.0"])
    assert not (tmp_path / "latest.json").exists()


def test_the_package_names_are_build_yml_s():
    """latest.json and the app's folder scan read the names build.yml writes (the spec: never rename an asset)."""
    yml = build_workflow.text()
    for part in ("pack.yml", "package-updates.yml"):                 # the packing and its update test
        assert build_workflow.text(part).count("PKG: SignalViewer-${{ inputs.version }}-${{ inputs.name }}-portable") == 1
    for name in ("Windows-x64", "Linux-x64", "macOS-arm64"):
        assert f"name: {name}, version:" in yml
    assert 'OutputBaseFilename=SignalViewer-Setup-{#AppVersion}' in open(os.path.join(ROOT, "installer", "SignalViewer.iss"), encoding="utf-8-sig").read()
    assert "make_latest_json.py out --version" in yml
    assert set(make_latest_json.PACKAGES.values()) == {"SignalViewer-Setup-{v}.exe", *(f"SignalViewer-{{v}}-{n}-portable.7z" for n in ("Windows-x64", "Linux-x64", "macOS-arm64"))}
    assert ".zip" not in build_workflow.text("pack.yml") + build_workflow.text("package-updates.yml")      # (owner, 2026-12-31: the .7z and the Setup are enough)


SYSTEMS = {"windows": ("Windows-x64", {"pack-windows-installer", "pack-windows-portable"}), "linux": ("Linux-x64", {"pack-linux"}), "macos": ("macOS-arm64", {"pack-macos"})}
PACKS = set().union(*(p for _, p in SYSTEMS.values()))


def test_build_yml_parses_and_runs_the_update_tests():
    yaml = pytest.importorskip("yaml")
    jobs = build_workflow.load(yaml)["jobs"]
    for system, (name, packs) in SYSTEMS.items():                    # after its own packing, with the packages that uploaded; the release waits for it
        updates, nxt = jobs[f"updates-{system}"], jobs[f"next-{system}"]
        assert set(updates["needs"]) == {"plan", f"next-{system}", *packs} and f"updates-{system}" in jobs["release"]["needs"]
        assert all(f"needs.{n}.result == 'success'" in updates["if"] for n in (*packs, f"next-{system}"))
        same = {(j["with"]["os"], j["with"]["name"]) for j in (updates, nxt, *(jobs[p] for p in packs))}
        assert len(same) == 1 and same.pop()[1] == name
        assert updates["uses"].endswith("/package-updates.yml") and nxt["uses"].endswith("/package-next.yml") and all(jobs[p]["uses"].endswith("/pack.yml") for p in packs)
    steps = build_workflow.load(yaml, "package-updates.yml")["jobs"]["updates"]["steps"]
    names = [s.get("name", "") for s in steps]
    for want in ("Update test: the portable package", "Update test: the installer", "Update test: an install for all users"):
        assert any(n.startswith(want) for n in names), want
    runs = "\n".join(s.get("run", "") for s in steps)
    assert "tools/update_smoke.py" in runs and "--kind windows-x64-installer" in runs
    assert not any(w in runs for w in ("pyinstaller", "make_windows_portable", " a -t"))       # what is tested was made elsewhere, and is not made again
    release = jobs["release"]["steps"]
    assert release[0]["uses"].startswith("actions/checkout")        # the release job reads tools/


def test_every_package_is_opened_before_it_is_uploaded():
    """Each job of the packing runs its smoke tests, and nothing is uploaded before them."""
    yaml = pytest.importorskip("yaml")
    steps = build_workflow.load(yaml, "pack.yml")["jobs"]["pack"]["steps"]
    upload = [i for i, s in enumerate(steps) if "upload-artifact" in s.get("uses", "")]
    assert upload == [len(steps) - 1]
    for what in ("installer", "portable"):
        tests = [s["name"] for s in steps if "smoke test" in s.get("name", "").lower() and s["if"] == f"inputs.what == '{what}'"]
        assert len(tests) == 2, (what, tests)
    assert {(j["with"]["name"], j["with"].get("what", "portable")) for k, j in build_workflow.load(yaml)["jobs"].items() if k in PACKS} == {
        ("Windows-x64", "installer"), ("Windows-x64", "portable"), ("Linux-x64", "portable"), ("macOS-arm64", "portable")}


def test_the_next_version_of_the_update_tests_reaches_no_page():
    """B is named as a release names its files: it may never be among what a page takes. Every artifact this build uploads, by the name it gets
    on GitHub: the pattern of `preview` and `release` takes the packages and the wheel, and nothing else."""
    from fnmatch import fnmatchcase
    yaml = pytest.importorskip("yaml")
    uploads = {}
    for key, runs in build_workflow.jobs(yaml).items():
        for given, job in runs:
            for step in job["steps"]:
                if "upload-artifact" in step.get("uses", ""):
                    name = build_workflow.filled(step["with"]["name"], given)
                    assert "${{" not in name, name
                    assert name not in uploads and "overwrite" not in step["with"], name      # nobody writes over another's
                    uploads[name] = key
    pages = build_workflow.load(yaml)["jobs"]
    for job in ("preview", "release"):
        took = [s["with"] for s in pages[job]["steps"] if "download-artifact" in s.get("uses", "")]
        assert [t["pattern"] for t in took] == ["[Ss]ignal[Vv]iewer-*"]
        assert {n: k for n, k in uploads.items() if fnmatchcase(n, took[0]["pattern"])} == {
            "SignalViewer-1.65.0-Windows-x64-installer": "pack-windows-installer", "SignalViewer-1.65.0-Windows-x64-portable": "pack-windows-portable",
            "SignalViewer-1.65.0-Linux-x64-portable": "pack-linux", "SignalViewer-1.65.0-macOS-arm64-portable": "pack-macos",
            "signalviewer-python-package": "pypi-build"}
    assert {n for n, k in uploads.items() if k.startswith("next-")} == {"update-test-Windows-x64", "update-test-Linux-x64", "update-test-macOS-arm64"}
    # the version is raised where B is made, and only there; the packing calls nothing of it
    raises = [f for f in ["build.yml", *build_workflow.called()] if "backend/app/version.py &&" in build_workflow.text(f)]
    assert raises == ["package-next.yml"]
    # the throw-away signing key is no part of what B uploads
    b = build_workflow.text("package-next.yml")
    assert '--private-out "$RUNNER_TEMP/test-signing.key"' in b and "path: ${{ runner.temp }}/upd\n" in b


def test_a_preview_waits_for_the_core_and_a_release_for_everything():
    """TST-1: the same files, two marks. A run by hand publishes nothing unless it is asked to; latest.json is made for a release alone."""
    yaml = pytest.importorskip("yaml")
    doc = build_workflow.load(yaml)
    jobs = doc["jobs"]
    assert set(jobs["preview"]["needs"]) == {"plan", "checks", "core", "tex-bundle", "pypi-build", *PACKS}
    assert set(jobs["release"]["needs"]) == {"plan", "preview", "all", *(f"updates-{s}" for s in SYSTEMS)}
    assert set(jobs["pypi-publish"]["needs"]) == {"plan", "release"}
    assert jobs["preview"]["if"] == "needs.plan.outputs.publish != 'no'" and jobs["release"]["if"] == "needs.plan.outputs.publish == 'release'"
    assert jobs["pypi-publish"]["if"].startswith("needs.plan.outputs.publish == 'release' && ")
    for p in PACKS:                                                  # packing and tests start together; a preview asks for the LaTeX bundle through it
        assert set(jobs[p]["needs"]) - {"checks"} == {"plan", "ui", "tex-bundle"}
    runs = build_workflow.jobs(yaml)
    says = {k: "\n".join(s.get("run", "") for _, j in got for s in j["steps"]) for k, got in runs.items()}
    assert [k for k, r in says.items() if "make_latest_json.py out" in r] == ["release"]
    assert not any("pyinstaller" in says[k] or "make_windows_portable" in says[k] for k in ("preview", "release"))
    on = doc[True]                                                   # yaml 1.1 reads the key `on` as true
    assert on["workflow_dispatch"]["inputs"]["preview"]["default"] is False
    # only what writes a page may write, also in the workflows that are called; the secrets are the release's alone
    assert doc["permissions"] == {"contents": "read"}
    assert {k for k, got in runs.items() for _, j in got if j.get("permissions", {"contents": "read"}) != {"contents": "read"}} == {"preview", "release", "pypi-publish"}
    assert {k for k, j in jobs.items() if j.get("permissions", {}).get("contents") == "write"} == {"preview", "release"}
    assert not any("secrets" in j for j in jobs.values()) and build_workflow.all_text().count("${{ secrets.") == 1
    assert "secrets.SV_UPDATE_SIGNING_KEY" in str(jobs["release"])


def test_the_release_waits_for_every_backend_test_on_every_system():
    """The parts are of any number; each system runs all of its own."""
    yaml = pytest.importorskip("yaml")
    job = build_workflow.load(yaml)["jobs"]["all"]
    rows = job["strategy"]["matrix"]["include"]
    assert {r["system"] for r in rows} == set(json.loads(build_workflow.load(yaml, "tests.yml")[True]["workflow_call"]["inputs"]["systems"]["default"])) and len(rows) == 3
    for r in rows:
        parts = json.loads(r["parts"])
        assert parts == [f"{i + 1}/{len(parts)}" for i in range(len(parts))]
    assert set(job["with"]) == {"systems", "parts"}                  # the layer is the default one: all


def _plan(tmp_path, event, typed="", ticked="false", ref="v1.65.0", code=None):
    """The step `plan` as GitHub runs it, in a folder with the version `code` (None: ours) -> (exit code, what it gives, what it says)."""
    import shutil
    import subprocess
    yaml = pytest.importorskip("yaml")
    doc = build_workflow.load(yaml)
    step = next(s for s in doc["jobs"]["plan"]["steps"] if s.get("id") == "plan")
    (tmp_path / "backend" / "app").mkdir(parents=True)
    for f in ("build.bat", "backend/app/version.py"):
        shutil.copy(os.path.join(ROOT, f), tmp_path / f)
    if code:
        (tmp_path / "backend" / "app" / "version.py").write_text(f'"""the version"""\n__version__ = "{code}"\n', encoding="utf-8")
    env = {**os.environ, "EVENT": event, "TYPED": typed, "PREVIEW": ticked, "GITHUB_REF_NAME": ref, "GITHUB_SHA": "abcdef0123456789", "GITHUB_OUTPUT": str(tmp_path / "o")}
    p = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=tmp_path, env=env, capture_output=True, text=True)
    out = tmp_path / "o"
    return p.returncode, dict(ln.split("=", 1) for ln in out.read_text().splitlines()) if out.exists() else {}, p.stdout


@pytest.mark.skipif(os.name == "nt", reason="the step runs on Linux: bash")
@pytest.mark.parametrize("event, typed, ticked, want", [
    ("push", "", "false", ("1.65.0", "release", "v1.65.0")),
    ("workflow_dispatch", "", "false", (None, "no", "")),            # by hand, also when the tag is the ref chosen: nothing
    ("workflow_dispatch", "v2.0.0", "false", ("2.0.0", "no", "")),
    ("workflow_dispatch", "2.0.0", "true", ("2.0.0", "preview", "preview-2.0.0-abcdef0")),
])
def test_what_a_run_may_publish(tmp_path, event, typed, ticked, want):
    import re
    code, got, _ = _plan(tmp_path, event, typed, ticked, code="1.65.0")
    here = re.search(r"^set VERSION=([0-9.]+)", open(os.path.join(ROOT, "build.bat"), encoding="utf-8").read(), re.M)[1]
    assert code == 0 and (got["version"], got["publish"], got["tag"]) == (want[0] or here, *want[1:])


@pytest.mark.skipif(os.name == "nt", reason="the step runs on Linux: bash")
@pytest.mark.parametrize("ref, code, says", [("v1.65.0-rc1", "1.65.0", "three numbers"), ("v1.65", "1.65.0", "three numbers"), ("vnext", "1.65.0", "three numbers"),
                                             ("v1.65.1", "1.65.0", "the code says 1.65.0")])
def test_a_wrong_tag_builds_nothing(tmp_path, ref, code, says):
    """No draft waits for a look any more: a tag that is no version, or not the code's, would be offered to every installed copy."""
    exit_code, got, out = _plan(tmp_path, "push", ref=ref, code=code)
    assert exit_code == 1 and not got and says in out


# ------------------------------------------------------------------ tools/release_page.py: `gh` played by a page in memory

class Page:
    def __init__(self, tool, monkeypatch, commit="c" * 40):
        self.at, self.commit, self.did = None, commit, []
        monkeypatch.setattr(tool, "gh", self.gh)

    def gh(self, *a, missing_ok=False):
        self.did.append(a[:2])
        if a[0] == "api":
            return self.commit + "\n"
        opt = dict(zip(a[3:], a[4:]))
        files = [f for f in a[3:] if os.path.isfile(f) and not f.endswith(".md")]
        if a[1] == "view":
            return json.dumps(self.at) if self.at else None
        if a[1] == "create":
            self.at = {"isDraft": False, "isPrerelease": "--prerelease" in a, "assets": [], "body": open(opt["--notes-file"], encoding="utf-8").read() + "\n## What changed"}
        for f in files:
            name = os.path.basename(f)
            self.at["assets"] = [x for x in self.at["assets"] if x["name"] != name]
            self.at["assets"].append({"name": name, "digest": "sha256:" + hashlib.sha256(open(f, "rb").read()).hexdigest()})
        if a[1] == "edit":
            self.at["isPrerelease"] = "--prerelease" in a
            self.at["body"] = open(opt["--notes-file"], encoding="utf-8").read()
        if "--title" in opt:
            self.at["title"] = opt["--title"]
        return ""


@pytest.fixture
def page(monkeypatch, tmp_path):
    import release_page
    p = Page(release_page, monkeypatch)
    out = tmp_path / "out"
    out.mkdir()
    _release(out, "1.65.0")
    p.out = out
    p.run = lambda what, tag="v1.65.0": release_page.main([what, "--tag", tag, "--version", "1.65.0", "--commit", "c" * 40, "--folder", str(out), "--repo", "o/r"])
    return p


def test_the_preview_becomes_the_release_with_the_same_files(page):
    page.run("preview")
    assert page.at["isPrerelease"] and page.at["title"] == "Signal Viewer 1.65.0 (preview)" and "This is a preview" in page.at["body"]
    first = {x["name"]: x["digest"] for x in page.at["assets"]}
    assert len(first) == 4 and not any("latest" in n or "preview" in n.lower() for n in first)
    (page.out / "latest.json").write_text("{}")
    page.did.clear()
    page.run("release")
    now = {x["name"]: x["digest"] for x in page.at["assets"]}
    assert {k: v for k, v in now.items() if k != "latest.json"} == first and "latest.json" in now
    assert not page.at["isPrerelease"] and page.at["title"] == "Signal Viewer 1.65.0"
    assert "preview" not in page.at["body"].lower() and page.at["body"].startswith("**Which file?**") and page.at["body"].endswith("## What changed")
    assert page.did[-2:] == [("release", "upload"), ("release", "edit")]       # latest.json is there before anybody is offered the release


def test_a_release_is_refused_when_its_files_are_not_the_tested_ones(page):
    page.run("preview")
    with pytest.raises(SystemExit, match="latest.json was not made"):
        page.run("release")
    (page.out / "latest.json").write_text("{}")
    (page.out / "SignalViewer-Setup-1.65.0.exe").write_bytes(b"built again")
    with pytest.raises(SystemExit, match="Setup-1.65.0.exe: not the file that was tested"):
        page.run("release")
    assert page.at["isPrerelease"]


def test_what_is_released_is_never_touched_and_a_moved_tag_publishes_nothing(page):
    page.run("preview")
    page.run("preview")                                                       # the same commit's run, started again whole: its files
    page.at["body"] = page.at["body"].replace("c" * 40, "e" * 40)
    with pytest.raises(SystemExit, match="a preview of another commit"):
        page.run("preview")
    page.at["isPrerelease"] = False
    with pytest.raises(SystemExit, match="already a release"):
        page.run("preview")
    page.at, page.commit = None, "d" * 40
    with pytest.raises(SystemExit, match="the tag was moved"):
        page.run("preview")
    assert page.at is None
    page.run("preview", tag="preview-1.65.0-ccccccc")                         # asked for by hand: a tag of its own, made with the page
    assert page.at["isPrerelease"]


@pytest.mark.parametrize("wrote", ["", "What I wrote.\r\n"])
def test_an_empty_page_made_on_the_site_with_the_tag_becomes_the_preview(page, wrote):
    """1.65.0: the owner makes the tag on GitHub's site, which publishes a page with no file. It was taken for a release that is out."""
    page.at = {"isDraft": False, "isPrerelease": False, "assets": [], "body": wrote}
    page.run("preview")
    assert page.at["isPrerelease"] and len(page.at["assets"]) == 4 and "This is a preview" in page.at["body"] and wrote.strip() in page.at["body"]
    assert page.did[-2:] == [("release", "edit"), ("release", "upload")]       # no moment in which it is a release with some of its files
    before = page.at["body"]
    page.run("preview")                                                       # started again: nothing is written twice, nothing is lost
    assert page.at["body"] == before
    (page.out / "latest.json").write_text("{}")
    page.run("release")
    assert not page.at["isPrerelease"] and "preview" not in page.at["body"].lower() and wrote.strip() in page.at["body"]
    with pytest.raises(SystemExit, match="already a release"):
        page.run("preview")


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
    yml = build_workflow.all_text()
    assert "--expect-tree build/upd-dist/SignalViewer" in yml and '--no-quarantine' in yml and 'RUNNER_OS" = "macOS" ] && set -- "$@" --no-quarantine' in yml
    assert '--expect-gone "$RUNNER_TEMP/svinst.old"' in yml and '--expect-log "/CURRENTUSER"' in yml
    assert "/ALLUSERS /NORESTART" in yml and "--env SV_UPDATES_NEEDS_ADMIN=1" in yml and '--expect-log "/ALLUSERS"' in yml
    assert "timeout-minutes: 20" in build_workflow.text("package-updates.yml")
    # the folder it is compared with is the one PyInstaller made, and it keeps links and executable bits on its way (an artifact does not)
    assert "tar -cf - -C build/upd-dist SignalViewer" in build_workflow.text("package-next.yml") and "tar -xpf - -C build/upd-dist" in yml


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
    yml = build_workflow.all_text()
    lines = yml.splitlines()
    made = [i for i, ln in enumerate(lines) if re.search(r'"\$Z" a -t7z|7z a -t7z', ln)]
    assert len(made) == 2
    for i in made:
        assert "-mf=off" in lines[i], lines[i]
        assert "tools/check_7z.py" in lines[i + 1], lines[i + 1]
    assert '-t7z -mx=9 -m0=lzma2 -mf=off -mmt=on -snl' in build_workflow.text("pack.yml")      # what is released is packed as hard as it goes
    assert 'python tools/check_7z.py "$UPD/portable/' in yml.split('make_windows_portable.py --out "$UPD/portable"')[1].split("\n\n")[0]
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
