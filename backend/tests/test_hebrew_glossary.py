"""FI 13: one Hebrew vocabulary (docs/dev/GLOSSARY.he.md) - the words it replaces are not in the UI's, the reports',
the examples' or the docs' Hebrew texts."""
import glob
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
HEB = "֐-׿"
# a data signal is "סיגנל": "אות" (with a one-letter prefix) only where the glossary keeps it
SIGNAL = re.compile(rf"(?<![{HEB}])[הלבמשו]?אות(?:ות)?(?![{HEB}])|(?<![{HEB}])(?:וה|שה|מה|כשה)אות(?:ות)?(?![{HEB}])")
KEEP = ("עוצמת אות", "עוצמת האות", "אות או שתיים", "מאות ", "באות **")
NOT = ["ספסל ניסוי", "בייט", "הגבהה מול", "דו\"ח"]


def _texts():
    pats = ["frontend/src/i18n/he/*.ts", "frontend/src/sweeps/i18n.ts", "backend/app/report_words.py", "backend/app/reportparts*.py",
            "backend/svcore/example_data/*.py", "examples/**/*.he.json", "examples/**/*.he.md", "examples/**/*checks.json", "docs/*.he.md",
            "docs/**/*.he.md"]
    for p in pats:
        for f in glob.glob(os.path.join(ROOT, p), recursive=True):
            if not f.endswith("GLOSSARY.he.md"):               # (it lists them)
                yield os.path.relpath(f, ROOT), open(f, encoding="utf-8").read()


def test_the_glossarys_words_only():
    bad = []
    for f, s in _texts():
        for i, line in enumerate(s.splitlines(), 1):
            if not any(k in line for k in KEEP):
                bad += [f"{f}:{i}: {m.group(0)}" for m in SIGNAL.finditer(line)]
            bad += [f"{f}:{i}: {w}" for w in NOT if w in line]
    assert not bad, "words the Hebrew glossary replaces (docs/dev/GLOSSARY.he.md):\n" + "\n".join(bad[:40])
