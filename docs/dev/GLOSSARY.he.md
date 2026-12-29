# Hebrew glossary - the app's own words (FI 13)

One word per idea in every Hebrew text: the UI (`frontend/src/i18n/he/*.ts`, `sweeps/i18n.ts`), the report's words
(`backend/app/report_words.py`, `reportparts_*.py`), the examples (their `*.he.json` templates, `*_report.he.md`,
guide lines, checks files' `names.he`) and the docs (`docs/*.he.md`). The word in the first column is the one to use;
the second column lists what it replaces. When a new text needs a word that is not here, take the one the UI already
uses most (`grep -rho "<word>" frontend/src/i18n/he | wc -l`) and add it here.

| English | Use | Not | Note |
|---|---|---|---|
| signal | סיגנל, סיגנלים | אות, אותות | "אות" stays only where it is not a data signal: a radio's signal strength (עוצמת אות, C/N0), a letter (אות או שתיים). |
| recording | הקלטה | רישום | A log file is "לוג" (a flight log: לוג טיסה); a recording is any opened file of data. |
| test bench | עמדת ניסוי | ספסל ניסוי | |
| byte, bytes | בית, בתים | בייט, בייטים | Gigabytes: ג'יגה־בתים. |
| roll / pitch / yaw (a vehicle's attitude) | גלגול / עלרוד / סבסוב | הגבהה, נטייה, סיבוב, העלאה | "הגבהה" only for a gun's elevation angle (ballistics: firing table, the best elevation); "נטייה מגנטית" is magnetic declination. |
| report | דוח, דוחות | דו"ח | |
| requirement | דרישה, דרישות | | A checks file's requirement name in Hebrew: `"names": {"he": "..."}` (docs/command-line.md). |
| limit (a line on a plot) | גבול, גבולות | | "סף" for a threshold that starts something (an event, a condition). |
| meets the limit / the limits (Sweeps) | בתוך הגבול / בתוך הגבולות | | Never "עומד בגבול" (read as "right on the edge"); its pair is "מעל הגבול", or "חורג מהגבול" where the side is not known. |
| template | תבנית | | |
| tab (of plots) | לשונית, לשוניות (feminine: הלשונית הזו, לשונית חדשה) | טאב, טאבים | The Tab character (a separator): "תו Tab". `test_a_tab_is_lashonit` checks the UI, the backend, the examples, the docs and the README. |
| Pareto front | חזית פארטו | פרטו, Pareto | |
| tolerance | טולרנס | | |
| run | ריצה, ריצות | | "הרצה" for the act of running (ההרצות הבאות - the runs to make next, in Sweeps). |
| combination (Sweeps: a value for every input that is chosen; "set" in the code) | צירוף, צירופים | סט, סטים | The Sweeps screens; older reports still say סט. |
| solid (a combination whose neighbours hold too) | יציב | רובסטי | On one value only: "על ערך בודד"; not known: "לא ידוע אם הוא יציב". |
| one step away (the next value of one input) | במרחק צעד אחד | | |
| state (a signal of discrete values) | מצב | | |
| scenario (Sweeps: the values a combination must hold in) | תרחיש, תרחישים | מצב (in Sweeps) | "מצב" is a run's State column there (a new user, 2026-12-29). By its column where there is one ("3 רוחות"). |
| design choice (Sweeps: PID or LQR, each at its own best) | בחירת תכן, בחירות תכן | בחירת תכנון, חלופות תכן, אפשרויות תכן | |
| from its motion (an attitude nobody recorded) | לפי התנועה | לפי הדרך | "לפי הדרך" was read as "by the way". |
| overshoot | חריגת יתר | תגובת יתר, overshoot | |
| a step of a command | מדרגה, מדרגות | צעד, צעדים | "צעד" stays for the next value of an input (Sweeps), a stage of work, an integration's step. |
| live links | חיבורים חיים | קווים חיים | A line on a plot is "קו". |
| automatic - not reviewed (a report's stamp) | נכתב אוטומטית - אדם עוד לא עבר עליו | לא נסקר | |
| no limit was given (a check) | לא הוגדר גבול | לא ניתן גבול | "ניתן" reads as "possible". |
| an actuator followed its command | ביצע את הפקודה | זז כמו שנאמר לו | |
| the opened check of a recording | ההקלטה נבדקה | מקצה לקצה פתוח | *מקצה לקצה* stays the check's name. |

The check: `backend/tests/test_hebrew_glossary.py` fails on a word of the "Not" column (and on "אות" for a data
signal) in those texts - add a kept use to its `KEEP` with the reason here.
