"""Write backend/app/report_words.py from the page's strings (frontend/src/i18n): what the server says in the page's
own words - the automatic check's findings ([[health]]: `h_<code>_<level>`, flightlog.ts) and the automatic report's
title and headings (app/autoreport.py, the command line's `report --auto`: live.ts).

    python tools/report_words.py            # write the file
    python tools/report_words.py --check    # exit 1 when it is not what the page's strings give (a test runs this)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEALTH = re.compile(r'\b(h_[A-Za-z]+_(?:ok|warning|error)|healthAllOk|healthSummary|healthNone):\s*"((?:[^"\\]|\\.)*)"')
# the automatic report's words (frontend/src/reportReady.ts readyText "auto" and "runs")
REPORT = ("rpTitleAuto", "rpTitleRuns", "rpIntro", "rdSummaryHint", "rpHReq", "rpHRecording", "rpHHealth", "rpHScenario", "rpHMoments",
          "rpHMessages", "rpHTracking", "rpHNav", "rpHChainTable", "rpChainGlance", "rpHCompare", "rpHRuns", "rpHRunsWhy", "rpHConclusion")
HEAD = '''"""The page's strings the server also says (1.50) - the automatic check's findings for [[health]] (`h_<code>_<level>`,
frontend/src/i18n/flightlog.ts) and the automatic report's title and headings (live.ts) for the command line's
`report --auto`. WRITTEN BY `python tools/report_words.py` - change a sentence in the page's file and run it; a test
(tests/test_report_words.py) fails when the two differ."""
from typing import Dict

WORDS: Dict[str, Dict[str, str]] = %s
'''


def _read(*parts: str) -> str:
    with open(os.path.join(ROOT, "frontend", "src", "i18n", *parts), encoding="utf-8") as fh:
        return fh.read()


def words(lang: str) -> dict:
    sub = () if lang == "en" else (lang,)
    out = {m.group(1): json.loads('"' + m.group(2) + '"') for m in HEALTH.finditer(_read(*sub, "flightlog.ts"))}
    live = _read(*sub, "live.ts")
    for k in REPORT:
        m = re.search(r'\b%s:\s*"((?:[^"\\]|\\.)*)"' % k, live)
        if not m:
            raise SystemExit("%s is not in i18n/%slive.ts" % (k, "" if lang == "en" else lang + "/"))
        out[k] = json.loads('"' + m.group(1) + '"')
    return out


def text() -> str:
    return HEAD % json.dumps({"en": words("en"), "he": words("he")}, ensure_ascii=False, indent=4)


if __name__ == "__main__":
    out = os.path.join(ROOT, "backend", "app", "report_words.py")
    if "--check" in sys.argv:
        with open(out, encoding="utf-8") as fh:
            sys.exit(0 if fh.read() == text() else 1)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text())
    print(out)
