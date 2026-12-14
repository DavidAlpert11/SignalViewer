"""FD (owner, 2026-12-14: people see what the app does before they install it): the live reports on the docs site -
the automatic report of the example flight log judged against the drone profile, in English and Hebrew, as the
command line makes it (one self-contained HTML page each, its results.json beside it) - kept in examples/ardupilot/
like the other examples' reports; the site serves them under live/ (tools/mkdocs_hooks.py LIVE_REPORTS).

    python tools/make_live_reports.py           # before a release, with the pictures (the reports change with the app)
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "examples", "ardupilot")


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    for lang, name in (("en", "auto_report.html"), ("he", "auto_report.he.html")):
        # run from the examples folder: the report names the file as a user's would, never this machine's path
        cmd = [sys.executable, os.path.join(ROOT, "cli.py"), "report", "--auto", "copter_flight.bin", "--profile", "drone",
               "--lang", lang, "--out", os.path.join(OUT, name)]
        subprocess.run(cmd, cwd=os.path.join(ROOT, "examples"), check=True)
        print(os.path.join(OUT, name))
    os.remove(os.path.join(OUT, "auto_report.he.results.json"))      # the same results in every language: one file
    return 0


if __name__ == "__main__":
    sys.exit(main())
