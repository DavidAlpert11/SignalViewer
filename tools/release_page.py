"""The release page on GitHub, for build.yml: first a preview, then - the same files - the release (TST-1). Only the standard library and `gh`.

  python tools/release_page.py preview --tag v1.65.0 --version 1.65.0 --commit SHA --folder out
      every file of the folder on a PRE-RELEASE. The word preview stands on the page only, never in a file; no latest.json: no installed app
      is offered it (the app asks for the latest release, and GitHub never counts a pre-release as one).
  python tools/release_page.py release --tag v1.65.0 --version 1.65.0 --commit SHA --folder out
      the page's files must be the folder's, byte for byte (GitHub's own sha256); latest.json (and its .sig) go up, and only then the page
      becomes the release and the latest one. Nothing is uploaded again, nothing was built again.

The tag may also be made on GitHub's site, with a published page and no file on it (the owner's way): that page becomes the preview, and what he
wrote on it stays.

A release that is out - one with files - is never touched: what is wrong in it is fixed by a new number."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

OURS = ("latest.json", "latest.json.sig")                                # what turns packages into a release: never on a preview
START, END = "<!-- preview -->", "<!-- /preview -->"
PREVIEW = f"""{START}
<!-- commit {{commit}} -->
> **This is a preview.** These packages open and pass the core tests; the rest of the tests are still running. When all of them pass, these
> same files become the release - nothing is built again. If this line is still here a few hours later, a test failed: it stays a preview,
> and the fix gets a new number. Installed copies are not offered a preview.
{END}

"""
WHICH = """**Which file?**
- **Windows:** `SignalViewer-Setup-{v}.exe` - installs for you only, no administrator rights, nothing else needed.
- Windows without installing: `SignalViewer-{v}-Windows-x64-portable.7z` - extract, double-click *Signal Viewer.bat*. Windows 11, updated since the end of 2023, opens a .7z by itself; an older Windows needs [7-Zip](https://www.7-zip.org) - or take the Setup.
- **Python:** `pip install signalviewer` (or the `.whl` here), then `signalviewer` starts the app; `signalviewer-cli` and `import signalviewer` read files from scripts.
- **Linux / macOS:** the `-portable.7z` for your system - extract and run `SignalViewer/SignalViewer` (macOS: see *Known limitations* in the docs, docs/limitations.md, the first time).

Everything runs offline; no Python is needed. Changes: [CHANGELOG](https://github.com/{repo}/blob/{tag}/CHANGELOG.md).
"""


def gh(*args, missing_ok=False):
    p = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if p.returncode:
        if missing_ok and "not found" in (p.stderr + p.stdout).lower():
            return None
        sys.exit(f"gh {' '.join(args[:3])}: {(p.stderr or p.stdout).strip()}")
    return p.stdout


def page(tag, repo):
    got = gh("release", "view", tag, "-R", repo, "--json", "isDraft,isPrerelease,body,assets", missing_ok=True)
    return json.loads(got) if got else None


def packages(folder):
    names = sorted(n for n in os.listdir(folder) if n not in OURS and os.path.isfile(os.path.join(folder, n)))
    if not names:
        sys.exit(f"{folder}: no package in it")
    return names


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def notes_file(text):
    fd, path = tempfile.mkstemp(suffix=".md")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return path


def tag_is_here(a):
    """the tag was not moved to another commit while this run built: its files are the tag's"""
    now = gh("api", f"repos/{a.repo}/commits/{a.tag}", "--jq", ".sha").strip()
    if now != a.commit:
        sys.exit(f"{a.tag} is at {now[:9]} now, and these packages are of {a.commit[:9]}: the tag was moved. Nothing was published; its own build does it.")


def preview(a):
    names = packages(a.folder)
    if a.tag.startswith("v"):                                            # the owner's tag (a preview asked for by hand makes one of its own)
        tag_is_here(a)
    old = page(a.tag, a.repo)
    files = [os.path.join(a.folder, n) for n in names]
    if old and old["assets"] and not old["isPrerelease"] and not old["isDraft"]:
        sys.exit(f"{a.tag} is already a release: its files stay as they are. A change gets a new number.")
    if old and START in old["body"] and f"commit {a.commit}" not in old["body"]:
        sys.exit(f"{a.tag} already shows a preview of another commit, and somebody may have it: give the change a new number "
                 "(or delete that page on GitHub first, and start this run again).")
    text = PREVIEW.format(commit=a.commit) + WHICH.format(v=a.version, repo=a.repo, tag=a.tag)
    said = old["body"].replace("\r\n", "\n") if old else ""
    notes = notes_file(said if START in said else text + (f"\n{said}" if said.strip() else ""))      # (its own words are there already: this run was started again)
    title = f"Signal Viewer {a.version} (preview)"
    if old:                                                              # made on the site with the tag, or the whole run was started again: the page shows the files of this one
        # a preview first, then its files: a page with files and no such mark is a release, and an upload cut off would leave one
        gh("release", "edit", a.tag, "--prerelease", "--draft=false", "--title", title, "--notes-file", notes, "-R", a.repo)
        gh("release", "upload", a.tag, *files, "--clobber", "-R", a.repo)
    else:
        gh("release", "create", a.tag, *files, "--prerelease", "--target", a.commit, "--title", title, "--notes-file", notes, "--generate-notes", "-R", a.repo)
    print(f"{a.tag}: a preview with {len(names)} files")


def release(a):
    names = packages(a.folder)
    if not os.path.isfile(os.path.join(a.folder, "latest.json")):
        sys.exit("latest.json was not made: without it no installed copy finds the release")
    tag_is_here(a)
    p = page(a.tag, a.repo)
    if not p:
        sys.exit(f"{a.tag} has no page on GitHub: the preview comes first")
    there = {x["name"]: x for x in p["assets"] if x["name"] not in OURS}
    bad = [f"{n}: not on the page" for n in names if n not in there] + [f"{n}: on the page, not of this build" for n in there if n not in names]
    for n in names:
        if n in there:
            said, mine = (there[n].get("digest") or "").partition(":")[2], sha256(os.path.join(a.folder, n))
            if said != mine:
                bad.append(f"{n}: not the file that was tested (sha256 {said[:12] or 'unknown'}, not {mine[:12]})")
    if bad:
        sys.exit("The page's files are not the tested ones; it stays as it is:\n  " + "\n  ".join(bad))
    gh("release", "upload", a.tag, *(os.path.join(a.folder, n) for n in OURS if os.path.isfile(os.path.join(a.folder, n))), "--clobber", "-R", a.repo)
    body = p["body"].replace("\r\n", "\n")
    if START in body and END in body:
        body = body.partition(START)[0] + body.partition(END)[2].lstrip("\n")
    gh("release", "edit", a.tag, "--prerelease=false", "--draft=false", "--latest", "--title", f"Signal Viewer {a.version}", "--notes-file", notes_file(body), "-R", a.repo)
    print(f"{a.tag}: the release, with the {len(names)} files of the preview")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["preview", "release"])
    for f in ("tag", "version", "commit", "folder"):
        ap.add_argument(f"--{f}", required=True)
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    a = ap.parse_args(argv)
    {"preview": preview, "release": release}[a.what](a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
