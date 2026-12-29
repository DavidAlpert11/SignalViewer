"""Write backend/app/report_words.py from the page's strings (frontend/src/i18n): what the server says in the page's
own words - the automatic check's findings ([[health]]: `h_<code>_<level>`, flightlog.ts) and the automatic report's
title and headings (app/autoreport.py, the command line's `report --auto`: live.ts), the thresholds' names (app.ts).

    python tools/report_words.py            # write the file
    python tools/report_words.py --check    # exit 1 when it is not what the page's strings give (a test runs this)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEALTH = re.compile(r'\b(h_[A-Za-z]+_(?:ok|warning|error)(?:_one)?|healthAllOk|healthNone|findingsOne|findingsN):\s*"((?:[^"\\]|\\.)*)"')
LABEL = re.compile(r'\b(setAuto_[A-Za-z0-9]+):\s*"((?:[^"\\]|\\.)*)"')
# the automatic report's words (frontend/src/reportReady.ts readyText "auto" and "runs")
REPORT = ("rpTitleAuto", "rpTitleRuns", "rpIntro", "rdSummaryHint", "rpHReq", "rpHRecording", "rpHResults", "rpHFidelity", "rpHAgainst", "rpQAuto", "rpQRuns", "rpQCompare", "rpHCampaign", "rpHComparison", "rpHCapability", "rpHObservations", "rpHCoverage", "rpHQuality", "rpHMethod", "rpHAppendix", "rpHHealth", "rpHScenario", "rpHMoments",
          "rpHMessages", "rpHTracking", "rpHNav", "rpHChainTable", "rpHReference", "rpChainGlance", "rpFilesMany", "rpHCompare", "rpHParted", "rpHRuns", "rpHRunsWhy", "rpHConclusion",
          "rpTitleSweeps", "rpTitleCombined", "rpHTuning",
          # TM0: every ready report is built by the server (app/autoreport.py ready_text)
          "rpReadyAuto", "rpReadyAutoHint", "rpReadyChain", "rpReadyChainHint", "rpReadyDebrief", "rpReadyDebriefHint", "rpTitleDebrief", "rpQDebrief", "rpHGaps", "rpReadyCompare", "rpReadyCompareHint",
          "rpReadyRuns", "rpReadyRunsHint", "rpReadyLab", "rpReadyLabHint", "rpReadySweeps", "rpReadySweepsHint",
          "rpReadyCombined", "rpReadyCombinedHint", "rpTitleCompare", "rpHNotes", "rpHReproduce", "rpReproduce",
          "rpTitleLab", "rpLabQ", "rpLabQText", "rpHLabAnswer", "rpLabAnswerText", "rpTitleChain", "rpIntroChain",
          "rpFlightOne", "rpFlightJoined", "rpFlightSpan", "rpFlightSecs", "rpFlightMins", "rpHTrajectory", "rpTitleFlights", "rpHScenarios", "rpHTracksTogether", "rpHSignalsDiffer", "rpHTrack", "rpHStates", "rpChainChecked",
          "rpChainMethod", "rpChainFidelity", "rpChainIdentify", "rpHMarked", "rpMarkedHint", "rpIntroSweeps",
          "rpIntroCombined", "rpHSweeps")
CONCLUDE = re.compile(r'\b(cc_[a-z0-9_]+):\s*"((?:[^"\\]|\\.)*)"')       # what a Sweeps table says (svcore/sweep/conclude.py)
# ... and how the page for the boss opens, the report's [[sweep]] the same (sweepsResults.ts)
RESULT = ("bpChose", "bpNotYet", "bpNotYetWhy", "bpNotYetNone", "bpMineBest", "bpNextGoal", "bpIf", "bpIfBy", "bpThen", "bpHow", "rvNothingBeside", "rvBlank", "bpCaption", "bpCaptionPlain", "rvMeets", "rvMeets1", "rvBreaks", "rvBreaks1")
# the page for the boss, whole (svcore/sweep/boss_page.py): wherever in the page's strings each one is
BOSS = ("bpAllowed", "bpNoSteps", "bpNothingChanges", "bpTrust", "bpKnown", "bpMind", "bpTables", "bpChange", "bpNext", "bpNextChoose", "bpNextRecorded", "bpNextRecord", "bpNextCloser",
        "bpBack", "bpBackSome", "bpWorstOf", "bpOver", "bpWith", "rvEach", "rvLimitLine", "rvLost", "rvAxisJudged", "rvAtMost", "rvAtLeast", "rvAllTried", "rvTried", "rvTriedN",
        "rvTriedMore", "rvTitleAssume", "rvAssumedAt", "rvWho_chosen", "rvWho_best", "rvWho_second", "rvWho_third", "rvWho_solid", "rvWhoSoFar", "swLeftOut", "swLeftOutAt", "bpLeftOutAt", "tpBossMine", "rvByTable", "rvByTableTogether", "rvByTableAll", "rvByTableOf", "rvByTableBest", "rhWordOver",
        "rhWordOver1", "tpDtRound", "tpBossRan", "swScoreOne", "tpDtTable", "tpDtHold", "tpBossIn", "tpBossAssumed", "tpBossLimits", "tpBossTen", "tpBossTen1", "tpBossAskHold", "tpBossAskBest", "tpBossAsk", "tpBossAskMax",
        "tpOn", "tpOnRound", "tpOnRounds", "tpOnMany", "tpAnd", "tpBack", "tpWritten", "tpReadAll", "tpRead", "tpOut", "tpOuts", "tpTablesOut", "tpInCalc", "tpFixed",
        *(f"tp{w}{n}" for w in ("Failed", "NotRun", "Unmatched", "Waiting") for n in ("", "1")), *(f"tpCut_{c}" for c in ("older", "double", "again", "excluded", "where", "values", "only", "other")))
STAGE = re.compile(r'\b(gncStage_[a-z0-9]+):\s*"((?:[^"\\]|\\.)*)"')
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
    # the chain's stages (files.ts) - the chain report's headings
    for m in STAGE.finditer(_read(*sub, "files.ts")):
        out[m.group(1)] = json.loads('"' + m.group(2) + '"')
    out.update({m.group(1): json.loads('"' + m.group(2) + '"') for m in CONCLUDE.finditer(_read(*sub, "sweepsConclude.ts"))})
    results = _read(*sub, "sweepsResults.ts")
    for k in RESULT:
        m = re.search(r'\b%s:\s*"((?:[^"\\]|\\.)*)"' % k, results)
        if not m:
            raise SystemExit("%s is not in i18n/%ssweepsResults.ts" % (k, "" if lang == "en" else lang + "/"))
        out[k] = json.loads('"' + m.group(1) + '"')
    texts = [_read(*sub, f) for f in sorted(os.listdir(os.path.join(ROOT, "frontend", "src", "i18n", *sub))) if f.endswith(".ts")]
    own = os.path.join(ROOT, "frontend", "src", "sweeps", "i18n.ts")           # (the Sweeps area's own English; its Hebrew is with the rest)
    if not sub:
        with open(own, encoding="utf-8") as fh:
            texts.append(fh.read())
    for k in BOSS:
        m = next((m for x in texts if (m := re.search(r'(?<![\w])%s:\s*"((?:[^"\\]|\\.)*)"' % k, x))), None)
        if not m:
            raise SystemExit("%s is in no file of i18n/%s" % (k, "/".join(sub)))
        out[k] = json.loads('"' + m.group(1) + '"')
    # each threshold's name, as Settings ▸ Events found by themselves says it (a report says which thresholds judged)
    for m in LABEL.finditer(_read(*sub, "app.ts")):
        if not m.group(1).endswith("Hint"):
            out[m.group(1)] = json.loads('"' + m.group(2) + '"')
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
