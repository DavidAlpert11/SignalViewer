"""FI 13: one Hebrew vocabulary (docs/dev/GLOSSARY.he.md) - the words it replaces are not in the UI's, the reports',
the examples' or the docs' Hebrew texts."""
import glob
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
HEB = "֐-׿"
# a data signal is "סיגנל": "אות" (with a one-letter prefix) only where the glossary keeps it
SIGNAL = re.compile(rf"(?<![{HEB}])[הלבמשו]?אות(?:ות)?(?![{HEB}])|(?<![{HEB}])(?:וה|שה|מה|כשה)אות(?:ות)?(?![{HEB}])")
KEEP = ("עוצמת אות", "עוצמת האות", "אות או שתיים", "מאות ", "באות **", "באות גדולה")
NOT = ["ספסל ניסוי", "בייט", "הגבהה מול", "דו\"ח", "בהעלאה",          # (בהעלאה: pitch is עלרוד)
       # what a Hebrew-speaking engineer read three times (2026-12-25)
       "מקצה לקצה פתוח", "לפי הדרך", "לא ניתן גבול", "שנאמר לו", "תגובת יתר", "קווים חיים", "לא נסקר", "{n} צעדים, חריגת", "צעד אחד, חריגת", "overshoot עד", "לא מתאימים לקרקע"]


def _texts():
    pats = ["frontend/src/i18n/he/*.ts", "frontend/src/sweeps/i18n.ts", "backend/app/*.py",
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


def test_a_tab_is_lashonit():
    """FX2 (owner, 2026-12-17): a tab of plots is "לשונית" (feminine: הלשונית הזו, לשונית חדשה, לשוניות) - never "טאב";
    the Tab character is "תו Tab". Every Hebrew text the app shows or writes: the UI, the backend's words (reports,
    the HTML page's hints), the examples, the docs and the README."""
    pats = ["frontend/src/i18n/**/*.ts", "frontend/src/sweeps/i18n.ts", "backend/app/**/*.py", "backend/svcore/**/*.py",
            "backend/signalviewer/**/*", "examples/**/*he*", "docs/**/*.md", "README.md"]
    bad = []
    for p in pats:
        for f in glob.glob(os.path.join(ROOT, p), recursive=True):
            if not os.path.isfile(f) or f.endswith("GLOSSARY.he.md"):
                continue
            try:
                s = open(f, encoding="utf-8").read()
            except UnicodeDecodeError:
                continue
            bad += [f"{os.path.relpath(f, ROOT)}:{i}" for i, line in enumerate(s.splitlines(), 1) if "טאב" in line]
    assert not bad, "a tab is \"לשונית\" (docs/dev/GLOSSARY.he.md):\n" + "\n".join(bad[:40])
