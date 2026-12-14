"""B9: MkDocs hooks for the documentation site (mkdocs.yml -> hooks).

The Hebrew user guide (docs/GUIDE.he.md) is written right to left. The same file is shown inside the
app (Help -> User guide, F1) by the app's own renderer, so it stays plain Markdown; the site gets its
direction here instead: the page's content is wrapped in dir="rtl" lang="he" (code, paths and
shortcuts inside it stay left to right - stylesheets/extra.css)."""

import os

# Owner, 2026-12-09: the reports the app made of its examples are exhibits of the site (Gallery > Reports to open) -
# the files stay where the examples keep them (examples/, one copy in git); the site serves them under live/.
LIVE_REPORTS = {
    "ballistics-lecture.html": "ballistics/lecture_report.html",
    "ballistics-lecture.he.html": "ballistics/lecture_report.he.html",
    "ballistics-lecture-slides.html": "ballistics/lecture_slides.html",          # RP 8: the same report as a lecture deck
    "ballistics-lecture-slides.he.html": "ballistics/lecture_slides.he.html",
    "sweeps-working-assumptions.html": "sweeps/mission_assumptions_report.html",
    "sweeps-one-tuning-every-payload.html": "sweeps/payload_transfer_report.html",
    "sweeps-one-tuning-every-payload.he.html": "sweeps/payload_transfer_report_he.html",
    "sweeps-drone-tuning-auto.html": "sweeps/drone_tuning_auto_report.html",          # AR 4: the table read with no question
    "sweeps-drone-tuning-auto.he.html": "sweeps/drone_tuning_auto_report.he.html",
    # FD: the flight log's automatic report against the drone profile, and its results file (tools/make_live_reports.py)
    "flight_report.html": "ardupilot/auto_report.html",
    "flight_report.he.html": "ardupilot/auto_report.he.html",
    "flight_report.results.json": "ardupilot/auto_report.results.json",
}

# every Hebrew page reads right to left (its tables and lists too) - before, only the guide and the lecture did


def on_page_content(html, page, config, files):
    if page.file.src_uri.endswith(".he.md"):
        return f'<div class="sv-rtl" dir="rtl" lang="he">{html}</div>'
    return html


def on_files(files, config):
    from mkdocs.structure.files import File
    examples = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples"))
    for name, src in LIVE_REPORTS.items():
        if os.path.exists(os.path.join(examples, src)):
            files.append(File.generated(config, f"live/{name}", abs_src_path=os.path.join(examples, src)))
    return files
