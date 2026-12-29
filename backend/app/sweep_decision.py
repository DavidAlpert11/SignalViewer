"""TR14 (owner, 2026-12-07): the decision page - a Sweeps study across working assumptions as one page that goes from
the question to a choice a manager can make (the recommendation, the decision needed and its price, *Tune for…*, all
options at a glance) and that an engineer can check (the limits, each case alone, side by side, the plan, greedy /
balanced / safest, loosen the limits, every set, the decision record). *Present* shows it as 9 slides.

One computation, four doors: `svcore/sweep/decision.py` (the rules on transfer()'s grid) -> the page here (Sweeps ▸
Across ▸ *Decision page…*, `/api/sweep/across` `format: "decision"`, the CLI `sweep-across --format decision`), and
the report document's part `[[sweep across decision]]` (`part`: the recommendation, the decision needed and the
options as words and a table, so PDF and Word carry it too).

The page is a template (`report_assets/decision.html`): one JSON slot (the grid, the words, the study's order and
names) and two scripts - `decision_core.js` (the rules, the same as decision.py: a test compares them) and
`decision_view.js` (the drawing). Generic: every word is in WORDS (en, he) and the study's own `texts` go over them;
nothing names a domain. Offline, no library, light and dark.
"""
import json
import math
import os
import re
from typing import Any, Dict, List, Optional

from svcore.sweep.conclude import exact, known
from svcore.sweep.decision import Decision, DecisionError, check, decide, key
from svcore.sweep.boss_page import ltr
from svcore.sweep.boss_picture import number
from svcore.sweep.transfer import GRID_CELLS, _levels

HERE = os.path.join(os.path.dirname(__file__), "report_assets")
SLOT = "__SV_DECISION_SPEC__"

WORDS: Dict[str, Dict[str, str]] = {
    "en": {
        "title": "Choosing {params} when {assume} is uncertain",
        "footer": "Signal Viewer · decision page. Every number comes from the study's runs; a change on this page is a "
                  "what-if on the same runs and is not saved back.",
        "headerLine": "Goal: {goal} ({stat} over the scenarios) · {sets} combinations · {cases} cases · {runs} runs",
        # R48-B1: a plain sweep (no column studied value by value) - the study as asked, one case
        "titleWhole": "Choosing {params}",
        "headerLineWhole": "Goal: {goal} ({stat} over the scenarios) · {sets} combinations · {runs} runs",
        "questionWhole": "Choose {params} ({n} combinations) to {goal} ({stat} over the scenarios), so that {conds} in every "
                         "scenario ({scen}).",
        "allRuns": "every scenario", "wholeBest": "The best combination", "wholeBestSub": "meets every limit in every scenario - the best {g}",
        "wholeHold": "{n} of {of} combinations meet every limit.", "wholeUnknown": "{n} not known: a run gave no result.", "wholeMargins": "Margin to each limit",
        "wholeMargin": "worst {x} · {p} margin", "wholePast": "worst {x} · past by {p}",
        "wholeRunners": "Runners-up: what each gives up", "wholeNoRunners": "No other combination meets every limit.",
        "givesUp": "Gives up", "tightestCol": "Tightest limit",
        "wholeNone": "No combination meets every limit in every scenario - see What it would take.",
        "wholeGet": "{s}: what it gets in every scenario", "wholeHolds": "meets every limit", "wholeBreaks": "breaks a limit",
        "checkOk": "Same answer as Signal Viewer for every case.",
        "checkBad": "This page's answer differs from Signal Viewer's in: {c}.",
        "whatIf": "Settings changed from the study as sent: the numbers below are this page's what-if.",
        "navTrade": "Trade-off",
        # TR23: three offers - the greedy one, the compromise (★), the safe one
        "prop_greedy": "Best result", "prop_greedySub": "the best if {c} - with a risk elsewhere",
        "prop_compromise": "Compromise", "prop_compromiseSub": "the best trade between the plan and the rest",
        "prop_safe": "Safest", "prop_safeSub": "meets the limits in {every} - at a price in performance",
        "propCompromise": "Compromise", "propCompromiseSub": "the best trade",
        "propNoSafe": "no combination meets the limits in every case - loosen the limits (What it would take) or accept a risk.",
        # ... and when some were not run in every case, that no combination does is not known
        "propSafeApart": "not known: no combination was run in every case.",
        "propSafeOpen": "not known: of the combinations run in every case ({n}) none meets the limits there; not run in all of them: {k} more.",
        "needsSayRun": "None of the combinations run in every case meets every limit there. Each limit, how far it must move for one of them to fit them all:",
        "tradeNoFrontRun": "None of the combinations run in every case meets every limit there: each point shows what it gives up and, in red, in how many cases "
                           "it breaks a limit - the way out is in Decision needed.",
        "propIfPlan": "if {c}", "propBest": "the best there", "propGivesUp": "gives up {p} there",
        "propLosesUpTo": "loses up to {p} in the others", "propHoldsAll": "meets the limits in {every}",
        "propBreaksPlan": "breaks a limit if {c}",
        "caseByCase": "Case by case", "propSetting": "Combination", "propElsewhere": "In the other cases",
        "dGreedy": "Or take the best result if {c}, {s}, and accept: {x}.",
        "needsTitle": "What it would take", "needsSay": "No combination meets every limit in every case. Each limit, how far "
                      "it must move for one combination to fit them all:",
        "needsThen": "Then {s} fits {c}.", "needsSlideSay": "The limits loosened just enough: one combination for every case.",
        "everyLimit": "The other limits ({n})",
        "pProps": "Three offers", "pPropsSay": "The best result, the compromise and the safest - and what each costs.",
        "tradeTitle": "Choose between the best: the plan against the rest",
        "tradeHint": "Each point is a candidate combination - the best 3 of every case, the safest and the one good in the most cases: further right, more is "
                     "given up in the planned case; higher, more is lost in the others (where it meets the limits); dashed red - it "
                     "breaks a limit (✗n: in n other cases). The green line joins the combinations nothing beats in both; ★ the "
                     "best trade; the size - the loss weighted by likelihood. Click a point to see it in Tune for…",
        "tradeX": "Given up in {c} (the plan)", "tradeY": "Largest loss in the other cases",
        "tradeExp": "weighted by likelihood", "tradeFailsPlan": "✗ breaks in the plan", "tradeFailsElse": "✗ breaks elsewhere", "tradeGreedy": "best for {c}",
        "tradeKnee": "The #{n} combination for {c} ({s}) gives up {x} there and loses at most {y} in the other cases, meeting "
                     "every limit, while the best for it {g}.",
        "tradeGreedyBreaks": "breaks a limit in {n} other case(s)", "tradeGreedyLoses": "loses up to {y}",
        "tradeIsBest": "The best combination for {c} is also the best trade: nothing gives up less there for less loss elsewhere.",
        "tradeNoFront": "No combination meets every limit in every case in scope: each point shows what it gives up and, in red, "
                        "in how many cases it breaks a limit - the way out is in Decision needed.",
        "tradeNoPlan": "No trade-off to show: one case, or no combination for the planned one.",
        "pTrade": "The trade-off", "pTradeSay": "The plan against the rest: what each combination gives up, what it saves.",
        "navRec": "The answer", "navTune": "Tune for…", "navAll": "All options", "navEng": "For engineers",
        "showing": "Showing", "breaksIn": "breaks a limit in {n} of {of}", "holdsAll": "meets the limits in all {n}",
        "noneSolvable": "No case can be solved under these limits.",
        "present": "Present", "reset": "Reset", "undo": "↶", "redo": "↷", "undoName": "Undo", "redoName": "Redo",
        "undoTip": "Undo the last change of the settings (Ctrl+Z)", "redoTip": "Redo (Ctrl+Y)", "nothing": "Nothing to undo yet", "endPresent": "End (Esc)",
        "question": "Choose {params} ({n} combinations) to {goal} ({stat} over the scenarios), so that {conds} in every "
                    "scenario ({scen}), not knowing {assume}: {order} (most likely first).",
        "noLimits": "no limits", "noScenarios": "no scenario columns", "changed": "changed from the study",
        "tryQuestion": "What if…?", "editQuestion": "Edit the question", "done": "Done",
        "youChoose": "You choose: the parameters", "mustHold": "Must hold in every scenario",
        "youDontKnow": "You don't know: the working assumptions", "theGoal": "The goal",
        "candidates": "{n} of {of} combinations are candidates (click a value to leave it out).",
        "scenHint": "A crossed-out value is left out: a combination no longer has to hold in it.",
        "scenNoRuns": "Too many runs to carry one by one: scenario values cannot be left out on this page.",
        "casesHint": "Each case is one value (or combination) you could tune for; reality may be any of them. "
                     "Click a case to leave it out; ↑ ↓ set the order from the most likely.",
        "moreLikely": "more likely", "lessLikely": "less likely",
        "direction": "direction", "goalColumn": "goal column", "statistic": "statistic",
        "minimise": "minimise", "maximise": "maximise", "min": "min", "max": "max",
        "overScenarios": "over each case's scenarios",
        "stat_worst": "worst case", "stat_p90": "P90", "stat_mean": "mean",
        "recommendation": "Recommendation", "noSettingAny": "No combination meets the limits in any case",
        "caseNeeds": "{c} would need {x}", "wouldNeed": "it would need {x}",
        "needsAlone": "{c} ({p})", "needsSeveral": "several limits loosened",
        "ifCase": "If {c}", "mostLikely": "most likely", "leastLikely": "least likely",
        "noSettingHere": "no combination meets the limits here", "notRun": "not run here",
        "notEveryScenario": "not known: no result in every scenario", "openIn": "not known in {n} other case(s)", "metBest": "limits met · the best possible",
        "metLoss": "limits met · {p} vs the best", "brokenBy": "{c} limit broken by {p}",
        "brokenFixed": "{c} not met", "emptyRun": "✗ a run has no value",
        "recSafe": "Use the combination that works for {every}", "everySolvable": "every solvable case",
        "everyCase": "every case", "tuneFor": "Tune for {c}", "worksSolvable": "Works for every solvable case",
        "worksEvery": "Works for every case", "balancedSub": "good in the most cases",
        "safest": "safest", "safestName": "Safest",
        "decisionNeeded": "Decision needed", "decisionMade": "Decided", "theBest": "the best", "eachBest": "The best at each {h}", "eachMeet": "meet the limits",
        "dUse": "Use {s}: it meets the limits in {every}; it costs {p} if {c}.",
        "dAccept": "Go with {o}, and accept: {x}.", "dAcceptClean": "Go with {o}.",
        "dBreakIn": "{x} if {c}",
        "brokenInN": "{c} limit broken in {n} cases (up to {p}, if {w})",
        "incompleteInN": "not every scenario ran in {n} cases", "casesN": "every case in scope ({n})",
        "metInN": "Limits met in {n} of {of} cases ({b} of them the best possible).",
        "noSettingIn": "No combination meets the limits if {c}.",
        "dSafest": "Or use {s}, which meets the limits in {every}: it costs {p} if {c}.",
        "dLoosen": "Or loosen the limits: {x}; then one combination ({s}) fits {c}.",
        "dLoosenLink": "Or loosen the limits just enough for one combination ({s}) to fit {c}: {w}.",
        "dUnsolvable": "And accept that no combination meets the limits if {c} (it would need {x}).",
        "loosenTo": "{c} → {b} ({p})", "showIt": "Show it", "apply": "Apply",
        "whatYouGet": "{o} ({s}): what you get in each case", "selected": "Selected",
        "limitsTitle": "The limits in each case: which one is critical",
        "critBroken": "{c} is the critical limit: it is broken if {w} (up to {p} past {l}).",
        "critBrokenN": "{c} is the critical limit: it is broken in {n} cases (up to {p} past {l}, if {w}).",
        "critOk": "Every limit is met in every case that can be solved. The closest is {c}, with {p} margin left.",
        "critTight": "Every limit is met in every case that can be solved, but {c} has almost no margin ({p}): little "
                     "room if conditions get worse.",
        "notCounted": "Not counted: {c}, where no combination meets the limits.", "noLimitsSet": "No limits are set.",
        "critical": "critical", "tightest": "tightest margin {p}",
        "fixedTitle": "Conditions from the study this page cannot change", "fixed": "fixed (from the study)",
        "limit": "limit", "limitIs": "limit: {v}", "over": "✗ {p} over", "atLimit": "✓ at the limit",
        "margin": "✓ {p} margin", "lowerBetter": "lower is better", "higherBetter": "higher is better",
        "bestHere": "the best possible here: {v}", "runs": "runs",
        "numbersOnly": "Too many runs to draw for a combination picked by hand: its least and largest value.",
        "violinNote": "Each violin: the values over that case's scenarios - every run is a dot (hover it for its "
                      "scenario); the black line is the worst case. Goal chart: the green dashes are the best any "
                      "combination can do in that case. Limit charts: the dashed red line is the limit, the shaded side is "
                      "past it; red means the limit is broken there.",
        "option": "option", "worksIn": "works in", "recommended": "recommended", "chosenOne": "chosen", "best": "best", "fails": "fails",
        "nOf": "{n} of {of}", "allNote": "Click a row to see it in the charts above.",
        "engTitle": "For engineers: how this was worked out",
        "limitsYours": "Your limits", "on": "on", "condition": "condition", "asSent": "as sent",
        "s1Title": "Each case alone: the best combinations, or what stops it", "topN": "Combinations shown per case:",
        "solvableN": "{n} of {of} cases have a combination that meets the limits in every scenario.",
        "unsolvableList": "No combination meets the limits if {c}.",
        "setsHold": "{n} of {of} combinations meet the limits", "noSetHolds": "no combination meets the limits", "same": "same",
        "closest": "closest: {c} {p}", "moreHold": "+{n} more meet the limits",
        "aloneRow": "{c} → needs {b} ({p})", "aloneNone": "{c}: loosening it alone is not enough",
        "aloneTry": "Loosen {c} to {v} and {s} meets the limits here.", "try": "Try",
        "s2Title": "Side by side: which cases can be solved, and how well",
        "t2Uns": "{n} of {of} cases cannot be solved under these limits.", "t2All": "Every case can be solved.",
        "t2Range": "The best {g} goes from {a} ({ca}) to {b} ({cb}), {p}.",
        "t2Hard": "gives the worst {g} for {n} of {of} combinations: it is harder whatever you choose.",
        "harder": "harder whatever you choose",
        "s3Title": "Which case do you plan for?", "planLikely": "The most likely ({c})",
        "planUnknown": "I really don't know",
        "planKnownText": "You plan for {c}. The best result is tuned for it alone; the compromise "
                         "gives up a little there to lose less in the other cases; the safest meets the limits in every case.",
        "planUnknownText": "You don't know which case will be reality. The best result then bets on {c}, where the best {g} is "
                           "possible; the compromise counts every case; the safest meets the limits in all of them.",
        "unsolvableAre": "Cases no combination can solve:", "scopeSolvable": "leave them out ({n})",
        "scopeAll": "count them as failures",
        "s4Title": "Best result, compromise or safest", "tolerance": "Good = within",
        "greedyHow": "the best combination if {c} is reality; no protection if it is not.",
        "kneeHow": "meets the limits in {every}, and gives up the least there and elsewhere together.",
        "balancedHow": "meets the limits in the planned case, then good in the most cases; ties: the smaller largest loss.",
        "safestHow": "meets the limits in {every}; among those, the smallest largest loss.",
        "noneHere": "none under these limits", "sameAs": "the same combination as {x}",
        "underPlan": "if {c}", "goodUnder": "good (within {t}%) in", "ifWrong": "if the plan is wrong",
        "lossUpTo": "meets the limits; loses up to {p}",
        "expectTitle": "What to expect from each choice, in each reality", "ifReality": "if reality is",
        "planned": "planned", "theBet": "the bet", "limitsHold": "meets the limits",
        "hardTitle": "{c} is poor whatever you choose (the worst goal for {n} of {of} combinations)", "tunedFor": "tuned for",
        "hardBreaksBy": "the {c} limit (by {p})", "hardBreaksOne": "the {c} limit",
        "hardBreaks": "But the combination tuned for {w} breaks {x} if {h}: that is not a small penalty. Tuning for {w} only "
                      "makes sense if you accept that {h} will not happen, or loosen that limit.",
        "hardCheap": "Tuning for {w} costs only {p} if {h}, which is poor anyway.",
        "hardOther": "Tuning for {h} costs {p} if {w}.",
        "hardCost": "Tuning for {w} costs {p} if {h}.",
        "relaxTitle": "Loosen the limits just enough for one combination to meet them in every case in scope",
        "set": "combination", "limitsNeeded": "limits it needs", "largest": "largest change", "worstGoal": "worst {g}",
        "noChange": "meets the limits as it is", "noRelax": "No combination ran every scenario in every case in scope.",
        "everySet": "Every combination", "holdsCases": "meets the limits (cases by likelihood)", "inPlan": "in the planned case",
        "largestLoss": "largest loss", "recordTitle": "Decision record", "copy": "Copy", "copied": "Copied.",
        "p1": "The question", "p1Say": "What we choose, what it must meet, and what we do not know.",
        "p4": "Tuned as recommended", "p4Say": "Every run of every case: the black line is the worst case.",
        "p5": "The limits", "p5Say": "Which limit is critical, and by how much.",
        "p6": "If we tune for another case", "p6Say": "One click: the cost of being wrong.",
        "p7": "All options at a glance", "p7Say": "Each option in each case: met, and at what cost, or which limit breaks.",
        "p8": "What it takes", "p8Say": "The choice, then the limits loosened just enough: one combination for every case in "
                                       "scope. The decision is yours.",
        "p9": "The decision record", "p9Say": "What was chosen, under which limits and assumptions.",
    },
    "he": {
        "title": "בחירת {params} כש-{assume} אינו ידוע",
        "footer": "Signal Viewer · דף החלטה. כל מספר מחושב מהריצות של המחקר; שינוי בדף הוא \"מה אם\" על אותן ריצות "
                  "ואינו נשמר בחזרה.",
        "headerLine": "המטרה: {goal} ({stat} על פני התרחישים) · {sets} צירופים · {cases} מקרים · {runs} ריצות",
        "titleWhole": "בחירת {params}",
        "headerLineWhole": "המטרה: {goal} ({stat} על פני התרחישים) · {sets} צירופים · {runs} ריצות",
        "questionWhole": "לבחור {params} ({n} צירופים) כדי {goal} ({stat} על פני התרחישים), כך ש-{conds} בכל תרחיש ({scen}).",
        "allRuns": "כל התרחישים", "wholeBest": "הצירוף הטוב ביותר", "wholeBestSub": "בתוך כל הגבולות בכל תרחיש - ה-{g} הטוב ביותר",
        "wholeHold": "{n} מתוך {of} צירופים בתוך כל הגבולות.", "wholeUnknown": "{n} לא ידועים: לריצה אין תוצאה.", "wholeMargins": "המרווח מכל מגבלה",
        "wholeMargin": "הגרוע {x} · מרווח {p}", "wholePast": "הגרוע {x} · חורג ב-{p}",
        "wholeRunners": "הבאים אחריו: מה כל אחד מוותר", "wholeNoRunners": "אין צירוף אחר שבתוך כל הגבולות.",
        "givesUp": "מוותר", "tightestCol": "המגבלה הצמודה ביותר",
        "wholeNone": "אין צירוף שבתוך כל הגבולות בכל תרחיש - ראו מה זה דורש.",
        "wholeGet": "{s}: מה הוא מקבל בכל תרחיש", "wholeHolds": "בתוך כל הגבולות", "wholeBreaks": "חורג ממגבלה",
        "checkOk": "אותה תשובה כמו Signal Viewer בכל מקרה.",
        "checkBad": "התשובה בדף שונה מזו של Signal Viewer ב: {c}.",
        "whatIf": "ההגדרות שונו מהמחקר כפי שנשלח: המספרים כאן הם \"מה אם\" של הדף.",
        "navTrade": "פשרה",
        "prop_greedy": "התוצאה הטובה ביותר", "prop_greedySub": "הטובה ביותר אם {c} - עם סיכון באחרים",
        "prop_compromise": "פשרה", "prop_compromiseSub": "האיזון הטוב ביותר בין התכנון לכל השאר",
        "prop_safe": "הבטוחה ביותר", "prop_safeSub": "בתוך הגבולות ב{every} - במחיר של ביצועים",
        "propCompromise": "פשרה", "propCompromiseSub": "הפשרה הטובה ביותר",
        "propNoSafe": "אין צירוף שבתוך הגבולות בכל מקרה - להרחיב את המגבלות (מה זה דורש) או לקבל סיכון.",
        "propSafeApart": "לא ידוע: אף צירוף לא הורץ בכל המקרים.",
        "propSafeOpen": "לא ידוע: מבין הצירופים שהורצו בכל המקרים ({n}) אף אחד לא בתוך הגבולות שם; לא הורצו בכולם: עוד {k}.",
        "needsSayRun": "אף צירוף שהורץ בכל המקרים לא בתוך כל הגבולות שם. כל מגבלה - כמה היא צריכה לזוז כדי שאחד מהם יתאים לכולם:",
        "tradeNoFrontRun": "אף צירוף שהורץ בכל המקרים לא בתוך כל הגבולות שם: כל נקודה מראה על מה הצירוף מוותר, ובאדום - בכמה מקרים הוא שובר מגבלה. "
                           "הדרך החוצה - בהחלטה הנדרשת.",
        "propIfPlan": "אם {c}", "propBest": "הטוב ביותר שם", "propGivesUp": "מוותר על {p} שם",
        "propLosesUpTo": "מפסיד עד {p} באחרים", "propHoldsAll": "בתוך הגבולות ב{every}",
        "propBreaksPlan": "שובר מגבלה אם {c}",
        "caseByCase": "מקרה אחר מקרה", "propSetting": "צירוף", "propElsewhere": "במקרים האחרים",
        "dGreedy": "או לקחת את התוצאה הטובה ביותר אם {c}, ‏{s}, ולקבל: {x}.",
        "needsTitle": "מה זה ידרוש", "needsSay": "אין צירוף שבתוך כל הגבולות בכל המקרים. כל מגבלה - כמה היא צריכה "
                      "לזוז כדי שצירוף אחד יתאים לכולם:",
        "needsThen": "אז {s} מתאים ל-{c}.", "needsSlideSay": "המגבלות מורחבות בדיוק כמה שצריך: צירוף אחד לכל מקרה.",
        "everyLimit": "שאר המגבלות ({n})",
        "pProps": "שלוש הצעות", "pPropsSay": "התוצאה הטובה ביותר, הפשרה והבטוחה ביותר - ומה כל אחת עולה.",
        "tradeTitle": "לבחור בין הטובים: התכנון מול כל השאר",
        "tradeHint": "כל נקודה היא צירוף מועמד - 3 הטובים של כל מקרה, הבטוח ביותר ומי שטוב ברוב המקרים: "
                     "ככל שהיא ימינה יותר, הוא מוותר "
                     "על יותר במקרה המתוכנן; ככל שהיא גבוהה יותר, הוא מפסיד יותר באחרים (היכן שהוא בתוך הגבולות); אדום מקווקו - "
                     "הוא שובר מגבלה (✗n: ב-n מקרים אחרים). הקו הירוק מחבר את הצירופים שאין טוב מהם בשניהם; ★ הפשרה "
                     "הטובה ביותר; הגודל - ההפסד המשוקלל לפי הסבירות. לחיצה על נקודה מציגה אותה בכוונון עבור…",
        "tradeX": "ויתור ב-{c} (התכנון)", "tradeY": "ההפסד הגדול במקרים האחרים",
        "tradeExp": "משוקלל לפי הסבירות", "tradeFailsPlan": "✗ שובר בתכנון", "tradeFailsElse": "✗ שובר באחרים", "tradeGreedy": "הטוב ל-{c}",
        "tradeKnee": "הצירוף ה-{n} בטיבו עבור {c} ({s}) מוותר על {x} שם ומפסיד לכל היותר {y} במקרים האחרים, "
                     "ונשאר "
                     "בתוך כל הגבולות, בעוד שהטוב ביותר עבורו {g}.",
        "tradeGreedyBreaks": "שובר מגבלה ב-{n} מקרים אחרים", "tradeGreedyLoses": "מפסיד עד {y}",
        "tradeIsBest": "הצירוף הטוב ביותר עבור {c} הוא גם הפשרה הטובה ביותר: אין צירוף שמוותר פחות שם ומפסיד פחות באחרים.",
        "tradeNoFront": "אין צירוף שבתוך כל הגבולות בכל המקרים שבתחום: כל נקודה מראה על מה הצירוף מוותר, ובאדום - בכמה מקרים "
                        "הוא שובר מגבלה. הדרך החוצה - בהחלטה הנדרשת.",
        "tradeNoPlan": "אין פשרה להציג: מקרה אחד, או שאין צירוף למקרה המתוכנן.",
        "pTrade": "הפשרה", "pTradeSay": "התכנון מול כל השאר: על מה כל צירוף מוותר ומה הוא חוסך.",
        "navRec": "התשובה", "navTune": "כוונון עבור…", "navAll": "כל האפשרויות", "navEng": "למהנדסים",
        "showing": "מוצג", "breaksIn": "חורג ממגבלה ב-{n} מתוך {of}", "holdsAll": "בתוך הגבולות בכל {n}",
        "noneSolvable": "אף מקרה אינו פתיר במגבלות האלה.",
        "present": "הצגה", "reset": "איפוס", "undo": "↶", "redo": "↷", "undoName": "ביטול", "redoName": "חזרה",
        "undoTip": "ביטול השינוי האחרון בהגדרות (Ctrl+Z)", "redoTip": "חזרה (Ctrl+Y)", "nothing": "אין עדיין מה לבטל", "endPresent": "סיום (Esc)",
        "question": "לבחור {params} ({n} צירופים) כדי {goal} ({stat} על פני התרחישים), כך ש-{conds} בכל תרחיש "
                    "({scen}), בלי לדעת את {assume}: {order} (הסביר ביותר ראשון).",
        "noLimits": "אין מגבלות", "noScenarios": "אין עמודות תרחיש", "changed": "שונה מהמחקר",
        "tryQuestion": "מה אם…?", "editQuestion": "עריכת השאלה", "done": "סיום",
        "youChoose": "אתה בוחר: הפרמטרים", "mustHold": "חייב לעמוד בכל תרחיש",
        "youDontKnow": "אינך יודע: הנחות העבודה", "theGoal": "המטרה",
        "candidates": "{n} מתוך {of} צירופים מועמדים (לחיצה על ערך מוציאה אותו).",
        "scenHint": "ערך מחוק הוצא: צירוף כבר אינו צריך לעמוד בו.",
        "scenNoRuns": "יותר מדי ריצות כדי לשאת אחת-אחת: לא ניתן להוציא ערכי תרחיש בדף הזה.",
        "casesHint": "כל מקרה הוא ערך (או צירוף) שאפשר לכוונן עבורו; המציאות יכולה להיות כל אחד מהם. "
                     "לחיצה על מקרה מוציאה אותו; ↑ ↓ קובעים את הסדר מהסביר ביותר.",
        "moreLikely": "סביר יותר", "lessLikely": "סביר פחות",
        "direction": "כיוון", "goalColumn": "עמודת המטרה", "statistic": "סטטיסטיקה",
        "minimise": "להקטין", "maximise": "להגדיל", "min": "מינימום", "max": "מקסימום",
        "overScenarios": "על פני התרחישים של כל מקרה",
        "stat_worst": "המקרה הגרוע", "stat_p90": "P90", "stat_mean": "ממוצע",
        "recommendation": "המלצה", "noSettingAny": "אף צירוף לא בתוך הגבולות באף מקרה",
        "caseNeeds": "{c} היה צריך {x}", "wouldNeed": "היה צריך {x}",
        "needsAlone": "{c} ({p})", "needsSeveral": "הרחבה של כמה מגבלות",
        "ifCase": "אם {c}", "mostLikely": "הסביר ביותר", "leastLikely": "הכי פחות סביר",
        "noSettingHere": "אף צירוף לא בתוך הגבולות כאן", "notRun": "לא רץ כאן",
        "notEveryScenario": "לא ידוע: אין תוצאה בכל תרחיש", "openIn": "לא ידוע ב-{n} מקרים אחרים", "metBest": "בתוך הגבולות · הטוב ביותר האפשרי",
        "metLoss": "בתוך הגבולות · {p} מול הטוב ביותר", "brokenBy": "חריגה ממגבלת {c} ב-{p}",
        "brokenFixed": "{c} לא מתקיים", "emptyRun": "✗ לריצה אין ערך",
        "recSafe": "להשתמש בצירוף שעובד עבור {every}", "everySolvable": "כל מקרה פתיר",
        "everyCase": "כל מקרה", "tuneFor": "כוונון עבור {c}", "worksSolvable": "עובד בכל מקרה פתיר",
        "worksEvery": "עובד בכל מקרה", "balancedSub": "טוב ברוב המקרים",
        "safest": "הבטוח ביותר", "safestName": "הבטוח ביותר",
        "decisionNeeded": "ההחלטה הנדרשת", "decisionMade": "הוחלט", "theBest": "הטוב ביותר", "eachBest": "הטוב ביותר בכל {h}", "eachMeet": "בתוך הגבולות",
        "dUse": "להשתמש ב-{s}: הוא בתוך הגבולות ב{every}; המחיר {p} אם {c}.",
        "dAccept": "ללכת עם {o}, ולקבל: {x}.", "dAcceptClean": "ללכת עם {o}.",
        "dBreakIn": "{x} אם {c}",
        "brokenInN": "חריגה ממגבלת {c} ב-{n} מקרים (עד {p}, אם {w})",
        "incompleteInN": "לא כל התרחישים רצו ב-{n} מקרים", "casesN": "כל מקרה בתחום ({n})",
        "metInN": "המגבלות מתקיימות ב-{n} מתוך {of} מקרים (ב-{b} מהם הטוב ביותר האפשרי).",
        "noSettingIn": "אף צירוף לא בתוך הגבולות אם {c}.",
        "dSafest": "או להשתמש ב-{s}, שבתוך הגבולות ב{every}: המחיר {p} אם {c}.",
        "dLoosen": "או להרחיב את המגבלות: {x}; אז צירוף אחד ({s}) מתאים ל-{c}.",
        "dLoosenLink": "או להרחיב את המגבלות בדיוק כדי שצירוף אחד ({s}) יתאים ל-{c}: {w}.",
        "dUnsolvable": "ולקבל שאף צירוף לא בתוך הגבולות אם {c} (היה צריך {x}).",
        "loosenTo": "{c} ← {b} ({p})", "showIt": "הצג", "apply": "החל",
        "whatYouGet": "{o} ({s}): מה מקבלים בכל מקרה", "selected": "נבחר",
        "limitsTitle": "המגבלות בכל מקרה: איזו קריטית",
        "critBroken": "{c} היא המגבלה הקריטית: יש חריגה ממנה אם {w} (עד {p} מעבר ל-{l}).",
        "critBrokenN": "{c} היא המגבלה הקריטית: יש חריגה ממנה ב-{n} מקרים (עד {p} מעבר ל-{l}, אם {w}).",
        "critOk": "כל המגבלות מתקיימות בכל מקרה פתיר. הקרובה ביותר היא {c}, עם מרווח של {p}.",
        "critTight": "כל המגבלות מתקיימות בכל מקרה פתיר, אבל ל-{c} כמעט אין מרווח ({p}): מעט מקום אם התנאים יחמירו.",
        "notCounted": "לא נספר: {c}, שבו אף צירוף לא בתוך הגבולות.", "noLimitsSet": "לא נקבעו מגבלות.",
        "critical": "קריטית", "tightest": "המרווח הצר ביותר {p}",
        "fixedTitle": "תנאים מהמחקר שהדף אינו יכול לשנות", "fixed": "קבוע (מהמחקר)",
        "limit": "מגבלה", "limitIs": "מגבלה: {v}", "over": "✗ חריגה {p}", "atLimit": "✓ על המגבלה",
        "margin": "✓ מרווח {p}", "lowerBetter": "נמוך יותר עדיף", "higherBetter": "גבוה יותר עדיף",
        "bestHere": "הטוב ביותר האפשרי כאן: {v}", "runs": "ריצות",
        "numbersOnly": "יותר מדי ריצות לציור עבור צירוף שנבחר ידנית: הערך הקטן והגדול שלו.",
        "violinNote": "כל כינור: הערכים על פני התרחישים של המקרה - כל ריצה היא נקודה (ריחוף מציג את התרחיש שלה); "
                      "הקו השחור הוא המקרה הגרוע. בגרף המטרה: המקפים הירוקים הם הטוב ביותר שצירוף כלשהו משיג במקרה. "
                      "בגרפי המגבלות: הקו האדום המקווקו הוא המגבלה, הצד המוצלל הוא מעבר לה; אדום פירושו חריגה.",
        "option": "אפשרות", "worksIn": "עובד ב", "recommended": "מומלץ", "chosenOne": "נבחר", "best": "הטוב ביותר", "fails": "נכשל",
        "nOf": "{n} מתוך {of}", "allNote": "לחיצה על שורה מציגה אותה בגרפים למעלה.",
        "engTitle": "למהנדסים: איך זה חושב",
        "limitsYours": "המגבלות שלך", "on": "פעיל", "condition": "תנאי", "asSent": "כפי שנשלח",
        "s1Title": "כל מקרה לבד: הצירופים הטובים ביותר, או מה עוצר", "topN": "צירופים לכל מקרה:",
        "solvableN": "ל-{n} מתוך {of} מקרים יש צירוף שבתוך הגבולות בכל תרחיש.",
        "unsolvableList": "אף צירוף לא בתוך הגבולות אם {c}.",
        "setsHold": "{n} מתוך {of} צירופים בתוך הגבולות", "noSetHolds": "אף צירוף לא בתוך הגבולות", "same": "זהה",
        "closest": "הקרוב ביותר: {c} {p}", "moreHold": "עוד {n} בתוך הגבולות",
        "aloneRow": "{c} ← צריך {b} ({p})", "aloneNone": "{c}: הרחבה שלה לבדה אינה מספיקה",
        "aloneTry": "להרחיב את {c} ל-{v} ואז {s} בתוך הגבולות כאן.", "try": "נסה",
        "s2Title": "זה לצד זה: אילו מקרים פתירים, ועד כמה טוב",
        "t2Uns": "{n} מתוך {of} מקרים אינם פתירים במגבלות האלה.", "t2All": "כל המקרים פתירים.",
        "t2Range": "ה-{g} הטוב ביותר נע מ-{a} ({ca}) עד {b} ({cb}), {p}.",
        "t2Hard": "נותן את ה-{g} הגרוע ביותר עבור {n} מתוך {of} צירופים: הוא קשה יותר מה שלא תבחר.",
        "harder": "קשה יותר מה שלא תבחר",
        "s3Title": "לאיזה מקרה מתכננים?", "planLikely": "הסביר ביותר ({c})",
        "planUnknown": "באמת שאינני יודע",
        "planKnownText": "מתכננים עבור {c}. התוצאה הטובה ביותר מכווננת עבורו בלבד; הפשרה מוותרת שם על מעט כדי להפסיד פחות "
                         "במקרים האחרים; הבטוח ביותר בתוך הגבולות בכל מקרה.",
        "planUnknownText": "לא ידוע איזה מקרה יהיה המציאות. התוצאה הטובה ביותר מהמרת אז על {c}, שבו ה-{g} הטוב ביותר אפשרי; הפשרה סופרת כל מקרה; הבטוח ביותר בתוך הגבולות בכולם.",
        "unsolvableAre": "מקרים שאף צירוף אינו פותר:", "scopeSolvable": "להשאיר אותם בחוץ ({n})",
        "scopeAll": "לספור אותם ככישלון",
        "s4Title": "התוצאה הטובה ביותר, פשרה או הבטוח ביותר", "tolerance": "טוב = בטווח",
        "greedyHow": "הצירוף הטוב ביותר אם {c} הוא המציאות; אין הגנה אם לא.",
        "kneeHow": "בתוך הגבולות ב{every}, ומוותר הכי מעט שם ובאחרים יחד.",
        "balancedHow": "בתוך הגבולות במקרה המתוכנן, ואז טוב ברוב המקרים; בשוויון: ההפסד הגדול הקטן יותר.",
        "safestHow": "בתוך הגבולות ב{every}; מביניהם, ההפסד הגדול הקטן ביותר.",
        "noneHere": "אין במגבלות האלה", "sameAs": "אותו צירוף כמו {x}",
        "underPlan": "אם {c}", "goodUnder": "טוב (בטווח {t}%) ב", "ifWrong": "אם התכנון שגוי",
        "lossUpTo": "המגבלות מתקיימות; הפסד עד {p}",
        "expectTitle": "מה לצפות מכל בחירה, בכל מציאות", "ifReality": "אם המציאות היא",
        "planned": "מתוכנן", "theBet": "ההימור", "limitsHold": "המגבלות מתקיימות",
        "hardTitle": "{c} גרוע מה שלא תבחר (המטרה הגרועה ביותר עבור {n} מתוך {of} צירופים)", "tunedFor": "מכוונן עבור",
        "hardBreaksBy": "ממגבלת {c} (ב-{p})", "hardBreaksOne": "ממגבלת {c}",
        "hardBreaks": "אבל הצירוף שמכוונן עבור {w} חורג {x} אם {h}: זה לא מחיר קטן. כוונון עבור {w} הגיוני רק אם "
                      "מקבלים ש-{h} לא יקרה, או מרחיבים את המגבלה.",
        "hardCheap": "כוונון עבור {w} עולה רק {p} אם {h}, שגרוע בכל מקרה.",
        "hardOther": "כוונון עבור {h} עולה {p} אם {w}.",
        "hardCost": "כוונון עבור {w} עולה {p} אם {h}.",
        "relaxTitle": "להרחיב את המגבלות בדיוק כדי שצירוף אחד יעמוד בכל מקרה בתחום",
        "set": "צירוף", "limitsNeeded": "המגבלות שהוא צריך", "largest": "השינוי הגדול", "worstGoal": "{g} הגרוע",
        "noChange": "בתוך הגבולות כמו שהוא", "noRelax": "אף צירוף לא הריץ כל תרחיש בכל מקרה בתחום.",
        "everySet": "כל הצירופים", "holdsCases": "בתוך הגבולות (מקרים לפי סבירות)", "inPlan": "במקרה המתוכנן",
        "largestLoss": "ההפסד הגדול", "recordTitle": "תיעוד ההחלטה", "copy": "העתק", "copied": "הועתק.",
        "p1": "השאלה", "p1Say": "מה בוחרים, במה זה חייב לעמוד, ומה אנחנו לא יודעים.",
        "p4": "מכוונן כמומלץ", "p4Say": "כל ריצה בכל מקרה: הקו השחור הוא המקרה הגרוע.",
        "p5": "המגבלות", "p5Say": "איזו מגבלה קריטית, ובכמה.",
        "p6": "אם מכווננים למקרה אחר", "p6Say": "לחיצה אחת: המחיר של טעות.",
        "p7": "כל האפשרויות במבט אחד", "p7Say": "כל אפשרות בכל מקרה: בתוך הגבולות, ובאיזה מחיר, או איזו מגבלה נשברת.",
        "p8": "מה זה דורש", "p8Say": "הבחירה, ואז המגבלות מורחבות בדיוק כמה שצריך: צירוף אחד לכל מקרה בתחום. ההחלטה שלך.",
        "p9": "תיעוד ההחלטה", "p9Say": "מה נבחר, תחת אילו מגבלות והנחות.",
    },
}

# the report part's own words (the Markdown of [[sweep across decision]]: PDF, Word)
PART_WORDS = {"en": {"case": "case", "options": "Options at a glance", "decision": "Decision needed",
                     "reco": "Recommendation",
                     "noLive": "{n} combinations × cases - too many for the live decision block of this page (at most "
                               "{max}): the picture, the words and the table below are the decision. For the live block "
                               "keep fewer parameter values or fewer cases (Columns step: a column's Values; Across: leave combinations "
                               "out)."},
              "he": {"case": "מקרה", "options": "האפשרויות במבט אחד", "decision": "ההחלטה הנדרשת",
                     "reco": "המלצה",
                     "noLive": "{n} צירופים × מקרים - יותר מדי לחלק החי של ההחלטה בדף הזה (לכל היותר {max}): "
                               "התמונה, המילים והטבלה שלמטה הן ההחלטה. לחלק החי השאירו פחות ערכי פרמטרים או פחות "
                               "מקרים (שלב העמודות: הערכים של עמודה; לאורך עמודה: השמטת צירופים)."}}


# C4, the people test: a ready table whose sets were each measured in some scenarios only is judged where they were - in these words
WHERE: Dict[str, Dict[str, str]] = {
    "en": {
        "questionWhole": "Choose {params} ({n} combinations) to {goal}, so that {conds} where each was measured ({scen}).",
        "allRuns": "where it was measured", "wholeBest": "The first of the ranking", "wholeBestSub": "meets every limit where it was measured - the best {g} there; the others were measured elsewhere",
        "wholeNone": "No combination meets every limit where it was measured - see What it would take.",
        "wholeGet": "{s}: what it gets where it was measured", "mustHold": "Judged where each was measured",
        "recommended": "",                                # (no set was measured in every scenario: no ★ over all - Results says so)
    },
    "he": {
        "questionWhole": "לבחור {params} ({n} צירופים) כדי {goal}, כך ש-{conds} היכן שכל אחד נמדד ({scen}).",
        "allRuns": "היכן שנמדד", "wholeBest": "הראשון בדירוג", "wholeBestSub": "בתוך כל הגבולות היכן שנמדד - ה-{g} הטוב ביותר שם; האחרים נמדדו במקום אחר",
        "wholeNone": "אין צירוף שבתוך כל הגבולות היכן שנמדד - ראו מה זה דורש.",
        "wholeGet": "{s}: מה הוא נותן היכן שנמדד", "mustHold": "נשפט היכן שכל אחד נמדד", "recommended": "",
    },
}


# no scenario in the question (none marked, or "not used"): nothing holds "in every scenario" and nothing is "the worst of" them. RUNS: a
# combination has several runs, judged by the worst (the mean ...) of them; ONE: one run each, so its value is its value
FLAT: Dict[str, Dict[str, str]] = {
    "en": {
        "headerLine": "Goal: {goal} ({stat}) · {sets} combinations · {cases} cases · {runs} runs",
        "headerLineWhole": "Goal: {goal} ({stat}) · {sets} combinations · {runs} runs",
        "questionWhole": "Choose {params} ({n} combinations) to {goal} ({stat}), so that {conds}.",
        "question": "Choose {params} ({n} combinations) to {goal} ({stat}), so that {conds}, not knowing {assume}: {order} (most likely first).",
        "allRuns": "all its runs", "wholeBestSub": "meets every limit - the best {g}",
        "wholeNone": "No combination meets every limit - see What it would take.", "wholeGet": "{s}: what it gives", "mustHold": "The limits",
        "overScenarios": "over each combination's runs", "stat_worst": "the worst of its runs", "stat_p90": "P90 of its runs", "stat_mean": "the mean of its runs",
        "notEveryScenario": "not known: no result", "incompleteInN": "no result in {n} cases",
        "violinNote": "Each violin: the combination's runs, every run a dot; the black line is the worst of them. Goal chart: the green dashes are the best any "
                      "combination gives there. Limit charts: the dashed red line is the limit, the shaded side is past it; red means the limit is broken there.",
        "solvableN": "{n} of {of} cases have a combination that meets the limits.", "noRelax": "No combination has a result in every case in scope.",
        "p4Say": "Every run of every case: the black line is the worst of them.",
    },
    "he": {
        "headerLine": "המטרה: {goal} ({stat}) · {sets} צירופים · {cases} מקרים · {runs} ריצות",
        "headerLineWhole": "המטרה: {goal} ({stat}) · {sets} צירופים · {runs} ריצות",
        "questionWhole": "לבחור {params} ({n} צירופים) כדי {goal} ({stat}), כך ש-{conds}.",
        "question": "לבחור {params} ({n} צירופים) כדי {goal} ({stat}), כך ש-{conds}, בלי לדעת את {assume}: {order} (הסביר ביותר ראשון).",
        "allRuns": "כל הריצות שלו", "wholeBestSub": "בתוך כל הגבולות - ה-{g} הטוב ביותר",
        "wholeNone": "אין צירוף שבתוך כל הגבולות - ראו מה זה דורש.", "wholeGet": "{s}: מה הוא נותן", "mustHold": "הגבולות",
        "overScenarios": "על פני הריצות של כל צירוף", "stat_worst": "הגרוע מבין הריצות שלו", "stat_p90": "P90 של הריצות שלו", "stat_mean": "ממוצע הריצות שלו",
        "notEveryScenario": "לא ידוע: אין תוצאה", "incompleteInN": "אין תוצאה ב-{n} מקרים",
        "violinNote": "כל כינור: הריצות של הצירוף, כל ריצה היא נקודה; הקו השחור הוא הגרועה מביניהן. בגרף המטרה: המקפים הירוקים הם הטוב ביותר שצירוף כלשהו "
                      "נותן שם. בגרפי המגבלות: הקו האדום המקווקו הוא המגבלה, הצד המוצלל הוא מעבר לה; אדום פירושו חריגה.",
        "solvableN": "ל-{n} מתוך {of} מקרים יש צירוף שבתוך הגבולות.", "noRelax": "לאף צירוף אין תוצאה בכל מקרה בתחום.",
        "p4Say": "כל ריצה בכל מקרה: הקו השחור הוא הגרועה מביניהן.",
    },
}
ONE: Dict[str, Dict[str, str]] = {
    "en": {
        "headerLine": "Goal: {goal} · {sets} combinations · {cases} cases · {runs} runs", "headerLineWhole": "Goal: {goal} · {sets} combinations, one run each",
        "questionWhole": "Choose {params} ({n} combinations) to {goal}, so that {conds}.",
        "question": "Choose {params} ({n} combinations) to {goal}, so that {conds}, not knowing {assume}: {order} (most likely first).",
        "allRuns": "its run", "wholeMargin": "{x} · {p} margin", "wholePast": "{x} · past by {p}",
        "stat_worst": "its run", "stat_p90": "its run", "stat_mean": "its run", "overScenarios": "",
        "violinNote": "Each dot is the combination's one run. Goal chart: the green dashes are the best any combination gives there. Limit charts: the dashed red "
                      "line is the limit, the shaded side is past it; red means the limit is broken there.",
        "p4Say": "Its run in every case.",
    },
    "he": {
        "headerLine": "המטרה: {goal} · {sets} צירופים · {cases} מקרים · {runs} ריצות", "headerLineWhole": "המטרה: {goal} · {sets} צירופים, ריצה אחת לכל צירוף",
        "questionWhole": "לבחור {params} ({n} צירופים) כדי {goal}, כך ש-{conds}.",
        "question": "לבחור {params} ({n} צירופים) כדי {goal}, כך ש-{conds}, בלי לדעת את {assume}: {order} (הסביר ביותר ראשון).",
        "allRuns": "הריצה שלו", "wholeMargin": "{x} · מרווח {p}", "wholePast": "{x} · חורג ב-{p}",
        "stat_worst": "הריצה שלו", "stat_p90": "הריצה שלו", "stat_mean": "הריצה שלו", "overScenarios": "",
        "violinNote": "כל נקודה היא הריצה האחת של הצירוף. בגרף המטרה: המקפים הירוקים הם הטוב ביותר שצירוף כלשהו נותן שם. בגרפי המגבלות: הקו האדום "
                      "המקווקו הוא המגבלה, הצד המוצלל הוא מעבר לה; אדום פירושו חריגה.",
        "p4Say": "הריצה שלו בכל מקרה.",
    },
}
# the study as asked, one case: no word of "each case", "every case that can be solved"
ONE_CASE: Dict[str, Dict[str, str]] = {
    "en": {
        "critOk": "Every limit is met. The closest is {c}, with {p} margin left.", "critTight": "Every limit is met, but {c} has almost no margin ({p}): little room if conditions get worse.",
        "critBroken": "{c} is the critical limit: it is broken (up to {p} past {l}).", "limitsTitle": "The limits: which one is critical", "s1Title": "The best combinations, or what stops them",
        "topN": "Combinations shown:", "solvableN": "", "unsolvableList": "No combination meets the limits.", "relaxTitle": "Loosen the limits just enough for one combination to meet them",
        "noRelax": "No combination has a result to loosen the limits for.", "checkOk": "Same answer as Signal Viewer.", "checkBad": "This page's answer differs from Signal Viewer's.", "noneSolvable": "No combination meets these limits.",
    },
    "he": {
        "critOk": "כל המגבלות מתקיימות. הקרובה ביותר היא {c}, עם מרווח של {p}.", "critTight": "כל המגבלות מתקיימות, אבל ל-{c} כמעט אין מרווח ({p}): מעט מקום אם התנאים יחמירו.",
        "critBroken": "{c} היא המגבלה הקריטית: יש חריגה ממנה (עד {p} מעבר ל-{l}).", "limitsTitle": "המגבלות: איזו קריטית", "s1Title": "הצירופים הטובים ביותר, או מה עוצר אותם",
        "topN": "צירופים מוצגים:", "solvableN": "", "unsolvableList": "אף צירוף לא בתוך הגבולות.", "relaxTitle": "להרחיב את המגבלות בדיוק כדי שצירוף אחד יעמוד בהן",
        "noRelax": "לאף צירוף אין תוצאה שאפשר להרחיב עבורה את המגבלות.", "checkOk": "אותה תשובה כמו Signal Viewer.", "checkBad": "התשובה בדף שונה מזו של Signal Viewer.", "noneSolvable": "אף צירוף לא בתוך המגבלות האלה.",
    },
}
# no limit is set: nothing "meets" one
NO_LIMIT: Dict[str, Dict[str, str]] = {
    "en": {
        "wholeBestSub": "the best {g}", "wholeHold": "{of} combinations, no limit is set.", "wholeHolds": "no limit is set", "wholeNoRunners": "No other combination.", "holdsAll": "no limit is set",
        "metBest": "the best possible", "metLoss": "{p} vs the best", "setsHold": "{of} combinations", "solvableN": "{n} of {of} cases have a combination with a result.",
        "propHoldsAll": "no limit is set", "prop_safeSub": "the smallest loss in the case that suits it least", "dUse": "Use {s}: it costs {p} if {c}.", "dSafest": "Or use {s}: it costs {p} if {c}.",
        "lossUpTo": "loses up to {p}", "safestHow": "the smallest largest loss.", "kneeHow": "gives up the least in the planned case and elsewhere together.", "holdsCases": "has a result (cases by likelihood)",
    },
    "he": {
        "wholeBestSub": "ה-{g} הטוב ביותר", "wholeHold": "{of} צירופים, לא נקבעה מגבלה.", "wholeHolds": "לא נקבעה מגבלה", "wholeNoRunners": "אין צירוף אחר.", "holdsAll": "לא נקבעה מגבלה",
        "metBest": "הטוב ביותר האפשרי", "metLoss": "{p} מול הטוב ביותר", "setsHold": "{of} צירופים", "solvableN": "ל-{n} מתוך {of} מקרים יש צירוף עם תוצאה.",
        "propHoldsAll": "לא נקבעה מגבלה", "prop_safeSub": "ההפסד הקטן ביותר במקרה שהכי פחות מתאים לו", "dUse": "להשתמש ב-{s}: המחיר {p} אם {c}.", "dSafest": "או להשתמש ב-{s}: המחיר {p} אם {c}.",
        "lossUpTo": "הפסד עד {p}", "safestHow": "ההפסד הגדול הקטן ביותר.", "kneeHow": "מוותר הכי מעט במקרה המתוכנן ובאחרים יחד.", "holdsCases": "יש תוצאה (מקרים לפי סבירות)",
    },
}
# nobody said which case is the more likely: the cases are in the order of their values, and no word of likelihood
NO_ORDER: Dict[str, Dict[str, str]] = {
    "en": {"mostLikely": "first", "leastLikely": "last", "moreLikely": "earlier: more likely", "lessLikely": "later: less likely", "planLikely": "The first ({c})", "tradeExp": "the first cases count more",
           "holdsCases": "meets the limits (the first cases count more)"},
    "he": {"mostLikely": "ראשון", "leastLikely": "אחרון", "moreLikely": "קודם: סביר יותר", "lessLikely": "אחר כך: סביר פחות", "planLikely": "הראשון ({c})", "tradeExp": "המקרים הראשונים נספרים יותר",
           "holdsCases": "בתוך הגבולות (המקרים הראשונים נספרים יותר)"},
}
UNSEEN = ("noScenarios", "scenHint", "scenNoRuns")         # what the page has no place for without scenarios


def one_run(r: Dict[str, Any]) -> bool:
    """No scenario, and each combination is one run in each case: nothing is judged over anything."""
    return not r["grid"]["scenarioColumns"] and r["grid"]["runs"] <= r["grid"]["cells"]


def said_in(r: Dict[str, Any], lang: str, opts: Optional[Dict] = None) -> Dict[str, str]:
    """The words this answer may be told in: those of its scenarios, of where each was measured (C4), or of no scenario at all."""
    W, la = words_of(lang, opts), lang if lang in FLAT else "en"
    if r.get("where"):
        W.update(WHERE[la])
    if not r["grid"]["scenarioColumns"]:
        W.update(FLAT[la])
        if one_run(r):
            W.update(ONE[la])
            if r.get("kind") == "whole":
                W["worstGoal"] = "{g}"
    if r.get("kind") == "whole":
        W.update(ONE_CASE[la])
    if not r.get("order") and r.get("kind") != "whole":
        W.update(NO_ORDER[la])
        for k in ("question", "tradeHint"):
            W[k] = re.sub(r" \((?:most likely first|הסביר ביותר ראשון)\)|; the size - the loss weighted by likelihood|; הגודל - ההפסד המשוקלל לפי הסבירות", "", W[k])
    if not r["grid"]["conditions"]:
        W.update({**NO_LIMIT[la], **({} if r.get("order") else {"holdsCases": {"en": "has a result", "he": "יש תוצאה"}[la]})})
        for k in ("question", "questionWhole"):               # ("..., so that no limits in every scenario")
            W[k] = re.sub(r", (?:so that |כך ש-)\{conds\}.*?(?=, not knowing|, בלי לדעת|\.$)", "", W[k])
    return W


def left_words(r: Dict[str, Any], lang: str) -> List[Dict[str, str]]:
    """What the study does not take into account, a sentence for each: `now` with where the best (the chosen one) was measured, and `plain`
    for when a setting was changed on the page - the best is another then."""
    from app.boss_file import words
    from svcore.sweep.boss_page import Words, left_said
    left, t = (r.get("verdict") or {}).get("left") or {}, Words(words(lang), lang)
    return [{"now": left_said(t, {**left, "items": [x]})[0], "plain": left_said(t, {"items": [{**x, "at": []}]})[0]} for x in left.get("items") or []]


def words_of(lang: str, opts: Optional[Dict] = None) -> Dict[str, str]:
    """The page's words in `lang` with the study's own over them (opts.texts[lang]: any key of WORDS)."""
    W = dict(WORDS["en"])
    W.update(WORDS.get(lang, {}))
    own = (opts or {}).get("texts") or {}
    own = own.get(lang, {}) if isinstance(own.get(lang), dict) else {}
    W.update({k: str(v) for k, v in own.items() if k in W and isinstance(v, str) and v.strip()})
    return W


def _fv(v: Any) -> str:
    if isinstance(v, float) and math.isfinite(v) and v.is_integer():
        return str(int(v))
    return str(v)


def spec(r: Dict[str, Any], lang: str = "en", title: str = "", source: str = "", opts: Optional[Dict] = None) -> Dict[str, Any]:
    """The page's one JSON block from an Across answer (`transfer()` with its grid)."""
    r = named(r, lang)
    grid = r.get("grid")
    if not grid:
        raise DecisionError("This Across answer has no decision grid")
    check(grid)
    if grid["cells"] > GRID_CELLS:          # measured (TR17): ~285 bytes a cell - 300 000 cells are an 85 MB page
        raise DecisionError(f"{grid['cells']} combination x case cells: too many for one page (at most {GRID_CELLS}) - "
                            "keep fewer parameter values or fewer cases (Columns step: a column's Values; Across: leave combinations out)")
    W = said_in(r, lang, opts)
    cols = r.get("columns") or [r["column"]]
    d = decide(r)
    levels: Dict[str, Any] = {}
    if not grid["carriesRuns"]:
        # past the runs carried one by one: the sets the page shows by default (the answer's chosen sets, each at
        # every case) as height steps with their counts - every run counted (CLAUDE.md: no point left out)
        at = {tuple(s): i for i, s in enumerate(grid["sets"])}
        for c in r["chosen"]:
            i = at.get(tuple(c["params"].get(p) for p in grid["params"]))
            if i is None:
                continue
            for w, a in enumerate(c["at"]):
                ru = a.get("runs") if a.get("ran") else None
                if ru:
                    levels[f"{i}|{w}"] = {"goal": list(_levels(ru.get("goal") or [])),
                                          "conditions": [list(_levels(x)) for x in ru.get("conditions") or []]}
    return {
        "version": 1, "lang": lang, "words": W, "source": source,
        "title": title or (W["titleWhole"].format(params=", ".join(grid["params"])) if r.get("kind") == "whole"
                           else W["title"].format(params=", ".join(grid["params"]), assume=" / ".join(cols))),
        "whole": r.get("kind") == "whole",
        "columns": cols, "order": r.get("order"), "grid": grid,
        "conditionLabels": [c.get("label") for c in r.get("conditions") or []],
        "check": [{"holding": pv["holding"], "best": pv["best"]} for pv in r["perValue"]],
        "levels": levels or None,
        "recommended": d.rec["key"] if d.rec else None,
        "chosen": chosen_in(r), "head": head_said(r, lang), "one": one_run(r), "left": left_words(r, lang), "leftAt": r.get("leftAt"),
    }


TABLE = {"en": "table", "he": "טבלה"}


def named(r: Dict[str, Any], lang: str) -> Dict[str, Any]:
    """The answer with the tables called by their names: "table design_A", never the column that says which ("_source design_A.csv")."""
    v, g = r.get("verdict") or {}, r.get("grid")
    src = v.get("source")
    if not src or not g or src not in g["params"]:
        return r
    from svcore.sweep.naming import stem
    j = g["params"].index(src)
    own = {TABLE.get(lang, "table") if k == src else k: stem(x) if k == src else x for k, x in (r.get("decided") or {}).items()}
    return {**r, **({"decided": own} if own else {}), "grid": {**g, "params": [TABLE.get(lang, "table") if p == src else p for p in g["params"]],
                                                               "sets": [[stem(x) if i == j else x for i, x in enumerate(s)] for s in g["sets"]]}}


def head_said(r: Dict[str, Any], lang: str) -> Optional[Dict[str, Any]]:
    """The study's own conclusion in words (svcore/sweep/headline.py): its title and lines, each with its mark; `star`: the place of the best
    among the sets here, while it is final; `each`: the best in every scenario, where none was measured in all of them."""
    v = r.get("verdict")
    if not v:
        return None
    from app.boss_file import words
    from svcore.sweep.boss_page import Words, set_said, stem
    t, h, g = Words(words(lang), lang), v["head"], r["grid"]
    marks = {"star": "★ ", "luck": "★ ", "none": "○ ", "chosen": "✓ "}

    def line(x: Dict[str, Any]) -> str:
        own = x["parts"] and x["parts"][0]["code"].startswith("h_star")          # (it begins with its mark)
        return ("" if own else f"{x['mark']} " if isinstance(x["mark"], int) else marks.get(str(x["mark"]), "")) + t.parts(x["parts"])
    src = v.get("source")

    def place(values: Dict[str, Any]) -> Optional[int]:
        """Where a combination of the conclusion is among the sets here, its table's name included."""
        own = {TABLE.get(lang, "table") if p == src else p: stem(x) if p == src else x for p, x in values.items()} if src not in g["params"] else values
        return next((i for i, s in enumerate(g["sets"]) if all(key(x) == key(own[p]) for p, x in zip(g["params"], s) if p in own)), None)
    at = place(v["star"]) if v.get("star") else None

    def of(p: Dict[str, Any]) -> str:
        return set_said({k: x for k, x in p.items() if k != src}, p.get(src))
    return {"title": (marks.get(str(h["mark"]), "") if h["title"]["code"] == "h_set" else "") + t.parts([h["title"]]), "lines": [line(x) for x in h["lines"]], "notes": [t.parts([x]) for x in h["notes"]],
            "final": v["final"], "star": at, "unknown": v["unknown"],
            "places": None if v["places"] is None else [[place(x["values"]), x["n"]] for x in v["places"]],          # the numbers Results gives them: a number is one combination on every screen
            "each": [{"values": x["at"], "at": set_said(x["at"]), "set": of(x["best"]["params"]) if x["best"] else "", "goal": x["best"]["goal"] if x["best"] else None, "holding": x["holding"], "sets": x["sets"]} for x in v["each"]] if v.get("each") else None}


def chosen_in(r: Dict[str, Any]) -> Optional[int]:
    """The place of the study's decision among the sets here; None: nothing was chosen, or it is none of them."""
    own, g = r.get("decided"), r["grid"]
    if not own or not any(p in own for p in g["params"]):
        return None
    return next((i for i, s in enumerate(g["sets"]) if all(p not in own or key(v) == key(own[p]) for p, v in zip(g["params"], s))), None)


def page(r: Dict[str, Any], lang: str = "en", title: str = "", source: str = "", opts: Optional[Dict] = None,
         embedded: bool = False, in_app: bool = False) -> str:
    """The page: the template with the study's JSON and the two scripts in it (offline: nothing loaded). `embedded`:
    the block of a report's page (TR16) - no title of its own (the report's heading is), the rest the same."""
    def read(name: str) -> str:
        with open(os.path.join(HERE, name), encoding="utf-8") as f:
            return f.read()
    html = read("decision.html")
    data = json.dumps({**spec(r, lang, title, source, opts), "embedded": embedded, "inApp": in_app}, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    data = data.replace("</", "<\\/")
    if SLOT not in html:
        raise DecisionError("decision.html has no data slot")
    html = html.replace("/*__SV_DECISION_CORE__*/", read("decision_core.js").replace("</", "<\\/"), 1)
    html = html.replace("/*__SV_DECISION_VIEW__*/", read("decision_view.js").replace("</", "<\\/"), 1)
    rtl = ' dir="rtl"' if lang == "he" else ""
    html = html.replace('<html lang="en">', f'<html lang="{lang}"{rtl}>', 1)
    return html.replace(SLOT, data, 1)


def embedded(r: Dict[str, Any], lang: str = "en", opts: Optional[Dict] = None) -> str:
    """TR16 (owner, 2026-12-07: "Save the report and Put in the report made two reports"): the decision page as a block
    of the report's own page - in a frame of its own (its styles and scripts stay its own), as tall as its content,
    Present allowed full screen. The part's words and table that follow it in the text (for PDF and Word) are hidden
    on the page: the block says them, live."""
    import html as _html
    doc = page(r, lang, opts=opts, embedded=True)
    return ('<iframe class="sv-dec" name="sv-decision" title="decision" allow="fullscreen" allowfullscreen '
            'style="width:min(1100px,calc(100vw - 48px));max-width:none;border:0;min-height:480px;display:block" srcdoc="' + _html.escape(doc, quote=True) + '"></iframe>'
            + _EMBED_JS)


# the block's own script: fits the frame to its page (in a right-to-left page it grows to the left of its column - TR22
# found it clipped on the right), and hides the part's printed words that follow it (up to its
# the next heading: TR23 - the offers table opens it now) - on the page they are the live block's
_EMBED_JS = """<script>(function(s){var f=s.previousElementSibling;if(!f||f.tagName!=='IFRAME')return;var on=false,keep='';
var fit=function(){if(on)return;try{var d=f.contentDocument;if(d&&d.documentElement)f.style.height=d.documentElement.scrollHeight+'px'}catch(e){}};
var theme=function(){try{var t=document.documentElement.getAttribute('data-theme');if(t)f.contentDocument.documentElement.setAttribute('data-theme',t)}catch(e){}};
try{new MutationObserver(theme).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})}catch(e){}
var place=function(){if(on||document.documentElement.dir!=='rtl')return;f.style.marginLeft='0';var p=f.parentElement.getBoundingClientRect(),r=f.getBoundingClientRect();f.style.marginLeft=Math.min(0,p.right-r.right)+'px'};
window.addEventListener('resize',place);place();
f.addEventListener('load',function(){theme();fit();place();try{new ResizeObserver(fit).observe(f.contentDocument.body)}catch(e){setInterval(fit,1000)}
if(/present=1/.test(location.hash))try{f.contentWindow.__svDecision.present(true)}catch(e){}});
window.addEventListener('message',function(m){if(m.source!==f.contentWindow||!m.data||!('svPresent' in m.data))return;
if(m.data.svPresent&&!on){on=true;keep=f.style.cssText;f.style.cssText=keep+';position:fixed;inset:0;width:100vw;height:100vh;z-index:9999'}
else if(!m.data.svPresent&&on){on=false;f.style.cssText=keep;fit();place()}});
var hide=function(){var b=f.parentElement;while(b&&b.parentElement&&!b.nextElementSibling&&b.parentElement.tagName!=='BODY')b=b.parentElement;
var e=b?b.nextElementSibling:null;while(e&&!/^H[1-6]$/.test(e.tagName)){e.classList.add('sv-dec-static');e.style.display='none';e=e.nextElementSibling}};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',hide);else hide()})(document.currentScript)</script>"""


def fig_decision(r: Dict[str, Any], d: Decision, W: Dict[str, str]) -> Optional[bytes]:
    """The recommended setting's goal in each case (for PDF and Word; the page shows the live block in its place):
    each case's runs as a violin when the answer carries them, the worst case as a dash, the best any setting can do
    there as a green dashed line, a case where a limit breaks outlined in red."""
    from app import sweep_transfer as ST
    from app.report import _pyplot
    if d.rec is None:
        return None
    plt = _pyplot()
    g = d.g
    i = d.rec["set"]
    cols = r.get("columns") or [r["column"]]
    fig, ax = plt.subplots(figsize=(8.6, 3.6), dpi=150)
    labels = []
    for k, w in enumerate(d.W):
        cs = g["cases"][w]
        labels.append(ST._fmt(cs["value"]))
        x = d.cell(i, w)
        if x is None:
            continue
        R = cs.get("runs")
        ys = ([v for v, s_ in zip(R["values"].get(d.gcol) or [], R["set"]) if s_ == i and v is not None]
              if R and d.gcol in (R.get("values") or {}) else [])
        colour = ST.SERIES[0]
        if ys:
            ST._violin(ax, k, ys, 0.6, colour, not x["ok"])
        if x["g"] is not None:
            ax.plot([k - 0.32, k + 0.32], [x["g"]] * 2, color=ST.INK, lw=1.8, zorder=4)
            if not x["ok"]:
                ax.text(k, x["g"], " ✗", color=ST.FAILC, fontsize=10, va="bottom", ha="center", zorder=5)
        b = d.best.get(w, -1)
        if b >= 0 and b != i:
            ax.plot([k - 0.4, k + 0.4], [d.cell(b, w)["g"]] * 2, color="#1b7f3a", lw=1.8, ls="--", zorder=3)
    ax.set_xticks(range(len(labels)))
    ST._xlabels(ax, labels)
    ax.set_xlim(-0.6, len(labels) - 0.4)
    ax.set_xlabel(ST._bidi(" / ".join(cols)), color=ST.INK2, fontsize=9)
    ax.set_ylabel(ST._bidi(d.gcol), color=ST.INK2, fontsize=9)
    ST._style(ax)
    fig.tight_layout()
    return ST._png(fig)


def write(r: Dict[str, Any], path: str, lang: str = "en", title: str = "", opts: Optional[Dict] = None,
          source: str = "") -> str:
    """The report page into a file (.html added when missing). Returns the path."""
    path = os.path.abspath(os.path.expanduser(path))
    if not path.lower().endswith((".html", ".htm")):
        path += ".html"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    from app import sweep_transfer
    text = sweep_transfer.html_page(r, lang, None, title, "", opts)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


# ------------------------------------------------------------------------------------------ the report document's part
def _fmt(x: Any) -> str:
    """As every screen shows a value (4 significant digits)."""
    return number(None if isinstance(x, float) and not math.isfinite(x) else x)


def _pct(x: Optional[float]) -> str:
    if x is None or not math.isfinite(x):
        return "–"
    return ("+" if x >= 0 else "−") + _fv(round(abs(x) * 1000) / 10) + "%"


def _pa(x: Optional[float]) -> str:
    return "–" if x is None or not math.isfinite(x) else _fv(round(abs(x) * 1000) / 10) + "%"


def _esc(s: str) -> str:
    return str(s).replace("|", "\\|")


def no_safe(d: Decision, W: Dict[str, str]) -> str:
    """Why there is no safest one: none meets the limits in every case - or that is not known, where some were not run in all."""
    return W["propSafeApart"] if d.apart else W["propSafeOpen"].format(n=d.everywhere, k=d.open) if d.open else W["propNoSafe"]


def _live_block(r: Dict[str, Any], lang: str, opts: Optional[Dict], PW: Dict[str, str], b64: str) -> str:
    """The report page's live decision block, or - when it cannot be made (TR17, owner: "with a file too large, Save the
    report said it does not work") - the picture with a line that says why: the words and the table after it stay."""
    import html as _html
    try:
        return embedded(r, lang, opts)
    except DecisionError as e:
        cells = (r.get("grid") or {}).get("cells") or 0
        why = PW["noLive"].format(n=f"{cells:,}", max=f"{GRID_CELLS:,}") if cells > GRID_CELLS else str(e)
    return ('<img class="pic" alt="%s" src="data:image/png;base64,%s"><span class="sv-dec-note" role="note" '
            'style="display:block;font-size:.9em;opacity:.8;margin:.3em 0 1em">%s</span>'
            % (_html.escape(PW["reco"], quote=True), b64, _html.escape(why)))


def part(r: Dict[str, Any], lang: str = "en", opts: Optional[Dict] = None, figures: bool = True) -> str:
    """`[[sweep across decision]]`: the recommendation, the decision needed and the options at a glance as Markdown
    (words and a table: the page, PDF and Word read the same)."""
    r = named(r, lang)
    W, PW = said_in(r, lang, opts), PART_WORDS.get(lang, PART_WORDS["en"])
    try:
        d = decide(r)
    except DecisionError as e:
        return f"*{e}*"
    g = d.g
    cols = r.get("columns") or [r["column"]]
    ops = g["conditions"]

    whole = r.get("kind") == "whole"                     # (one case, all the runs: it has no column and no value)

    def case_name(w: int) -> str:
        v = g["cases"][w]["value"]
        return W["allRuns"] if whole else f"{cols[0]} = {_fv(v)}" if len(cols) == 1 else str(v)     # several: the question names the columns

    def breaks_text(br: List[Dict[str, Any]]) -> str:
        if len(br) <= 3:
            return "; ".join(W["dBreakIn"].format(x=", ".join(broken(z) for z in b["broken"]) if b["complete"]
                                                  else W["notEveryScenario"], c=case_name(b["case"])) for b in br)
        by: Dict[int, Dict[str, Any]] = {}
        inc = 0
        for b in br:
            if not b["complete"]:
                inc += 1
                continue
            for z in b["broken"]:
                e = by.setdefault(z["k"], {"n": 0, "past": -math.inf, "w": None})
                e["n"] += 1
                if z["past"] is not None and z["past"] > e["past"]:
                    e["past"], e["w"] = z["past"], b["case"]
        out = [W["brokenInN"].format(c=ops[k]["column"], n=e["n"], p=_pa(e["past"]) if e["w"] is not None else "–",
                                     w=case_name(e["w"]) if e["w"] is not None else "–") for k, e in by.items()]
        if inc:
            out.append(W["incompleteInN"].format(n=inc))
        return "; ".join(out)

    def case_short(w: int) -> str:
        return W["allRuns"] if whole else _fv(g["cases"][w]["value"])

    def set_name(i: int) -> str:
        return ", ".join(f"{p} = {_fv(v)}" for p, v in zip(g["params"], g["sets"][i]) if known(v))

    def set_short(i: int) -> str:            # R48-B6: with the parameters' names, as the page writes it
        return " · ".join(f"{p} {_fv(v)}" for p, v in zip(g["params"], g["sets"][i]) if known(v))

    def broken(z: Dict[str, Any]) -> str:
        if z["past"] is None:
            return W["brokenFixed"].format(c=ops[z["k"]]["column"])
        return W["brokenBy"].format(c=ops[z["k"]]["column"], p=_pa(z["past"]))

    def alone(a: Optional[Dict[str, Any]]) -> str:
        if not a or a.get("none"):
            return W["needsSeveral"]
        c = ops[a["k"]]
        return W["needsAlone"].format(c=f"{c['column']} {c['op']} {_fmt(a['nice'])}", p=_pct(a["stretch"]))

    def opt_label(o: Dict[str, Any]) -> str:
        if o["kind"] == "case":
            return W["tuneFor"].format(c=case_name(o["case"]))
        if o["kind"] == "safe":
            return W["worksSolvable"] if len(d.solv) < len(d.W) else W["worksEvery"]
        return W["propCompromise"]

    def known_broken(i: int, w: int) -> List[Dict[str, Any]]:
        """What it breaks for sure: with a result missing, only what a value that did come breaks."""
        x, b = d.cell(i, w), d.broken(i, w)
        return b if x is None or x["complete"] else [z for z in b if z["past"] is not None]

    def status(i: int, w: int) -> str:
        x = d.cell(i, w)
        if d.best[w] < 0:
            return W["noSettingHere"]
        if x is None:
            return W["notRun"]
        b = known_broken(i, w)
        if not x["complete"] and not b:
            return W["notEveryScenario"]
        if b:
            return ", ".join(broken(z) for z in b)
        rel = d.rel(i, w)
        return W["metBest"] if rel is not None and rel <= 1e-12 else W["metLoss"].format(p=_pct(rel))

    out: List[str] = []
    rec, mine, head = d.rec, chosen_in(r), head_said(r, lang)
    every = W["everySolvable"] if len(d.solv) < len(d.W) else W["everyCase"]
    best = head["star"] if head else rec["set"] if rec else None          # (★ is the study's best, and nothing else)
    try:                                         # TR16: the picture (PDF, Word) whose live twin is the decision block
        from app import live_figure
        from app.report import ReportNeedsExtra
        png = fig_decision(r, d, W) if figures else None
    except ReportNeedsExtra:
        png = None
    if png:
        import base64
        b64 = base64.b64encode(png).decode("ascii")
        live_figure.register_html(png, lambda: _live_block(r, lang, opts, PW, b64))
        out.append("![%s](data:image/png;base64,%s)" % (PW["reco"], b64))
    # TR23: the three offers - the best result, the compromise (★), the safest - one row per setting
    # (no scenario in use: one offer - the headline's own - and no other case to set it beside, as on the page)
    if not whole and d.plan is not None and d.proposals and not (head and head["each"]):          # (measured apart: the best at each, below, and no offer over them)
        cn = case_name(d.plan)
        rows_ = []
        for p_ in d.proposals:
            if p_.get("same"):
                continue
            kinds = [p_["kind"], *[q["kind"] for q in d.proposals if q.get("same") == p_["kind"]]]
            name = " = ".join(W["prop_" + k] for k in kinds) + (" ✓" if mine is not None and p_["set"] == mine else " ★" if mine is None and p_["set"] is not None and p_["set"] == best else "")
            if p_["set"] is None:
                rows_.append([name, "–", "–", no_safe(d, W)])
                continue
            c_ = d.cell(p_["set"], d.plan)
            inp = (f"{_fmt(c_['g'])} ({W['propBest'] if (p_['x'] or 0) <= 1e-12 else W['propGivesUp'].format(p=_pa(p_['x']))})"
                   if c_ is not None and c_["ok"] else W["propBreaksPlan"].format(c=cn))
            fails = p_["fails"] - (0 if c_ is not None and c_["ok"] else 1)
            open_ = p_["open"] - (0 if d.judged(p_["set"], d.plan) else 1)
            fails -= open_
            rest = (" · ".join([*([W["tradeGreedyBreaks"].format(n=fails)] if fails > 0 else []), *([W["openIn"].format(n=open_)] if open_ > 0 else [])]) if fails > 0 or open_ > 0 else W["propHoldsAll"].format(every=every)
                    + ("" if p_["y"] is None else " · " + W["propLosesUpTo"].format(p=_pa(p_["y"]))))
            rows_.append([name, set_short(p_["set"]), inp, rest])
        out.append(f"**{W['pProps']}**\n\n" + "\n".join(["| " + " | ".join(_esc(x) for x in [W["option"], W["propSetting"],
                   W["propIfPlan"].format(c=cn), W["propElsewhere"]]) + " |", "|---|---|---|---|"]
                   + ["| " + " | ".join(_esc(x) for x in r_) + " |" for r_ in rows_]))
    sure = head is None or head["final"]
    if head and (r.get("kind") == "whole" or not sure):          # what the study concludes, in its own words
        out.append("\n\n".join([f"**{head['title']}**", *head["lines"], *head["notes"]]))
        if head["each"]:
            h = " + ".join(head["each"][0]["values"]) if head["each"] else ""
            met = bool(g["conditions"])                         # (no limit: how many meet it is not a question)
            out.append("\n".join([f"| {_esc(h)} | {_esc(W['set'])} | {_esc(g['goal']['column'])} |" + (f" {_esc(W['eachMeet'])} |" if met else ""), "|---|---|---|" + "---|" * met,
                                  *(f"| {_esc(x['at'])} | {_esc(x['set'] or '–')} | {'★ ' + _fmt(x['goal']) if x['goal'] is not None else '–'} |" + (f" {ltr(str(x['holding']) + ' / ' + str(x['sets']))} |" if met else "") for x in head["each"])]))
    elif mine is not None:                                    # (one verdict: what was chosen, below)
        pass
    elif rec is None:
        out.append(f"**{PW['reco']}: {W['noSettingAny']}.**")
    elif whole:                                               # (nothing was concluded to say it: the best of the one ranking there is)
        x = d.cell(rec["set"], d.W[0])
        out.append(f"**{PW['reco']}: {set_name(rec['set'])}.** {_fmt(x and x['g'])} {g['goal']['column']}")
    else:
        what = (W["recSafe"].format(every=every)
                if rec["kind"] == "safe" else opt_label(rec))
        out.append(f"**{PW['reco']}: {what}: {set_name(rec['set'])}.**")
        lines = []
        if len(d.W) > 8:
            ok = [w for w in d.W if d.ok(rec["set"], w)]
            lines.append("- " + W["metInN"].format(n=len(ok), of=len(d.W), b=sum(1 for w in ok if (d.rel(rec["set"], w) or 0) <= 1e-12)))
            br_ = [{"case": w, "broken": d.broken(rec["set"], w), "complete": bool(d.cell(rec["set"], w) and d.cell(rec["set"], w)["complete"])}
                   for w in d.W if d.best[w] >= 0 and not d.ok(rec["set"], w)]
            if br_:
                lines.append("- " + breaks_text(br_) + ".")
            uns = [case_name(w) for w in d.W if d.best[w] < 0]
            if uns:
                lines.append("- " + W["noSettingIn"].format(c=", ".join(uns)))
        for k, w in (enumerate(d.W) if len(d.W) <= 8 else []):
            tag = f" ({W['mostLikely']})" if k == 0 else ""
            if d.best[w] < 0:
                lines.append(f"- {W['ifCase'].format(c=case_name(w))}{tag}: {W['noSettingHere']} "
                             f"({W['wouldNeed'].format(x=alone(next((a for a in d.alone[w] if not a.get('none')), None)))}).")
            else:
                x = d.cell(rec["set"], w)
                lines.append(f"- {W['ifCase'].format(c=case_name(w))}{tag}: **{_fmt(x and x['g'])}** "
                             f"{g['goal']['column']}, {status(rec['set'], w)}.")
        out.append("\n".join(lines))
    if whole and not (head and head["each"]) and d.best[d.W[0]] >= 0:
        at = [(i, d.cell(i, d.W[0])) for i in dict.fromkeys([d.best[d.W[0]], *([mine] if mine is not None else [])])]
        out.append("\n".join([f"| {_esc(W['set'])} | {_esc(g['goal']['column'])} |", "|---|---|",
                              *(f"| {'✓ ' if i == mine else '★ ' if i == best else ''}{_esc(set_short(i))} | {_fmt(x and x['g'])} |" for i, x in at)]))
    out += [x["now"] for x in left_words(r, lang)]
    items = []
    for n, it in enumerate(d.decision, 1):
        k = it["kind"]
        if k == "use":
            items.append(W["dUse"].format(every=every, s=f"**{set_short(it['set'])}**", p=_pct(it["cost"]), c=case_name(d.plan)))
        elif k == "accept":
            br = breaks_text(it["breaks"])
            items.append((W["dAccept"] if br else W["dAcceptClean"]).format(o=f"**{opt_label(rec)}**", x=br))
        elif k == "greedy":                     # TR23: the best result and its risk
            x = breaks_text(it["breaks"]) if it["breaks"] else W["propLosesUpTo"].format(p=_pa(it["loss"]))
            items.append(W["dGreedy"].format(c=case_name(d.plan), s=f"**{set_short(it['set'])}**", x=x))
        elif k == "safest":
            items.append(W["dSafest"].format(every=every, s=f"**{set_short(it['set'])}**", p=_pct(it["cost"]), c=case_name(d.plan)))
        elif k == "loosen":
            x = ", ".join(W["loosenTo"].format(c=f"{ops[y['k']]['column']} {ops[y['k']]['op']} {exact(d.lims[y['k']])}",
                                               b=_fmt(y["nice"]), p=_pct(y["stretch"])) for y in it["needs"])
            cs = W["casesN"].format(n=len(it["cases"])) if len(it["cases"]) > 4 else ", ".join(case_short(w) for w in it["cases"])
            items.append(W["dLoosen"].format(x=x, s=f"**{set_short(it['set'])}**", c=cs))
        elif k == "unsolvable":
            items.append(W["dUnsolvable"].format(c=case_name(it["case"]), x=alone(it.get("alone"))))
    if mine is not None:                         # somebody chose: nothing is needed any more
        out.append(f"**{W['decisionMade']}:** ✓ {set_short(mine)}")
    elif whole:                                               # one combination is the answer, or none is: then what it would take
        w = d.W[0]
        needs = [", ".join(W["loosenTo"].format(c=f"{ops[y['k']]['column']} {ops[y['k']]['op']} {exact(d.lims[y['k']])}", b=_fmt(y["nice"]), p=_pct(y["stretch"])) for y in it["needs"]) + f" \u2192 {set_short(it['set'])}"
                 for it in d.decision if it["kind"] == "loosen"] or [alone(a) for a in d.alone[w] if not a.get("none")][:1] if sure and d.best[w] < 0 else []
        if needs:
            out.append(f"**{W['needsTitle']}**\n\n" + "\n".join(f"- {x}" for x in needs))
    elif items and sure:
        out.append(f"**{PW['decision']}**\n\n" + "\n".join(f"{n}. {x}" for n, x in enumerate(items, 1)))
    tr = d.trade                                 # TR22: the best trade, in words (the page draws it)
    if tr and not whole:
        tpts: Dict[int, Dict[str, Any]] = {p["set"]: p for p in tr["points"]}
        gp, kp = tpts.get(tr["greedy"]), tpts.get(tr["knee"]) if tr["knee"] is not None else None
        if not tr["front"] or kp is None:      # a front always has its knee: kp None only without one
            say = W["tradeNoFrontRun" if d.open else "tradeNoFront"]
        elif kp["set"] == tr["greedy"]:
            say = W["tradeIsBest"].format(c=case_name(tr["plan"]))
        else:
            gw = W["tradeGreedyBreaks"].format(n=gp["fails"] - gp["open"]) if gp and gp["fails"] > gp["open"] else W["openIn"].format(n=gp["open"]) if gp and gp["open"] else W["tradeGreedyLoses"].format(y=_pa(gp["y"] if gp else None))
            say = W["tradeKnee"].format(n=tr["kneeRank"], c=case_name(tr["plan"]), x=f"**{_pa(kp['x'])}**", y=f"**{_pa(kp['y'])}**",
                                        g=gw, s=f"**{set_short(kp['set'])}**")
        out.append(f"**{W['tradeTitle']}**\n\n{say}")
    if whole:
        return "\n\n".join(out)
    heads = [W["option"], *[W["ifCase"].format(c=case_short(w)) for w in d.W], W["worksIn"]]
    rows = []
    for o in d.options:
        cells = []
        for w in d.W:
            x = d.cell(o["set"], w)
            if x is not None and x["ok"]:
                rel = d.rel(o["set"], w)
                cells.append(f"✓ {_fmt(x['g'])} ({W['best'] if rel is not None and rel <= 1e-12 else _pct(rel)})")
            else:
                b = known_broken(o["set"], w)
                cells.append(W["notRun"] if x is None else W["notEveryScenario"] if not x["complete"] and not b
                             else "✗ " + (", ".join(ops[z["k"]]["column"] + ("" if z["past"] is None else " " + _pct(z["past"])) for z in b) or W["fails"]))
        n = sum(1 for w in d.W if d.ok(o["set"], w))
        rows.append([f"{opt_label(o)} ({set_short(o['set'])})", *cells, W["nOf"].format(n=n, of=len(d.W))])
    out.append(f"**{PW['options']}**\n\n" + "\n".join(["| " + " | ".join(_esc(x) for x in heads) + " |", "|" + "---|" * len(heads)]
                                                      + ["| " + " | ".join(_esc(x) for x in r_) + " |" for r_ in rows]))
    return "\n\n".join(out)


__all__ = ["WORDS", "Decision", "DecisionError", "page", "part", "spec", "write", "words_of"]
