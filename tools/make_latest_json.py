#!/usr/bin/env python3
"""UP7: write latest.json - what the app's online check reads (docs/dev/RUN_UP_MR.md, SPEC UP) - from the release's own
files, with their sizes and sha256 computed here. build.yml's release job runs it on the files it uploads; never
written by hand.

    python tools/make_latest_json.py out --version 1.58.0 --notes https://github.com/<repo>/releases/tag/v1.58.0

Writes <folder>/latest.json. Fails (exit 1) when a package of the four kinds is missing: a release without one would
offer nothing to that kind of install.

A required update (offered without Later / Skip, online and from the folder's copy of latest.json): --required, or -
what build.yml's release job does - --changelog CHANGELOG.md: the version's section (## X.Y.Z) has a line that starts
with "Required update" (bold or not). The owner writes that line before he tags; nothing else marks a release required.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from typing import Dict, Optional

# the install kinds (app/updates.py InstallKind) -> the release file each one updates from (build.yml's names)
PACKAGES = {
    "windows-x64-installer": "SignalViewer-Setup-{v}.exe",
    "windows-x64-portable": "SignalViewer-{v}-Windows-x64-portable.zip",
    "linux-x64-portable": "SignalViewer-{v}-Linux-x64-portable.7z",
    "macos-arm64-portable": "SignalViewer-{v}-macOS-arm64-portable.7z",
}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def latest(folder: str, version: str, notes: Optional[str] = None, required: bool = False, partial: bool = False) -> dict:
    packages: Dict[str, dict] = {}
    missing = []
    for kind, pattern in PACKAGES.items():
        name = pattern.format(v=version)
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            packages[kind] = {"file": name, "sha256": sha256(path), "size": os.path.getsize(path)}
        else:
            missing.append(name)
    if missing and not (partial and packages):
        raise SystemExit(f"latest.json: missing in {folder}: {', '.join(missing)}")
    return {"version": version, "required": required, "notes": notes, "packages": packages}


def required_in_changelog(path: str, version: str) -> bool:
    """FINB: the version's CHANGELOG section says "Required update" at the start of a line."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return False
    m = re.search(r"^## +v?%s\b.*?$(.*?)(?=^## |\Z)" % re.escape(version), text, re.M | re.S)
    return bool(m and re.search(r"^[ \t>*_-]*required update\b", m.group(1), re.M | re.I))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder", help="the folder with the release's files (latest.json is written there)")
    ap.add_argument("--version", required=True, help="X.Y.Z (the tag without its v)")
    ap.add_argument("--notes", default=None, help="the release page (What's new)")
    ap.add_argument("--required", action="store_true", help="an update the app offers without Later / Skip")
    ap.add_argument("--changelog", default=None, help="CHANGELOG.md: required when the version's section has a line "
                    "starting with 'Required update' (build.yml's release job)")
    ap.add_argument("--partial", action="store_true", help="only the packages that are there (build.yml's update test)")
    a = ap.parse_args(argv)
    required = a.required or bool(a.changelog and required_in_changelog(a.changelog, a.version))
    doc = latest(a.folder, a.version, a.notes, required, a.partial)
    out = os.path.join(a.folder, "latest.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(f"{out}: version {a.version}{' (REQUIRED)' if required else ''}, " + ", ".join(f"{k} {p['size']} bytes" for k, p in doc["packages"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
