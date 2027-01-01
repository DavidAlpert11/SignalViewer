"""TM3 (spec docs/dev/SPEC_TEST_METHOD.md ★, skeleton B): the parts of a verification report's skeleton, all read from
the one verdict model (svcore/verdicts.py) so the opening, the tables and results.json cannot disagree.

  [[bottomline]]  the opening: the badge and the counts, the identity line (files, configuration hash, "Automatic - not
                  reviewed"), how it was checked, the top events, the key numbers; a delivered file adds Reviewed by /
                  Disposition. A Fail only against a declared criterion (A2): the app's own findings are observations.
  [[verdicts]]    every declared criterion: verdict · criterion · measured · limit · margin · time · source (A3)
  [[coverage]]    what was judged, what could not be and why, the validity window (A4, A6)
  [[quality]]     the data-quality gate (A5): gaps, time going back, missing values - a doubtful recording makes a Pass
                  inconclusive
  [[method]]      how it was checked: the vocabulary, the rule for a Fail, the window, the configuration, reproduce
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Sequence


from app.run_line import changed
from app.reportparts_base import Part, table
from app.on_the_line import DRAWN
from svcore import verdicts as vd

W: Dict[str, Dict[str, Any]] = {
    "en": {
        "state": {"fail": "✖ **FAIL**", "inconclusive": "? **INCONCLUSIVE**", "not_evaluated": "– **NOT EVALUATED**",
                  "pass": "✔ **PASS**", "findings_only": "**No limit was given**"},
        "state_fail": "{n} of {of} declared criteria failed.", "state_fail_left": "{n} of {of} declared criteria failed, {k} could not be judged.",
        "state_inc": "No criterion failed, but {n} of {of} could not be decided.",
        "state_ne": "No criterion could be evaluated on this recording ({of} declared).",
        "state_pass": "Every declared criterion passed ({of}).",
        "state_runs_fail": "{k} of {m} declared criteria failed in at least one run ({r} of {R} runs).",
        "state_runs_pass": "Every declared criterion passed in every run ({m} criteria, {R} runs).",
        "cells": " - counted per criterion × run",
        "state_pass_doubt": "Every declared criterion passed ({of}), but the data quality is in doubt - see Data quality.",
        # no criteria declared: ONE line says what was and was not checked (the tables of verdicts that do not exist are left out)
        "state_obs": "what stands out:",
        "state_obs_many": "no checks file and no profile: {k} observations outside of {n} looked at{src}.",
        "state_obs_none": "nothing stands out in this recording.",
        "state_obs0": "nothing here can pass or fail.",
        "win_of": "{run}: {win}",
        "counts": "✔ {pass} passed · ✖ {fail} failed · ? {inconclusive} inconclusive · – {not_evaluated} not evaluated",
        "partial": " ({n} only partly checkable)", "waived": " · {n} waived",
        "obs_count": "Observations (never a Fail): {k} outside of {n} looked at{src}.",
        "obs_src": {"auto": "{n} by the app's automatic check", "profile": "{n} by the suggested profile's limits", "other": "{n} other"},
        "id_files_many": "**Files:** {n} runs ({first} … {last}; each with its hash in How it was checked)",
        "id_filedate": "file dated {d}", "id_nodate": "date not recorded", "id_len": "{s} s long",
        "id_phase": "{how} {t0} – {t1} s", "id_profile": "**profile** {id} v{v}, {how}", "id_chosen": "chosen",
        "id_suggested": "suggested (observations)", "id_report": "**report** `{id}` rev {rev}, made {at}",
        "id_config": "**configuration** `{hash}`", "id_stamp": "*Automatic - not reviewed*",
        "nav_ok": "Navigation: {o} stayed within {d} m of {ref} horizontally{less}, {what}; the farthest at {t} s.",
        "nav_ref": {"truth": "the true path in the recording", "gnss": "the recording's own GNSS receiver, which has an error of its own", "precise": "the more precise receiver", "chosen": "as chosen"},
        "each_files": "{n} recordings", "each_head": "**{n} recordings that hold different things** - each is reported by itself, and nothing is compared between them.",
        "each_groups": "**{n} recordings of {k} different kinds** - each is reported by itself, and only recordings of one kind are compared with each other.",
        "each_fail": "{k} of {n} declared criteria failed.", "each_pass": "{n} of {of} declared criteria passed.", "each_dep": "{n} departures, in time order: {list}.", "each_dep1": "One departure:",
        "each_none": "Nothing stands out.", "each_more": "{n} more recordings - each has its section below.",
        "how_time": "time base: the recording's own clock, s (a step's metrics from its step)",
        "how_rate": "sampled at {r} Hz (a time is good to ±{dt} s)",
        "how_gate_ok": "data quality: usable", "how_gate_hit": "data quality: {n} passes made inconclusive (Data quality)", "q_hit": "◐ {n} verdicts affected", "how_gate_doubt": "data quality: in doubt - see Data quality",
        "how_ne": "not evaluated: {n} (see Coverage)", "how_ne_none": "not evaluated: none",
        "ev_many": "{first} and {n} more criteria", "ev_one": "{first} and 1 more criterion", "ev_merged": " · {n} findings merged", "margin_w": "margin", "ev_was": "it was {m}", "ev_out": "outside {a} s", "ch_failed": "failed in {k} of {n} runs", "ch_worst": "the worst {run}", "ch_more": "{n} more criteria failed - see Results.", "ev_beside": "; with it: {list}",
        "gate_gap": "{s} has a gap of {g} s at {t} s - more than the 1 s tolerated: the pass cannot be relied on",
        "gate_missing": "{s} misses {p} % of its values - more than the 1 % tolerated: the pass cannot be relied on",
        "q_affected": "Verdicts the data quality made inconclusive:", "q_none_affected": "No verdict was affected by the data quality (a gap up to 1 s and up to 1 % of a signal's values missing are tolerated).",
        "gl_met": "{p} / {n}", "gl_inc": " ({n} inconclusive)", "sec": "s",
        "ev_ref": "reference", "ev_tol": "tolerance", "ev_limit": "limit", "ev_final": "final value", "ev_os_limit": "the overshoot allowed", "ev_plot": "Evidence: {c}", "ev_cap": "Measured {m} against the limit {l}, at {t} s.", "ev_cap_m": "Measured {m}, at {t} s.", "ev_cap_t": "At {t} s.",
        "ev_more": "{n} more failed events - see Results.", "at_t": "at {t} s", "out_span": "{at} (outside the limit {d} s in all, within {a} – {b})", "out_span0": "{at} (outside the limit within {a} – {b})",
        "how": "**Checked against:** {list}.",
        "how_req": "{f} ({n} criteria)", "how_auto": "the app's own checks (observations)",
        "how_win": "judged while {how} {t0} – {t1} s", "how_wins": "judged while {how} - each of {n} runs its own window, within {t0} – {t1} s (Coverage)", "airborne": "airborne", "armed": "armed", "working": "working",
        "top": "**What stands out:**", "top_also": "**What else stands out:**", "top_more": "{n} more: {list}. [All of them](#{at}).", "top_more1": "One more: {list}. [Both](#{at}).", 
        "not_checked": "**Not checked:** {list}.", "nc_limit": "acceptable or not (no limit was given)", "top_failed": "**Failed:**",
        # RP-1: what the parts below found that is not a row of the verdict model - the chain's elements off their bounds,
        # what changed between two files - said on page 1 too (each line links to its section)
        "top_chain": "**In the chain** (the elements off their bounds - observations):", "top_chain_more": "{n} more off or limited - [the chain's table](#{at}).",
        "top_diff_noise": "**Between the files:** {large} of {n} signals differ beyond their own noise. {text}.",
        "top_diff": "**Between the files:** {large} of {n} signals differ a lot{small}. {text}.", "top_diff_small": ", {n} a little",
        "paper": "**Report** `{id}` rev {rev}, made {at}",
        "glance": "**At a glance:**",
        "review": "**Reviewed by:** ____________ · **Disposition:** ____________ · **Date:** ________",
        "head": ["", "Criterion", "Measured", "Limit", "Margin", "At (s, recording time)", "Rule · window", "Run", "Source"],
        "step_from": "from the step at {t} s", "whole": "the whole recording",
        "rules": {},
        "no_crit": "No declared criteria. Put a checks file beside the recording (the Checks panel writes one) or choose a "
                   "profile, and this table gives each criterion a verdict.",
        "footer": "{counts}. Margin: positive inside the limit, negative outside.",
        "obs_head": ["", "Observation", "At (s)", "Run"],
        "obs_title": "**Observations** - found by the app's own thresholds; shown, never a Fail:",
        "obs_profile": "**Outside the suggested profile's limits** - observations, never a Fail (choose the profile to judge against them):",
        "cov_head": ["Run", "Criteria", "Judged", "Not evaluated", "Partial", "Window judged"],
        "cov_all": "the whole recording", "cov_own": "each criterion's own window (Results)", "cov_none": "Nothing declared to cover: only the app's own observations ran.",
        "cov_why": "**Not evaluated:**",
        "q_head": ["Run", "Length (s)", "Signals", "Signals with gaps", "Lost in gaps (s)", "Time going back", "Missing values", "Gate"],
        "q_ok": "✔ usable", "q_doubt": "? in doubt",
        "q_note": "The same check as the Data quality panel. Lost in gaps: the most time one signal lost in pauses; missing values are NaN samples. A recording in doubt "
                  "makes a Pass inconclusive: the criteria may not have seen the moments that are missing.",
        "m_vocab": "**Verdicts.** ✔ pass: inside its declared limit on every sample its rule names. ✖ fail: outside a declared limit. "
                   "? inconclusive: the data could not decide (missing, in doubt). – not evaluated: not in the recording, or "
                   "only part of it checkable. w waived: declared, listed, not judged. A stretch outside a limit runs from its "
                   "first sample outside to the first sample back inside (each sample stands until the next) - its time outside "
                   "and its end are counted so.",
        "m_rule": "**What can fail.** Only a criterion someone declared - a checks file's requirement or a profile you chose. "
                  "What the app finds by itself (its own thresholds: oscillations, tracking, gaps) is an observation, ranked "
                  "and linked, never a Fail; findings within 2 s of each other are one event.",
        "m_window": "**When.** Loops and moments are judged while the vehicle works - airborne (from its altitude), else armed; "
                    "a signal that is an exact copy of its command is not judged.",
        "m_window_all": "**When.** Each criterion over its own window (the Results table says which); the whole recording when it names none. Times are the recording's own clock in s.",
        "m_defs": "**Definitions** (every step metric; the step starts at the check's own window start `t0` - given, not detected):",
        "m_def": {"overshoot": "*overshoot* - the peak after the step past the final value, in % of the step (initial value: the median of the samples before the response leaves it; final value: the mean of the window's last second)",
                  "rise": "*rise time* - from 10 % to 90 % of the step, counted from the step",
                  "settle": "*settling time* - from the step until the signal stays inside the band (the check's band, or its % of the step around the final value) to the window's end",
                  "sserror": "*steady-state error* - the mean of the window's last part (1 s unless the check says) against the target"},
        "m_gate": "**Data quality gate.** A pass on a signal with a gap longer than {g} s or more than {m} % of its values missing is inconclusive; a recording with time going back, over 1 % missing or over 5 % lost in gaps makes every pass inconclusive.",
        "m_config": "**Configuration** `{hash}`: {inputs}{checks}; Signal Viewer {app}. The same files and checks give the same "
                    "results file, byte for byte.",
        "m_reproduce": "**Reproduce:**",
        "pf_chosen": "**Profile: {kind}.** Judged against: {list}.",
        "pf_guess": "**Profile (suggested): {kind}** - the names look like one. Its limits ran as observations only; write "
                    "`[[profile {id}]]` (or choose the kind of its object on the map) to judge against them: {list}.",
        "pf_none": "**Profile: none** - nothing in the names says what the vehicle is. Write `[[profile KIND]]` - aircraft, uav, "
                   "drone, missile, ship or vehicle - to judge against its limits.",
        # a delivered file (Part.final) says what judged it, with no editing hint
        "pf_guess_final": "**Profile (suggested): {kind}** - the names look like one. It was not chosen: its limits ran as observations only: {list}.",
        "pf_none_final": "**Profile: none** - nothing in the names says what the vehicle is; no vehicle's limits judged it.",
        "pf_not": "Not asked of this kind: {list}.", "pf_missing": "Asked, not in the recording: {list}.",
        "pf_generic": "**Profile: generic** - no limits of a kind; only the checks file and the app's own observations.",
        "how_pf": "the profile {kind} v{v}", "how_pf_guess": "the profile {kind} v{v} (suggested - observations)",
        "rg_line": "**Against the baseline** `{hash}` ({files}): {counts}.",
        "rg_counts": {"new_fail": "✖ {n} newly failing", "fixed": "✔ {n} fixed", "still_fail": "{n} still failing",
                      "changed": "~ {n} moved", "new": "{n} new checks", "gone": "{n} no longer checked"},
        "rg_same": "nothing changed", "rg_obs": "Observations outside the app's bounds: {a} then, {b} now.",
        "rg_head": ["", "Criterion", "Limit", "Before", "Now", "Margin before", "Margin now"],
        "rg_mark": {"new_fail": "✖ new", "fixed": "✔ fixed", "still_fail": "✖ still", "changed": "~ moved", "new": "new", "gone": "gone"},
        "rg_nofile": "[[regression]] needs a baseline: a results file written beside an earlier report (`<report>.results.json`) - "
                     "`[[regression earlier.results.json]]`.",
        "rg_bad": "The baseline {f} cannot be read ({e}) - give the results file written beside an earlier report.",
    },
    "he": {
        "state": {"fail": "✖ **נכשל**", "inconclusive": "? **לא חד-משמעי**", "not_evaluated": "– **לא הוערך**",
                  "pass": "✔ **עבר**", "findings_only": "**לא הוגדר גבול**"},
        "state_fail": "{n} מתוך {of} הקריטריונים המוצהרים נכשלו.", "state_fail_left": "{n} מתוך {of} הקריטריונים המוצהרים נכשלו, {k} לא ניתנו לשיפוט.",
        "state_inc": "אף קריטריון לא נכשל, אך {n} מתוך {of} לא הוכרעו.",
        "state_ne": "אף קריטריון לא ניתן להערכה בהקלטה הזו ({of} מוצהרים).",
        "state_pass": "כל הקריטריונים המוצהרים עברו ({of}).",
        "state_runs_fail": "{k} מתוך {m} הקריטריונים המוצהרים נכשלו בריצה אחת לפחות ({r} מתוך {R} ריצות).",
        "state_runs_pass": "כל קריטריון מוצהר עבר בכל ריצה ({m} קריטריונים, {R} ריצות).",
        "cells": " - נספר לפי קריטריון × ריצה",
        "state_pass_doubt": "כל הקריטריונים המוצהרים עברו ({of}), אך איכות הנתונים מוטלת בספק - ראו איכות הנתונים.",
        "state_obs": "מה בולט:",
        "state_obs_many": "אין קובץ בדיקות ואין פרופיל: {k} תצפיות מחוץ לגבול מתוך {n} שנבדקו{src}.",
        "state_obs_none": "שום דבר לא בולט בהקלטה הזאת.",
        "state_obs0": "אין כאן מה שיכול לעבור או להיכשל.",
        "win_of": "{run}: {win}",
        "counts": "✔ {pass} עברו · ✖ {fail} נכשלו · ? {inconclusive} לא חד-משמעיים · – {not_evaluated} לא הוערכו",
        "partial": " ({n} ניתנים לבדיקה רק בחלקם)", "waived": " · {n} בפטור",
        "obs_count": "תצפיות (אף פעם לא כישלון): {k} מחוץ לגבול מתוך {n} שנבדקו{src}.",
        "obs_src": {"auto": "{n} בבדיקה האוטומטית של האפליקציה", "profile": "{n} בגבולות הפרופיל המוצע", "other": "{n} אחרות"},
        "id_files_many": "**קבצים:** {n} ריצות ({first} … {last}; כל אחת עם ה-hash שלה ב'איך נבדק')",
        "id_filedate": "תאריך הקובץ {d}", "id_nodate": "התאריך לא הוקלט", "id_len": "באורך {s} ש'",
        "id_phase": "{how} {t0} – {t1} ש'", "id_profile": "**פרופיל** {id} v{v}, {how}", "id_chosen": "נבחר",
        "id_suggested": "מוצע (תצפיות)", "id_report": "**דוח** `{id}` גרסה {rev}, הופק {at}",
        "id_config": "**תצורה** `{hash}`", "id_stamp": "*נכתב אוטומטית - אדם עוד לא עבר עליו*",
        "nav_ok": "ניווט: {o} נשאר במרחק אופקי של עד {d} מ׳ מ־{ref}{less}, {what}; הכי רחוק בשנייה {t}.",
        "nav_ref": {"truth": "המסלול האמיתי שבהקלטה", "gnss": "מקלט ה־GNSS של ההקלטה, שיש לו שגיאה משלו", "precise": "המקלט המדויק יותר", "chosen": "לפי הבחירה"},
        "each_files": "{n} הקלטות", "each_head": "**{n} הקלטות של דברים שונים** - לכל אחת דיווח משלה, ושום דבר לא מושווה ביניהן.",
        "each_groups": "**{n} הקלטות מ־{k} סוגים שונים** - לכל אחת דיווח משלה, ורק הקלטות מאותו סוג מושוות זו לזו.",
        "each_fail": "{k} מתוך {n} הקריטריונים שהוצהרו נכשלו.", "each_pass": "{n} מתוך {of} הקריטריונים שהוצהרו עברו.", "each_dep": "{n} חריגות, לפי סדר הזמן: {list}.", "each_dep1": "חריגה אחת:",
        "each_none": "שום דבר לא בולט.", "each_more": "ועוד {n} הקלטות - לכל אחת פרק משלה בהמשך.",
        "how_time": "בסיס הזמן: השעון של ההקלטה עצמה, בשניות (מדדי מדרגה - מהמדרגה)",
        "how_rate": "דגימה ב-{r} Hz (זמן מדויק עד ±{dt} ש')",
        "how_gate_ok": "איכות הנתונים: שמיש", "how_gate_hit": "איכות הנתונים: {n} מעברים הפכו ללא חד-משמעיים (איכות הנתונים)", "q_hit": "◐ {n} הכרעות הושפעו", "how_gate_doubt": "איכות הנתונים: בספק - ראו איכות הנתונים",
        "how_ne": "לא הוערכו: {n} (ראו כיסוי)", "how_ne_none": "לא הוערכו: אין",
        "ev_many": "{first} ועוד {n} קריטריונים", "ev_one": "{first} ועוד קריטריון אחד", "ev_merged": " · {n} ממצאים אוחדו", "margin_w": "מרווח", "ev_was": "נמדד {m}", "ev_out": "מחוץ לגבול {a} ש'", "ch_failed": "נכשל ב־{k} מתוך {n} ריצות", "ch_worst": "הגרועה {run}", "ch_more": "עוד {n} קריטריונים נכשלו - ראו תוצאות.", "ev_beside": "; איתו: {list}",
        "gate_gap": "ב-{s} יש פער של {g} ש' ב-{t} ש' - יותר מ-1 ש' שמותר: אי אפשר לסמוך על המעבר",
        "gate_missing": "ל-{s} חסרים {p} % מהערכים - יותר מ-1 % שמותר: אי אפשר לסמוך על המעבר",
        "q_affected": "הכרעות שאיכות הנתונים הפכה ללא חד-משמעיות:", "q_none_affected": "איכות הנתונים לא השפיעה על אף הכרעה (פער עד 1 ש' ועד 1 % ערכים חסרים בסיגנל מותרים).",
        "gl_met": "{p} / {n}", "gl_inc": " ({n} לא חד-משמעיים)", "sec": "ש'",
        "ev_ref": "ייחוס", "ev_tol": "סבולת", "ev_limit": "גבול", "ev_final": "ערך סופי", "ev_os_limit": "החריגה המותרת", "ev_plot": "הראיה: {c}", "ev_cap": "נמדד {m} מול הגבול {l}, ב-{t} ש'.", "ev_cap_m": "נמדד {m}, ב-{t} ש'.", "ev_cap_t": "ב-{t} ש'.",
        "ev_more": "עוד {n} אירועים שנכשלו - ראו תוצאות.", "at_t": "ב-⁨{t}⁩ ש'", "out_span": "{at} (מחוץ לגבול ⁨{d}⁩ ש' בסך הכול, בתוך ⁨{a} – {b}⁩)", "out_span0": "{at} (מחוץ לגבול בתוך ⁨{a} – {b}⁩)",
        "how": "**נבדק מול:** {list}.",
        "how_req": "{f} ({n} קריטריונים)", "how_auto": "הבדיקות של האפליקציה עצמה (תצפיות)",
        "how_win": "נשפט בזמן {how} {t0} – {t1} ש'", "how_wins": "נשפט בזמן {how} - לכל אחת מ-{n} הריצות חלון משלה, בתוך {t0} – {t1} ש' (כיסוי)", "airborne": "באוויר", "armed": "חמוש", "working": "עובד",
        "top": "**מה בולט:**", "top_also": "**מה עוד בולט:**", "top_more": "ועוד {n}: {list}. [כולן](#{at}).", "top_more1": "ועוד אחת: {list}. [שתיהן](#{at}).", 
        "not_checked": "**לא נבדק:** {list}.", "nc_limit": "האם זה מתקבל על הדעת (לא הוגדר גבול)", "top_failed": "**נכשלו:**",
        "top_chain": "**בשרשרת** (הרכיבים שמחוץ לגבולות שלהם - תצפיות):", "top_chain_more": "עוד {n} חורגים או מוגבלים - [טבלת השרשרת](#{at}).",
        "top_diff_noise": "**בין הקבצים:** {large} מתוך {n} סיגנלים שונים מעבר לרעש של עצמם. {text}.",
        "top_diff": "**בין הקבצים:** {large} מתוך {n} סיגנלים שונים מאוד{small}. {text}.", "top_diff_small": ", {n} מעט",
        "paper": "**דוח** `{id}` גרסה {rev}, הופק {at}",
        "glance": "**במבט אחד:**",
        "review": "**נסקר על ידי:** ____________ · **החלטה:** ____________ · **תאריך:** ________",
        "head": ["", "קריטריון", "נמדד", "גבול", "מרווח", "בזמן (ש', זמן ההקלטה)", "כלל · חלון", "ריצה", "מקור"],
        "step_from": "מהמדרגה ב-{t} ש'", "whole": "כל ההקלטה",
        "rules": {"every sample in the window": "כל דגימה בחלון", "from the time given on": "מהזמן שניתן והלאה",
                  "the peak after the step": "השיא אחרי המדרגה", "10 % to 90 % of the step": "10 % עד 90 % מהמדרגה",
                  "the mean of the last part of the window": "הממוצע של החלק האחרון של החלון", "the first moment of each": "הרגע הראשון של כל אחד"},
        "no_crit": "אין קריטריונים מוצהרים. שימו קובץ בדיקות ליד ההקלטה (חלונית הבדיקות כותבת אחד) או בחרו פרופיל, "
                   "והטבלה הזו תיתן לכל קריטריון הכרעה.",
        "footer": "{counts}. מרווח: חיובי בתוך הגבול, שלילי מחוצה לו.",
        "obs_head": ["", "תצפית", "בזמן (ש')", "ריצה"],
        "obs_title": "**תצפיות** - נמצאו בספים של האפליקציה עצמה; מוצגות, אף פעם לא כישלון:",
        "obs_profile": "**מחוץ לגבולות הפרופיל המוצע** - תצפיות, אף פעם לא כישלון (בחרו את הפרופיל כדי לשפוט מולם):",
        "cov_head": ["ריצה", "קריטריונים", "נשפטו", "לא הוערכו", "חלקיים", "החלון שנשפט"],
        "cov_all": "כל ההקלטה", "cov_own": "החלון של כל קריטריון (תוצאות)", "cov_none": "אין מה לכסות: רצו רק התצפיות של האפליקציה עצמה.",
        "cov_why": "**לא הוערכו:**",
        "q_head": ["ריצה", "אורך (ש')", "סיגנלים", "סיגנלים עם פערים", "אבד בפערים (ש')", "זמן חוזר אחורה", "ערכים חסרים", "שער"],
        "q_ok": "✔ שמיש", "q_doubt": "? בספק",
        "q_note": "אותה בדיקה כמו בחלונית איכות הנתונים. אבד בפערים: הזמן הרב ביותר שסיגנל אחד איבד בהפסקות; ערכים חסרים הם דגימות NaN. הקלטה בספק הופכת מעבר "
                  "ללא חד-משמעי: ייתכן שהקריטריונים לא ראו את הרגעים החסרים.",
        "m_vocab": "**הכרעות.** ✔ עבר: בתוך הגבול המוצהר בכל דגימה שהכלל שלו מונה. ✖ נכשל: מחוץ לגבול מוצהר. ? לא חד-משמעי: "
                   "הנתונים לא הכריעו (חסרים, בספק). – לא הוערך: לא בהקלטה, או ניתן לבדיקה רק בחלקו. w פטור: מוצהר, מופיע, לא נשפט. "
                   "קטע מחוץ לגבול נמשך מהדגימה הראשונה בחוץ עד הדגימה הראשונה שחזרה פנימה (כל דגימה עומדת עד הבאה) - כך נספרים "
                   "הזמן בחוץ והסוף שלו.",
        "m_rule": "**מה יכול להיכשל.** רק קריטריון שמישהו הצהיר עליו - דרישה בקובץ בדיקות או פרופיל שבחרתם. מה שהאפליקציה "
                  "מוצאת בעצמה (בספים שלה: תנודות, עקיבה, פערים) הוא תצפית, מדורגת ומקושרת, אף פעם לא כישלון; ממצאים בטווח 2 ש' "
                  "זה מזה הם אירוע אחד.",
        "m_window_all": "**מתי.** כל קריטריון בחלון שלו (טבלת התוצאות אומרת איזה); כל ההקלטה כשאינו נוקב בחלון. הזמנים הם השעון של ההקלטה, בשניות.",
        "m_defs": "**הגדרות** (כל מדד מדרגה; המדרגה מתחילה בתחילת החלון של הבדיקה `t0` - נתון, לא מזוהה):",
        "m_def": {"overshoot": "*חריגה* - השיא אחרי המדרגה מעבר לערך הסופי, באחוזים מהמדרגה (ערך התחלתי: החציון של הדגימות לפני שהתגובה עוזבת אותו; ערך סופי: הממוצע של השנייה האחרונה בחלון)",
                  "rise": "*זמן עלייה* - מ-10 % עד 90 % מהמדרגה, נספר מהמדרגה",
                  "settle": "*זמן התייצבות* - מהמדרגה עד שהסיגנל נשאר בתוך הרצועה (הרצועה של הבדיקה, או האחוז שלה מהמדרגה סביב הערך הסופי) עד סוף החלון",
                  "sserror": "*שגיאת מצב מתמיד* - הממוצע של החלק האחרון בחלון (שנייה אחת אם הבדיקה לא אומרת אחרת) מול היעד"},
        "m_gate": "**שער איכות הנתונים.** מעבר על סיגנל עם פער ארוך מ-{g} ש' או יותר מ-{m} % ערכים חסרים אינו חד-משמעי; הקלטה שבה הזמן חוזר אחורה, יותר מ-1 % חסר או יותר מ-5 % אבד בפערים הופכת כל מעבר ללא חד-משמעי.",
        "m_window": "**מתי.** חוגים ורגעים נשפטים בזמן שהכלי עובד - באוויר (לפי הגובה), אחרת חמוש; סיגנל שהוא העתק מדויק של "
                    "הפקודה שלו אינו נשפט.",
        "m_config": "**תצורה** `{hash}`: {inputs}{checks}; Signal Viewer {app}. אותם קבצים ובדיקות נותנים אותו קובץ תוצאות, "
                    "בית אחר בית.",
        "m_reproduce": "**לשחזור:**",
        "pf_chosen": "**פרופיל: {kind}.** נשפט מול: {list}.",
        "pf_guess": "**פרופיל (הצעה): {kind}** - השמות נראים כך. הגבולות שלו רצו כתצפיות בלבד; כתבו `[[profile {id}]]` "
                    "(או בחרו את סוג האובייקט שלו במפה) כדי לשפוט מולם: {list}.",
        "pf_none": "**פרופיל: אין** - שום דבר בשמות לא אומר מה הכלי. כתבו `[[profile KIND]]` - aircraft, uav, drone, missile, "
                   "ship או vehicle - כדי לשפוט מול הגבולות שלו.",
        "pf_guess_final": "**פרופיל (הצעה): {kind}** - השמות נראים כך. הוא לא נבחר: הגבולות שלו רצו כתצפיות בלבד: {list}.",
        "pf_none_final": "**פרופיל: אין** - שום דבר בשמות לא אומר מה הכלי; גבולות של שום כלי לא שפטו אותו.",
        "pf_not": "לא נדרש מסוג כזה: {list}.", "pf_missing": "נדרש, לא בהקלטה: {list}.",
        "pf_generic": "**פרופיל: כללי** - בלי גבולות של סוג; רק קובץ הבדיקות והתצפיות של האפליקציה.",
        "how_pf": "הפרופיל {kind} v{v}", "how_pf_guess": "הפרופיל {kind} v{v} (הצעה - תצפיות)",
        "rg_line": "**מול קו הבסיס** `{hash}` ({files}): {counts}.",
        "rg_counts": {"new_fail": "✖ {n} נכשלים לראשונה", "fixed": "✔ {n} תוקנו", "still_fail": "{n} עדיין נכשלים",
                      "changed": "~ {n} זזו", "new": "{n} בדיקות חדשות", "gone": "{n} כבר לא נבדקים"},
        "rg_same": "דבר לא השתנה", "rg_obs": "תצפיות מחוץ לגבולות האפליקציה: {a} אז, {b} עכשיו.",
        "rg_head": ["", "קריטריון", "גבול", "לפני", "עכשיו", "מרווח לפני", "מרווח עכשיו"],
        "rg_mark": {"new_fail": "✖ חדש", "fixed": "✔ תוקן", "still_fail": "✖ עדיין", "changed": "~ זז", "new": "חדש", "gone": "הוסר"},
        "rg_nofile": "ל-[[regression]] דרוש קו בסיס: קובץ תוצאות שנכתב ליד דוח קודם (`<report>.results.json`) - "
                     "`[[regression earlier.results.json]]`.",
        "rg_bad": "אי אפשר לקרוא את קו הבסיס {f} ({e}) - תנו את קובץ התוצאות שנכתב ליד דוח קודם.",
    },
}

import contextvars

# the command that makes this report again, set by the command line while it builds one (app/autoreport.make): Method
# prints exactly what results.json holds; in the app (no command) Method writes the files' own `report --auto`
REPRODUCE: "contextvars.ContextVar[str]" = contextvars.ContextVar("reproduce", default="")

# the items page 1 shows (failed events, observation events) - the command line writes them into results.json (A11)
OPENING: "contextvars.ContextVar[Optional[List[Dict[str, Any]]]]" = contextvars.ContextVar("opening", default=None)


def _shown(item: Dict[str, Any]) -> None:
    lst = OPENING.get()
    if lst is not None:
        lst.append(item)

TOP_EVENTS = 3
GLANCE = 5
_MEMO: Dict[Any, Dict[str, Any]] = {}


def _w(p: Part) -> Dict[str, Any]:
    return W.get(p.lang, W["en"])


def judged(p: Part, rids: Sequence[str]) -> Dict[str, Any]:
    """The rows, the checks files, the data quality and the configuration of these runs - found once per document."""
    from app.reportparts import _SHARED
    memo = _SHARED.get(id(p.extra))
    key = ("verdicts", tuple(rids), p.lang)
    if memo is not None and key in memo:
        return memo[key]
    from app.verdict_rows import pick_profile, profile_ref, profile_rows, rows_of
    from app.version import __version__
    pick = pick_profile(p.store, rids, str(((memo or {}).get("profile") or {}).get("want") or ""))
    rows, used = rows_of(p.store, rids, p.lang, pick)
    quality = {rid: data_quality(p.store, rid) for rid in rids}
    rows = gate_rows(rows, {p.store.get(r).name: q for r, q in quality.items()}, p.lang)
    paths = [p.store.get(r).run.file_path or p.store.get(r).name for r in rids]
    missing = {rid: profile_rows(p.store, rid, pick, p.lang)[1] for rid in rids} if pick else {}
    out = {"rows": rows, "used": used, "quality": quality, "config": vd.configuration(paths, __version__, used, profile_ref(pick)),
           "app": __version__, "summary": gated(vd.summary(rows), quality), "pick": pick, "missing": missing}
    if memo is not None:
        memo[key] = out
    return out


def gated(s: Dict[str, Any], quality: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """A5: a Pass on a recording in doubt is not a Pass - it reads inconclusive (the counts stay as judged)."""
    doubt = any(q["doubt"] for q in quality.values())
    return {**s, "doubt": doubt, "state": "inconclusive" if doubt and s["state"] == vd.PASS else s["state"]}


def data_quality(store, rid: str) -> Dict[str, Any]:
    """The gate's numbers for one run, from the same check as the overview and the Data quality panel
    (svcore/quality.run_quality) so they cannot disagree: signals with gaps, the longest time lost in gaps, time going
    back, missing values."""
    from app.reportparts_messages import byte_streams
    from svcore.quality import run_quality
    lr = store.get(rid)
    run = lr.run
    # a byte stream's columns are not measurements (the overview leaves them out too): a tx and an rx column that take
    # turns are each empty half the time - that is the format, not missing data (RP-1)
    streams = set(byte_streams(store, rid))
    q = run_quality((n, sg.time if sg.time is not None else run.time, sg.data, store.is_state(f"{rid}/{n}"))
                    for n, sg in run.signals.items() if n not in streams)
    rows = q["signals"]
    length = float(run.end_time - run.start_time) if run.end_time > run.start_time else 0.0
    # a signal written only when it changes (an event or mode channel: a handful of samples) has pauses, not gaps
    lost = max((float(r.get("gapTime") or 0.0) for r in rows if not r.get("event") and int(r.get("n") or 0) >= 20), default=0.0)
    from svcore.off_state import off_in
    off = off_in(run)                                    # empty exactly while a mode has no command: not values that are missing
    rows = [{**r, "missing": 0, "missingPct": 0.0} if r["name"] in off else r for r in rows]
    missing = sum(int(r.get("missing") or 0) for r in rows)
    total = sum(int(r.get("n") or 0) for r in rows if not r.get("event"))
    share = missing / total if total else 0.0
    back = sum(int(r.get("backwards") or 0) for r in rows)
    # in doubt: time running backwards, more than 1 % of the numbers missing, or more than 5 % of the recording lost in gaps
    doubt = back > 0 or share > 0.01 or (length > 0 and lost > 0.05 * length)
    per = {r["name"]: {"gap": float(r.get("gapTime") or 0.0), "at": r.get("firstGap"), "missing": float(r.get("missingPct") or 0.0)}
           for r in rows}
    return {"length": round(length, 3), "signals": len(rows), "gaps": q["count"]["gaps"], "longest": lost, "back": back,
            "missing": missing, "share": share, "doubt": bool(doubt), "per": per}


GAP_TOL = 1.0                    # s: a gap up to this long in a judged signal is tolerated (Method says so)
MISSING_TOL = 1.0                # %: of a judged signal's values missing


def gate_rows(rows: List[Dict[str, Any]], quality: Dict[str, Dict[str, Any]], lang: str = "en") -> List[Dict[str, Any]]:
    """A5 per check: a pass on a signal with a gap longer than GAP_TOL or more than MISSING_TOL % of its values missing
    is inconclusive - the reason says which and where (`quality` by run name)."""
    w = W.get(lang, W["en"])
    out = []
    for r in rows:
        q = (quality.get(r["run"]) or {}).get("per", {}).get(r["signal"]) if r["normative"] and r["verdict"] == vd.PASS else None
        if q and (q["gap"] > GAP_TOL or q["missing"] > MISSING_TOL):
            why = (w["gate_gap"].format(s=r["signal"], g=vd.fmt(round(q["gap"], 2)), t=vd.fmt(round(q["at"] or 0.0, 2)))
                   if q["gap"] > GAP_TOL else w["gate_missing"].format(s=r["signal"], p=vd.fmt(round(q["missing"], 2))))
            r = {**r, "verdict": vd.INCONCLUSIVE, "reason": why, "gated": True}
        out.append(r)
    return out


def _counts(w: Dict[str, Any], s: Dict[str, Any]) -> str:
    c = s["counts"]
    out = " · ".join(x for x, k in zip(w["counts"].split(" · "), ("pass", "fail", "inconclusive", "not_evaluated")) if c[k] or k == "pass").format(
        **{k: c[k] for k in ("pass", "fail", "inconclusive", "not_evaluated")})      # ("0 passed" is an answer; a kind there is none of is not counted - a ✖ beside a 0 marked a passed report red)
    if s["partial"]:
        out += w["partial"].format(n=s["partial"])
    if c[vd.WAIVED]:
        out += w["waived"].format(n=c[vd.WAIVED])
    return out


def said_above(p: Part) -> bool:
    """The document opens with [[bottomline]]: when nothing was declared its one line says so, and the parts under it
    ([[verdicts]], [[coverage]], [[comparison]], [[campaign]]) do not say it again - an empty one writes nothing and its
    heading goes (app/reportparts.py QUIET_UNDER). Written alone, each still says its one italic line."""
    return "bottomline" in p.doc_parts


def _obs_src(w: Dict[str, Any], rows: Sequence[Dict[str, Any]]) -> str:
    """Where the observations outside come from - the automatic check (`check --auto` counts the same), a suggested
    profile's limits: " (3 by ..., 3 by ...)", or ''."""
    out = [r for r in rows if not r["normative"] and r["verdict"] == vd.FAIL]
    k = {"auto": sum(r["source"] == vd.AUTO_SOURCE for r in out), "profile": sum(vd.of_profile(r) for r in out)}   # not by the source's (translated) words
    k["other"] = len(out) - k["auto"] - k["profile"]
    src = ", ".join(w["obs_src"][x].format(n=n) for x, n in k.items() if n)
    return " (%s)" % src if src else ""


def _obs_line(w: Dict[str, Any], s: Dict[str, Any], rows: Sequence[Dict[str, Any]]) -> str:
    """A1: the observations counted from the same rows, and where the ones outside come from."""
    return w["obs_count"].format(n=s["observations"], k=s["observations_outside"], src=_obs_src(w, rows))


def _state_line(w: Dict[str, Any], s: Dict[str, Any], rows: Sequence[Dict[str, Any]] = ()) -> str:
    st, of = s["state"], s["total"] - s["counts"][vd.WAIVED]
    if st == "findings_only":                            # one line: nothing declared, and what was looked at all the same
        why = (w["state_obs_many"].format(n=s["observations"], k=s["observations_outside"], src=_obs_src(w, rows))
               if s["observations"] else w["state_obs0"])
    elif st == vd.FAIL:
        left = s["counts"][vd.INCONCLUSIVE] + s["counts"][vd.NOT_EVALUATED]      # a reader takes "2 of 5 failed" for three that passed
        why = w["state_fail_left" if left else "state_fail"].format(n=s["counts"][vd.FAIL], of=of, k=left)
    elif st == vd.INCONCLUSIVE and s["doubt"] and not s["counts"][vd.INCONCLUSIVE]:
        why = w["state_pass_doubt"].format(of=of)
    elif st == vd.INCONCLUSIVE:
        why = w["state_inc"].format(n=s["counts"][vd.INCONCLUSIVE], of=of)
    elif st == vd.NOT_EVALUATED:
        why = w["state_ne"].format(of=of)
    else:
        why = w["state_pass"].format(of=of)
    return "%s - %s" % (w["state"][st], why)


def _windows(p: Part, rids: Sequence[str]) -> List[str]:
    from app.validity import active_window
    w = _w(p)
    out = []
    of = []
    for rid in rids:
        win = active_window(p.store, rid)
        if win:
            out.append(w["how_win"].format(how=w.get(win["how"], win["how"]), t0=vd.fmt(round(win["t0"], 1)),
                                           t1=vd.fmt(round(win["t1"], 1))))
            of.append(w["win_of"].format(run=p.store.get(rid).name, win=out[-1]))
    same = len(set(out)) == 1 and len(out) == len(rids)  # one window that is every run's needs no name
    out = sorted(set(out))
    if 1 < len(rids) and len(out) <= 2 and not same:     # a window is some file's: say whose
        return of
    if len(out) > 2:                                     # many runs, each its own window: one line, the details in Coverage
        wins: List[Dict[str, Any]] = [x for x in (active_window(p.store, rid) for rid in rids) if x]
        return [w["how_wins"].format(how=w.get(wins[0]["how"], wins[0]["how"]), n=len(wins),
                                     t0=vd.fmt(round(min(x["t0"] for x in wins), 1)), t1=vd.fmt(round(max(x["t1"] for x in wins), 1)))]
    return out


def bottomline(p: Part, rids: Sequence[str], highlights: List[Dict], facts: List[Dict], o: Dict):
    """The opening (skeleton B): what a manager reads and stops - page 1 alone answers."""
    w, S_ = _w(p), p.S
    if not rids:
        p.say("*%s*" % S_["sum_none"])
        return
    j = judged(p, rids)
    s, rows = j["summary"], j["rows"]
    if len(rids) > 1:                                    # recordings of different things: a line each, their sections say the rest
        from app.report_kinds import kinds
        groups = kinds(p.store, rids)
        if len(groups) > 1:
            _each(p, rids, groups, j)
            return
        facts = [f for f in facts if f["key"] in SHARED]       # (a length, a distance: one recording's, and nobody said whose)
    elif p.among:
        facts = [x for x in facts if x.get("rids") == list(rids)]
        highlights = [x for x in highlights if set(rids) <= set(x.get("rids") or rids)]
    head = _state_line(w, s, rows)
    per_run = len(rids) > 1 and not any(r["kind"] == "fidelity" for r in rows if r["normative"])   # a pair's check is not per run
    if per_run and s["state"] in (vd.FAIL, vd.PASS):     # A1: several runs - criteria first, the cells labelled
        c = vd.campaign(rows, [p.store.get(r).name for r in rids])
        if c["normative"]:
            k = "state_runs_fail" if s["state"] == vd.FAIL else "state_runs_pass"
            head = "%s - %s" % (w["state"][s["state"]], w[k].format(k=sum(1 for ch in c["checks"] if ch["fail"]),
                                                                  m=len(c["checks"]), r=len(c["runs_failed"]), R=len(rids)))
    out = {r: doc_departures(p, r) for r in rids}
    if "method" in p.doc_parts:                  # small, over everything: a machine wrote this and nobody read it yet; what it is about
        p.say((ANSWER if p.foldable else "") + _identity(p, rids, j, "what") if p.among else "%s · %s" % (w["id_stamp"], _identity(p, rids, j, "what")))
    if s["state"] == "findings_only":
        some = any(d["items"] for d in out.values())
        # a level that changed and stayed: said, never "nothing" over it (as the line over the recording)
        moved = [] if some else [(p.store.get(r).name, x) for r in rids for x in [changed(p.store, r, p.lang)] if x]
        said_ = " ".join(("\u2068%s\u2069" % f + ": " if len(rids) > 1 else "") + x for f, x in moved[:3]) + (" …" if len(moved) > 3 else "")
        head = "%s - %s" % (w["state"]["findings_only"], w["state_obs"] if some else said_ or w["state_obs_none"])
    p.say(head)
    if s["state"] != "findings_only":
        p.say(_counts(w, s) + (w["cells"] if per_run else ""))
    from app.reportparts import _SHARED
    against = ((_SHARED.get(id(p.extra)) or {}).get("against") or {}).get("file")
    if against:                                          # skeleton B: the change against the baseline, on page 1
        try:
            g = _against(p, rids, against)
            p.say(w["rg_line"].format(hash=g["baseline"]["hash"] or "—", files=", ".join(g["baseline"]["inputs"]) or "—",
                                      counts=_rg_counts(w, g)))
        except Exception:                                # the [[regression]] part says what is wrong with the file
            pass
    # RP-1 (owner, 2026-12-22: findings first, paperwork last): in a document that has [[method]] the hashes, the report's
    # id, what it was checked against and the sign-off line are said there, at the end; page 1 keeps what the recording is
    paper_later = "method" in p.doc_parts
    if not paper_later:
        p.say(_identity(p, rids, j, "all"))
        p.say(_how_line(p, rids, j))
    # A1 / A7 / A11 (engineer, sign-off round 5): page 1's items are the events of the one model (vd.events) - the same
    # ids, spans and merged rows as results.json's `events`; a finding that is not a row (a stage's tracking, a special
    # moment) stays in its section, never joined to a line here
    allev = vd.events(rows)
    evs = [e for e in allev if e["normative"]]
    by = {r["id"]: r for r in rows}
    rid_of = {p.store.get(r).name: r for r in rids}
    # the section where the app found it (What to look at's link): a finding at the same moment of the same run
    found = [h for h in highlights if "t0" in h and h.get("at")]

    def go(e: Dict[str, Any]) -> str:
        h = next((h for h in found if (not h.get("run") or h.get("run") == rid_of.get(e["run"]))
                  and h["t0"] <= e["t1"] + vd.EVENT_GAP and h["t1"] >= e["t0"] - vd.EVENT_GAP), None)
        return " · [%s](#%s)" % (S_["sum_go"], h["at"]) if h else ""

    def ev_line(e: Dict[str, Any], mark: str) -> str:
        """One event: its id, run, span, the lead row in full (its measured value with the unit, the margin), how many
        rows were merged (their ids are results.json's) - shortened by leaving the members out, never by cutting."""
        mine = [by[i] for i in e["rows"] if by[i]["normative"]]
        r = _lead(e, by)
        u = vd.unit(r)
        span = vd.fmt(round(e["t0"], 2)) if e["t1"] - e["t0"] < 0.005 else "%s – %s" % (vd.fmt(round(e["t0"], 2)), vd.fmt(round(e["t1"], 2)))
        what = _crit(r) if len(mine) <= 1 else (w["ev_one"] if len(mine) == 2 else w["ev_many"]).format(first=_crit(r), n=len(mine) - 1)
        d = _dec(r["measured"])
        nums = ""
        if r["measured"] is not None:
            nums = " - " + w["ev_was"].format(m=_fixed(r["measured"], d, u))
            if e["t1"] - e["t0"] >= 0.005 and r["at"] is not None:
                nums += " " + w["at_t"].format(t=vd.fmt(round(r["at"], 2)))
        # which else failed in the same stretch, by name and size - "and 1 more" sent the reader to look for it
        beside = [by[i] for i in e["rows"] if by[i]["normative"] and by[i]["id"] != r["id"]]
        nums2 = w["ev_beside"].format(list=", ".join("%s (%s)" % (q["name"].replace("m/s/s", "m/s²"), _fixed(q["measured"], _dec(q["measured"]), vd.unit(q))) if q["measured"] is not None
                                                     else q["name"] for q in beside[:3]) + (" …" if len(beside) > 3 else "")) if beside else ""
        more = w["ev_merged"].format(n=e["merged"]) if e["merged"] > max(len(mine), 1) else ""
        _shown({"id": e["id"], "kind": "failed" if e["normative"] else "observation", "t0": round(e["t0"], 3),
                "t1": round(e["t1"], 3), "merged": e["merged"], "rows": e["rows"]})
        return "- %s %s%s%s · %s %s%s%s" % (mark, ("%s · " % e["run"]) if len(rids) > 1 else "", what, nums, span, w["sec"], (more if not mine else "") + nums2, go(e)) if e["t1"] - e["t0"] < 0.005 or not mine else "- %s %s%s%s · %s%s" % (
            mark, ("%s · " % e["run"]) if len(rids) > 1 else "", what, nums, w["ev_out"].format(a=span) + nums2, go(e))
    n_failed = 0
    if evs and per_run:                                  # several runs: a line a criterion - in how many, the worst - not a line a run
        checks = [c for c in vd.campaign(rows, [p.store.get(r).name for r in rids])["checks"] if c["fail"]]
        # in the most runs first, then by how far the worst is past its limit, in shares of the limit
        checks.sort(key=lambda c: (-c["fail"], -abs((c["worst"] or {}).get("margin") or 0.0) / (abs(c["limit"] or 0.0) or 1.0), c["name"]))
        n_failed = len(checks)
        p.say(w["top_failed"] + "\n\n" + "\n".join(_failed_across(p, c, rows, evs) for c in checks[:TOP_EVENTS]))
        if n_failed > TOP_EVENTS:
            p.say("*%s*" % w["ch_more"].format(n=n_failed - TOP_EVENTS))
    elif evs:           # A3 / A7: the failed criteria as events - one line per moment, its rows merged, the worst numbers
        # (an empty line before the list: the page's Markdown reads a list right under a line as that line's words)
        n_failed = len(evs)
        p.say(w["top_failed"] + "\n\n" + "\n".join(ev_line(e, "✖") for e in evs[:TOP_EVENTS]))
        if len(evs) > TOP_EVENTS:
            p.say("*%s*" % w["ev_more"].format(n=len(evs) - TOP_EVENTS))
    first = _leading(p, rids, out, max(0, TOP_EVENTS - n_failed), bool(evs), allev, highlights)
    from app.departures import alike
    one_kind = alike(p.store, rids)
    if len(rids) >= 2 and one_kind:                      # TM7: several runs - the change across them, on page 1
        from app.reportparts_campaign import opening
        across = opening(p, list(rids))
        if across:
            p.say(across)
    _between(p, rids, highlights)
    if evs or "trajectory" not in p.doc_parts or len(rids) > 2:      # (one run's scene, or a pair's, is the picture)
        if evs:
            _evidence(p, rids, rows)
        elif first is None:
            _whole(p, rids)
        else:
            from app.reportparts_gaps import draw
            draw(p, first[0], first[1])
    seen: Dict[str, Dict] = {}
    for f in facts:
        seen.setdefault(f["key"], f)
    if "req" in seen and len(rids) == 1:                 # A1: read from the one summary - an inconclusive check is not met
        c = s["counts"]
        seen["req"] = {**seen["req"], "value": w["gl_met"].format(p=c[vd.PASS], n=s["total"] - c[vd.WAIVED]) +
                       (w["gl_inc"].format(n=c[vd.INCONCLUSIVE]) if c[vd.INCONCLUSIVE] else "")}
    if "dur" in seen and len(rids) == 1:                 # the line over it says how long the recording is
        del seen["dur"]
        most = GLANCE - 1
    else:
        most = GLANCE
    if seen and one_kind:                                # (a distance and a duration of files that have nothing in common: whose?)
        iso = (lambda v: v) if p.lang == "en" else (lambda v: "⁨%s⁩" % v)
        p.say("%s %s" % (w["glance"], " · ".join("%s **%s**" % (f["label"], iso(f["value"])) for f in
                                                  sorted(seen.values(), key=lambda f: f["order"])[:most])))
    if p.final and not paper_later:
        p.say(w["review"])


SHARED = ("files", "req", "lag", "runs", "sets", "scen", "best")      # the key numbers that are of all the recordings together
ANSWER = "\u2064"            # before a recording's own opening in a report of several: seen by nobody, the page opens its section
EACH = 12


def nav_line(p: Part, d: Dict[str, Any]) -> str:
    """The navigation's result where nothing of it is a departure - a good answer is an answer: how near it stayed, to what.
    "" where a departure says it, or there was nothing to compare it with (that is said as not checked)."""
    from app.departures import _secs, iso, num
    from app.run_nav import alone_said, less, own_of
    w, nav = _w(p), d.get("nav") or {}
    n = (nav.get("nav") or [None])[0]
    if not n or any(x["stage"] == "navigation" for q in d["items"] for x in [q, *q["with"]]) or n.get("max") is None:
        return ""
    return w["nav_ok"].format(o=iso(n["name"]), d=num(n["max"]), t=_secs(n["t"]), less=less(n, p.lang, nav), ref=iso(own_of(n, nav)["ref"]),
                             what=w["nav_ref"][nav["kind"] if nav["kind"] in w["nav_ref"] else "chosen"]) + (" " + alone_said(n["far"], p.lang) if n.get("far") else "")


def owned(p: Part, rid: str, d: Dict[str, Any], against: bool = True) -> str:
    """What else is said of ONE recording: how near its target it came, how it ended, its navigation, what it does not hold."""
    return " ".join(x for x in (d["end"], d["note"], nav_line(p, d) or (d["against"] if against else ""), d["absent"]) if x)


def _each(p: Part, rids: Sequence[str], groups: Sequence[Sequence[str]], j: Dict[str, Any]) -> None:
    """The opening over recordings of different things: that they are, and each one's own answer in a line - good or bad, against
    what, where - with its section a press away. Nothing is counted or compared across them."""
    from app.departures import iso, short_of, text_of, unchecked
    from app.reportparts import heading_id
    w = _w(p)
    if "method" in p.doc_parts:
        p.say("%s · %s" % (w["id_stamp"], w["each_files"].format(n=len(rids))))
    p.say(w["each_head" if len(groups) == len(rids) else "each_groups"].format(n=len(rids), k=len(groups)))
    lines = []
    for r in list(rids)[:EACH]:
        d, name = doc_departures(p, r), p.store.get(r).name
        mine = [x for x in j["rows"] if x["run"] == name and x["normative"]]
        bad = [x for x in mine if x["verdict"] == vd.FAIL]
        said = []
        if mine:
            said.append((w["each_fail"].format(k=len(bad), n=len(mine)) if bad else w["each_pass"].format(n=sum(x["verdict"] == vd.PASS for x in mine), of=len(mine))))
        n = len(d["items"])
        if n:
            q = d["items"][0]
            if n == 1:
                said.append(w["each_dep1"] + " " + text_of({**q, "more": q["more"][:1], "with": []}, p.lang, bold=False))
            else:                                        # none of them is dropped: what came first in time is often not the heaviest
                first = sorted(d["items"][:3], key=lambda x: (x["t0"] is None, x["t0"] or 0.0))
                said.append(w["each_dep"].format(n=n, list="; ".join(short_of({**x, "with": []}, p.lang) for x in first) + (" …" if n > 3 else "")))
        elif not mine:
            said.append(changed(p.store, r, p.lang) or w["each_none"])
        nav = nav_line(p, d) or (unchecked("", d["navSaid"], p.lang) + "." if d["navSaid"] and not d["navSaid"]["checked"] else "")
        mark = "✖" if bad else "⚠" if n else "✔" if not mine or all(x["verdict"] == vd.PASS for x in mine) else "◐"
        go = " [%s](#%s)" % (p.S["sum_go"], heading_id(name)) if p.foldable else ""
        lines.append("- %s **%s** - %s" % (mark, iso(name), " ".join(x for x in (*said, nav) if x)) + go)
    p.say("\n".join(lines))
    if len(rids) > EACH:
        p.say(w["each_more"].format(n=len(rids) - EACH))


def _failed_across(p: Part, c: Dict[str, Any], rows: List[Dict[str, Any]], evs: List[Dict[str, Any]]) -> str:
    """A failed criterion over several runs: in how many of those it was judged in, and the worst - its size, when, from when to when."""
    from app.departures import iso
    w = _w(p)
    out = "- ✖ **%s** %s" % (c["name"].replace("m/s/s", "m/s²"), w["ch_failed"].format(k=c["fail"], n=c["judged"]))
    x = c["worst"]
    r = next((q for q in rows if x and q["run"] == x["run"] and q["name"] == c["name"] and q["verdict"] == vd.FAIL), None)
    if r is None:
        return out
    e = next((e for e in evs if r["id"] in e["rows"]), None)
    if e:                                                # A11: page 1's items are in results.json's opening
        _shown({"id": e["id"], "kind": "failed", "t0": round(e["t0"], 3), "t1": round(e["t1"], 3), "merged": e["merged"], "rows": e["rows"]})
    out += "; " + w["ch_worst"].format(run=iso(r["run"])) + (": " + _fixed(r["measured"], _dec(r["measured"]), vd.unit(r)) if r["measured"] is not None else "")
    if r["at"] is not None:
        out += ", " + w["at_t"].format(t=vd.fmt(round(r["at"], 2)))
    if r.get("first") is not None and r.get("last") is not None and r["last"] - r["first"] >= 0.005:
        out += ", " + w["ev_out"].format(a="%s – %s" % (vd.fmt(round(r["first"], 2)), vd.fmt(round(r["last"], 2))))
    return out


def doc_departures(p: Part, rid: str) -> Dict[str, Any]:
    """The departures of one recording (app/departures.py), found once per document: the opening, the table and the scene."""
    from app.departures import departures
    from app.reportparts import _SHARED
    from app.reportparts_chain import doc_chain
    memo = _SHARED.get(id(p.extra))
    key = ("departures", rid, p.lang)
    if memo is not None and key in memo:
        return memo[key]
    try:
        from app.reportparts import _chain_files
        chain: Optional[Dict[str, Any]] = doc_chain(p, rid, p.lang) if _chain_files(p.store, [rid]) else {}
    except Exception:                                    # a recording the chain was not written for: the rest still says what it found
        chain = None
    out = departures(p.store, rid, p.lang, chain)
    if memo is not None:
        memo[key] = out
    return out


def _leading(p: Part, rids: Sequence[str], out: Dict[str, Dict[str, Any]], room: int, after: bool, allev: List[Dict[str, Any]], highlights: List[Dict]) -> Optional[tuple]:
    """Says the leading departures; returns the heaviest as (its run, it) for the picture, None when nothing departs. The first screen (a manager had thirty seconds, 2026-12-25): at most three plain sentences in order of weight, the rest
    by name, how near the target it came, and what was not checked."""
    from app.departures import W as DW, across, alike, iso, text_of
    from app.reportparts_gaps import anchor
    w, dw = _w(p), DW.get(p.lang, DW["en"])
    at = next((h["at"] for h in highlights if h.get("part") == "gaps" and h.get("at")), "") if p.foldable else ""      # (a printed page has no links)
    # a declared criterion that failed on the same signal at the same time has said it already
    failed = [(e["run"], e["t0"], e["t1"], {x["signal"] for x in judged(p, rids)["rows"] if x["id"] in e["rows"]}) for e in allev if e["normative"]]
    told = lambda r, q: any(run == p.store.get(r).name and set(q["signals"]) & sg and q["t0"] is not None and q["t0"] <= b + 1 and q["t1"] >= a - 1 for run, a, b, sg in failed)      # noqa: E731
    kept = [(r, [q for q in out[r]["items"] if not told(r, q)]) for r in rids]
    # one list, one run or many: what several runs have is one item, with how many of them (app/departures.across)
    one_kind = alike(p.store, rids)
    every = [(q["run"], {**q, "run": p.store.get(q["run"]).name, **({} if one_kind else {"file": p.store.get(q["run"]).name})}) for q in across(kept, one_kind)] if len(rids) > 1 else [(rids[0], q) for q in kept[0][1]]
    lines = []
    for r, q in every[:room]:
        lines.append("%s%s" % (text_of(q, p.lang), " [%s](#%s)" % (p.S["sum_go"], anchor(r, q)) if at else ""))
        rows = [e for e in allev if not e["normative"] and q["t0"] is not None and e["t0"] <= q["t1"] + vd.EVENT_GAP and e["t1"] >= q["t0"] - vd.EVENT_GAP]
        _shown({"id": q["id"], "kind": "observation", "t0": None if q["t0"] is None else round(q["t0"], 3), "t1": None if q["t1"] is None else round(q["t1"], 3),
                "merged": 1 + len(q["with"]), "rows": [i for e in rows for i in e["rows"]]})
    if lines:
        p.say((w["top_also"] + "\n\n" if after else "") + "\n".join("%d. %s" % (i + 1, x) for i, x in enumerate(lines)))
    if len(rids) == 1 and lines and out[rids[0]].get("meanwhile"):
        p.say(out[rids[0]]["meanwhile"])
    rest = every[room:]
    if rest:
        say = ", ".join(list(dict.fromkeys(q["what"] for _r, q in rest))[:4]) + (" …" if len(rest) > 4 else "")
        line = w["top_more1" if len(rest) == 1 and room == 1 else "top_more"].format(n=len(rest), list=say, at=at)
        line = line.replace("….", "…")
        p.say(line if at else re.sub(r" \[[^\]]*\]\(#\)\.$", "", line))
    from app.run_gaps import run_gaps
    for r in rids if len(rids) <= 2 else ():                                       # WA-10: one departure that kept following another, three times or more
        tied = run_gaps(p.store, r, p.lang)
        if tied["head"]:
            p.say("%s**%s** %s" % ("%s: " % iso(p.store.get(r).name) if len(rids) > 1 else "", tied["head"], tied["lead"]))
    for r in rids if len(rids) <= 2 else ():             # every sentence is of one recording, and says of which when there are two
        said = owned(p, r, out[r], against=len(rids) > 1)
        if said:
            p.say(said if len(rids) == 1 else "**%s**: %s" % (iso(p.store.get(r).name), said))
    # what a reader might take for checked and was not
    left = [] if after or any(e["normative"] for e in allev) or _declared(p, rids) else [w["nc_limit"]]
    left.append(dw["not"])
    against = list(dict.fromkeys(out[r]["against"] for r in rids))      # (many runs: said when it is one thing for all of them)
    p.say(w["not_checked"].format(list="; ".join(left)) + "".join(" " + x for x in against if x and len(against) == 1 and (len(rids) > 2 or len(rids) == 1 and not nav_line(p, out[rids[0]]))))
    return every[0] if every else None


def _declared(p: Part, rids: Sequence[str]) -> bool:
    return any(r["normative"] for r in judged(p, rids)["rows"])


def _whole(p: Part, rids: Sequence[str]):
    """Nothing departs and there is no way flown to show: the recording itself - its first signals that move, under its modes."""
    from app.reportparts_base import sig_line
    from app.reportparts_gaps import mode_line
    import numpy as np
    for rid in rids[:1]:
        lines: List[Dict[str, Any]] = []
        for n in p.store.get(rid).run.signals:
            if p.store.is_state(f"{rid}/{n}"):
                continue
            y = np.asarray(p.store.signal(f"{rid}/{n}")[1], dtype=np.float64)
            y = y[np.isfinite(y)]
            if len(y) >= 2 and np.ptp(y) > 0:
                lines.append(sig_line(f"{rid}/{n}", n, len(lines), **({"axis": "right"} if lines else {})))
            if len(lines) == 2:
                break
        if lines:
            p.plot(p.store.get(rid).name, lines + mode_line(p, rid))


def _between(p: Part, rids: Sequence[str], highlights: List[Dict]):
    """RP-1: for two files, what changed between them - said on page 1 too, linked to its section."""
    w = _w(p)
    d = next((h for h in highlights if h.get("part") == "differences" and h.get("diff")), None) if len(rids) == 2 else None
    if d:
        c = d["diff"]
        p.say(w["top_diff" if c.get("limited") else "top_diff_noise"].format(large=c["large"], n=c["n"], small=w["top_diff_small"].format(n=c["small"]) if c["small"] else "",
                                   text=d["text"]) + (" [%s](#%s)" % (p.S["sum_go"], d["at"]) if d.get("at") else ""))


def _how_line(p: Part, rids: Sequence[str], j: Dict[str, Any]) -> str:
    """B4: what the recording was checked against, in one line (page 1; with [[method]] in the document, there)."""
    w = _w(p)
    rows = j["rows"]
    how = [w["how_req"].format(f=os.path.basename(c), n=len({r["name"] for r in rows if r["basis"] == "requirement" and c and
                                                              r["source"].startswith(os.path.basename(c))}))
           for c in j["used"]]
    if j["pick"]:
        how.append(w["how_pf" if j["pick"]["chosen"] else "how_pf_guess"].format(kind=_kind(p, j["pick"]), v=j["pick"]["profile"]["version"]))
    how.append(w["how_auto"])
    return w["how"].format(list=" · ".join(how + _windows(p, rids) + _how_more(p, rids, j)))


_LOG_LINES = ("logWarnings", "logErrors")          # what the log says of itself ranks under what was measured


def _evidence(p: Part, rids: Sequence[str], rows: List[Dict[str, Any]]):
    """B6: one evidence plot on page 1 - the worst failed criterion at its moment with its limit drawn; with no criterion
    failed, the worst observation outside (the first event's); the same size and style in every report and language."""
    from app.reportparts import _label, _on_the_line, _sig, _verdicts, sig_line
    w = _w(p)
    rid_of = {p.store.get(r).name: r for r in rids}
    cands = [r for r in rows if r["normative"] and r["verdict"] == vd.FAIL and r["signal"] and r["at"] is not None]
    cands.sort(key=lambda r: r["margin"] if r["margin"] is not None else 0.0)
    if not cands:
        evs = [e for e in vd.events(rows) if not e["normative"]]
        by = {r["id"]: r for r in rows}
        cands = [r for r in (_lead(e, by) for e in evs[:1]) if r["signal"]]
    for r in cands[:1]:
        rid = rid_of.get(r["run"])
        sig = r["signal"].split(",")[0]
        if not rid or sig not in p.store.get(rid).run.signals:
            continue
        if r["basis"] == "requirement" and r["kind"] in DRAWN:      # LEAP C: drawn as Checks draws it, the same headline
            of = [(rid, x) for _rid, res in _verdicts(p.store, [rid], p.lang)[1] for x in res]
            one = next((x for _, x in of if x.get("_picture") and x.get("signal") == sig and str(x["name"]).replace("m/s/s", "m/s²") == r["name"]), None)
            if one:
                _on_the_line(p, rid, one["_picture"], [q for q in of if q[1].get("_picture") is one["_picture"]], len(rids) > 1)
                return
        sid = "%s/%s" % (rid, sig)
        t, _y = _sig(p.store, sid)
        if not len(t):
            continue
        lines = [sig_line(sid, _label(p.store, sid, list(rids)), 0)]
        u = vd.unit(r)
        if r["kind"] == "fidelity":                      # a model against its test: the reference on the test's clock
            from app.reportparts_fidelity import compared
            try:
                c = compared(p.store, list(rids))
            except Exception:
                c = None
            from svcore.naming import without_unit
            rname = next((n for n in (p.store.get(c["ref"]).run.signals if c else [])
                          if n == sig or without_unit(n) == without_unit(sig)), None)
            if c and rname:
                sh = float((c.get("shift") or {}).get("seconds") or 0.0)
                rsid = "%s/%s" % (c["ref"], rname)
                lines.append(sig_line(rsid, "%s (%s)" % (_label(p.store, rsid, list(rids)), w["ev_ref"]), 1, tOffset=-sh))
                if r["limit"] is not None:               # B6: the tolerance drawn - the reference ± its declared band
                    import numpy as np
                    tr, yr = _sig(p.store, rsid)
                    tr = np.asarray(tr, dtype=float) - sh
                    yr = np.asarray(yr, dtype=float)
                    band = "%s ± %s" % (w["ev_tol"], vd.with_unit(r["limit"], u))
                    lines.append(sig_line(p.series(band, tr, yr + float(r["limit"])), band, 2, style="dash", width=1))
                    lines.append(sig_line(p.series(band + " ", tr, yr - float(r["limit"])), band + " ", 2, style="dash", width=1))
                lims = []
        lims = [r["limit"]] if r["limit"] is not None and r["kind"] in ("range", "") else []
        if r["kind"] == "range" and r["criterion"].count(",") == 1 and "∈" in r["criterion"] and r["limit"] is not None:
            lims = [r["limit"], -r["limit"]] if r["limit"] > 0 else [r["limit"], -r["limit"]]
        if r["kind"] in STEP_KINDS:                       # a step metric: the step, its final value and the overshoot allowed
            import re
            import numpy as np
            m = re.match(r"\s*([-\d.]+)", r["window"] or "")
            ts = float(m.group(1)) if m else float(t[0])
            y = np.asarray(_y, dtype=float)
            y0 = float(np.median(y[t < ts])) if np.any(t < ts) else float(y[0])
            # the step's own window (a second step after it is another one's): its last second is what it settled at
            m = re.match(r"\s*[-\d.]+\s*–\s*([-\d.]+)", r["window"] or "")
            te = float(m.group(1)) if m else float(t[-1])
            tail = (t <= te + 1e-9) & (t >= te - 1.0)
            y1 = float(np.nanmean(y[tail])) if tail.any() else float(y[-1])
            fin = ("%s %s %s" % (w["ev_final"], vd.fmt(y1, 3), vd.unit({"signal": sig}))).strip()
            lines.append(sig_line(p.series(fin, [ts, te], [y1, y1]), fin, 3, style="dot", width=1))
            if r["kind"] == "overshoot" and r["limit"] is not None:
                yl = y1 + float(r["limit"]) / 100.0 * (y1 - y0)
                name = w["ev_os_limit"]
                lines.append(sig_line(p.series(name, [ts, te], [yl, yl]), name, 2, style="dash", width=1))
            r = {**r, "at": max(r["at"], ts)}
        for k, lim in enumerate(lims):
            name = ("%s %s %s" % (w["ev_limit"], vd.fmt(lim), u)).strip() + (" " if k else "")
            lines.append(sig_line(p.series(name, [t[0], t[-1]], [lim, lim]), name, 2, style="dash", width=1))
        half = max((float(t[-1]) - float(t[0])) * 0.06, 2.0)
        rng = [max(float(t[0]), r["at"] - half), min(float(t[-1]), r["at"] + half)]
        # US-1: the value axis is the SIGNAL's (its own unit - an oscillation's row is in Hz, the pressure drawn is not);
        # the caption says only what there is (an observation has no limit, often no single measured value)
        su = vd.unit({"signal": sig}) or (u if r["kind"] in ("range", "", "fidelity") else "")
        at = "%.2f" % r["at"]
        cap = (w["ev_cap"].format(m=vd.with_unit(r["measured"], u), l=vd.with_unit(r["limit"], u), t=at) if r["measured"] is not None and r["limit"] is not None
               else w["ev_cap_m"].format(m=vd.with_unit(r["measured"], u), t=at) if r["measured"] is not None else w["ev_cap_t"].format(t=at))
        p.plot(w["ev_plot"].format(c=_crit(r)), lines, rng=rng, ylabel=("%s [%s]" % (sig.split(" [")[0], su)) if su else "", caption=cap)
        return


STAMP = [W[k]["id_stamp"].strip("*") for k in ("en", "he")]


def _identity(p: Part, rids: Sequence[str], j: Dict[str, Any], what: str = "all") -> str:
    """B2: one line - the files (a campaign: how many, the hashes in Method), the date, the length, the phases, the
    profile with its version, the report's id and revision, when it was made, the configuration hash, the stamp."""
    import datetime
    from app.validity import active_window
    w = _w(p)
    ins = j["config"]["inputs"]
    pick = j["pick"]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if what == "paper":                                  # RP-1: under [[method]] - the configuration line beside it has the hashes
        return " · ".join([w["paper"].format(id="TR-" + j["config"]["hash"], rev=1, at=now)] )
    hashed = what == "all"
    files = (", ".join(("%s (`%s`)" % (i["name"], i["sha256"][:8] if i["sha256"] else "—")) if hashed else i["name"] for i in ins) if len(ins) <= 3 else
             w["id_files_many"].format(n=len(ins), first=ins[0]["name"], last=ins[-1]["name"]))
    runs = [p.store.get(r).run for r in rids]
    t0 = min(float(r.start_time) for r in runs)
    if t0 > 1e9:                                         # the recording's own date; its zone only where the file states one
        zone = "" if all((p.store.get(r).load_report or {}).get("noZone") for r in rids) else " UTC"
        date = datetime.datetime.fromtimestamp(t0, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M") + zone
    else:
        paths = [r.file_path for r in runs if r.file_path and os.path.isfile(r.file_path)]
        ds = sorted({datetime.datetime.fromtimestamp(os.path.getmtime(x)).strftime("%Y-%m-%d") for x in paths})
        date = (w["id_filedate"].format(d=ds[0] if len(ds) == 1 else "%s – %s" % (ds[0], ds[-1])) if paths else w["id_nodate"])
    lens = sorted(float(r.end_time - r.start_time) for r in runs)
    span = vd.fmt(round(lens[-1], 1)) if lens[-1] - lens[0] < 0.05 else "%s – %s" % (vd.fmt(round(lens[0], 1)), vd.fmt(round(lens[-1], 1)))
    parts = [files, date, w["id_len"].format(s=span)]
    if len(rids) == 1:
        win = active_window(p.store, rids[0])
        if win:
            parts.append(w["id_phase"].format(how=w.get(win["how"], win["how"]), t0=vd.fmt(round(win["t0"], 1)), t1=vd.fmt(round(win["t1"], 1))).replace(" ", "\u00a0").replace("–", "–\u2060"))
    if what == "what":                                   # RP-1: what the recording is; the paperwork is [[method]]'s
        return " · ".join(parts)
    if pick:
        parts.append(w["id_profile"].format(id=pick["profile"]["id"], v=pick["profile"]["version"],
                                            how=w["id_chosen" if pick["chosen"] else "id_suggested"]))
    parts += [w["id_report"].format(id="TR-" + j["config"]["hash"], rev=1, at=now),
              w["id_config"].format(hash=j["config"]["hash"]), "Signal Viewer %s" % j["app"], w["id_stamp"]]
    return " · ".join(parts)


def _how_more(p: Part, rids: Sequence[str], j: Dict[str, Any]) -> List[str]:
    """B4: the time base, the judged signals' sample rate (and so the resolution of every time), the data-quality gate's
    result and what was not evaluated - never left out ("none")."""
    import numpy as np
    w = _w(p)
    sigs = {(r["run"], r["signal"]) for r in j["rows"] if r["normative"] and r["signal"]} or \
           {(r["run"], r["signal"]) for r in j["rows"] if r["signal"]}
    rid_of = {p.store.get(r).name: r for r in rids}
    rates = []
    for run, sig in sigs:
        rid = rid_of.get(run)
        if not rid:
            continue
        sg = p.store.get(rid).run.signals.get(sig.split(",")[0])
        if sg is None:
            continue
        t = np.asarray(sg.time if sg.time is not None else p.store.get(rid).run.time, dtype=float)
        if len(t) > 2:
            dt = float(np.median(np.diff(t)))
            if dt > 0:
                rates.append(1.0 / dt)
    out = [w["how_time"]]
    if rates:
        lo, hi = min(rates), max(rates)
        rate = vd.fmt(lo, 3) if hi - lo < 0.5 else "%s – %s" % (vd.fmt(lo, 2), vd.fmt(hi, 3))
        out.append(w["how_rate"].format(r=rate, dt=vd.fmt(1.0 / hi, 2)))
    hit = sum(1 for r in j["rows"] if r.get("gated"))
    out.append(w["how_gate_doubt"] if j["summary"]["doubt"] else w["how_gate_hit"].format(n=hit) if hit else w["how_gate_ok"])
    ne = [r for r in j["rows"] if r["normative"] and r["verdict"] == vd.NOT_EVALUATED]
    out.append(w["how_ne"].format(n=len(ne)) if ne else w["how_ne_none"])
    return out


def _kind(p: Part, pick: Dict[str, Any]) -> str:
    from svcore import profiles
    pr = pick["profile"]
    label = profiles.WORDS.get(p.lang, profiles.WORDS["en"])["kind"].get(pr["kind"], pr["kind"])
    return label if pr["id"] == pr["kind"] else "%s (%s)" % (pr["id"], label)


def profile(p: Part, rids: List[str], arg: str, o: Dict):
    """TM4: which profile judges this report and against what - chosen ([[profile drone]]), suggested, or none."""
    from svcore import profiles
    w = _w(p)
    j = judged(p, rids)
    pick = j["pick"]
    if not pick:
        p.say(w["pf_none_final" if p.final else "pf_none"])
        return
    pr = pick["profile"]
    if not pr["checks"]:
        p.say(w["pf_generic"])
        return
    names: List[str] = []
    for rid in rids:
        names += list(p.store.get(rid).run.signals)
    crit, _ = profiles.criteria(pr, names, p.lang)
    words = profiles.WORDS.get(p.lang, profiles.WORDS["en"])
    said = sorted({c["name"].split(" · ")[0] for c in crit}) or [words["role"][r] for r, _, _ in pr["checks"]]
    p.say(w["pf_chosen" if pick["chosen"] else "pf_guess_final" if p.final else "pf_guess"].format(kind=_kind(p, pick), id=pr["kind"], list="; ".join(said).replace("m/s/s", "m/s²")))
    if pr["notAsked"]:
        p.say("*%s*" % w["pf_not"].format(list=", ".join(words["role"][r] for r in pr["notAsked"])))
    miss = sorted({r for rid in rids for r in j["missing"].get(rid, [])})
    if miss and pick["chosen"]:
        p.say("*%s*" % w["pf_missing"].format(list="; ".join(profiles.missing_text(r, p.lang) for r in miss)))


def baseline(p: Part, rids: Sequence[str], arg: str) -> Dict[str, Any]:
    """TM5: the baseline results file named - beside the current folder, else beside the first recording."""
    import json
    from app.reportparts_base import PartError
    w = _w(p)
    f = arg.strip().strip('"')
    if not f:
        raise PartError(w["rg_nofile"])
    cands = [f] if os.path.isabs(f) else [os.path.abspath(f)] + [
        os.path.join(os.path.dirname(p.store.get(r).run.file_path or ""), f) for r in rids if p.store.get(r).run.file_path]
    path = next((c for c in cands if os.path.isfile(c)), cands[0])
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        if not isinstance(doc, dict) or "rows" not in doc:
            raise ValueError("not a results file")
        return doc
    except (OSError, ValueError) as e:
        raise PartError(w["rg_bad"].format(f=os.path.basename(path), e=str(e) or e.__class__.__name__))


def _against(p: Part, rids: Sequence[str], arg: str) -> Dict[str, Any]:
    return vd.regression(judged(p, rids)["rows"], baseline(p, rids, arg))


def _rg_counts(w: Dict[str, Any], g: Dict[str, Any]) -> str:
    said = [w["rg_counts"][k].format(n=n) for k, n in g["counts"].items() if n]
    return " · ".join(said) or w["rg_same"]


def regression(p: Part, rids: List[str], arg: str, o: Dict):
    """TM5: what changed against a baseline results file - newly failing first, then fixed, still failing, moved."""
    w = _w(p)
    g = _against(p, rids, arg)
    b = g["baseline"]
    p.say(w["rg_line"].format(hash=b["hash"] or "—", files=", ".join(b["inputs"]) or "—", counts=_rg_counts(w, g)))
    lines = []
    for k in ("new_fail", "fixed", "still_fail", "changed", "new", "gone"):
        for pair in g[k]:
            now, was = pair.get("now"), pair.get("before")
            r = now or was
            assert r is not None
            def m(x: Optional[Dict[str, Any]], f: str) -> str:
                if x is None:
                    return "—"
                v = x.get(f)
                return vd.with_unit(v, vd.unit(x))            # A9: a unit on the limit, the values and the margins
            lim_a, lim_b = m(was, "limit"), m(now, "limit")
            lim = lim_b if lim_a == lim_b or was is None else lim_a if now is None else "%s → %s" % (lim_a, lim_b)
            lines.append([w["rg_mark"][k], _crit(r), lim, "%s %s" % (vd.MARK.get(was["verdict"], "") if was else "", m(was, "measured")),
                          "%s %s" % (vd.MARK.get(now["verdict"], "") if now else "", m(now, "measured")),
                          m(was, "margin"), m(now, "margin")])
    if lines:
        p.say(table(w["rg_head"], lines[:o.get("top", 40)]))
    a, b2 = g["observations"]
    if a is not None and a != b2:
        p.say("*%s*" % w["rg_obs"].format(a=a, b=b2))


def _lead(e: Dict[str, Any], by: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """An event's lead row: its worst failed criterion; with none, the observation furthest outside its bound (a row
    with a margin and a signal first), what the app's log says of itself last."""
    if e.get("worst"):
        return by[e["worst"]]
    rs = [by[i] for i in e["rows"]]
    return min(rs, key=lambda r: (r["kind"] in _LOG_LINES, r["margin"] is None, not r["signal"],
                                  r["margin"] if r["margin"] is not None else 0.0))


def _crit(r: Dict[str, Any]) -> str:
    """A3: the requirement's own name, and the criterion it states when the name does not say it."""
    # A9: m/s² written one way (a profile's criterion says m/s/s, the signal's unit is kept as the log has it)
    name, crit = (str(r[k] or "").replace("m/s/s", "m/s²") for k in ("name", "criterion"))
    return name if not crit or crit == name else crit if not name else "%s (%s)" % (name, crit)


STEP_KINDS = ("settle", "overshoot", "rise", "sserror")


def _dec(v: Optional[float], sig: int = 4) -> int:
    """The decimals `sig` significant digits of v take (a row's measured value sets its margin's - A9)."""
    import math
    if v is None or v == 0 or not math.isfinite(v):
        return 2
    return max(0, min(4, sig - 1 - int(math.floor(math.log10(abs(v))))))


def _fixed(v: Optional[float], d: int, u: str) -> str:
    if v is None:
        return "—"
    s = "%.*f" % (d, v)
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return ("%s %s" % ("0" if s in ("-0", "") else s, u)).strip()


def _rule_text(w: Dict[str, Any], r: Dict[str, Any]) -> str:
    """A3: how the row was judged - its rule, its window, and a step's metrics from the step (one time base)."""
    rule = w["rules"].get(r["rule"], r["rule"]) if r["rule"] else ""
    win = r["window"] or ""
    if r["kind"] in STEP_KINDS:
        import re
        m = re.match(r"\s*([-\d.]+)", win)
        if m:
            rule = (rule + " · " if rule else "") + w["step_from"].format(t=vd.fmt(float(m.group(1))))
    elif not win and r["kind"] in ("range", "rate", "track"):
        win = w["whole"]
    return " · ".join(x for x in (rule, win) if x) or "—"


def _row(w: Dict[str, Any], r: Dict[str, Any]) -> List[str]:
    """One verdict row (A3, A9): the unit on every number, the margin to the measured value's precision, the time to
    0.01 s (the recording's own clock), the rule and the window."""
    u = vd.unit(r)
    d = _dec(r["measured"] if r["measured"] is not None else r["limit"])
    at = "—" if r["at"] is None else "%.2f" % r["at"]
    if r.get("first") is not None and r.get("last") is not None and r["last"] - r["first"] >= 0.005:
        # when it was outside its limit, not only its worst moment: the time in all (results.json's outside_s) and the
        # stretch it lies in, at the page's precision
        a, b = vd.fmt(round(r["first"], 2)), vd.fmt(round(r["last"], 2))
        at = (w["out_span"].format(at=at, d=vd.fmt(round(r["outside_s"], 1)), a=a, b=b) if r.get("outside_s") is not None
              else w["out_span0"].format(at=at, a=a, b=b))
    return [vd.MARK[r["verdict"]], _crit(r), _fixed(r["measured"], d, u), _fixed(r["limit"], d, u), _fixed(r["margin"], d, u),
            at, _rule_text(w, r), r["run"], r["source"] + (" · id `%s`" % r["id"])]


def verdicts(p: Part, rids: List[str], arg: str, o: Dict):
    """Every declared criterion, worst first; `| all` adds the app's observations under it."""
    w = _w(p)
    j = judged(p, rids)
    rows = j["rows"]
    if o.get("observations"):        # RP-1: no criteria declared - what was seen outside and [[health]] does not list
        own = "health" in p.doc_parts
        seen = [r for r in rows if not r["normative"] and r["verdict"] == vd.FAIL and not (own and r["source"] == vd.AUTO_SOURCE)]
        if seen:
            p.say(w["obs_profile" if all(vd.of_profile(r) for r in seen) else "obs_title"])
            p.say(table(w["obs_head"], [["⚠", r["name"].replace("m/s/s", "m/s²"), vd.fmt(None if r["at"] is None else round(r["at"], 2)), r["run"]]
                                        for r in seen]))
        return
    norm = sorted((r for r in rows if r["normative"]), key=lambda r: (vd.VERDICTS.index(r["verdict"]),
                                                                       r["margin"] if r["margin"] is not None else 0.0))
    if norm:
        p.say(table(w["head"], [_row(w, r) for r in norm]))
        p.say("*%s*" % w["footer"].format(counts=_counts(w, j["summary"])))
    elif not said_above(p):                              # the opening said it once: no line about a table that is not there
        p.say("*%s*" % w["no_crit"])
    obs = [r for r in rows if not r["normative"] and r["verdict"] == vd.FAIL]
    if obs and (o.get("all") or not norm):
        p.say(w["obs_title"])
        p.say(table(w["obs_head"], [["⚠", r["name"].replace("m/s/s", "m/s²"), vd.fmt(None if r["at"] is None else round(r["at"], 2)), r["run"]]
                                    for r in obs]))


def coverage(p: Part, rids: List[str], arg: str, o: Dict):
    """A4 / A6: what was judged and what not, per run, and the window it was judged in."""
    from app.validity import active_window
    w = _w(p)
    j = judged(p, rids)
    norm = [r for r in j["rows"] if r["normative"]]
    if not norm:
        if said_above(p):                                # the opening said it once: no table of zeros (its heading goes too)
            return
        p.say("*%s*" % w["cov_none"])
    lines = []
    for rid in rids:
        name = p.store.get(rid).name
        mine = [r for r in norm if r["run"] == name]
        win = active_window(p.store, rid)
        span = (w["id_phase"].format(how=w.get(win["how"], win["how"]), t0=vd.fmt(round(win["t0"], 1)), t1=vd.fmt(round(win["t1"], 1)))
                if win else w["cov_own"] if any(r["window"] for r in mine) else w["cov_all"])
        lines.append([name, str(len(mine)), str(sum(r["verdict"] in (vd.PASS, vd.FAIL) for r in mine)),
                      str(sum(r["verdict"] == vd.NOT_EVALUATED for r in mine)), str(sum(r["partial"] for r in mine)), span])
    p.say(table(w["cov_head"], lines))
    if j["pick"] and j["pick"]["chosen"]:
        from svcore import profiles
        miss = sorted({r for rid in rids for r in j["missing"].get(rid, [])})
        if miss:
            p.say("*%s*" % w["pf_missing"].format(list="; ".join(profiles.missing_text(r, p.lang) for r in miss)))
    why = [r for r in norm if r["verdict"] == vd.NOT_EVALUATED]
    if why:
        p.say(w["cov_why"] + "\n" + "\n".join("- %s%s" % (_crit(r), " - " + r["reason"] if r["reason"] else "")
                                              for r in why))


def quality(p: Part, rids: List[str], arg: str, o: Dict):
    """A5: the data-quality gate, per run."""
    w = _w(p)
    j = judged(p, rids)
    if o.get("quiet") and not any(q["doubt"] for q in j["quality"].values()) and not any(r.get("gated") for r in j["rows"]):
        return                       # RP-1: every recording usable, no verdict affected - the opening / the method said so
    lines = []
    for rid in rids:
        q = j["quality"][rid]
        lines.append([p.store.get(rid).name, vd.fmt(round(q["length"], 1)), str(q["signals"]), str(q["gaps"]),
                      vd.fmt(round(q["longest"], 2)) if q["gaps"] else "—", str(q["back"]),
                      ("%d (%s %%)" % (q["missing"], vd.fmt(round(100 * q["share"], 2)))) if q["missing"] else "0",
                      w["q_doubt"] if q["doubt"] else w["q_hit"].format(n=sum(1 for r in j["rows"] if r.get("gated") and r["run"] == p.store.get(rid).name))
                      if any(r.get("gated") and r["run"] == p.store.get(rid).name for r in j["rows"]) else w["q_ok"]])
    p.say(table(w["q_head"], lines))
    hit = [r for r in j["rows"] if r.get("gated")]
    if hit:
        p.say(w["q_affected"] + "\n" + "\n".join("- ? %s · id `%s` - %s" % (_crit(r), r["id"], r["reason"]) for r in hit))
    elif any(r["normative"] for r in j["rows"]):         # with no verdicts there is none to be affected: not said
        p.say("*%s*" % w["q_none_affected"])
    p.say("*%s*" % w["q_note"])


def method(p: Part, rids: List[str], arg: str, o: Dict, command: Optional[str] = None):
    """How it was checked - the same words in every verification report."""
    w = _w(p)
    j = judged(p, rids)
    cfg = j["config"]
    inputs = ", ".join("%s `%s`" % (i["name"], (i["sha256"] or "—")[:8]) for i in cfg["inputs"])
    checks = "".join("; %s `%s`" % (c["name"], (c["sha256"] or "—")[:8]) for c in cfg["checks"])
    declared = any(r["normative"] for r in j["rows"])
    opened = "bottomline" in p.doc_parts                 # RP-1: the opening left its paperwork to this part
    if opened:
        p.say(_how_line(p, rids, j))
    if declared:                                         # the verdicts' words only where there are verdicts
        p.say(w["m_vocab"])
    p.say(w["m_rule"])
    # A6: the flight window only where there is one (a bench or a step response is judged over each criterion's own)
    if _windows(p, rids):
        p.say(w["m_window"])
    elif declared:                                       # no criteria: no windows of theirs to explain
        p.say(w["m_window_all"])
    kinds = {r["kind"] for r in j["rows"] if r["normative"]}
    defs = [w["m_def"][k] for k in ("overshoot", "rise", "settle", "sserror") if k in kinds]
    if defs:                                             # A3: each metric's definition, once
        p.say(w["m_defs"] + "\n" + "\n".join("- " + d for d in defs))
    if declared:
        p.say(w["m_gate"].format(g=vd.fmt(GAP_TOL), m=vd.fmt(MISSING_TOL)))
    p.say(w["m_config"].format(hash=cfg["hash"], inputs=inputs, checks=checks, app=j["app"]))
    files = [p.store.get(r).run.file_path for r in rids]
    cmd = REPRODUCE.get()
    if not cmd and all(files):
        from app.autoreport import check_args
        pick = j["pick"]
        cmd = "signalviewer-cli report --auto %s%s" % (check_args([{"name": os.path.basename(f or "")} for f in files]),
                                                      " --profile %s" % pick["profile"]["id"] if pick and pick["chosen"] else "")
    if opened:
        p.say(_identity(p, rids, j, "paper"))
    if cmd:
        p.say(w["m_reproduce"] + "\n\n```\n%s\n```" % cmd)
    if opened and p.final:
        p.say(w["review"])
