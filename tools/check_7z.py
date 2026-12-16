"""BF: a .7z package the app can update from - checked right after build.yml makes it, so one it cannot read is never
released. 1.57's macOS / Linux packages were made with 7-Zip's default filters (BCJ2 for executables at -mx=9): they
listed fine and failed only when the app unpacked them (py7zr cannot read BCJ2 or ARM64). Every .7z is now written
with -mf=off; this proves it with the app's own check (app.updates.archive_problem) and a full test of every file's
CRC through py7zr - the reader the app uses.

    python tools/check_7z.py dist/SignalViewer-1.58.0-Linux-x64-portable.7z [more.7z ...]

Exit 0 when every file is usable; 1 with the reason for each one that is not.
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))


def check(path: str) -> str:
    """'' when the app can install from it, else why not."""
    import py7zr
    from app import updates
    try:
        bad = updates.archive_problem(path)
    except updates.Unusable as e:
        return str(e)
    if bad:
        return bad
    try:
        with py7zr.SevenZipFile(path, "r") as a:
            n = len(a.getnames())
            failed = a.testzip()           # unpacks every file and checks its CRC (nothing is written)
    except Exception as e:                 # noqa: BLE001 - any failure is the answer
        return "py7zr could not unpack it (%s: %s)" % (type(e).__name__, e)
    if failed:
        return "%s does not match its CRC" % failed
    print("%s: %d entries, every file unpacks with py7zr %s" % (os.path.basename(path), n, py7zr.__version__))
    return ""


def main(argv=None) -> int:
    paths = sys.argv[1:] if argv is None else argv
    if not paths:
        print(__doc__)
        return 2
    bad = 0
    for p in paths:
        why = check(p)
        if why:
            bad += 1
            print("%s: the app cannot update from this package: %s. Make it with 7-Zip's -mf=off (no BCJ2 / ARM64 "
                  "filter) - see build.yml." % (p, why), file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
