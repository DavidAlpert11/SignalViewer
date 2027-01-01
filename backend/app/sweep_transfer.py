"""TR1: the report of a Sweeps study across a column's values (svcore/sweep/transfer.py) - the set chosen for one
value, run on the others: a summary per anchor, the goal across the values, the loss against each value's own best,
which condition limits where, the sets chosen and each value alone.

One Markdown text (with its figures as pictures) is the report: it goes into the one report document as part of
`[[sweep]]` (app/reportparts_sweep.py) and, from the command line or Sweeps' *Save the report…*, through the report
document's own writers (app/reportdoc.build_doc: the page, PDF, Word), so every format reads the same.

The report is a template (TR3): `opts` - the study's *Across a column* settings - carries `texts` (the report's words
by language, {"he": {"summary": "..."}}: any key of S below, empty = the default; {c}, {goal}... are filled in) and
`colour` (what colours the parallel plot: "#rank" - the set's rank at that value - or a column; default the goal).
Saved with the study and its template, the same report is made for the next table (the app, `[[sweep]]`, the CLI).

What the report shows is set by `include` (every part on by default):
    summary  the verdict per anchor          violins  the goal run by run at each value (figure, TR2)
    constraints  each condition run by run against its limit (figure, TR2)
    parallel each chosen set's runs at every value as a parallel plot, coloured as asked (figure, TR3)
    goal     the loss across the values (figure)
    matrix   the loss table (figure + table) margins  each condition's margin per value (figure)
    sets     the sets chosen (table)         values   each value alone (table)
"""
import base64
import csv
import io
import json
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app import live_figure
from app.report import _bidi as _visual_bidi, _pyplot
from svcore.sweep.numbers import number


def _bidi(text: str) -> str:
    """Hebrew for a PNG in visual order; in a live figure (an SVG with its text as text) the browser orders it."""
    return text if live_figure.capturing() else _visual_bidi(text)

PARTS = ("decision", "options", "summary", "level", "sensitivity", "violins", "constraints", "parallel", "goal", "matrix", "margins", "sets",
         "values")
# TR16 (owner, 2026-12-07: "one report"): the decision first, in every report (the page, PDF, Word, the document)
OFF_BY_DEFAULT: Tuple[str, ...] = ()
# TR21: a parameter's options - a choice, not an assumption: no set chosen for one value and run at the others, so only
# the parts that speak of each option on its own
OPTION_PARTS = ("options", "level", "values")


def parts_of(r: Dict) -> Tuple[str, ...]:
    """The parts that mean something for this answer: an options study's own, else every other one."""
    if len(r.get("goals") or []) > 1:                     # ranked by several goals together: no part that weighs the first of them alone (its level, its loss)
        return OPTION_PARTS[:1] if r.get("apart") else ("options",) if r.get("kind") == "options" else ("values",)
    return OPTION_PARTS[:1] if r.get("apart") else OPTION_PARTS if r.get("kind") == "options" else tuple(k for k in PARTS if k != "options")

# the sets drawn, in the order the answer chose them (owner, 2026-12-07: "the legend has more than two entries, the
# chart only red and blue"): the colour follows the set's place among those drawn, so two sets never share a hue, and
# no set is red - red is "fails / past the limit" in every chart
SERIES = ["#257de0", "#f47230", "#00b894", "#9b5de5", "#f2a600", "#008a17", "#ee7fac", "#8c6d31"]
LABEL_BOX = {"fc": "white", "ec": "none", "alpha": 0.8, "boxstyle": "round,pad=0.15"}   # a label over lines
# the conditions' own colours (the margins chart): never a set's
COND_SERIES = ["#5c6bc0", "#d4a017", "#26a69a", "#ad1457", "#795548", "#78909c"]
INK, INK2, GRID, FAILC, ROBUSTC = "#191919", "#666666", "#e3e6ea", "#c62828", "#191919"

S: Dict[str, Dict[str, str]] = {
    "en": {
        "title": "Which setting to choose when {c} is not known for sure",
        "manyIntro": "For each value of **{c}** ({vals}): the best combination of its own runs.",
        "optManyIntro": "**{c}** is a choice: each option ({vals}) was studied on its own runs, with the best combination of the other parameters ({others}).",
        "intro": "Each value of **{c}** was studied on its own runs ({vals}). For each value the best combination that "
                 "meets the limits was chosen by its goal (**{dir} {goal}**, worst case over the scenarios); then that combination was looked "
                 "up in every other value's answer. *Robust* is the combination that meets the limits in every value with the best worst case.",
        "conds": "Conditions: {c}.",
        "runsHere": "{n} runs here",
        "order": "From the most likely to the least: {c} - the values in that order, the most likely combination first.",
        "optOpen": "{k} not known", "optNoneKnown": "none is known to meet the limits", "optElsewhere": "not told: measured elsewhere", "noConds": "No limit is set.", "allGoals": "Several goals ({list}): what is best is by all of them together.",
        "summary": "Summary",
        "level": "{goal} at every value",
        "levelNote": "What {goal} gets at each value of {c}: the grey band - from the worst to the best combination that meets the limits "
                     "there, the dashed line - that value's best; each chosen combination's own {goal} on it (✗: it breaks a "
                     "condition there).",
        "levelAxis": "{goal}",
        "levelBand": "the combinations that meet the limits",
        "levelSame": "{name} (+{n} with the same combination)",
        "goalFig": "The goal across the values",
        "goalNote": "How much worse each chosen combination's {goal} is than the best combination of each value (0: it is the best there; "
                    "below 0 only where it fails - a combination that breaks a condition can look better).",
        "lossAxis": "{goal}: % worse than the best",
        "matrix": "The loss against each value's own best",
        "matrixNote": "Each cell: the goal of the combination chosen for the row's value, run at the column's value, and how much "
                      "worse it is than that value's own best (0 on the diagonal). ✗ - the combination fails there (the condition "
                      "that fails is named).",
        "margins": "Which condition limits",
        "marginsNote": "Margin: how far the worst case is inside the limit, as a share of the limit (below 0: the "
                       "condition fails). The limiting condition, outlined, is the one with the smallest margin.",
        "sets": "The combinations chosen",
        "values": "Each value alone",
        "decisionH": "The decision",
        # TR9: working assumptions - several columns, a value is a combination of theirs
        "sensitivity": "Which wrong assumption costs most",
        "sensitivityNote": "For the combination chosen for each assumed combination (a row): each assumption alone wrong - the "
                           "combinations that differ from the row's in that column only. ✗ n/m: it fails in n of the m; "
                           "else the largest loss against those combinations' own best. Red: a wrong assumption the combination "
                           "does not survive.",
        "sensAlone": "{c} alone wrong", "sensFails": "✗ {n}/{m}", "sensNone": "–",
        "chosenFor": "Chosen for",
        "robust": "Robust (every value)", "robustShort": "robust",
        "sameAs": "the combination chosen for {c} = {v} - it is also the best choice that meets the limits in every value.",
        "noRobust": "No combination meets the limits in every value of {c}: no single choice fits them all.",
        "holdsIn": "meets the limits in {h} of {n} values",
        "failsAt": "fails at {c} = {v} (limited by {cond})",
        "notRun": "not run at {c} = {v}", "notKnown": "not known at {c} = {v}: {x}", "noResultAt": "no result at {at}", "noResult": "no result",
        "noneKnown": "{c} = {v}: nothing to choose yet - {k} lack results, so it is not known whether they meet the limits.",
        "noRobustKnown": "None is known to meet the limits in every value of {c}: some lack results.",
        "lossLine": "the largest loss of {goal}: {loss} ({pct})",
        "noLossRun": "the best where it was run",
        "noLoss": "the best at every value it meets the limits in",
        "limits": "closest to its limit: {list}",
        "noneHold": "{c} = {v}: no combination meets the limits - nothing to choose for this value.",
        "value": "Value", "sets_": "Combinations", "holding": "Meet every condition", "best": "Best {goal}", "bestSet": "The best combination",
        "anchor": "Chosen for", "place": "#", "holdsInH": "Meets the limits in", "worst": "Worst {goal}", "maxLoss": "Largest loss",
        "at": "at {c} = {v}", "bestEach": "best of each value", "fails": "fails", "notRunS": "not run",
        "margin": "margin (% of the limit)", "lossPct": "loss %",
        "violins": "The goal at each value, scenario by scenario",
        "violinsNote": "At each value of {c} (across), one violin per chosen combination (colour: the value it was chosen for): "
                       "its {goal} in each scenario, every run a dot. The dash is the worst case of that value's own best "
                       "set - the gap to it is the price of using a combination chosen for another value. A red outline and ✗: "
                       "the combination fails a condition there.",
        "constraints": "The conditions at each value, scenario by scenario",
        "constraintsNote": "One chart per condition: its value in each run of each chosen combination (colour: the value it was "
                           "chosen for) at each value of {c}; the dashed line is the limit. Red dots are runs past the "
                           "limit (their count above the violin); ▲ marks the condition that limits the combination there.",
        "worstBest": "worst case of each value's best", "limit": "limit", "beyond": "past the limit",
        "parallel": "Each chosen combination, run by run",
        "parallelNote": "One parallel plot per chosen combination: each line is one run - at a value of {c} (the first axis), in "
                        "a scenario - through its conditions (the red mark: the limit, the shaded end: past it) to "
                        "{goal}. Colour: {colour}. Every plot has the same axes and the same colours, so they compare.",
        "rank": "the combination's rank at that value (1: the best there)", "notRanked": "fails there (no rank)",
        "colourBy": "Colour by", "rankShort": "rank at that value", "reset": "Clear the filters",
        "undo": "Undo", "redo": "Redo", "undoTip": "Undo the last filter or choice (Ctrl+Z)", "redoTip": "Redo (Ctrl+Y)",
        "modeChosen": "the chosen combinations, a plot each", "modeEvery": "every combination in one plot (the chosen ones bold)",
        "setsKept": "{n} of {all} combinations have a run kept", "show": "Show",
        "shown": "{n} of {all} runs shown", "sets_shown": "Combinations",
        "filterHint": "Drag along an axis to keep only the runs in that range (on every plot at once); a click on the "
                      "axis clears it. Hover a line for its run.",
        # TR21: a parameter's options (a choice, not an assumption)
        "optTitle": "Which {c} to choose, and the best of the other parameters for each",
        "optIntro": "**{c}** is a choice: each option ({vals}) was studied on its own runs, and the best combination of the "
                    "other parameters ({others}) chosen for it by its goal (**{dir} {goal}**, worst case over the "
                    "scenarios). An option's price is how much worse its best is than the best option's.",
        "options": "The options side by side",
        "optionsNote": "Each option of {c} (across): its best combination's {goal} in each scenario - a violin, every run a dot, "
                       "the dash its worst case - and above it the price against the best option. ✗: no combination meets the limits with "
                       "this option; the table names the closest one and what it breaks.",
        "optBestIs": "The best option: **{c} = {v}** ({goal} {g}).",
        "optNoBest": "No option has a combination that meets every condition.",
        "optChanges": "What else changes with the option: {list}.",
        "optSame": "The other parameters' best values are the same for every option - only {c} itself changes.",
        "optOption": "Option", "optPrice": "Price", "optBestCell": "the best", "optBestSet": "Its best combination",
        "optLimiting": "Limiting (margin)", "optHolding": "Combinations that meet the limits",
        "optApartNote": "Each option of {c} by the scenario its combinations were measured at: its best combination there, ★ the best there. They were not all "
                        "measured at the same ones, so no option is the best over all of them.",
        "optApartIntro": "**{c}** is a choice: each option ({vals}) was studied on its own runs, with the best combination of the other parameters ({others}) by its goal "
                         "(**{dir} {goal}**).",
        "optApartIn": "{n} of {of} meet the limits", "optApartAll": "{of} combinations", "optNoValue": "has no {goal}", "optAt": "measured at {at}",
        "leftOut": "**{c} was not taken into account**: each combination was measured where it says.",
        "notEverywhere": "No combination was run at every value of {c}, so it is not known whether one fits them all.",
        "notEverywhereSome": "Of the {n} combinations run at every value of {c} none meets the limits in all of them; {k} more were not run at all of them.",
        "insideNote": "Inside one value of {c} the combinations were measured in different scenarios: the best of a value is the best of those numbers, not of all its scenarios.",
        "dir_min": "the smallest", "dir_max": "the largest",
        "tooMany": "{c} has {n} values: too many to compare one by one (at most {max}).",
        "optNone": "none meets the limits", "optClosest": "closest: {p} - {x}", "optAxis": "{goal} (each option's best combination)",
    },
    "he": {
        "title": "איזה כיוונון לבחור כש-{c} לא ידוע בוודאות",
        "manyIntro": "לכל ערך של **{c}** ({vals}): הצירוף הטוב ביותר מהריצות שלו.",
        "optManyIntro": "**{c}** היא בחירה: כל אפשרות ({vals}) נבחנה על הריצות שלה, עם הצירוף הטוב ביותר של שאר הפרמטרים ({others}).",
        "intro": "כל ערך של **{c}** נבחן על הריצות שלו ({vals}). לכל ערך נבחר הצירוף הטוב ביותר שבתוך הגבולות, לפי "
                 "המטרה (**{dir} {goal}**, המקרה הגרוע על פני התרחישים); ואז אותו צירוף נבדק בתשובה של כל ערך אחר. "
                 "*רובסטי* הוא הצירוף שבתוך הגבולות בכל הערכים עם המקרה הגרוע הטוב ביותר.",
        "conds": "תנאים: {c}.",
        "runsHere": "{n} ריצות כאן",
        "order": "מהסביר ביותר לפחות סביר: {c} - הערכים בסדר הזה, הצירוף הסביר ביותר ראשון.",
        "optOpen": "{k} לא ידועים", "optNoneKnown": "לא ידוע על צירוף בתוך הגבולות", "optElsewhere": "לא ידוע: נמדד בתרחיש אחר", "noConds": "לא נקבעה מגבלה.", "allGoals": "כמה מטרות ({list}): הטוב ביותר הוא לפי כולן יחד.",
        "summary": "סיכום",
        "level": "{goal} בכל ערך",
        "levelNote": "מה {goal} מקבל בכל ערך של {c}: הפס האפור - מהצירוף הגרוע ועד הטוב ביותר שבתוך הגבולות שם, הקו המקווקו - "
                     "הטוב ביותר של אותו ערך; ועליו {goal} של כל צירוף שנבחר (✗: הוא שובר שם תנאי).",
        "levelAxis": "{goal}",
        "levelBand": "הצירופים שבתוך הגבולות",
        "levelSame": "{name} (+{n} עם אותו צירוף)",
        "goalFig": "המטרה לאורך הערכים",
        "goalNote": "בכמה {goal} של כל צירוף שנבחר גרוע מהצירוף הטוב ביותר של כל ערך (0: הוא הטוב ביותר שם; מתחת ל-0 רק "
                    "כשהוא נכשל - צירוף ששובר תנאי יכול להיראות טוב יותר).",
        "lossAxis": "{goal}: % גרוע מהטוב ביותר",
        "matrix": "ההפסד מול הטוב ביותר של כל ערך",
        "matrixNote": "כל תא: המטרה של הצירוף שנבחר לערך של השורה, כשהוא רץ בערך של העמודה, וכמה הוא גרוע מהטוב ביותר של "
                      "אותו ערך (0 באלכסון). ✗ - הצירוף נכשל שם (עם שם התנאי שנכשל).",
        "margins": "איזה תנאי מגביל",
        "marginsNote": "מרווח: כמה המקרה הגרוע נמצא בתוך הגבול, כחלק מהגבול (מתחת ל-0: התנאי נכשל). התנאי המגביל, "
                       "במסגרת, הוא זה עם המרווח הקטן ביותר.",
        "sets": "הצירופים שנבחרו",
        "values": "כל ערך לבד",
        "decisionH": "ההחלטה",
        "sensitivity": "איזו הנחה שגויה עולה הכי הרבה",
        "sensitivityNote": "לצירוף שנבחר לכל צירוף של הנחות (שורה): כל הנחה שגויה לבד - הצירופים שנבדלים מהצירוף של השורה "
                           "רק בעמודה הזו. ✗ n/m: הצירוף נכשל ב-n מתוך m; אחרת - ההפסד הגדול ביותר מול הטוב ביותר של אותם "
                           "צירופים. אדום: הנחה שגויה שהצירוף לא שורד.",
        "sensAlone": "{c} שגוי לבד", "sensFails": "✗ {n}/{m}", "sensNone": "–",
        "chosenFor": "נבחר עבור",
        "robust": "רובסטי (כל הערכים)", "robustShort": "רובסטי",
        "sameAs": "הצירוף שנבחר ל-{c} = {v} - הוא גם הבחירה הטובה ביותר שבתוך הגבולות בכל הערכים.",
        "noRobust": "אין צירוף שבתוך הגבולות בכל הערכים של {c}: אין בחירה אחת שמתאימה לכולם.",
        "holdsIn": "בתוך הגבולות ב-{h} מתוך {n} ערכים",
        "failsAt": "נכשל ב-{c} = {v} (מוגבל על ידי {cond})",
        "notRun": "לא רץ ב-{c} = {v}", "notKnown": "לא ידוע ב-{c} = {v}: {x}", "noResultAt": "אין תוצאה ב-{at}", "noResult": "אין תוצאה",
        "noneKnown": "{c} = {v}: עוד אין מה לבחור - ל-{k} חסרות תוצאות, ולכן לא ידוע אם הם בתוך הגבולות.",
        "noRobustKnown": "לא ידוע על אף צירוף שהוא בתוך הגבולות בכל הערכים של {c}: לחלקם חסרות תוצאות.",
        "lossLine": "ההפסד הגדול ביותר ב-{goal}: {loss} ({pct})",
        "noLossRun": "הטוב ביותר היכן שהורץ",
        "noLoss": "הטוב ביותר בכל ערך שהוא בתוך הגבולות בו",
        "limits": "הכי קרוב לגבול: {list}",
        "noneHold": "{c} = {v}: אף צירוף לא בתוך הגבולות - אין מה לבחור לערך הזה.",
        "value": "ערך", "sets_": "צירופים", "holding": "בתוך כל הגבולות", "best": "{goal} הטוב ביותר", "bestSet": "הצירוף הטוב ביותר",
        "anchor": "נבחר עבור", "place": "#", "holdsInH": "בתוך הגבולות ב-", "worst": "{goal} הגרוע", "maxLoss": "ההפסד הגדול",
        "at": "ב-{c} = {v}", "bestEach": "הטוב ביותר של כל ערך", "fails": "נכשל", "notRunS": "לא רץ",
        "margin": "מרווח (% מהגבול)", "lossPct": "הפסד %",
        "violins": "המטרה בכל ערך, תרחיש אחר תרחיש",
        "violinsNote": "בכל ערך של {c} (לרוחב), כינור אחד לכל צירוף שנבחר (הצבע: הערך שעבורו נבחר): {goal} שלו בכל תרחיש, "
                       "כל ריצה נקודה. הקו הקצר הוא המקרה הגרוע של הצירוף הטוב ביותר של אותו ערך - המרחק ממנו הוא המחיר של "
                       "שימוש בצירוף שנבחר לערך אחר. מסגרת אדומה ו-✗: הצירוף נכשל שם בתנאי.",
        "constraints": "התנאים בכל ערך, תרחיש אחר תרחיש",
        "constraintsNote": "גרף לכל תנאי: הערך שלו בכל ריצה של כל צירוף שנבחר (הצבע: הערך שעבורו נבחר) בכל ערך של {c}; הקו "
                           "המקווקו הוא הגבול. נקודות אדומות הן ריצות שעברו את הגבול (מספרן מעל הכינור); ▲ מסמן את "
                           "התנאי שמגביל את הצירוף שם.",
        "worstBest": "המקרה הגרוע של הטוב ביותר בכל ערך", "limit": "גבול", "beyond": "מעבר לגבול",
        "parallel": "כל צירוף שנבחר, ריצה אחר ריצה",
        "parallelNote": "גרף מקבילי לכל צירוף שנבחר: כל קו הוא ריצה אחת - בערך של {c} (הציר הראשון), בתרחיש - דרך "
                        "התנאים שלה (הסימן האדום: הגבול, הקצה המוצלל: מעבר לו) אל {goal}. הצבע: {colour}. לכל הגרפים "
                        "אותם צירים ואותם צבעים, כך שאפשר להשוות ביניהם.",
        "rank": "הדירוג של הצירוף באותו ערך (1: הטוב ביותר שם)", "notRanked": "נכשל שם (ללא דירוג)",
        "colourBy": "צבע לפי", "rankShort": "דירוג באותו ערך", "reset": "ניקוי הסינונים",
        "undo": "ביטול", "redo": "חזרה", "undoTip": "ביטול הסינון או הבחירה האחרונים (Ctrl+Z)", "redoTip": "חזרה (Ctrl+Y)",
        "modeChosen": "הצירופים שנבחרו, גרף לכל אחד", "modeEvery": "כל הצירופים בגרף אחד (שנבחרו - מודגשים)",
        "setsKept": "ל-{n} מתוך {all} צירופים נשארה ריצה", "show": "הצגה",
        "shown": "מוצגות {n} מתוך {all} ריצות", "sets_shown": "צירופים",
        "filterHint": "גוררים לאורך ציר כדי להשאיר רק את הריצות בטווח הזה (בכל הגרפים יחד); לחיצה על הציר מבטלת. "
                      "מעבר עם העכבר על קו מראה את הריצה.",
        "optTitle": "איזה {c} לבחור, והטוב ביותר של שאר הפרמטרים לכל אחת",
        "optIntro": "**{c}** היא בחירה: כל אפשרות ({vals}) נבחנה על הריצות שלה, ולכל אחת נבחר הצירוף הטוב ביותר של שאר "
                    "הפרמטרים ({others}) לפי המטרה (**{dir} {goal}**, המקרה הגרוע על פני התרחישים). המחיר של אפשרות "
                    "הוא בכמה הטוב ביותר שלה גרוע מזה של האפשרות הטובה ביותר.",
        "options": "האפשרויות זו לצד זו",
        "optionsNote": "כל אפשרות של {c} (לרוחב): {goal} של הצירוף הטוב ביותר שלה בכל תרחיש - כינור, כל ריצה נקודה, הקו "
                       "הקצר הוא המקרה הגרוע - ומעליו המחיר מול האפשרות הטובה ביותר. ✗: אין צירוף שבתוך הגבולות עם האפשרות הזו; "
                       "בטבלה - הקרוב ביותר ומה הוא שובר.",
        "optBestIs": "האפשרות הטובה ביותר: **{c} = {v}** ({goal} {g}).",
        "optNoBest": "לאף אפשרות אין צירוף שבתוך כל הגבולות.",
        "optChanges": "מה עוד משתנה עם האפשרות: {list}.",
        "optSame": "הערכים הטובים ביותר של שאר הפרמטרים זהים בכל האפשרויות - רק {c} עצמו משתנה.",
        "optOption": "אפשרות", "optPrice": "מחיר", "optBestCell": "הטובה ביותר", "optBestSet": "הצירוף הטוב ביותר שלה",
        "optLimiting": "מגביל (מרווח)", "optHolding": "צירופים שבתוך הגבולות",
        "optApartNote": "כל אפשרות של {c} לפי התרחיש שבו הצירופים שלה נמדדו: הצירוף הטוב ביותר שלה שם, ★ הטוב ביותר שם. לא כולם נמדדו באותם תרחישים, "
                        "ולכן אין אפשרות שהיא הטובה ביותר על פני כולם.",
        "optApartIntro": "**{c}** היא בחירה: כל אפשרות ({vals}) נבחנה על הריצות שלה, עם הצירוף הטוב ביותר של שאר הפרמטרים ({others}) לפי המטרה "
                         "(**{dir} {goal}**).",
        "optApartIn": "{n} מתוך {of} בתוך הגבולות", "optApartAll": "{of} צירופים", "optNoValue": "אין בה {goal}", "optAt": "נמדד ב-{at}",
        "leftOut": "**{c} לא נלקח בחשבון**: כל צירוף נמדד היכן שכתוב לידו.",
        "notEverywhere": "אף צירוף לא הורץ בכל הערכים של {c}, ולכן לא ידוע אם יש אחד שמתאים לכולם.",
        "notEverywhereSome": "מבין {n} הצירופים שהורצו בכל הערכים של {c} אף אחד לא בתוך הגבולות בכולם; עוד {k} לא הורצו בכולם.",
        "insideNote": "בתוך ערך אחד של {c} הצירופים נמדדו בתרחישים שונים: הטוב ביותר של ערך הוא הטוב מבין המספרים האלה, לא על פני כל התרחישים שלו.",
        "dir_min": "הכי קטן:", "dir_max": "הכי גדול:",
        "tooMany": "ל-{c} יש {n} ערכים: יותר מדי להשוואה אחד-אחד (לכל היותר {max}).",
        "optNone": "אף צירוף לא בתוך הגבולות", "optClosest": "הקרוב ביותר: {p} - {x}", "optAxis": "{goal} (הצירוף הטוב ביותר של כל אפשרות)",
    },
}


# no scenario in the question: nothing is "the worst case over the scenarios"
FLAT: Dict[str, List[Tuple[str, str]]] = {
    "en": [(", worst case over the scenarios", ""), ("with the best worst case", "with the best of its worst value"),
           ("how far the worst case is inside", "how far the value is inside"), ("The dash is the worst case of", "The dash is the value of"), ("the dash its worst case", "the dash its value"),
           ("worst case of each value's best", "each value's best"), (", scenario by scenario", ""), (" in each scenario", ""), (", in a scenario -", " -")],
    "he": [(", המקרה הגרוע על פני התרחישים", ""), ("עם המקרה הגרוע הטוב ביותר", "שהערך הגרוע שלו הוא הטוב ביותר"),
           ("המקרה הגרוע", "הערך"), (", תרחיש אחר תרחיש", ""), (" בכל תרחיש", ""), (", בתרחיש -", " -")],
}


def called(r: Dict, lang: str) -> Dict:
    """The answer with the tables as one names them - "table design_A", never the app's own column ("_source = design_A.csv")."""
    src = (r.get("verdict") or {}).get("source")
    if not src or src != r.get("column") and src not in r.get("params", []):
        return r
    from svcore.sweep.naming import stem

    from app.sweep_decision import TABLE
    word = TABLE.get(lang, "table")
    name, val = lambda c: word if c == src else c, lambda v: stem(v) if isinstance(v, str) else v                 # noqa: E731
    pars = lambda p: None if p is None else {name(c): val(v) if c == src else v for c, v in p.items()}                # noqa: E731
    mine = r["column"] == src
    out = {**r, "column": name(r["column"]), "columns": [name(c) for c in r.get("columns") or []], "params": [name(c) for c in r["params"]], "differs": [name(c) for c in r.get("differs") or []],
           "perValue": [{**x, "value": val(x["value"]) if mine else x["value"], "bestParams": pars(x.get("bestParams"))} for x in r["perValue"]],
           "chosen": [{**c, "params": pars(c["params"]), "anchor": val(c["anchor"]) if mine else c["anchor"], "at": [{**a, "value": val(a["value"]) if mine else a["value"]} for a in c["at"]]} for c in r["chosen"]]}
    if mine:
        out.update(values=[val(v) for v in r["values"]], bestOption=val(r.get("bestOption")))
    if r.get("options"):
        out["options"] = [{**o, "value": val(o["value"]) if mine else o["value"], "top": [{**s, "params": pars(s["params"])} for s in o["top"]], **({"each": [{**e, "params": pars(e.get("params"))} for e in o["each"]]} if o.get("each") else {}),
                           "closest": o["closest"] and {**o["closest"], "params": pars(o["closest"]["params"])}} for o in r["options"]]
    return out


# no limit is set: nothing "meets the limits", nothing is broken (the last one: the ✗ explained, to the end)
NO_LIMIT: Dict[str, List[Tuple[str, str]]] = {
    "en": [("the best combination that meets the limits was", "the best combination was"), ("is the combination that meets the limits in every value with", "is the combination that ran at every value with"),
           (" that meets the limits there", ""), ("the combinations that meet the limits", "the combinations"), ("Combinations that meet the limits", "Combinations"), ("meets the limits in {h}", "ran at {h}"),
           (" that meets the limits in every value", " over every value"), (" it meets the limits in", ""), ("Meets the limits in", "Ran at"), ("Meet every condition", "Combinations")],
    "he": [("הצירוף הטוב ביותר שבתוך הגבולות,", "הצירוף הטוב ביותר,"), ("הוא הצירוף שבתוך הגבולות בכל הערכים", "הוא הצירוף שהורץ בכל הערכים"), ("הטוב ביותר שבתוך הגבולות שם", "הטוב ביותר שם"),
           ("הצירופים שבתוך הגבולות", "הצירופים"), ("צירופים שבתוך הגבולות", "צירופים"), ("בתוך הגבולות ב-{h}", "הורץ ב-{h}"), ("הטובה ביותר שבתוך הגבולות בכל הערכים", "הטובה ביותר על פני כל הערכים"),
           ("בכל ערך שהוא בתוך הגבולות בו", "בכל ערך"), ("בתוך הגבולות ב-", "הורץ ב-")],
}
BROKEN = re.compile(r"\s*\(✗[^)]*\)|\s*(?:A red outline and |מסגרת אדומה ו-)?✗(?! \{).*$")


def texts_of(lang: str, opts: Optional[Dict] = None, r: Optional[Dict] = None) -> Dict[str, str]:
    """The report's words in `lang` with the study's own over them (opts.texts[lang], or a flat {key: text}). r: the answer they are said of."""
    T = dict(S.get(lang, S["en"]))
    if r is not None and not r.get("scenarios"):
        for k, v in T.items():
            for a, b in FLAT.get(lang, FLAT["en"]):
                v = v.replace(a, b)
            T[k] = v
    if r is not None and not r.get("conditions"):
        for k, v in T.items():
            for a, b in NO_LIMIT.get(lang, NO_LIMIT["en"]):
                v = v.replace(a, b)
            T[k] = BROKEN.sub("", v)
    own = (opts or {}).get("texts") or {}
    own = own.get(lang, {}) if isinstance(own.get(lang), dict) else {k: v for k, v in own.items() if not isinstance(v, dict)}
    T.update({k: str(v) for k, v in own.items() if k in T and isinstance(v, str) and v.strip()})
    T["@lang"] = lang if lang in S else "en"            # not a word: the language, for the parts that have their own
    return T


def _fmt(v: Any) -> str:
    if v is None:
        return "–"
    return number(v) if isinstance(v, float) else str(v)


def _pct(v: Optional[float]) -> str:
    return "–" if v is None else f"{v:+.1f} %"


def _anchor_name(T: Dict[str, str], r: Dict, an: Any) -> str:
    return T["robust"] if an == "*" else f"{r['column']} = {_fmt(an)}"


def _params(p: Dict[str, Any]) -> str:
    return ", ".join(f"{k} = {_fmt(v)}" for k, v in p.items())


def _esc(s: str) -> str:
    return str(s).replace("|", "\\|")


# ----------------------------------------------------------------------------- figures
def _drawn(r: Dict, T: Dict[str, str]) -> List[Tuple[Dict, str]]:
    """The first-place sets to draw, with their names: the robust set only when no value chose it (else that value's
    name says it is the robust one too)."""
    first = [c for c in r["chosen"] if c["place"] == 1]
    if len(first) > len(SERIES) + 1:            # TR9: many combinations - the robust set and the first ones (the table has all)
        first = [c for c in first if c["anchor"] != "*"][:len(SERIES)] + [c for c in first if c["anchor"] == "*"]
    rob = next((c for c in first if c["anchor"] == "*"), None)
    out = []
    for c in first:
        if c["anchor"] == "*":
            if not any(x is not c and x["params"] == c["params"] for x in first):
                out.append((c, T["robust"]))
            continue
        name = _anchor_name(T, r, c["anchor"])
        if rob is not None and rob["params"] == c["params"]:
            name += " = " + T["robustShort"]
        out.append((c, name))
    return out


def _colour(r: Dict, an: Any) -> str:
    """A chosen set's colour: by its place among the first-place sets (the robust one in ink)."""
    if an == "*":
        return ROBUSTC
    order = list(dict.fromkeys(str(c["anchor"]) for c in r["chosen"] if c["place"] == 1 and c["anchor"] != "*"))
    try:
        return SERIES[order.index(str(an)) % len(SERIES)]
    except ValueError:
        return INK2


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def _xlabels(ax, labels: List[str], fontsize: float = 8) -> None:
    """The values under the x axis - slanted when there are many or they are long (TR9: combinations "1.2 / 5 / 20")."""
    long = len(labels) > 8 or max((len(x) for x in labels), default=0) > 10
    ax.set_xticklabels(labels, fontsize=fontsize if not long else 7, rotation=40 if long else 0, ha="right" if long else "center")


def _png(fig) -> bytes:
    if live_figure.capturing():                  # TR12: the HTML page's live copy of this figure
        return live_figure.capture(fig)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, facecolor="white")
    _pyplot().close(fig)
    return buf.getvalue()


def fig_level(r: Dict, T: Dict[str, str]) -> bytes:
    """TR10 (owner, 2026-12-06: "a chart of what the optimized output gets in every option"): the goal itself at each
    value - the band of every set that holds there (worst to best), each value's best, and each chosen set on it."""
    plt = _pyplot()
    vals = r["values"]
    xs = list(range(len(vals)))
    fig, ax = plt.subplots(figsize=(8.6, 3.8), dpi=150)
    band = [(x, pv["goalRange"]) for x, pv in zip(xs, r["perValue"]) if pv.get("goalRange")]
    for x, (lo, hi) in band:
        ax.add_patch(_patch(x - 0.32, lo, 0.64, hi - lo))
    if band:
        ax.plot([], [], "s", ms=9, color=GRID, label=_bidi(T["levelBand"]))
    # R48-C6: values in the likelihood order, not the numbers' own (2, 1, 3), are not joined - a line would read as a
    # trend that is not there; and the sets are set a little apart, so two with the same goal both show
    try:
        nums = [float(v) for v in vals]
        trend = nums == sorted(nums) or nums == sorted(nums, reverse=True)
    except (TypeError, ValueError):
        trend = False
    best = [(x, pv["best"]) for x, pv in zip(xs, r["perValue"]) if pv.get("best") is not None]
    if best:
        ax.plot([x for x, _ in best], [b for _, b in best], ls="--" if trend else "none", color=INK2, lw=1.2, marker="_",
                ms=14 if trend else 30, mew=1.5, label=_bidi(T["bestEach"]), zorder=2)
    # one line per set: the values that chose the same set share it (else they hide each other)
    groups: Dict[str, List[Tuple[Dict, str]]] = {}
    for c, name in _drawn(r, T):
        groups.setdefault(repr(sorted(c["params"].items(), key=lambda kv: kv[0])), []).append((c, name))
    k_sets = len(groups)
    for g_i, same in enumerate(groups.values()):
        c, name = same[0]
        if len(same) > 1:
            name = T["levelSame"].format(name=name, n=len(same) - 1)
        col = _colour(r, c["anchor"])
        dx = (g_i - (k_sets - 1) / 2) * min(0.08, 0.5 / max(k_sets, 1)) if k_sets > 1 else 0.0
        pts = [(float(x) + dx, a) for x, a in zip(xs, c["at"]) if a.get("ran") and a.get("goal") is not None]
        if not pts:
            continue
        ax.plot([px for px, _ in pts], [a["goal"] for _, a in pts], color=col, lw=(2.4 if c["anchor"] == "*" else 1.8) if trend else 0,
                marker=None if trend else "o", ms=0 if trend else 7, label=_bidi(name), zorder=3)
        for px, a in pts:
            if a["holds"]:
                mk, = ax.plot(px, a["goal"], "o", ms=7, color=col, mec="white", mew=1.6, zorder=4)
            else:
                mk, = ax.plot(px, a["goal"], "X", ms=9, color=FAILC, mec="white", mew=1.4, zorder=5)
                live_figure.words(mk, tips=[f"{_fmt(a['value'])}: {_fmt(a['goal'])} ✗ {T['fails']}"])
            live_figure.words(mk, set_=name)
    ax.set_xticks(xs)
    ax.set_xlim(-0.6, len(xs) - 0.4)
    ax.autoscale(axis="y")
    _xlabels(ax, [_fmt(v) for v in vals])
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    ax.set_ylabel(_bidi(T["levelAxis"].format(goal=r["goal"]["column"])), color=INK2, fontsize=9)
    _style(ax)
    n = len(ax.get_legend_handles_labels()[0])
    if n > 4:                                   # many lines: the legend under the chart, not over the points
        fig.set_size_inches(8.6, 3.8 + 0.22 * ((n + 1) // 2))
        ax.legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.34), ncol=2)
    else:
        ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.01), ncol=3, borderaxespad=0)   # above: never on the data
    ax.text(1.0, -0.16, _bidi("✗ = " + T["fails"]), transform=ax.transAxes, ha="right", fontsize=7.5, color=FAILC)
    fig.tight_layout()
    return _png(fig)


def _patch(x: float, y: float, w: float, h: float):
    from matplotlib.patches import Rectangle
    return Rectangle((x, y), w, max(h, 1e-12), facecolor=GRID, edgecolor="none", alpha=0.9, zorder=1)


def fig_goal(r: Dict, T: Dict[str, str]) -> bytes:
    """Each chosen set (first place) across the values: how much worse its goal is than the best of each value (%) -
    the goal itself moves with the value for every set alike, the difference is what tells them apart."""
    plt = _pyplot()
    vals = r["values"]
    xs = list(range(len(vals)))
    fig, ax = plt.subplots(figsize=(8.6, 3.8), dpi=150)
    ax.axhline(0, ls="--", color=INK2, lw=1.2, label=_bidi(T["bestEach"]), zorder=2)
    for c, name in _drawn(r, T):
        col = _colour(r, c["anchor"])
        pts = [(x, a) for x, a in zip(xs, c["at"]) if a.get("ran") and a.get("lossPct") is not None]
        if not pts:
            continue
        ax.plot([x for x, _ in pts], [a["lossPct"] for _, a in pts], color=col, lw=2.4 if c["anchor"] == "*" else 2,
                label=_bidi(name), zorder=3)
        for x, a in pts:
            if a["holds"]:
                ax.plot(x, a["lossPct"], "o", ms=8, color=col, mec="white", mew=2, zorder=4)
            else:
                ax.plot(x, a["lossPct"], "X", ms=10, color=FAILC, mec="white", mew=1.5, zorder=5)
    ax.set_xticks(xs)
    _xlabels(ax, [_fmt(v) for v in vals])
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    ax.set_ylabel(_bidi(T["lossAxis"].format(goal=r["goal"]["column"])), color=INK2, fontsize=9)
    _style(ax)
    ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.01), ncol=3, borderaxespad=0)   # above: never on the data
    ax.text(1.0, -0.16, _bidi("✗ = " + T["fails"]), transform=ax.transAxes, ha="right", fontsize=7.5, color=FAILC)
    fig.tight_layout()
    return _png(fig)


def fig_matrix(r: Dict, T: Dict[str, str]) -> bytes:
    """Rows: the chosen sets; columns: the values; colour: the loss % (one hue, light = no loss); failing cells hatched."""
    plt = _pyplot()
    import numpy as np
    rows = r["chosen"]
    vals = r["values"]
    m = np.full((len(rows), len(vals)), np.nan)
    for i, c in enumerate(rows):
        for j, a in enumerate(c["at"]):
            if a.get("ran") and a.get("lossPct") is not None:
                m[i, j] = max(0.0, a["lossPct"])
    tall = len(vals) > 8          # many values (owner, 2026-12-07: nothing overlaps): a row per value, a column per set
    if tall:
        m = m.T
        fig, ax = plt.subplots(figsize=(min(11, 2.6 + 1.9 * len(rows)), 0.9 + 0.3 * len(vals)), dpi=150)
    else:
        fig, ax = plt.subplots(figsize=(min(11, 2.2 + 1.5 * len(vals)), 0.9 + 0.62 * len(rows)), dpi=150)
    top = np.nanmax(m) if np.isfinite(m).any() else 1.0
    im = ax.imshow(np.nan_to_num(m, nan=0.0), cmap="Blues", vmin=0, vmax=max(top, 1e-9) * 1.4, aspect="auto")
    words = [[_anchor_name(T, r, c["anchor"]) + "\n" + T["at"].format(c=r["column"], v=_fmt(a["value"])) + "\n"
              + (_not_run(T, a) if not a.get("ran") else f"{r['goal']['column']} = {_fmt(a.get('goal'))}"
                 + (f" ({_pct(a.get('lossPct'))})" if a.get("lossPct") is not None else "")
                 + ("" if a["holds"] else " ✗ " + (r["conditions"][a["binding"]]["label"]
                                                   if a.get("binding") is not None and r["conditions"] else "")))
              for a in c["at"]] for c in rows]
    live_figure.words(im, cells=[list(x) for x in zip(*words)] if tall else words)
    if tall:
        for i, c in enumerate(rows):
            for j, a in enumerate(c["at"]):
                colr, txt = INK2, _not_run(T, a)
                if a.get("ran"):
                    colr = INK if a["holds"] else FAILC
                    txt = _fmt(a.get("goal")) + (f"  {_pct(a.get('lossPct'))}" if a["holds"] and a.get("lossPct") is not None else "")
                    if not a["holds"]:
                        col_ = r["conditions"][a["binding"]]["column"] if a.get("binding") is not None and r["conditions"] else ""
                        txt = "✗ " + _fmt(a.get("goal")) + (f"  {col_}" if col_ else "")
                        ax.add_patch(plt.Rectangle((i - 0.5, j - 0.5), 1, 1, fc="#fdecea", ec="white", lw=2, zorder=2))
                ax.text(i, j, _bidi(txt), ha="center", va="center", fontsize=7, color=colr, zorder=3)
        ax.set_yticks(range(len(vals)))
        ax.set_yticklabels([_bidi(_fmt(v)) for v in vals], fontsize=7.5)
        ax.set_ylabel(_bidi(r["column"]), color=INK2, fontsize=8.5)
        ax.set_xticks(range(len(rows)))
        ax.set_xticklabels([_bidi(_anchor_name(T, r, c["anchor"]).replace(" = ", "\n= ", 1) + (f" #{c['place']}" if r["top"] > 1 else ""))
                            for c in rows], fontsize=7.5)
        ax.xaxis.tick_top()
        ax.tick_params(length=0, colors=INK2)
        for s_ in ax.spines.values():
            s_.set_visible(False)
        fig.tight_layout()
        return _png(fig)
    for i, c in enumerate(rows):
        for j, a in enumerate(c["at"]):
            if not a.get("ran"):
                txt, colr = _not_run(T, a), INK2
            else:
                txt = _fmt(a.get("goal")) + ("\n" + _pct(a.get("lossPct")) if a.get("lossPct") is not None else "")
                colr = INK
                if not a["holds"]:
                    cond = r["conditions"][a["binding"]]["label"] if a.get("binding") is not None and r["conditions"] else ""
                    txt = "✗ " + _fmt(a.get("goal")) + ("\n" + cond if cond else "")
                    colr = FAILC
                    ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fc="#fdecea", ec="white", lw=2, zorder=2))
            ax.text(j, i, _bidi(txt), ha="center", va="center", fontsize=7.5, color=colr, zorder=3)
    ax.set_xticks(range(len(vals)))
    _xlabels(ax, [_bidi(T["at"].format(c=r["column"], v=_fmt(v))) for v in vals], fontsize=8)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([_bidi(_anchor_name(T, r, c["anchor"]) + (f" #{c['place']}" if r["top"] > 1 else "")) for c in rows], fontsize=8)
    ax.tick_params(length=0, colors=INK2)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    return _png(fig)


def fig_margins(r: Dict, T: Dict[str, str]) -> Optional[bytes]:
    """One small chart per chosen set (first place): each condition's margin (% of its limit) at each value."""
    conds = r["conditions"]
    drawn = _drawn(r, T)
    if not conds or not drawn:                            # (nothing is known to meet the limits at any value: none was chosen)
        return None
    plt = _pyplot()
    rows = [c for c, _ in drawn]
    vals = r["values"]
    n = len(rows)
    fig, axes = plt.subplots(n, 1, figsize=(8.6, 1.0 + 1.9 * n), dpi=150, sharex=True, squeeze=False)
    k = len(conds)
    w = 0.8 / k
    lo = hi = 0.0
    for c in rows:
        for a in c["at"]:
            for x in a.get("conditions") or []:
                if x.get("norm") is not None:
                    lo, hi = min(lo, x["norm"] * 100), max(hi, x["norm"] * 100)
    span = (hi - lo) or 1.0
    for ax, (c, name) in zip(axes[:, 0], drawn):
        for j, a in enumerate(c["at"]):
            for q, x in enumerate(a.get("conditions") or []):
                if x.get("norm") is None:
                    continue
                v = x["norm"] * 100
                bind = a.get("binding") == q
                bars = ax.bar(j - 0.4 + w * (q + 0.5), v, w * 0.92, color=COND_SERIES[q % len(COND_SERIES)], ec=INK if bind else "white",
                              lw=1.6 if bind else 0.6, hatch="///" if not x["ok"] else None, zorder=3)
                for b_ in bars:
                    live_figure.words(b_, tip=f"{_fmt(a['value'])} · {conds[q]['label']}: {v:+.1f} %" + ("" if x["ok"] else " ✗"),
                                      set_=name)
        ax.axhline(0, color=INK, lw=0.9, zorder=4)
        ax.set_ylim(lo - 0.08 * span, hi + 0.12 * span)
        ax.set_title(_bidi(name + "  -  " + _params(c["params"])), fontsize=8.5, color=INK, loc="left")
        _style(ax)
    ax = axes[-1, 0]
    ax.set_xticks(range(len(vals)))
    _xlabels(ax, [_fmt(v) for v in vals])
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    fig.supylabel(_bidi(T["margin"]), fontsize=8.5, color=INK2)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COND_SERIES[q % len(COND_SERIES)]) for q in range(k)]
    fig.legend(handles, [_bidi(x["label"]) for x in conds], loc="upper center", ncol=min(k, 4), frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.35 / (1.0 + 1.9 * n)))
    return _png(fig)



PIXELS = 400               # a figure's height steps: past this many runs, one dot per step that has any


def _violin(ax, x: float, ys: List[float], width: float, colour: str, fails: bool, bad=None,
            names: Optional[Sequence[str]] = None, who: str = "", where: str = "", runs_word: str = "{n}"):
    """One violin with every run on it as a dot (no run is left out of the picture); with fewer than 3 distinct
    values a violin would be a guess - the dots and a bar from the least to the most stand alone."""
    import numpy as np
    named = [(y, n) for y, n in zip(ys, names if names is not None else [""] * len(ys)) if y is not None]
    ys = [y for y, _ in named]
    if not ys:
        return
    if len(set(ys)) >= 3:
        part = ax.violinplot([ys], positions=[x], widths=width, showextrema=False)
        for b in part["bodies"]:
            b.set_facecolor(colour)
            b.set_alpha(0.28)
            b.set_edgecolor(FAILC if fails else colour)
            b.set_linewidth(1.6 if fails else 0.8)
    else:
        ax.plot([x, x], [min(ys), max(ys)], color=colour, lw=1.2, alpha=0.6)
    dots = _pixel_dots(ys)
    n = len(dots)
    if live_figure.capturing():                  # TR12: a dot's words - its value, its scenario, the runs it stands for
        if len(dots) == len(ys):
            words = [f"{where}: {_fmt(y)}" + (f" · {nm}" if nm else "") for y, nm in named]
        else:
            lo, hi = min(ys), max(ys)
            k = np.round((np.asarray(ys, float) - lo) / ((hi - lo) or 1.0) * (PIXELS - 1)).astype(int)
            cnt = dict(zip(*np.unique(k, return_counts=True)))
            words = [f"{where}: {_fmt(y)} · " + runs_word.format(n=int(cnt.get(int(round((y - lo) / ((hi - lo) or 1.0) * (PIXELS - 1))), 1)))
                     for y in dots]
    else:
        words = []
    order = np.argsort(np.argsort(dots))
    off = (order / max(n - 1, 1) - 0.5) * width * 0.35 if n > 1 else np.zeros(1)   # spread by rank: no two dots hide
    bads = np.array([bool(bad(y)) if bad else False for y in dots])
    ys_ = np.asarray(dots, float)
    for mask, col in ((~bads, colour), (bads, FAILC)):    # one call per colour (thousands of runs: not one plot each)
        if mask.any():
            sc = ax.scatter(x + off[mask], ys_[mask], s=13, color=col, edgecolors="white", linewidths=0.5, zorder=4)
            if words:
                live_figure.words(sc, tips=[w_ for w_, m_ in zip(words, mask) if m_], set_=who)


def _pixel_dots(ys: List[float], levels: int = PIXELS) -> List[float]:
    """The dots of a violin: every run when they are few; else one per occupied height step (a pixel of the picture) -
    each run's place is still marked (the least and the most exactly), none is left out, two in one pixel are one dot."""
    if len(ys) <= levels:
        return list(ys)
    import numpy as np
    a = np.asarray(ys, float)
    lo, hi = float(a.min()), float(a.max())
    if hi <= lo:
        return [lo]
    k = np.unique(np.round((a - lo) / (hi - lo) * (levels - 1)).astype(int))
    out = lo + k * (hi - lo) / (levels - 1)
    out[0], out[-1] = lo, hi
    return out.tolist()


def _groups(r: Dict, T: Dict[str, str]):
    drawn = _drawn(r, T)
    k = max(len(drawn), 1)
    w = min(0.8 / k, 0.32)
    return drawn, w, [(-0.4 + 0.8 * (q + 0.5) / k) for q in range(k)]


def _legend(fig_or_ax, r: Dict, drawn, extra=()):
    plt = _pyplot()
    hs = [plt.Rectangle((0, 0), 1, 1, fc=_colour(r, c["anchor"]), alpha=0.5) for c, _ in drawn] + [h for h, _ in extra]
    labs = [_bidi(n) for _, n in drawn] + [_bidi(t) for _, t in extra]
    return hs, labs


def fig_violins(r: Dict, T: Dict[str, str]) -> Optional[bytes]:
    """TR2: x - the column's values; at each, one violin per chosen set (colour: the value it was chosen for) of its
    goal in each scenario; the dash - the worst case of that value's own best."""
    plt = _pyplot()
    drawn, w, offs = _groups(r, T)
    if not drawn:
        return None
    vals = r["values"]
    fig, ax = plt.subplots(figsize=(8.6, 4.0), dpi=150)
    for (c, name), dx in zip(drawn, offs):
        col = _colour(r, c["anchor"])
        for j, a in enumerate(c["at"]):
            if not a.get("ran"):
                continue
            ys = a["runs"]["goal"]
            _violin(ax, j + dx, ys, w, col, not a["holds"], names=a["runs"].get("scenario"), who=name,
                    where=f"{_fmt(a['value'])} · {r['goal']['column']}", runs_word=T["runsHere"])
            if not a["holds"]:
                top = max((y for y in ys if y is not None), default=None)
                if top is not None:
                    ax.text(j + dx, top, "✗", ha="center", va="bottom", color=FAILC, fontsize=9, zorder=5)
    for j, pv in enumerate(r["perValue"]):
        if pv["best"] is not None:
            ax.plot([j - 0.45, j + 0.45], [pv["best"], pv["best"]], ls="--", color=INK2, lw=1.3, zorder=3)
    ax.set_xticks(range(len(vals)))
    _xlabels(ax, [_fmt(v) for v in vals])
    ax.set_xlim(-0.6, len(vals) - 0.4)
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    ax.set_ylabel(_bidi(r["goal"]["column"]), color=INK2, fontsize=9)
    _style(ax)
    hs, labs = _legend(ax, r, drawn, [(plt.Line2D([], [], ls="--", color=INK2, lw=1.3), T["worstBest"])])
    ax.legend(hs, labs, frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.01),
              ncol=2 if max((len(x) for x in labs), default=0) > 28 else 3, borderaxespad=0, title=_bidi(T["chosenFor"]), title_fontsize=8, alignment="left")   # above the data
    fig.tight_layout()
    return _png(fig)


def fig_constraints(r: Dict, T: Dict[str, str]) -> Optional[bytes]:
    """TR2: one chart per condition - its value in each run of each chosen set at each value, against the limit."""
    conds = r["conditions"]
    drawn, w, offs = _groups(r, T)
    if not conds or not drawn:
        return None
    import operator
    plt = _pyplot()
    vals = r["values"]
    n = len(conds)
    fig, axes = plt.subplots(n, 1, figsize=(8.6, 1.0 + 2.3 * n), dpi=150, sharex=True, squeeze=False)
    ops = {"<=": operator.gt, "<": operator.ge, ">=": operator.lt, ">": operator.le}
    for q, (ax, cd) in enumerate(zip(axes[:, 0], conds)):
        lim = cd.get("limit")
        past = (lambda y, o=ops.get(cd.get("op") or ""), L=lim: o is not None and L is not None and o(y, L))
        for (c, name), dx in zip(drawn, offs):
            col = _colour(r, c["anchor"])
            for j, a in enumerate(c["at"]):
                if not a.get("ran"):
                    continue
                ys = [y for y in a["runs"]["conditions"][q] if y is not None]
                _violin(ax, j + dx, a["runs"]["conditions"][q], w, col, not a["conditions"][q]["ok"], past,
                        names=a["runs"].get("scenario"), who=name, where=f"{_fmt(a['value'])} · {cd['column']}",
                        runs_word=T["runsHere"])
                if not ys:
                    continue
                k = sum(1 for y in ys if past(y))
                top = max(ys)
                crowded = len(vals) * len(drawn) > 12            # no room for words: the mark alone (the tip has them)
                label = ("" if crowded else (f"{k}/{len(ys)}" if k else "")) + (" ▲" if a.get("binding") == q else "")
                if label:
                    ax.text(j + dx, top, _bidi(label.strip()), ha="center", va="bottom", fontsize=6.5,
                            color=FAILC if k else INK, zorder=5)
        if lim is not None:
            ax.axhline(lim, ls="--", color=FAILC, lw=1.2, zorder=2)
        ax.set_title(_bidi(cd["label"]), fontsize=8.5, color=INK, loc="left")
        ax.margins(y=0.15)
        _style(ax)
    ax = axes[-1, 0]
    ax.set_xticks(range(len(vals)))
    _xlabels(ax, [_fmt(v) for v in vals])
    ax.set_xlim(-0.6, len(vals) - 0.4)
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    hs, labs = _legend(fig, r, drawn, [(plt.Line2D([], [], ls="--", color=FAILC, lw=1.2), T["limit"]),
                                        (plt.Line2D([], [], ls="", marker="o", color=FAILC, ms=4), T["beyond"])])
    fig.legend(hs, labs, loc="upper center", ncol=min(len(labs), 4), frameon=False, fontsize=8)
    top_in = 0.55 if len(labs) > 4 else 0.35
    fig.tight_layout(rect=(0, 0, 1, 1 - top_in / (1.0 + 2.3 * n)))
    return _png(fig)



def _axes(r: Dict) -> List[str]:
    """The parallel plot's axes: the parameters (TR6: robustness is about them), the column studied, the scenarios, the
    conditions' columns, the goal."""
    out: List[str] = []
    for c in [*r["params"], r["column"], *r.get("scenarios", []), *[x["column"] for x in r["conditions"]], r["goal"]["column"]]:
        if c and c not in out:
            out.append(c)
    return out


def colour_label(r: Dict, T: Dict[str, str], colour: Optional[str]) -> str:
    key = colour or r["goal"]["column"]
    return T["rank"] if key == "#rank" else key


def parallel_runs(r: Dict, colour: Optional[str] = None) -> Tuple[List[str], List[Tuple[Dict, List[Dict[str, Any]]]]]:
    """Each drawn set's runs at every value as rows {axis: value, "#colour": number or None} (the report and tests)."""
    axes = _axes(r)
    key = colour or r["goal"]["column"]
    conds = {x["column"]: q for q, x in enumerate(r["conditions"])}
    out = []
    for c in [c for c in r["chosen"] if c["place"] == 1]:
        rows = []
        for a in c["at"]:
            if not a.get("ran"):
                continue
            ru = a["runs"]
            for k in range(len(ru["scenario"])):
                row: Dict[str, Any] = {}
                for ax in axes:
                    if ax in c["params"]:
                        row[ax] = c["params"][ax]
                    elif ax == r["column"]:
                        row[ax] = a["value"]
                    elif ax == r["goal"]["column"]:
                        row[ax] = ru["goal"][k]
                    elif ax in conds:
                        row[ax] = ru["conditions"][conds[ax]][k]
                    else:
                        row[ax] = (ru.get("values") or {}).get(ax, [None] * (k + 1))[k]
                if key == "#rank":
                    row["#colour"] = a.get("rank")
                elif key == r["column"]:
                    row["#colour"] = a["value"]
                else:
                    v = row.get(key, (ru.get("values") or {}).get(key, [None] * (k + 1))[k])
                    row["#colour"] = v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
                rows.append(row)
        out.append((c, rows))
    return axes, out


def _parallel_cols(r: Dict, colour: Optional[str] = None) -> Tuple[List[str], List[Tuple[Dict, Dict[str, List[Any]]]]]:
    """parallel_runs as columns: {axis: every run's value, "#colour": ...} per set - the same values, without a dict
    per run (a big table's millions of runs: the picture)."""
    axes = _axes(r)
    key = colour or r["goal"]["column"]
    conds = {x["column"]: q for q, x in enumerate(r["conditions"])}
    out = []
    for c in [c for c in r["chosen"] if c["place"] == 1]:
        cols: Dict[str, List[Any]] = {ax: [] for ax in [*axes, "#colour"]}
        for a in c["at"]:
            if not a.get("ran"):
                continue
            ru = a["runs"]
            n = len(ru["scenario"])
            vals = ru.get("values") or {}
            for ax in axes:
                if ax in c["params"]:
                    cols[ax] += [c["params"][ax]] * n
                elif ax == r["column"]:
                    cols[ax] += [a["value"]] * n
                elif ax == r["goal"]["column"]:
                    cols[ax] += list(ru["goal"])
                elif ax in conds:
                    cols[ax] += list(ru["conditions"][conds[ax]])
                else:
                    cols[ax] += list(vals.get(ax) or [None] * n)
            if key == "#rank":
                cols["#colour"] += [a.get("rank")] * n
            elif key == r["column"]:
                cols["#colour"] += [a["value"]] * n
            else:
                src = cols[key][-n:] if key in axes and n else (vals.get(key) or [None] * n)
                cols["#colour"] += [v if isinstance(v, (int, float)) and not isinstance(v, bool) else None for v in src]
        if cols["#colour"]:
            out.append((c, cols))
    return axes, out


DENSE_LINES = 3000          # past this many runs in one parallel plot: density per pixel (each run counted in its pixels)


def _density(axp, Y, C, norm, cmap, rows: int = 300, per_gap: int = 90) -> None:
    """The parallel plot of many runs as an image: each pixel's count of the lines through it (opacity, log) and their
    mean colour; a run with no colour value counts grey. Every run is in the picture (CLAUDE.md: density per pixel)."""
    import numpy as np
    n_ax = Y.shape[1]
    if n_ax < 2:
        return
    W = per_gap * (n_ax - 1)
    cnt = np.zeros((rows, W))
    csum = np.zeros((rows, W))
    gcnt = np.zeros((rows, W))
    t = np.linspace(0, 1, per_gap, endpoint=False)
    has_c = ~np.isnan(C)
    cv = norm(np.nan_to_num(C))
    cv = np.asarray(cv, float)
    for g in range(n_ax - 1):
        y0, y1 = Y[:, g], Y[:, g + 1]
        ok = ~(np.isnan(y0) | np.isnan(y1))
        yy = y0[ok, None] + (y1[ok] - y0[ok])[:, None] * t                   # (runs, columns) on 0..1
        yi = np.clip(np.round((yy + 0.08) / 1.16 * (rows - 1)), 0, rows - 1).astype(int)   # the axes' -0.08..1.08
        cell = yi * W + (g * per_gap + np.arange(per_gap))                    # each line's pixel in every column
        c_ok = has_c[ok]
        size = rows * W                       # bincount: the same sums as np.add.at, many times faster
        cnt += np.bincount(cell[c_ok].ravel(), minlength=size).reshape(rows, W)
        csum += np.bincount(cell[c_ok].ravel(), weights=np.repeat(cv[ok][c_ok], per_gap), minlength=size).reshape(rows, W)
        gcnt += np.bincount(cell[~c_ok].ravel(), minlength=size).reshape(rows, W)
    tot = cnt + gcnt
    img = np.zeros((rows, W, 4))
    mean = np.divide(csum, cnt, out=np.zeros_like(csum), where=cnt > 0)
    img[...] = cmap(mean)
    grey = (cnt == 0) & (gcnt > 0)
    img[grey, :3] = 0.69
    top = np.log1p(tot.max()) or 1.0
    img[..., 3] = np.where(tot > 0, 0.25 + 0.75 * np.log1p(tot) / top, 0.0)
    axp.imshow(img, origin="lower", extent=(0, n_ax - 1, -0.08, 1.08), aspect="auto", interpolation="nearest", zorder=3)


def _value_at(sc: Tuple, y: float) -> str:
    """A parallel axis's value at height y (0..1) - the inverse of the axis's scale."""
    if sc[0] == "num":
        return _fmt(sc[1] + y * (sc[2] - sc[1]))
    cats = sc[1]
    return str(cats[int(round(y * max(len(cats) - 1, 1)))]) if cats else ""


def fig_parallel(r: Dict, T: Dict[str, str], colour: Optional[str] = None) -> Optional[bytes]:
    """TR3: one parallel plot per chosen set (first place) - its runs at every value, one line each, through the same
    axes on the same scales; colour: the rank of the set at that value, or a column (viridis, one scale for all)."""
    import numpy as np
    axes, sets = _parallel_cols(r, colour)
    names = {id(c): n for c, n in _drawn(r, T)}
    sets = [(c, cols) for c, cols in sets if id(c) in names]
    if not sets or len(axes) < 2:
        return None
    plt = _pyplot()
    from matplotlib import cm, colors as mcolors
    scale: Dict[str, Any] = {}
    for ax in axes:                       # one scale per axis for every set: numbers min..max, text in order
        vs = [v for _, cols in sets for v in cols[ax] if v is not None]
        if vs and all(type(v) in (int, float) or (isinstance(v, (int, float)) and not isinstance(v, bool)) for v in vs):
            lo, hi = float(min(vs)), float(max(vs))
            lim = next((x["limit"] for x in r["conditions"] if x["column"] == ax and x.get("limit") is not None), None)
            if lim is not None:
                lo, hi = min(lo, lim), max(hi, lim)
            scale[ax] = ("num", lo, hi if hi > lo else lo + 1)
        else:
            cats = list(dict.fromkeys(str(v) for v in vs)) or [""]
            if ax == r["column"]:
                cats = [str(v) for v in r["values"]]
            scale[ax] = ("cat", cats)

    def _positions(sc: Tuple, vs: List[Any]):      # one axis for every run at once: pos() on a column
        if sc[0] == "num":
            a = np.array([np.nan if v is None else v for v in vs], float)
            return (a - sc[1]) / (sc[2] - sc[1])
        at = {cat: i_ / max(len(sc[1]) - 1, 1) for i_, cat in enumerate(sc[1])}
        return np.array([np.nan if v is None else at.get(str(v), np.nan) for v in vs], float)

    def pos(ax: str, v: Any) -> Optional[float]:
        if v is None:
            return None
        sc = scale[ax]
        if sc[0] == "num":
            return (float(v) - sc[1]) / (sc[2] - sc[1])
        cats = sc[1]
        return (cats.index(str(v)) / max(len(cats) - 1, 1)) if str(v) in cats else None

    cv = [v for _, cols in sets for v in cols["#colour"] if v is not None]
    rank = (colour == "#rank")
    norm = mcolors.Normalize(vmin=min(cv) if cv else 0, vmax=max(cv) if cv else 1)
    import matplotlib
    cmap = matplotlib.colormaps["viridis_r" if rank else "viridis"]
    n = len(sets)
    H = 0.9 + 2.3 * n
    fig, grid = plt.subplots(n, 1, figsize=(8.6, H), dpi=150, squeeze=False)
    fig.subplots_adjust(left=0.03, right=0.86, top=1 - 0.95 / H, bottom=0.15 / H, hspace=0.78)
    xs = list(range(len(axes)))
    for k, ((c, cols), axp) in enumerate(zip(sets, grid[:, 0])):
        for x, ax in zip(xs, axes):
            axp.axvline(x, color=GRID, lw=1, zorder=1)
            q = next((q for q, cd in enumerate(r["conditions"]) if cd["column"] == ax), None)
            y = pos(ax, r["conditions"][q].get("limit")) if q is not None else None
            if q is not None and y is not None:
                cd = r["conditions"][q]
                bad_up = cd.get("op") in ("<=", "<")
                axp.add_patch(plt.Rectangle((x - 0.08, y if bad_up else 0), 0.08, (1 - y) if bad_up else y,
                                            fc=FAILC, alpha=0.10, lw=0, zorder=1))
                axp.plot([x - 0.12, x], [y, y], color=FAILC, lw=2, zorder=5)   # left of the axis: its numbers are right
        # one collection of lines (thousands of runs: not a plot call each); runs on the same pixels at every axis and
        # of the same colour are one line - every run still draws where it goes (owner, 2026-12-06: an 800 MB table)
        from matplotlib.collections import LineCollection
        C = np.array([np.nan if v is None else float(v) for v in cols["#colour"]], float)
        # the best first (drawn last, on top): colour high to low (the rank low to high), runs with no colour last
        order = np.argsort(np.where(np.isnan(C), np.inf, C if rank else -C), kind="stable")
        Y = np.column_stack([_positions(scale[ax], cols[ax]) for ax in axes])[order]
        C = C[order]
        if len(Y) > PIXELS:
            Q = np.column_stack([np.where(np.isnan(Y), -1, np.round(Y * PIXELS)),
                                 np.where(np.isnan(C), -1, np.round(norm(np.nan_to_num(C)) * 64))])
            _, first = np.unique(Q, axis=0, return_index=True)
            keep = np.sort(first)
            Y, C = Y[keep], C[keep]
        if len(Y) > DENSE_LINES:
            _density(axp, Y, C, norm, cmap)
            Y = Y[:0]
            C = C[:0]
        rgba = cmap(norm(np.nan_to_num(C)))
        for dash in (True, False):
            sel = np.flatnonzero(np.isnan(C) == dash)[::-1]       # the best drawn last, on top
            if not len(sel):
                continue
            segs = [[(x, y) for x, y in zip(xs, Y[i]) if not np.isnan(y)] for i in sel]
            paint = ["#b0b0b0"] * len(sel) if dash else rgba[sel]
            lw = 1.3 if len(Y) < 2000 else 0.6
            lc = LineCollection(segs, colors=paint, linewidths=lw, alpha=0.85,
                                linestyles=(0, (3, 2)) if dash else "solid", zorder=3)
            if live_figure.capturing():          # TR12: a line's words - its run on every axis
                live_figure.words(lc, tips=["\n".join(f"{ax}: {_value_at(scale[ax], Y[i][q])}" for q, ax in enumerate(axes)
                                                       if not np.isnan(Y[i][q])) for i in sel], set_=names[id(c)])
            axp.add_collection(lc)
        axp.set_xlim(-0.35, len(axes) - 0.65)
        axp.set_ylim(-0.08, 1.08)
        axp.set_yticks([])
        for s_ in axp.spines.values():
            s_.set_visible(False)
        axp.set_title(_bidi(names[id(c)] + "  -  " + _params(c["params"])), fontsize=8.5, color=INK, loc="left")
        axp.set_xticks(xs)
        axp.xaxis.tick_top()              # the axes' names over every plot (owner: each plot read alone)
        # names that would touch their neighbours (owner, 2026-12-07: nothing overlaps): shortened, on two rows
        # R48-C3: every name whole - broken into lines, every other one lifted by its lines when they would touch
        from app.reportparts_base import axis_names
        room = 8.6 * 0.83 * 72 / max(len(axes), 1) / 4.3          # about how many characters fit under one axis
        shown_names = axis_names(axes, room)
        axp.set_xticklabels(["\n".join(_bidi(x) for x in a.split("\n")) for a in shown_names], fontsize=7.5, color=INK2,
                            linespacing=1.1, va="bottom")
        tall = max(a.count("\n") for a in shown_names) + 1
        axp.set_title(_bidi(names[id(c)] + "  -  " + _params(c["params"])), fontsize=8.5, color=INK, loc="left",
                      pad=10 + 9.5 * tall)
        axp.tick_params(length=0)
        for x, ax in zip(xs, axes):       # each axis's ends (the same on every plot)
            sc = scale[ax]
            if sc[0] == "num":            # R48-C6: round numbers along the axis, not its raw ends
                from app.reportparts_base import fmt_column, nice_ticks
                tk = nice_ticks(float(sc[1]), float(sc[2])) if sc[2] > sc[1] else [float(sc[1])]
                for t_, txt in zip(tk, fmt_column(tk)):
                    axp.text(x + 0.04, (t_ - sc[1]) / ((sc[2] - sc[1]) or 1.0), txt, fontsize=6.5, color=INK2, va="center", bbox=LABEL_BOX, zorder=6)
            else:                         # at most ~8 names on an axis, evenly (the first and the last always)
                cats = sc[1]
                step = max(1, int(np.ceil(len(cats) / 8)))
                show = sorted(set(range(0, len(cats), step)) | {len(cats) - 1})
                if len(show) > 1 and show[-1] - show[-2] < step:
                    show.pop(-2)
                for i_ in show:
                    axp.text(x + 0.04, i_ / max(len(cats) - 1, 1), _bidi(cats[i_]), fontsize=6.5, color=INK2, va="center",
                             bbox=LABEL_BOX, zorder=6)
    sm = cm.ScalarMappable(norm=norm, cmap=cmap)
    cax = fig.add_axes((0.89, 0.15 / H + 0.1, 0.018, 1 - 0.9 / H - 0.2))
    bar = fig.colorbar(sm, cax=cax)
    bar.set_label(_bidi(colour_label(r, T, colour)), fontsize=8, color=INK2)
    bar.ax.tick_params(labelsize=7, colors=INK2)
    if rank:
        bar.ax.invert_yaxis()
    return _png(fig)


MAX_LIVE = 30000           # runs a saved page's live parallel plot carries (past it: the picture only)


def parallel_data(r: Dict, T: Dict[str, str], colour: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """TR4: what the page's own parallel plot draws (the report's HTML): the axes, the limits, every drawn set's runs
    with every column (the colour and the filters are chosen on the page)."""
    names = {id(c): n for c, n in _drawn(r, T)}
    if sum(len(a["runs"]["scenario"]) for c in r["chosen"] if c["place"] == 1 and id(c) in names
           for a in c["at"] if a.get("ran")) > MAX_LIVE:
        return None                     # a big table: the page keeps the picture (every run in it), not a live copy
    axes, sets = parallel_runs(r, colour)
    out: List[Dict[str, Any]] = []
    for c, rows in sets:
        if id(c) not in names or not rows:
            continue
        runs: List[Dict[str, Any]] = []
        k = 0
        for a in c["at"]:
            if not a.get("ran"):
                continue
            ru = a["runs"]
            for j, sc in enumerate(ru["scenario"]):
                v = dict(rows[k])
                v.pop("#colour", None)
                for col, vals in (ru.get("values") or {}).items():
                    v.setdefault(col, vals[j])
                v["#rank"] = a.get("rank")
                v["#label"] = f"{r['column']} = {_fmt(a['value'])} · {sc}"
                runs.append(v)
                k += 1
        out.append({"name": names[id(c)], "params": _params(c["params"]), "colour": _colour(r, c["anchor"]), "runs": runs})
    if not out:
        return None
    every: List[Dict[str, Any]] = [v for s_ in out for v in s_["runs"]]
    numeric = [col for col in [*axes, *r.get("outputs", [])] if any(isinstance(v.get(col), (int, float)) and not isinstance(v.get(col), bool) for v in every)]
    every_d = None
    ev = r.get("every")
    if ev and ev.get("runs"):
        chosen = {_key_of(c["params"]) for c, _ in sets if id(c) in names}
        rows_e = []
        for v in ev["runs"]:
            row = dict(v)
            row["#chosen"] = _key_of({p_: v.get(p_) for p_ in r["params"]}) in chosen
            row["#label"] = f"{_params({p_: v.get(p_) for p_ in r['params']})} · {r['column']} = {_fmt(v.get(r['column']))}"
            rows_e.append(row)
        # REV B6: by columns - the names once, not again in each of the table's runs (a third of the page's data);
        # the page makes the runs back (every value kept)
        cols = list(dict.fromkeys(k for row in rows_e for k in row))
        every_d = {"cols": cols, "rows": [[row.get(k) for k in cols] for row in rows_e]}
        numeric = list(dict.fromkeys([*numeric, *[c_ for c_ in ev.get("columns", []) if any(
            isinstance(x.get(c_), (int, float)) and not isinstance(x.get(c_), bool) for x in ev["runs"][:200])]]))
    return {"axes": axes, "params": r["params"], "every": every_d, "column": r["column"], "values": [str(v) for v in r["values"]],
            "limits": {x["column"]: {"limit": x["limit"], "op": x.get("op")} for x in r["conditions"] if x.get("limit") is not None},
            "colours": ["#rank", *dict.fromkeys(numeric)], "colour": colour or r["goal"]["column"], "sets": out,
            "words": {k: T[k] for k in ("colourBy", "rankShort", "reset", "shown", "sets_shown", "filterHint", "limit",
                                        "modeChosen", "modeEvery", "setsKept", "show")}}


def _key_of(p: Dict[str, Any]) -> str:
    return json.dumps([_fmt(v) for v in p.values()])


_WIDGET = r"""<div class="svx-par" id="svx-par"><style>
.svx-par{font:13px/1.4 system-ui,sans-serif;margin:8px 0}.svx-par .bar{display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center;margin:4px 0}
.svx-par .hint{color:#666;font-size:12px}.svx-par figure{margin:6px 0 12px;border:1px solid #e3e6ea;border-radius:6px;padding:6px}
.svx-par figcaption{font-size:12.5px;display:flex;gap:6px;align-items:center}.svx-par figcaption i{width:10px;height:10px;display:inline-block;border-radius:2px;opacity:.7}
.svx-par svg{width:100%;height:auto;display:block;direction:ltr}.svx-par .ax{stroke:#d0d4da}.svx-par .nm{font-size:11px;fill:#444}
.svx-par .tk{font-size:9.5px;fill:#777}.svx-par .ln{fill:none;stroke-width:1.4;opacity:.9}.svx-par .ln.off{stroke:#d9d9d9!important;opacity:.45;stroke-width:1}
.svx-par .ln.none{stroke:#9a9a9a;stroke-dasharray:4 3}.svx-par .br{fill:#257de0;opacity:.15;stroke:#257de0}.svx-par .hit{fill:transparent;cursor:ns-resize}
.svx-par .lim{stroke:#c62828;stroke-width:2.5}.svx-par .past{fill:#c62828;opacity:.1}.svx-par .ramp{width:110px;height:9px;display:inline-block;border-radius:2px}
@media print{.svx-par{display:none}.svx-par+p img,.svx-par~.svx-png{display:block!important}}
</style><div class="bar"><label class="md">__SHOW__ <select class="mode"></select></label><label>__COLOURBY__ <select class="cb"></select></label><span class="lg"></span>
<span class="sets"></span><button type="button" class="rs">__RESET__</button><button type="button" class="un" disabled title="__UNDOTIP__">&#8630; __UNDO__</button><button type="button" class="re" disabled title="__REDOTIP__">__REDO__ &#8631;</button><b class="cnt"></b></div><div class="hint">__HINT__</div><div class="plots"></div>
<script type="application/json" class="data">__DATA__</script><script>(function(){
var root=document.getElementById('svx-par'),D=JSON.parse(root.querySelector('.data').textContent),W=D.words;
if(D.every&&D.every.cols){var EC=D.every.cols;D.every={runs:D.every.rows.map(function(r){var o={};EC.forEach(function(c,i){o[c]=r[i]});return o})};}
var png=root.nextElementSibling;if(png&&png.querySelector&&png.querySelector('img')){png.classList.add('svx-png');png.style.display='none';}
var VIR=[[68,1,84],[59,82,139],[33,145,140],[94,201,98],[253,231,37]];
function ramp(t){if(!isFinite(t))return'#999';t=Math.max(0,Math.min(1,t))*(VIR.length-1);var i=Math.min(VIR.length-2,Math.floor(t)),f=t-i,c=VIR[i].map(function(a,k){return Math.round(a+(VIR[i+1][k]-a)*f)});return'rgb('+c+')';}
var every=[];D.sets.forEach(function(s){s.runs.forEach(function(r){every.push(r)})});if(D.every)D.every.runs.forEach(function(r){every.push(r)});
var mode='chosen',md=root.querySelector('.mode');if(D.every){[['chosen',W.modeChosen],['every',W.modeEvery]].forEach(function(m){var o=document.createElement('option');o.value=m[0];o.textContent=m[1];md.appendChild(o)});md.onchange=function(){step();mode=md.value;setsEl.style.display=mode==='every'?'none':'';draw()};}else root.querySelector('.md').style.display='none';
function pk(r){return JSON.stringify(D.params.map(function(p){return r[p]}))}
var sc={};D.axes.forEach(function(ax){var vs=every.map(function(r){return r[ax]}).filter(function(v){return v!==null&&v!==undefined});
 if(vs.length&&vs.every(function(v){return typeof v==='number'})){var L=D.limits[ax];if(L)vs.push(L.limit);var lo=Math.min.apply(0,vs),hi=Math.max.apply(0,vs);sc[ax]={num:1,lo:lo,hi:hi>lo?hi:lo+1};}
 else{var cats=ax===D.column?D.values:[];vs.forEach(function(v){if(cats.indexOf(String(v))<0)cats.push(String(v))});sc[ax]={num:0,cats:cats};}});
function pos(ax,v){if(v===null||v===undefined)return null;var s=sc[ax];if(s.num)return typeof v==='number'?(v-s.lo)/(s.hi-s.lo):null;var i=s.cats.indexOf(String(v));return i<0?null:i/Math.max(1,s.cats.length-1);}
function fmt(v){if(typeof v!=='number')return String(v);var a=Math.abs(v);return a&&(a>=1e6||a<1e-3)?v.toPrecision(3):String(+v.toPrecision(4));}
var W0=760,H0=210,PL=34,PR=56,PT=40,PB=10,n=D.axes.length,flt={},on=D.sets.map(function(){return true}),colour=D.colour;
var HC=H0;function X(i){return PL+(n===1?.5:i/(n-1))*(W0-PL-PR)}function Y(u){return PT+(1-u)*(HC-PT-PB)}
// R48-C3: every axis name whole and apart - two rows (every other one lifted) when one is wider than its room, a name
// still too wide broken at "_" / " " near its middle; the top margin grows to hold them
var ROOM=(W0-PL-PR)/Math.max(n-1,1)/6.2,STAG=D.axes.some(function(a){return a.length>ROOM});
var NAMES=D.axes.map(function(a){if(a.length<=(STAG?2*ROOM:ROOM))return[a];var b=-1,bd=1e9;for(var k=1;k<a.length-1;k++)if('_ /'.indexOf(a[k])>=0&&Math.abs(a.length/2-k)<bd){bd=Math.abs(a.length/2-k);b=k}return b<0?[a]:[a.slice(0,b+1).trim(),a.slice(b+1).trim()]});
var NL=Math.max.apply(null,NAMES.map(function(l){return l.length}));PT=14+12*NL*(STAG?2:1);
// R48-C6: round numbers along a numeric axis (steps of 1, 2, 2.5, 5 times a power of ten)
function nice(lo,hi){if(!(hi>lo))return[lo];var raw=(hi-lo)/4,m=Math.pow(10,Math.floor(Math.log10(raw))),st=[1,2,2.5,5,10].map(function(k){return k*m}).filter(function(v){return v>=raw})[0],o=[];for(var t=Math.ceil(lo/st-1e-9)*st;t<=hi+1e-9*st;t+=st)o.push(+t.toPrecision(12));return o}
var cb=root.querySelector('.cb');D.colours.forEach(function(c){var o=document.createElement('option');o.value=c;o.textContent=c==='#rank'?W.rankShort:c;cb.appendChild(o)});cb.value=colour;
cb.onchange=function(){step();colour=cb.value;draw()};
var setsEl=root.querySelector('.sets');setsEl.textContent=W.sets_shown+': ';D.sets.forEach(function(s,k){var l=document.createElement('label'),i=document.createElement('input');i.type='checkbox';i.checked=true;
 i.onchange=function(){step();on[k]=i.checked;draw()};l.appendChild(i);l.appendChild(document.createTextNode(' '+s.name+'  '));setsEl.appendChild(l)});
root.querySelector('.rs').onclick=function(){if(!Object.keys(flt).length)return;step();flt={};draw()};
// C2 (owner: every page that lets the reader change something has Undo / Redo, as the decision page): a step is the
// filters, the mode, the colour and the sets shown before a change; Ctrl+Z / Ctrl+Y while no field is typed in
var H={u:[],r:[]},unB=root.querySelector('.un'),reB=root.querySelector('.re');
function snap(){return JSON.stringify({flt:flt,mode:mode,colour:colour,on:on})}
function btns(){unB.disabled=!H.u.length;reB.disabled=!H.r.length}
function step(s){H.u.push(s||snap());if(H.u.length>200)H.u.shift();H.r=[];btns()}
function put(s){var o=JSON.parse(s);flt=o.flt;mode=o.mode;colour=o.colour;on=o.on;if(D.every)md.value=mode;cb.value=colour;
 setsEl.style.display=mode==='every'?'none':'';setsEl.querySelectorAll('input').forEach(function(i,k){i.checked=on[k]});draw()}
function travel(a,b){if(!a.length)return;b.push(snap());put(a.pop());btns()}
unB.onclick=function(){travel(H.u,H.r)};reB.onclick=function(){travel(H.r,H.u)};
document.addEventListener('keydown',function(e){if(!(e.ctrlKey||e.metaKey)||e.altKey)return;var tg=e.target;
 if(tg&&(tg.tagName==='TEXTAREA'||(tg.tagName==='INPUT'&&/^(text|number|search)$/.test(tg.type))||tg.isContentEditable))return;
 var k=e.key.toLowerCase();if(k==='z'&&!e.shiftKey){e.preventDefault();travel(H.u,H.r)}else if(k==='y'||(k==='z'&&e.shiftKey)){e.preventDefault();travel(H.r,H.u)}});
window.__svxPar={undo:function(){travel(H.u,H.r)},redo:function(){travel(H.r,H.u)},state:function(){return JSON.parse(snap())},history:function(){return{undo:H.u.length,redo:H.r.length}}};
function keep(r){for(var ax in flt){var u=pos(ax,r[ax]);if(u===null||u<flt[ax][0]||u>flt[ax][1])return false}return true}
var NS='http://www.w3.org/2000/svg';function el(t,a,p){var e=document.createElementNS(NS,t);for(var k in a)e.setAttribute(k,a[k]);if(p)p.appendChild(e);return e}
function figs(){return mode==='every'?[{name:W.modeEvery,params:'',colour:'#888',runs:D.every.runs,all:1}]:D.sets.filter(function(s,k){return on[k]})}
function draw(){var plots=root.querySelector('.plots');plots.innerHTML='';
 var cv=[];figs().forEach(function(s){s.runs.forEach(function(r){var v=r[colour];if(typeof v==='number'&&keep(r))cv.push(v)})});
 var lo=cv.length?Math.min.apply(0,cv):0,hi=cv.length?Math.max.apply(0,cv):1,rank=colour==='#rank';
 function tc(v){var u=hi>lo?(v-lo)/(hi-lo):.5;return rank?1-u:u}
 var g=rank?'linear-gradient(90deg,'+VIR.slice().reverse().map(function(c){return'rgb('+c+')'})+')':'linear-gradient(90deg,'+VIR.map(function(c){return'rgb('+c+')'})+')';
 root.querySelector('.lg').innerHTML=(rank?W.rankShort:colour)+': <span dir="ltr">'+fmt(lo)+' <i class="ramp" style="background:'+g+'"></i> '+fmt(hi)+'</span> &nbsp; <span style="color:#c62828">▬</span> '+W.limit;
 var shown=0,all=0,keys={},kept={};
 figs().forEach(function(s){var f=document.createElement('figure'),c=document.createElement('figcaption');
  c.innerHTML='<i style="background:'+s.colour+'"></i><b></b> <span></span>';c.querySelector('b').textContent=s.name;c.querySelector('span').textContent=s.params?'('+s.params+')':'';f.appendChild(c);
  HC=s.all?H0+60:H0;var svg=el('svg',{viewBox:'0 0 '+W0+' '+HC,role:'img'},f);
  D.axes.forEach(function(ax,i){var x=X(i);el('line',{class:'ax',x1:x,x2:x,y1:Y(0),y2:Y(1)},svg);
   var nl=NAMES[i],lift=STAG&&i%2?NL:0;nl.forEach(function(line,k){var t=el('text',{class:'nm',x:x,y:PT-8-12*(lift+nl.length-1-k),'text-anchor':i===0?'start':i===n-1?'end':'middle'},svg);t.textContent=line;if(k===0){var tt_=el('title',{},t);tt_.textContent=ax}});
   var s_=sc[ax];if(s_.num){nice(s_.lo,s_.hi).forEach(function(v){var u=pos(ax,v);if(u===null)return;var tt=el('text',{class:'tk',x:x+4,y:Y(u)+3},svg);tt.textContent=fmt(v)})}
   else{var ends=s_.cats;ends.forEach(function(e,j){var tt=el('text',{class:'tk',x:x+4,y:Y(ends.length===1?.5:j/(ends.length-1))+3},svg);tt.textContent=e})}
   var L=D.limits[ax];if(L){var y=pos(ax,L.limit),up=L.op==='<='||L.op==='<';el('rect',{class:'past',x:x-5,width:10,y:up?Y(1):Y(y),height:Math.max(0,up?Y(y)-Y(1):Y(0)-Y(y))},svg);el('line',{class:'lim',x1:x-8,x2:x+8,y1:Y(y),y2:Y(y)},svg);}
  });
  var rows=s.runs.slice().sort(function(a,b){var ka=keep(a),kb=keep(b);if(ka!==kb)return ka?1:-1;if(!!a['#chosen']!==!!b['#chosen'])return a['#chosen']?1:-1;var va=a[colour],vb=b[colour];if(typeof va!=='number')return-1;if(typeof vb!=='number')return 1;return tc(va)-tc(vb)});
  rows.forEach(function(r){all++;var ok=keep(r);if(ok)shown++;if(s.all){keys[pk(r)]=1;if(ok)kept[pk(r)]=1;}var d='',q=0;D.axes.forEach(function(ax,i){var u=pos(ax,r[ax]);if(u===null)return;d+=(q++?'L':'M')+X(i)+' '+Y(u)});
   var v=r[colour],has=typeof v==='number',p=el('path',{d:d,class:'ln'+(ok?'':' off')+(has?'':' none')},svg);if(has&&ok)p.style.stroke=ramp(tc(v));if(r['#chosen']&&ok)p.style.strokeWidth='3';else if(s.all)p.style.strokeWidth='1';
   var ti=el('title',{},p);ti.textContent=r['#label']+(has?' · '+(rank?W.rankShort:colour)+' = '+fmt(v):'')});
  D.axes.forEach(function(ax,i){var x=X(i);if(flt[ax])el('rect',{class:'br',x:x-7,width:14,y:Y(flt[ax][1]),height:Y(flt[ax][0])-Y(flt[ax][1])},svg);
   var h=el('rect',{class:'hit',x:x-12,width:24,y:Y(1)-4,height:Y(0)-Y(1)+8},svg);
   h.addEventListener('mousedown',function(e){e.preventDefault();var b=svg.getBoundingClientRect(),k_=W0/b.width;var hc=svg.viewBox.baseVal.height;function u(ev){return Math.max(0,Math.min(1,1-((ev.clientY-b.top)*k_-PT)/(hc-PT-PB)))}
    var a0=u(e),moved=false,before=snap();function mv(ev){var a1=u(ev);if(Math.abs(a1-a0)>.01){if(!moved)step(before);moved=true;flt[ax]=[Math.min(a0,a1),Math.max(a0,a1)];draw()}}
    function upf(){window.removeEventListener('mousemove',mv);window.removeEventListener('mouseup',upf);if(!moved&&flt[ax]){step(before);delete flt[ax];draw()}}
    window.addEventListener('mousemove',mv);window.addEventListener('mouseup',upf)});
  });
  root.querySelector('.plots').appendChild(f)});
 var txt=W.shown.replace('{n}',shown).replace('{all}',all);if(mode==='every'){var a_=Object.keys(keys).length,k_=Object.keys(kept).length;txt+=' · '+W.setsKept.replace('{n}',k_).replace('{all}',a_);}
 root.querySelector('.cnt').textContent=txt;}
draw();})();</script></div>"""


def _interactive(page: str, r: Dict, T: Dict[str, str], colour: Optional[str]) -> str:
    """The report's HTML: the parallel plot's picture gets the page's own plot before it - the colour chosen, the runs
    filtered by dragging on the axes (the picture stays for printing and for a page without scripts)."""
    import html as _html
    data = parallel_data(r, T, colour)
    alt = f'alt="{_html.escape(T["parallel"], quote=True)}"'
    i = page.find(alt)
    if i < 0:                                   # TR12: the picture shown live
        i = page.find(f'aria-label="{_html.escape(T["parallel"], quote=True)}"')
    if data is None or i < 0:
        return page
    j = page.rfind("<p", 0, i)
    if j < 0:
        return page
    blob = json.dumps(data, ensure_ascii=False, default=str).replace("</", "<\\/")
    w = (_WIDGET.replace("__COLOURBY__", _html.escape(T["colourBy"])).replace("__RESET__", _html.escape(T["reset"]))
         .replace("__HINT__", _html.escape(T["filterHint"])).replace("__SHOW__", _html.escape(T["show"]))
         .replace("__UNDOTIP__", _html.escape(T["undoTip"], quote=True)).replace("__REDOTIP__", _html.escape(T["redoTip"], quote=True))
         .replace("__UNDO__", _html.escape(T["undo"])).replace("__REDO__", _html.escape(T["redo"])).replace("__DATA__", blob))
    return page[:j] + w + page[j:]


# ----------------------------------------------------------------------------- the text
def _pic(alt: str, png: bytes, make=None) -> str:
    if make is not None:                         # TR12: the page shows it live (app/live_figure.py)
        live_figure.register(png, make)
    return "![%s](data:image/png;base64,%s)" % (alt.replace("[", "(").replace("]", ")"), base64.b64encode(png).decode("ascii"))


def _not_run(T: Dict[str, str], a: Dict) -> str:
    """Nothing is judged there: it was not run, or a run of it gave no result - said where."""
    return T["notRunS"] if "lacks" not in a else T["noResultAt"].format(at=a["lacks"]) if a["lacks"] else T["noResult"]


def _verdict(r: Dict, c: Dict, T: Dict[str, str]) -> str:
    """One chosen set in a line: where it holds, where it fails and by which condition (the values of one condition
    together), its largest loss, the condition that limits it - no code marks (R48-C6: readable)."""
    col, n = r["column"], len(r["values"])
    lab = lambda k: r["conditions"][k]["label"].replace("<=", "≤").replace(">=", "≥")       # noqa: E731
    bits = [T["holdsIn"].format(h=c["holdsIn"], n=n)]
    not_run = [_fmt(a["value"]) for a in c["at"] if not a.get("ran") and "lacks" not in a]
    bits += [T["notKnown"].format(c=col, v=_fmt(a["value"]), x=_not_run(T, a)) for a in c["at"] if "lacks" in a]
    if not_run:
        bits.append(T["notRun"].format(c=col, v=", ".join(not_run)))
    fails: Dict[str, List[str]] = {}
    for a in c["at"]:
        if a.get("ran") and not a["holds"]:
            fails.setdefault(lab(a["binding"]) if a.get("binding") is not None and r["conditions"] else "–", []).append(_fmt(a["value"]))
    for cond, vs in fails.items():
        bits.append(T["failsAt"].format(c=col, v=", ".join(vs), cond=cond))
    held = [a for a in c["at"] if a.get("ran") and a["holds"] and a.get("loss") is not None]
    worst = max(held, key=lambda a: a["loss"], default=None)
    if worst is not None and worst["loss"] > 0:
        bits.append(T["lossLine"].format(goal=r["goal"]["column"], loss=_fmt(worst["loss"]), pct=_pct(worst.get("lossPct"))) +
                    " " + T["at"].format(c=col, v=_fmt(worst["value"])))
    else:
        bits.append(T["noLossRun" if not_run and not r["conditions"] else "noLoss"])
    lim: Dict[str, List[str]] = {}
    for a in c["at"]:
        if a.get("ran") and a["holds"] and a.get("binding") is not None and r["conditions"]:
            lim.setdefault(lab(a["binding"]), []).append(_fmt(a["value"]))
    if lim:
        bits.append(T["limits"].format(list=", ".join(f"{k} ({', '.join(v)})" for k, v in lim.items())))
    return "; ".join(bits)


# the parts drawn lately for the answers kept by transfer_spec (shared, read only): the report's preview asks again at
# each edit, and a big table's pictures take seconds (owner, 2026-12-06). Only while that answer is kept there.
_PIECES: Dict[Any, Tuple[Dict, str]] = {}


def piece(r: Dict, key: str, T: Dict[str, str], colour: Optional[str] = None, figures: bool = True) -> str:
    from svcore.sweep import transfer as _tr
    kept = [v[1] for v in _tr._MEMO.values()]          # (a list of its own: others ask meanwhile)
    if not any(x is r for x in kept):
        return _piece(r, key, T, colour, figures)
    for k_ in [k_ for k_, v in list(_PIECES.items()) if not any(v[0] is x for x in kept)]:
        _PIECES.pop(k_, None)                               # its answer is gone: so are its pictures
    k = (id(r), key, colour, figures, json.dumps(T, sort_keys=True, ensure_ascii=False))
    hit = _PIECES.get(k)
    if hit is not None and hit[0] is r:
        return hit[1]
    out = _PIECES[k] = (r, _piece(r, key, T, colour, figures))
    return out[1]


def _piece(r: Dict, key: str, T: Dict[str, str], colour: Optional[str] = None, figures: bool = True) -> str:
    """One part of the report without its heading and note (TR5: `[[sweep across KEY]]` in the report document - the
    words around it are the writer's own): the summary list, a figure, a table. "" when there is nothing to show."""
    if key != "decision":
        r = called(r, T.get("@lang", "en"))
    col, goal = r["column"], r["goal"]["column"]
    if key == "summary":
        first = [c for c in r["chosen"] if c["place"] == 1]
        lines = []
        for pv in r["perValue"]:
            if pv["best"] is None:
                lines.append("- " + T["noneKnown" if pv.get("open") else "noneHold"].format(c=col, v=_fmt(pv["value"]), k=pv.get("open")))
        for c in first:
            who = T["robust"] if c["anchor"] == "*" else f"{T['chosenFor']} {col} = {_fmt(c['anchor'])}"
            same = next((x for x in first if x is not c and x["anchor"] != "*" and x["params"] == c["params"]), None) if c["anchor"] == "*" else None
            if same is not None:                       # the robust set is one already chosen: said, not repeated
                lines.append(f"- **{who}**: {T['sameAs'].format(c=col, v=_fmt(same['anchor']))}")
                continue
            lines.append(f"- **{who}** ({_params(c['params'])}): {_verdict(r, c, T)}.")
        if not any(c["anchor"] == "*" for c in r["chosen"]) and any(a == "*" for a in r.get("anchorsAsked", ["*"])):
            n, of = r.get("everywhere"), r.get("sets")              # (known only of those that were run at every value)
            lines.append("- " + (T["notEverywhere"].format(c=col) if n == 0 else T["noRobustKnown"].format(c=col) if any(pv.get("open") for pv in r["perValue"]) and all(pv["best"] is not None or pv.get("open") for pv in r["perValue"])
                                 else T["notEverywhereSome"].format(c=col, n=n, k=of - n) if n is not None and n < of else T["noRobust"].format(c=col)))
        return "\n".join(lines)
    if key == "sensitivity":
        rows = [c for c in r["chosen"] if c.get("sensitivity")]
        if not rows:
            return ""                           # one column: nothing to take apart
        head = [T["anchor"], *[T["sensAlone"].format(c=x["column"]) for x in rows[0]["sensitivity"]]]
        body = [[_anchor_name(T, r, c["anchor"]) + (f" #{c['place']}" if r["top"] > 1 else ""),
                 *[_sens_cell(x, T) for x in c["sensitivity"]]] for c in rows]
        png = fig_sensitivity(r, T) if figures else None
        return "\n\n".join(([_pic(T["sensitivity"], png, lambda: fig_sensitivity(r, T))] if png else []) + [_table(head, body)])
    if key in ("level", "violins", "constraints", "parallel", "goal", "margins"):
        if not figures:
            return ""
        make = {"violins": lambda: fig_violins(r, T), "constraints": lambda: fig_constraints(r, T),
                "parallel": lambda: fig_parallel(r, T, colour), "goal": lambda: fig_goal(r, T), "level": lambda: fig_level(r, T),
                "margins": lambda: fig_margins(r, T)}[key]
        png = make()
        return _pic(_title(r, T, key), png, make) if png else ""
    if key == "matrix":
        head = [T["anchor"], *[T["at"].format(c=col, v=_fmt(v)) for v in r["values"]]]
        body = []
        for c in r["chosen"]:
            cells = [_anchor_name(T, r, c["anchor"]) + (f" #{c['place']}" if r["top"] > 1 else "")]
            for a in c["at"]:
                if not a.get("ran"):
                    cells.append(_not_run(T, a))
                elif not a["holds"]:
                    cond = r["conditions"][a["binding"]]["label"] if a.get("binding") is not None and r["conditions"] else ""
                    cells.append(f"✗ {_fmt(a.get('goal'))} ({cond})" if cond else f"✗ {_fmt(a.get('goal'))}")
                else:
                    cells.append(f"{_fmt(a.get('goal'))} ({_pct(a.get('lossPct'))})")
            body.append(cells)
        return "\n\n".join(([_pic(T["matrix"], fig_matrix(r, T), lambda: fig_matrix(r, T))] if figures else []) + [_table(head, body)])
    if key == "sets":
        head = [T["anchor"], *([T["place"]] if r["top"] > 1 else []), *r["params"], T["holdsInH"],
                T["worst"].format(goal=goal), T["maxLoss"]]
        from app.reportparts_base import fmt_column       # R48-C5: a column the same way down
        ch = r["chosen"]
        pc = {p: fmt_column([c["params"].get(p) for c in ch]) for p in r["params"]}
        wg, ml = fmt_column([c["worstGoal"] for c in ch]), fmt_column([c["maxLoss"] for c in ch])
        body = [[_anchor_name(T, r, c["anchor"]), *([str(c["place"])] if r["top"] > 1 else []),
                 *[pc[p][i] for p in r["params"]], f"{c['holdsIn']} / {len(r['values'])}", wg[i], ml[i]] for i, c in enumerate(ch)]
        return _table(head, body)
    if key == "options":                               # TR21: a parameter's options side by side
        return _options_part(r, T, figures) if r.get("kind") == "options" else ""
    if key == "decision":                              # TR14: the words and the table (svcore/sweep/decision.py)
        from app import sweep_decision
        return sweep_decision.part(r, T.get("@lang", "en"), figures=figures)
    if key == "values":
        head = [T["value"], T["sets_"], *([T["holding"]] if r["conditions"] else []), T["best"].format(goal=_goal_names(r)), T["bestSet"]]
        from app.reportparts_base import fmt_column
        vv, bb = fmt_column([pv["value"] for pv in r["perValue"]]), fmt_column([pv["best"] for pv in r["perValue"]])
        body = [[vv[i], str(pv["sets"]), *([str(pv["holding"]) + (f" · {T['optOpen'].format(k=pv['open'])}" if pv.get("open") else "")] if r["conditions"] else []), _goals_text(pv.get("goals")) or bb[i],
                 _params(pv["bestParams"]) if pv["bestParams"] else "–"] for i, pv in enumerate(r["perValue"])]
        return _table(head, body)
    raise ValueError(f"No part named {key!r} - {', '.join(PARTS)}")


def _goal_names(r: Dict) -> str:
    return " + ".join(r["goals"]) if len(r.get("goals") or []) > 1 else r["goal"]["column"]


def _goals_text(goals: Optional[List[Dict[str, Any]]]) -> str:
    """Several goals: each one's number, by its name; "" - one goal."""
    return " · ".join(f"{g['column']} {_fmt(g['value'])}" for g in goals or [])


def _limiting(r: Dict, a: Dict[str, Any]) -> str:
    """The condition that limits a set at its option and its margin (% of the limit; below 0: past it)."""
    b = a.get("binding")
    if b is None or not r["conditions"]:
        return "–"
    m = (a.get("conditions") or [{}] * (b + 1))[b].get("norm")
    return f"{r['conditions'][b]['label']} ({'–' if m is None else f'{100 * m:+.1f} %'})"


def _left(s: Dict[str, Any]) -> str:
    """"wind 5": where a set was measured, by what is not taken into account."""
    return " · ".join(f"{x['column']} {', '.join(_fmt(v) for v in x['at'])}" for x in s.get("left") or [] if x["at"])


def _options_apart(r: Dict, T: Dict[str, str]) -> str:
    """The options where their bests may not be compared (options.set_beside): the best of each in each scenario, ★ the best there."""
    goal, ats = r["goal"]["column"], list({_params(e["at"]): None for o in r["options"] for e in o["each"]})
    body = []
    for o in r["options"]:
        by = {_params(e["at"]): e for e in o["each"]}
        cells = []
        for a in ats:
            e = by.get(a)
            n = "" if e is None else T["optApartIn" if r["conditions"] else "optApartAll"].format(n=e["holding"], of=e["sets"])
            best = "" if e is None else " · ".join(f"{g['column']} {_fmt(g['value'])}" for g in e["goals"]) if e.get("goals") else _fmt(e["goal"])
            cells.append("–" if e is None else f"{'★ ' if e['star'] else ''}{best} ({_params(e['params'] or {})}) · {n}" if e["goal"] is not None
                         else f"{T['optNoValue'].format(goal=goal) if e['holding'] else T['optNone']} · {n}")
        body.append([f"{r['column']} = {_fmt(o['value'])}", *cells])
    return _table([T["optOption"], *(a.replace(" = ", " ") for a in ats)], body)


def _options_part(r: Dict, T: Dict[str, str], figures: bool) -> str:
    """TR21: the best option said, what else changes with it, the figure, and a row per option (and its next best
    sets with `top`): its best goal, its price, how many sets hold, the set, the limiting condition - or, where none
    holds, the closest set and what it breaks."""
    col, goal, one = r["column"], r["goal"]["column"], len(r.get("goals") or []) < 2
    if r.get("apart"):
        return _options_apart(r, T)
    out = []
    best = next((o for o in r["options"] if o["value"] == r.get("bestOption") and o["best"] is not None), None)
    out.append(T["optBestIs"].format(c=col, v=_fmt(best["value"]), goal=goal if one else "", g=_fmt(best["best"]) if one else _goals_text(best["top"][0].get("goals"))).replace("( ", "(") if best else T["optNoBest"])
    if r.get("differs"):
        ch = []
        for p in r["differs"]:
            vals = [f"{_fmt(o['value'])}: {_fmt(o['top'][0]['params'].get(p))}" for o in r["options"] if o["top"]]
            ch.append(f"**{p}** ({', '.join(vals)})")
        out.append(T["optChanges"].format(list="; ".join(ch)))
    elif sum(1 for o in r["options"] if o["top"]) > 1:
        out.append(T["optSame"].format(c=col))
    if figures and one:                                   # (several goals: a chart of the first alone would say another best)
        png = fig_options(r, T)
        if png:
            out.append(_pic(T["options"], png, lambda: fig_options(r, T)))
    head = [T["optOption"], *([T["place"]] if r["top"] > 1 else []), T["best"].format(goal=_goal_names(r)), *([T["optPrice"]] if one else []),
            T["optHolding" if r["conditions"] else "sets_"], T["optBestSet"], T["optLimiting"]]
    lacks = lambda o: f" · {T['optOpen'].format(k=o['open'])}" if o.get("open") else ""                                 # noqa: E731  (some run gave no result: neither meets nor fails)
    count = lambda o: f"{o['holding']} / {o['sets']}{lacks(o)}" if r["conditions"] else str(o["sets"])                        # noqa: E731  (no limit: nothing meets one)
    body = []
    for o in r["options"]:
        name = f"{col} = {_fmt(o['value'])}"
        if not o["top"]:
            c = o.get("closest")
            what = T["optClosest"].format(p=_params(c["params"]), x=_limiting(r, c)) if c else "–"
            body.append([name, *(["–"] if r["top"] > 1 else []), ("? " + T["optNoneKnown"]) if o.get("open") else "✗ " + T["optNone"], *(["–"] if one else []), count(o), what, "–"])
            continue
        for s in o["top"]:
            price = T["optBestCell"] if s["place"] == 1 and o["value"] == r.get("bestOption") else T["optElsewhere"] if o.get("elsewhere") else _pct(s.get("pricePct"))
            body.append([name if s["place"] == 1 else "", *([str(s["place"])] if r["top"] > 1 else []), (_fmt(s["goal"]) if one else ("★ " if o["value"] == r.get("bestOption") and s["place"] == 1 else "") + _goals_text(s.get("goals"))), *([price] if one else []),
                         count(o) if s["place"] == 1 else "", _params(s["params"]) + (f" ({T['optAt'].format(at=at)})" if (at := _left(s)) else ""), _limiting(r, s)])
    out.append(_table(head, body))
    return "\n\n".join(out)


def fig_options(r: Dict, T: Dict[str, str]) -> Optional[bytes]:
    """TR21: each option's best set, scenario by scenario (a violin, every run a dot), its worst case as a dash, the price
    above it; an option where nothing holds - ✗ at its closest set's goal."""
    plt = _pyplot()
    opts = r["options"]
    if not opts:
        return None
    goal = r["goal"]["column"]
    fig, ax = plt.subplots(figsize=(8.6, 3.8), dpi=150)
    xs = list(range(len(opts)))
    top = []
    for x, o in zip(xs, opts):
        colour = SERIES[2] if o["value"] == r.get("bestOption") else SERIES[0]
        if o["top"]:
            ys = [y for y in ((o.get("bestRuns") or {}).get("goal") or []) if y is not None]
            if ys:
                _violin(ax, x, ys, 0.6, colour, False, who=f"{r['column']} = {_fmt(o['value'])}", where=f"{r['column']} = {_fmt(o['value'])}")
            g = o["best"]
            if g is not None:
                ax.plot([x - 0.3, x + 0.3], [g, g], color=INK, lw=1.8, zorder=5)
                top.append((x, max([g, *ys]) if ys else g,
                            T["optBestCell"] if o["value"] == r.get("bestOption") else "" if o["pricePct"] is None else _pct(o["pricePct"])))
        else:
            c = o.get("closest")
            if c and c.get("goal") is not None:
                mk, = ax.plot(x, c["goal"], "X", ms=10, color=FAILC, mec="white", mew=1.4, zorder=5)
                live_figure.words(mk, tips=[f"{r['column']} = {_fmt(o['value'])}: {T['optNone']} - {_limiting(r, c)}"])
                top.append((x, c["goal"], "✗"))
    if not top:
        plt.close(fig)
        return None
    lo, hi = ax.get_ylim()
    for x, y, words in top:
        ax.text(x, y + (hi - lo) * 0.03, _bidi(words), ha="center", va="bottom", fontsize=8,
                color=FAILC if words == "✗" else INK, bbox=LABEL_BOX, zorder=6)
    ax.set_xticks(xs)
    ax.set_xlim(-0.6, len(xs) - 0.4)
    _xlabels(ax, [_fmt(o["value"]) for o in opts])
    ax.set_xlabel(_bidi(r["column"]), color=INK2, fontsize=9)
    ax.set_ylabel(_bidi(T["optAxis"].format(goal=goal)), color=INK2, fontsize=9)
    _style(ax)
    fig.tight_layout()
    return _png(fig)


def _sens_cell(x: Dict[str, Any], T: Dict[str, str]) -> str:
    if not x.get("ran"):
        return T["sensNone"]
    if x["fails"]:
        return T["sensFails"].format(n=x["fails"], m=x["ran"])
    return _pct(x.get("worstLossPct"))


def fig_sensitivity(r: Dict, T: Dict[str, str]) -> Optional[bytes]:
    """TR9: rows - the set chosen for each assumed combination; columns - each assumption alone wrong; the cell's colour
    the share of those combinations where the set fails (red) or, when it holds in all, its worst loss (%)."""
    rows = [c for c in r["chosen"] if c.get("sensitivity") and c["place"] == 1]
    if not rows:
        return None
    plt = _pyplot()
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap
    cols = [x["column"] for x in rows[0]["sensitivity"]]
    fail = np.array([[(x["fails"] / x["ran"]) if x.get("ran") else np.nan for x in c["sensitivity"]] for c in rows])
    loss = np.array([[x.get("worstLossPct") or 0.0 for x in c["sensitivity"]] for c in rows])
    lmax = max(1e-9, float(np.nanmax(np.abs(loss))) if loss.size else 1.0)
    # one scale: 0..1 the loss (light to amber), 1..2 failing (to red)
    val = np.where(np.nan_to_num(fail) > 0, 1.0 + np.nan_to_num(fail), np.abs(loss) / lmax)
    cmap = LinearSegmentedColormap.from_list("sens", ["#f4f6f8", "#f2a600", "#f6b3b3", FAILC])
    h = max(2.6, 0.32 * len(rows) + 1.4)
    fig, ax = plt.subplots(figsize=(min(9.5, 2.2 + 2.0 * len(cols)), h), dpi=150)
    im = ax.imshow(val, cmap=cmap, vmin=0, vmax=2, aspect="auto")
    live_figure.words(im, cells=[[_anchor_name(T, r, c["anchor"]) + "\n" + T["sensAlone"].format(c=x["column"]) + "\n"
                                  + _sens_cell(x, T) for x in c["sensitivity"]] for c in rows])
    for i, c in enumerate(rows):
        for j, x in enumerate(c["sensitivity"]):
            ax.text(j, i, _sens_cell(x, T), ha="center", va="center", fontsize=7.5,
                    color="white" if x.get("fails") and x["fails"] == x.get("ran") else INK)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels([_bidi(T["sensAlone"].format(c=c)) for c in cols], fontsize=8)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([_fmt(c["anchor"]) for c in rows], fontsize=7.5)
    ax.set_ylabel(_bidi(r["column"]), color=INK2, fontsize=9)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(colors=INK2, length=0)
    fig.tight_layout()
    return _png(fig)


# each part's heading and note (keys of S); the note filled with the column, the goal and the colour
SECTIONS: Dict[str, Tuple[str, Optional[str]]] = {
    "summary": ("summary", None), "level": ("level", "levelNote"), "sensitivity": ("sensitivity", "sensitivityNote"), "violins": ("violins", "violinsNote"), "constraints": ("constraints", "constraintsNote"),
    "parallel": ("parallel", "parallelNote"), "goal": ("goalFig", "goalNote"), "matrix": ("matrix", "matrixNote"),
    "margins": ("margins", "marginsNote"), "sets": ("sets", None), "values": ("values", None),
    "decision": ("decisionH", None), "options": ("options", "optionsNote"),
}


def _title(r: Dict, T: Dict[str, str], key: str) -> str:
    r = called(r, T.get("@lang", "en"))
    return T[SECTIONS[key][0]].replace("{goal}", str(r["goal"]["column"])).replace("{c}", str(r["column"]))


def _note(r: Dict, T: Dict[str, str], key: str, colour: Optional[str]) -> str:
    r, nk = called(r, T.get("@lang", "en")), SECTIONS[key][1]
    if key == "options" and r.get("apart"):
        nk = "optApartNote"
    if not nk:
        return ""
    return T[nk].format(c=r["column"], goal=r["goal"]["column"], colour=colour_label(r, T, colour))


def _head(r: Dict, T: Dict[str, str], level: int, title: bool) -> List[str]:
    r = called(r, T.get("@lang", "en"))
    col, goal = r["column"], r["goal"]["column"]
    opt = r.get("kind") == "options"
    out = [f"{'#' * max(1, level - 1)} {T['optTitle' if opt else 'title'].format(c=col)}"] if title else []
    many = len(r.get("goals") or []) > 1
    out.append(T["optManyIntro" if opt and many else "manyIntro" if many else "optApartIntro" if r.get("apart") else "optIntro" if opt else "intro"].format(c=col, vals=", ".join(_fmt(v) for v in r["values"]), dir=T["dir_" + r["goal"]["direction"]],
                                                     goal=goal, others=", ".join(r["params"])))
    out.append(T["conds"].format(c=", ".join(f"`{x['label']}`" for x in r["conditions"])) if r["conditions"] else T["noConds"])
    if len(r.get("goals") or []) > 1:
        out.append(T["allGoals"].format(list=", ".join(r["goals"])))
    out += [T["leftOut"].format(c=c) for c in r.get("unused") or []]
    if r.get("inside"):
        out.append(T["insideNote"].format(c=col))
    if r.get("order"):                  # the owner's likelihood order (svcore/sweep/transfer.py `order`)
        out.append(T["order"].format(c="; ".join(f"**{c}** " + " → ".join(_fmt(v) for v in vs) for c, vs in r["order"].items())))
    return out


def markdown(r: Dict, lang: str = "en", include: Optional[Dict[str, bool]] = None, figures: bool = True,
             level: int = 2, title: bool = True, opts: Optional[Dict] = None) -> str:
    """The report as Markdown (figures as pictures in it). `level`: the headings' level (3 inside [[sweep]])."""
    T = texts_of(lang, opts, r)
    colour = (opts or {}).get("colour") or None
    inc = {k: k not in OFF_BY_DEFAULT for k in PARTS}
    inc.update({k: bool(v) for k, v in (include or {}).items() if k in PARTS})
    h = "#" * level
    out = _head(r, T, level, title)
    for key in parts_of(r):
        if not inc[key]:
            continue
        body = piece(r, key, T, colour, figures)
        if not body:
            continue
        note = "" if key == "options" and len(r.get("goals") or []) > 1 and not r.get("apart") else _note(r, T, key, colour)
        out.append(f"{h} {_title(r, T, key)}\n\n" + (note + "\n\n" if note else "") + body)
    return "\n\n".join(out) + "\n"


def skeleton(r: Dict, lang: str = "en", include: Optional[Dict[str, bool]] = None, level: int = 2,
             opts: Optional[Dict] = None) -> str:
    """TR5: the report as the writer's own text in the report document - its headings and notes as words to edit, each
    part's numbers and figures a live `[[sweep across KEY]]` (made again from the table open in Sweeps)."""
    T = texts_of(lang, opts, r)
    colour = (opts or {}).get("colour") or None
    inc = {k: k not in OFF_BY_DEFAULT for k in PARTS}
    inc.update({k: bool(v) for k, v in (include or {}).items() if k in PARTS})
    h = "#" * level
    out = _head(r, T, level, True)
    for key in parts_of(r):
        if inc[key]:
            note = _note(r, T, key, colour)
            out.append(f"{h} {_title(r, T, key)}\n\n" + (note + "\n\n" if note else "") + f"[[sweep across {key}]]")
    return "\n\n".join(out) + "\n"


def _table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    return "\n".join(["| " + " | ".join(_esc(x) for x in head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(_esc(x) for x in r) + " |" for r in rows])


# ----------------------------------------------------------------------------- files
def rows(r: Dict) -> Tuple[List[str], List[List[Any]]]:
    """One row per chosen set and value - the numbers behind the report (CSV)."""
    head = ["anchor", "place", *r["params"], "value", "ran", "holds", "goal", "best_at_value", "loss", "loss_pct", "rank", "limiting"]
    for x in r["conditions"]:
        head += [f"{x['label']} worst", f"{x['label']} margin"]
    out = []
    for c in r["chosen"]:
        for a in c["at"]:
            row = [c["anchor"], c["place"], *[c["params"].get(p) for p in r["params"]], a["value"], a.get("ran", False)]
            if a.get("ran"):
                b = a.get("binding")
                row += [a["holds"], a.get("goal"), a.get("best"), a.get("loss"), a.get("lossPct"), a.get("rank"),
                        r["conditions"][b]["label"] if b is not None and r["conditions"] else None]
                for x in a["conditions"]:
                    row += [x.get("worst"), x.get("norm")]
            out.append(row)
    return head, out


def write(r: Dict, fmt: str, path: str, lang: str = "en", include: Optional[Dict[str, bool]] = None,
          title: str = "", notes: str = "", opts: Optional[Dict] = None) -> str:
    """The report into a file: html | pdf | docx (the report document's writers), md, csv, json. Returns the path."""
    fmt = fmt.lower().lstrip(".")
    ext = {"html": ".html", "pdf": ".pdf", "docx": ".docx", "md": ".md", "csv": ".csv", "json": ".json"}.get(fmt)
    if not ext:
        raise ValueError(f"Unknown report format {fmt!r} - html, pdf, docx, md, csv or json")
    path = os.path.abspath(os.path.expanduser(path))
    if not path.lower().endswith(ext):
        path += ext
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if fmt == "json":
        with open(path, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1, default=str)
        return path
    if fmt == "csv":
        head, body = rows(r)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows(body)
        return path
    T = texts_of(lang, opts)
    if fmt == "html":                            # TR16: one report - the Report document's own page (html_page)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html_page(r, lang, include, title, notes, opts))
        return path
    heading = T["optTitle" if r.get("kind") == "options" else "title"].format(c=called(r, lang)["column"])
    text = (f"# {title or heading}\n\n" + (notes.strip() + "\n\n" if notes.strip() else "")
            + markdown(r, lang, include, figures=True, level=2, title=False, opts=opts))
    if fmt == "md":
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path
    from app.reportdoc import build_doc
    req = {"text": text, "items": [], "lang": lang, "title": title or heading}
    build_doc(None, req, fmt, path)
    return path


def html_page(r: Dict, lang: str = "en", include: Optional[Dict[str, bool]] = None, title: str = "", notes: str = "",
              opts: Optional[Dict] = None) -> str:
    """The Across report as one HTML page - the report document's own page (TR16, owner: "Save the report and Put in the
    report made two reports"): the same text *Put in the report* writes, the same writer; live figures, the page's own
    parallel plot, and the decision part live (app/sweep_decision.py: the decision page in its place)."""
    from app.reportdoc import build_doc
    T = texts_of(lang, opts, r)
    heading = T["optTitle" if r.get("kind") == "options" else "title"].format(c=called(r, lang)["column"])
    text = (f"# {title or heading}\n\n" + (notes.strip() + "\n\n" if notes.strip() else "")
            + markdown(r, lang, include, figures=True, level=2, title=False, opts=opts))
    page = build_doc(None, {"text": text, "items": [], "lang": lang, "title": title or heading},
                     "html", "") or ""
    if (include or {}).get("parallel", True) is not False:
        page = _interactive(page, called(r, lang), T, (opts or {}).get("colour") or None)
    return page
