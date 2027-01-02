"""What went wrong in a recording, in one order - ANY recording, in plain sentences (owner, 2026-12-24: "the wow is
focusing on the main thing and not on the trivial"). One list, made once: the report's first screen says its first three, its
table all of them in time order, its scene opens on the first, and the line over the app's map reads the same sentences.

The order (app/tiers.py) is by tier: an aim missed, the navigation, what did not follow its command or left its level, a limit
reached and samples missing; inside a tier by the peak against the signal's own usual outside it. A departure is measured, its cause
is not known: nothing here says why."""
import logging
import math
import os
import re
import threading
from collections import OrderedDict
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app import basemap, run_line, thresholds
from app.beside import found
from app.names import names_of
from app.tiers import BROKE
from svcore.site import origin_beside
from svcore.time_axis import unit_off
from svcore.closed import FileClosed

log = logging.getLogger(__name__)

W: Dict[str, Dict[str, str]] = {
    "en": {
        "wp": "Waypoint {k} was passed {d} m away", "wp_others": "the others within {m} m", "wp_skip": "Waypoint {k} was skipped: {d} m at the nearest",
        "wp_believed": "guidance itself recorded {b} m to it at that moment", "wp_what": "waypoint {k} missed", "runs": "in {k} of {n} runs, the worst {run}", "runs1": "in 1 of {n} runs: {run}",
        "loop": "{m} was up to {d} away from its command", "stood_over": "{m} stood about {d} above its command", "stood_under": "{m} stood about {d} below its command", "loop_usual": "usually within {u}", "loop_step": "a larger gap ({m}) only while it was answering a step of its command", "loop_what": "{m} away from its command",
        "nav_usual": "{g} itself is usually off by {n} m", "nav_own": "usual between them: {n} m", "nav_what": "{o} away from {r}",
        "stand1": "{list} held its {edge} recorded value, {v}", "stand": "{list} held their largest recorded values", "max": "largest", "min": "smallest",
        "end1": "{list} stood at the end of its range, {v}", "end": "{list} stood at the end of their range",
        "stand_what": "{list} at its {edge} recorded value for {d} s", "stand_whats": "{list} at their largest recorded values for {d} s",
        "end_what": "{list} at the end of its range for {d} s", "end_whats": "{list} at the end of their range for {d} s", "share": "{p} % of the recording", "longest": "the longest {s}",
        "missing": "{s} has no samples", "missing_what": "{s} without samples", "frozen": "{s} held {v} and never moved again", "frozen_what": "{s} frozen",
        "bias": "{s} was off by {v} all along", "bias_lim": "more than {lim}", "bias_what": "{s} off all along",
        "bound": "{s} reached {v}", "bound_lim": "outside {lim}", "bound_what": "{s} out of its bounds",
        "at": "at {t} s", "for": "for {d} s", "over": "over {l}", "span": "{a} – {b} s", "to_end": "to the end", "from_end": "from {t} s to the end", "until": "from {t} s to the end of the recording ({d} s)", "whole": "all along", "with": "At the same time: {list}.", "in": ", in {p}",
        "end_closing": "**The recording ends {d} m from the target**, still closing.", "end_passed": "**The nearest to the target was {d} m**, at {t} s.",
        "none": "Nothing stands out.", "unchecked": "Its navigation was not checked: nothing to compare it with", "each": "There is no true path: the solutions were compared only with each other", "not": "a slow drift with nothing to compare it with; a wrong scale; a slowly changing signal that froze; a jump in the first or last 5 % of the recording, in a signal of a few whole numbers or in one that often repeats its value; a level away for over a fifth of the recording; a fault in a signal that rises and falls in strokes; what comes at one beat or more than 16 times (a short jump: in more than 1 % of the samples)",
        "stopped": "{s} stopped moving and stood at {v}", "stopped_more": "its command went up to {d} away from there", "stopped_what": "{s} not moving",
        "ran": "{s} ran to {v} against its command at {t} s", "ran_end": "and stayed there to the end", "ran_for": "and stayed there for {d} s", "ran_what": "{s} against its command",
        "against": "{s} went the other way than its command at {t} s", "against_more": "from {a} to {b}, while its command went to {c}", "against_held": "from {a} to {b}, while its command stood at its limit, {c}",
        "lost": "{s} gave nothing", "lost_more": "while {c} was commanded", "lost_what": "{s} at 0",
        "left_up": "The height of {s} went from {a} to {b} off {r}", "left_north": "The place of {s} went from {a} to {b} off {r}, north or south", "left_east": "The place of {s} went from {a} to {b} off {r}, east or west",
        "left_loop": "{s} went from {a} to {b} off its command", "left_when": "between {t0} and {t1} s, and stayed there", "left_still": "from {t0} s on, and was still growing at the end", "left_what": "{s} off since {t} s",
        "mw": "At the same time {list}.", "mw_stood": "{s} stood at {v} ({u} in the rest of the recording)", "mw_up": "{s} rose by {v}", "mw_down": "{s} fell by {v}", "and": " and ",
        "held": "{s} stood still at {v}", "held_more": "while the way to the waypoint turned by {d}°; before that it never stood for more than {u}", "held_what": "{s} standing still",
        "slowed": "{s} moved no faster than {v}/s", "slowed_more": "before that it moved at up to {b}/s", "slowed_what": "{s} held back",
        "height": "The height of {s} was off by up to {d} m", "height_own": "{k} × the uncertainty it logged of itself", "height_what": "the height of {s} off",
        "odd": "{s} left the other {n} of its kind", "odd_more": "{v} against {o}", "odd_what": "{s} away from the others of its kind",
        "late": "{s} is {v} s late", "late_more": "so it shows the place {d} m back along the way", "late_rest": "without the delay it is {r} m off", "late_what": "{s} late",
        "target": "{s} was missed by {d} m", "too_high": ", {u} m too high", "too_low": ", {u} m too low", "order": "In time order: {list}.", "order_cmd": "the command of {s} at its limit, {v}", "order_at": "at {t} s {what}", "target_what": "{s} missed", "off_way": "The way to waypoint {k} went {d} m off its line", "off_way_others": "the other ways up to {m} m", "off_way_what": "the way to waypoint {k} off its line",
        "posvel": "The position of {s} did not move as its own velocity says", "posvel_more": "up to {d} m/s between them (averaged over 1 s)", "posvel_what": "{s}: position against velocity",
        "high_coarse": "The ground's height is known there only every {g}, so this is approximate.", "high_guess": "Its heights begin at 0 where the ground is far under the sea, so they are read as above the place where it began. That is a guess: if they are above the sea, say so in the object's window (*Altitude is*).", "high_home": "Its heights are drawn as above the place where it began: read as above the sea they do not fit the ground here.", "high_corner": "Its heights are metres above its corner, and are drawn so above the ground there: with the origin's {c} m added they do not fit the ground.", "corner": "The altitude shown is its height above the corner plus the origin's {c} m.", "high_ground": "It is drawn on the ground: its heights, read as above the sea, do not fit the ground here.",
        "unplaced": "The positions are in metres ({list}) and nothing says where they start: they are drawn on a plain ground in metres, not on the Earth.", "ahead": "It ends before waypoint {k}.", "air": "The recording ends in the air, {h} m above where it began.", "above": "The recording ends {h} m above where it began.", "height_only": "The height of {s} was off by up to {d} m, at {t} s.", "absent": "Not in this recording: {list}.",
        "stage_sensors": "sensors", "stage_sixdof": "a physics model", "stage_navigation": "navigation", "stage_guidance": "guidance", "stage_control": "control loops", "stage_actuators": "actuators",
        "dip_what": "{s} out of its level", "gap_what": "samples missing", "stuck_what": "{s} frozen", "spike_what": "{s} jumping", "saturated_what": "{s} flat at its {edge} recorded value",
        },
    "he": {
        "wp": "נקודת ציון {k} נחלפה במרחק {d} מ׳", "wp_others": "האחרות בתוך {m} מ׳", "wp_skip": "נקודת ציון {k} דולגה: {d} מ׳ בקרוב ביותר",
        "wp_believed": "ההנחיה עצמה הקליטה באותו רגע {b} מ׳ אליה", "wp_what": "נקודת ציון {k} הוחמצה", "runs": "ב־{k} מתוך {n} ריצות, הגרועה {run}", "runs1": "ב־1 מתוך {n} ריצות: {run}",
        "loop": "{m} התרחק עד {d} מהפקודה שלו", "stood_over": "{m} עמד כ־{d} מעל הפקודה שלו", "stood_under": "{m} עמד כ־{d} מתחת לפקודה שלו", "loop_usual": "בדרך כלל בתוך {u}", "loop_step": "פער גדול יותר ({m}) היה רק בזמן התגובה למדרגה בפקודה", "loop_what": "{m} רחוק מהפקודה שלו",
        "nav_usual": "{g} עצמו סוטה בדרך כלל ב־{n} מ׳", "nav_own": "הרגיל ביניהם: {n} מ׳", "nav_what": "{o} רחוק מ־{r}",
        "stand1": "{list} נשאר על הערך {edge} שהוקלט לו, {v}", "stand": "{list} נשארו על הערכים הקיצוניים שהוקלטו להם", "max": "הגדול ביותר", "min": "הקטן ביותר",
        "end1": "{list} עמד בקצה התחום שלו, {v}", "end": "{list} עמדו בקצה התחום שלהם",
        "stand_what": "{list} על הערך {edge} שהוקלט לו במשך {d} שניות", "stand_whats": "{list} על הערכים הקיצוניים שהוקלטו להם במשך {d} שניות",
        "end_what": "{list} בקצה התחום שלו במשך {d} שניות", "end_whats": "{list} בקצה התחום שלהם במשך {d} שניות", "share": "{p} % מההקלטה", "longest": "הארוך ביותר {s}",
        "missing": "ל־{s} אין דגימות", "missing_what": "{s} בלי דגימות", "frozen": "{s} נעצר על {v} ולא זז יותר", "frozen_what": "{s} קפוא",
        "bias": "{s} הוסט ב־{v} לאורך כל ההקלטה", "bias_lim": "יותר מ־{lim}", "bias_what": "{s} מוסט לאורך ההקלטה",
        "bound": "{s} הגיע ל־{v}", "bound_lim": "מחוץ ל־{lim}", "bound_what": "{s} מחוץ לתחום שלו",
        "at": "בשנייה {t}", "for": "במשך {d} שניות", "over": "מעל {l}", "span": "{a} – {b}", "to_end": "עד הסוף", "from_end": "משנייה {t} ועד הסוף", "until": "משנייה {t} ועד סוף ההקלטה ({d} שניות)", "whole": "לאורך כל ההקלטה", "with": "באותו זמן: {list}.", "in": ", בזמן {p}",
        "end_closing": "**ההקלטה נגמרת {d} מ׳ מהמטרה**, עדיין מתקרב.", "end_passed": "**הקרוב ביותר למטרה היה {d} מ׳**, בשנייה {t}.",
        "none": "שום דבר לא בולט.", "unchecked": "הניווט לא נבדק: אין למה להשוות אותו", "each": "אין מסלול אמת; הושוו רק הפתרונות זה לזה", "not": "סחיפה איטית בלי משהו להשוות אליו; קנה מידה שגוי; סיגנל שמשתנה לאט וקפא; קפיצה ב־5% הראשונים או האחרונים של ההקלטה, בסיגנל של מעט מספרים שלמים או בכזה שחוזר לעתים קרובות על אותו ערך; רמה שעזבה ליותר מחמישית מההקלטה; תקלה בסיגנל שעולה ויורד בפעימות; מה שבא בקצב קבוע או יותר מ־16 פעמים (קפיצה קצרה: ביותר מ־1% מהדגימות)",
        "stopped": "{s} הפסיק לזוז ונשאר על {v}", "stopped_more": "הפקודה שלו הייתה בהפרש של עד {d} משם", "stopped_what": "{s} לא זז",
        "ran": "{s} זז עד {v} נגד הפקודה שלו, בשנייה {t}", "ran_end": "ונשאר שם עד הסוף", "ran_for": "ונשאר שם במשך {d} שניות", "ran_what": "{s} נגד הפקודה שלו",
        "against": "{s} זז הפוך מהפקודה שלו, בשנייה {t}", "against_more": "מ־{a} עד {b}, בזמן שהפקודה שלו הלכה עד {c}", "against_held": "מ־{a} עד {b}, בזמן שהפקודה שלו עמדה בגבול שלה, {c}",
        "lost": "{s} ירד לאפס", "lost_more": "בזמן ש־{c} קיבל פקודה", "lost_what": "{s} על 0",
        "left_up": "הגובה של {s} עבר מ־{a} ל־{b} מ־{r}", "left_north": "המיקום של {s} עבר מ־{a} ל־{b} מ־{r}, צפונה או דרומה", "left_east": "המיקום של {s} עבר מ־{a} ל־{b} מ־{r}, מזרחה או מערבה",
        "left_loop": "{s} עבר מ־{a} ל־{b} מהפקודה שלו", "left_when": "בין שנייה {t0} לשנייה {t1}, ונשאר שם", "left_still": "משנייה {t0}, ועדיין גדל בסוף", "left_what": "{s} סוטה משנייה {t}",
        "mw": "באותו זמן {list}.", "mw_stood": "{s} עמד על {v} ({u} בשאר ההקלטה)", "mw_up": "{s} עלה ב־{v}", "mw_down": "{s} ירד ב־{v}", "and": " ו־",
        "held": "{s} עמד במקום על {v}", "held_more": "בזמן שהכיוון לנקודת הציון הסתובב ב־{d}°; לפני כן הוא לא עמד יותר מ־{u}", "held_what": "{s} עומד במקום",
        "slowed": "{s} לא זז מהר יותר מ־{v} לשנייה", "slowed_more": "לפני כן הוא זז עד {b} לשנייה", "slowed_what": "{s} מעוכב",
        "height": "הגובה של {s} סטה עד {d} מ׳", "height_own": "פי {k} מאי הוודאות שהוא עצמו רשם", "height_what": "הגובה של {s} סטה",
        "odd": "{s} נפרד מ־{n} האחרים מסוגו", "odd_more": "{v} מול {o}", "odd_what": "{s} רחוק מהאחרים מסוגו",
        "late": "{s} מאחר ב־{v} שניות", "late_more": "לכן הוא מראה את המקום {d} מ׳ אחורה בדרך", "late_rest": "בלי האיחור הוא סוטה ב־{r} מ׳", "late_what": "{s} מאחר",
        "target": "{s} הוחטאה ב־{d} מ׳", "too_high": ", {u} מ׳ גבוה מדי", "too_low": ", {u} מ׳ נמוך מדי", "order": "לפי סדר הזמן: {list}.", "order_cmd": "הפקודה של {s} בגבול שלה, {v}", "order_at": "בשנייה {t} {what}", "target_what": "{s} הוחטאה", "off_way": "הדרך לנקודת ציון {k} סטתה {d} מ׳ מהקו שלה", "off_way_others": "הדרכים האחרות עד {m} מ׳", "off_way_what": "הדרך לנקודת ציון {k} מחוץ לקו",
        "posvel": "המיקום של {s} לא זז כמו שהמהירות שלו עצמו אומרת", "posvel_more": "עד {d} מ׳/ש׳ ביניהם (בממוצע על שנייה)", "posvel_what": "{s}: מיקום מול מהירות",
        "high_coarse": "גובה הקרקע שם ידוע רק כל {g}, ולכן זה בקירוב.", "high_guess": "הגבהים שלו מתחילים ב־0 במקום שהקרקע בו עמוק מתחת לפני הים, ולכן הם נקראים כגובה מעל נקודת ההתחלה. זה ניחוש: אם הם מעל פני הים, בחרו זאת בחלון של האובייקט (*הגובה הוא*).", "high_home": "הגבהים שלו מצוירים מעל נקודת ההתחלה: אילו נמדדו מעל פני הים, הם לא היו מתאימים לגובה הקרקע כאן.", "high_corner": "הגבהים שלו נמדדים מעל הפינה שלו, וכך הם מצוירים מעל הקרקע שם: בתוספת {c} המטרים של נקודת המוצא הם לא היו מתאימים לגובה הקרקע.", "corner": "הגובה המוצג הוא הגובה מעל הפינה ועוד {c} המטרים של נקודת המוצא.", "high_ground": "הוא מצויר על הקרקע: אילו הגבהים שלו נמדדו מעל פני הים, הם לא היו מתאימים לגובה הקרקע כאן.",
        "unplaced": "המיקומים במטרים ({list}) ושום דבר לא אומר איפה הם מתחילים: הם מצוירים על קרקע ריקה במטרים, לא על כדור הארץ.", "ahead": "היא נגמרת לפני נקודת ציון {k}.", "air": "ההקלטה נגמרת באוויר, {h} מ׳ מעל המקום שבו התחילה.", "above": "ההקלטה נגמרת {h} מ׳ מעל המקום שבו התחילה.", "height_only": "הגובה של {s} סטה עד {d} מ׳, בשנייה {t}.", "absent": "לא בהקלטה הזאת: {list}.",
        "stage_sensors": "חיישנים", "stage_sixdof": "מודל פיזיקלי", "stage_navigation": "ניווט", "stage_guidance": "הנחיה", "stage_control": "חוגי בקרה", "stage_actuators": "מפעילים",
        "dip_what": "{s} מחוץ לרמה שלו", "gap_what": "דגימות חסרות", "stuck_what": "{s} קפוא", "spike_what": "{s} קופץ", "saturated_what": "{s} שטוח על הערך {edge} שהוקלט לו",
        }}
# how a loop answers (slower than its command's steps, closing at its own rate) and a command that is held: not departures
RESPONSE = ("closing", "brief", "ratelimit", "follows", "inactive", "cmdLimit", "orbitOk", "sensor_ok", "overshoot", "wpAhead", "cut")
CAP = 10.0                  # times over its usual: past this more is not worse, it is a quieter usual
LEAST = 0.005               # of the recording: a moment counts as this much


def iso(s: str) -> str:
    return "\u2068%s\u2069" % s


def num(v: float) -> str:
    """A size as it is worth reading: 150, 25.9, 8.01"""
    a = abs(v)
    out = "%.0f" % v if a >= 100 else "%.1f" % v if a >= 10 else "%.2f" % v if a >= 1 else "%.2g" % v
    return out.rstrip("0").rstrip(".") if "." in out and "e" not in out else out


def _secs(v: float) -> str:
    from app.reportparts_base import secs
    return secs(v)


def _whole_value(v: str, lang: str) -> str:
    """A value with its unit inside a Hebrew sentence reads from left to right: "-200 m/s^2" was drawn "m/s^2 200-"."""
    return "\u2066%s\u2069" % v if lang == "he" and re.search("[A-Za-z]|^-", v) else v


def _dur(d: float) -> str:
    return "%.0f" % d if d >= 10 else ("%.1f" % d).rstrip("0").rstrip(".")


def unit_in(store, rid: str, name: str) -> str:
    """The unit a signal has: in its name, else beside it in the file; "" when nothing says."""
    from svcore.derived_units import unit_of
    sg = store.get(rid).run.signals.get(name)
    # (a conversion's unit first: the values are in it - F shown in °C)
    return (store.transforms.get(f"{rid}/{name}") or {}).get("unit") or unit_of(name) or str(getattr(sg, "unit", "") or "")


def _with(v: str, u: str) -> str:
    return v + (u if u in ("°", "%") else " " + u if u else "")


class _Maker:
    def __init__(self, store, rid: str, lang: str):
        self.store, self.rid, self.w = store, rid, W.get(lang, W["en"])
        self.lang = lang if lang in W else "en"
        run = store.get(rid).run
        off = float(run.time_offset or 0.0)
        self.t0, self.t1 = float(run.start_time) + off, float(run.end_time) + off
        self.long = max(1e-9, self.t1 - self.t0)
        self.nav: Dict[str, Any] = {}                    # the navigation's answer (_gaps), for what stood beside a lost receiver
        self.items: List[Dict[str, Any]] = []
        self.phases = store.overview(rid)["phases"]
        self.swept: List[Tuple[str, float, float]] = []  # (a command, from, to): a frequency sweep
        self.against: Dict[str, Dict[str, Any]] = {}     # a response that went the other way than its command, by its name
        self.layer: Dict[str, str] = {}                  # a loop's stage, by the name of its response

    def mode(self, at: Optional[float]) -> str:
        """The mode in force at a moment, where the recording has more than one."""
        if at is None or len(self.phases) < 2:
            return ""
        return next((str(p.get("label") or p.get("name") or "") for p in self.phases if p["a"] <= at < p["b"]), "")

    def open(self, b: Optional[float]) -> bool:
        """Does a stretch reach the end of the recording? (Within its last thousandth, or 0.1 s.)"""
        return b is not None and b >= self.t1 - max(0.1, 0.001 * self.long)

    def when(self, a: Optional[float], b: Optional[float] = None, at: Optional[float] = None, over: str = "") -> str:
        """"at 199.9 s, for 13 s (186.7 – 200.0 s)": how long it lasted is said as a time it lasted, never as a distance flown.
        `over`: the size it was over all that time - an error does not end where its interval does."""
        w = self.w
        out = [w["at"].format(t=_secs(at))] if at is not None else []
        above = w["over"].format(l=over) + " " if over else ""
        if a is not None and b is not None and b - a >= 0.05 and self.open(b):         # it was still so when the recording ended: nobody saw it end
            out.append(above + (w["whole"] if a <= self.t0 + 0.001 * self.long else w["until"].format(t=_secs(a), d=_dur(b - a))))
        elif a is not None and b is not None and b - a >= 0.05:
            out.append(above + w["for"].format(d=_dur(b - a)) + " (%s)" % w["span"].format(a=_secs(a), b=_secs(b)))
        elif a is not None and at is None:
            out.append(w["at"].format(t=_secs(a)))
        return ", ".join(out)

    def add(self, id: str, kind: str, head: str, more: Sequence[str], what: str, times: float, t0=None, t1=None, at=None, size: str = "",
            signals: Sequence[str] = (), aim: bool = False, stage: str = "", came: str = "", share: Optional[float] = None, **kw) -> None:
        self.items.append({"id": id, "kind": kind, "head": head, "more": [x for x in more if x], "what": what, "times": float(times), "aim": aim,
                           "t0": t0, "t1": t1 if t1 is not None else t0, "mode": self.mode(at if at is not None else t0) if share != 1.0 else "", "at": at if at is not None else t0, "size": size, "signals": list(signals), "open": self.open(t1 if t1 is not None else None), "stage": stage, "came": came, "usual": "; ".join(x for x in list(more)[1:] if x), **kw})


def _aims(m: _Maker, chain: Dict) -> None:
    """The points the run was sent to: each one missed, against how near the others were passed."""
    w = m.w
    for el in (chain["stages"].get("guidance") or {}).get("elements") or []:
        if el.get("element") != "waypoints":
            continue
        legs = (el.get("numbers") or {}).get("legs") or []
        _off_way(m, legs, chain)
        near = [lg["pass"] for lg in legs if lg.get("reached") and lg.get("pass") is not None]
        for lg in legs:
            if lg.get("reached") or lg.get("pass") is None or lg.get("unfinished"):
                continue
            code = "wp_skip" if (el["numbers"].get("shape") == "list") else "wp"
            a = (chain.get("answer") or {}).get("waypoint") or {}
            believed = a.get("believed") if a.get("k") == lg["k"] else None
            lim = float(chain["options"].get("wpRadius") or 50.0)
            m.add("wp:%s" % lg["k"], "aim", w[code].format(k=lg["k"], d=num(lg["pass"])),
                  [m.when(lg.get("tPass")) if lg.get("tPass") is not None else "", w["wp_others"].format(m="%.0f" % max(1.0, math.ceil(max(near)))) if near else "",
                   w["wp_believed"].format(b=num(believed)) if believed is not None else ""],
                  w["wp_what"].format(k=lg["k"]), lg["pass"] / max(1.0, max(near, default=lim)), lg.get("tPass"), lg.get("tPass"), size="%s m" % num(lg["pass"]) if m.lang == "en" else "%s מ׳" % num(lg["pass"]),
                  aim=True, stage="guidance", lat=lg.get("lat"), lon=lg.get("lon"), alt=lg.get("altPlan"), k=lg["k"])


def _targets(m: _Maker, chain: Dict) -> None:
    """The target, where it was missed: the nearest it was passed, and when."""
    w = m.w
    for el in (chain["stages"].get("guidance") or {}).get("elements") or []:
        n = el.get("numbers") or {}
        if el.get("kind") != "target" or el["status"] != "error" or n.get("miss") is None:
            continue
        s = iso(str(el.get("label") or el["element"]))
        up = n.get("up") or 0.0                          # which way, where most of the miss is its height
        side = w["too_high" if up > 0 else "too_low"].format(u=num(abs(up))) if abs(up) >= 0.5 * n["miss"] else ""
        m.add("target:" + str(el["element"]), "aim", w["target"].format(s=s, d=num(n["miss"])) + side, [m.when(None, None, n["t"])], w["target_what"].format(s=s) + side, n["miss"] / max(1.0, float(chain["options"].get("miss") or 30.0)),
              n["t"], n["t"], size=_metres(m, n["miss"]), aim=True, stage="guidance", object=el["element"])


def _metres(m: _Maker, d: float) -> str:
    return "%s %s" % (num(d), "m" if m.lang == "en" else "מ׳")


def _held(m: _Maker, chain: Dict) -> None:
    """The command that was no longer worked out while its aim went on moving (svcore/stopped.py `held`)."""
    q = next((q for el in (chain["stages"].get("guidance") or {}).get("elements") or [] for q in [(el.get("numbers") or {}).get("courseHeld")] if q), None)
    if not q:
        return
    n = q["id"].split("/", 1)[1]
    s, v = iso(_bare(n)), _with(num(q["v"]), unit_in(m.store, m.rid, n))
    u = _dur(max(q["usual"], 0.1)) + (" s" if m.lang == "en" else " ש׳")
    m.add("held:" + n, "held", m.w["held"].format(s=s, v=v), [m.when(q["t0"], q["t1"]), m.w["held_more"].format(d=num(q["moved"]), u=u)], m.w["held_what"].format(s=s),
          max(3.0, q["moved"] / 2.0), q["t0"], q["t1"], q["t0"], v, [n], stage="guidance")


def _off_way(m: _Maker, legs: Sequence[Dict[str, Any]], chain: Dict) -> None:
    """How far a way to a waypoint went off its line, against the other ways of this recording: a turn onto a new one always
    swings out; four times the widest of the others - or of the distance a waypoint is reached at - does not."""
    w = m.w
    got = [(lg["xtrack"], lg) for lg in legs if lg.get("xtrack") is not None and not lg.get("orbit")]
    if len(got) < 3:
        return
    for d, lg in got:
        if not lg.get("reached") and not lg.get("unfinished"):
            continue                                     # it was missed: said as that
        rest = max(x for x, q in got if q is not lg)
        if d > 4.0 * max(rest, float(chain["options"].get("wpRadius") or 50.0)):
            a, b = lg.get("t0", lg["tXtrack"]), lg.get("tPass") or lg["tXtrack"]
            m.add("way:%s" % lg["k"], "way", w["off_way"].format(k=lg["k"], d=num(d)), [m.when(a, b, lg["tXtrack"]), w["off_way_others"].format(m=num(max(rest, 1.0)))], w["off_way_what"].format(k=lg["k"]),
                  d / max(rest, 1.0), a, b, lg["tXtrack"], _metres(m, d), stage="guidance")


def _stops(m: _Maker) -> None:
    """What is commanded and stopped answering (svcore/stopped.py): it stands still while its command moves on, it gives
    nothing although it is asked, it moves slower than it did. Asked of every command and its answer, and of a thrust
    against the throttle that makes it, by the rule the two keep in the rest of the recording."""
    from svcore import reportparts as rp, stopped as sp
    w = m.w
    names = list(m.store.get(m.rid).run.signals)
    pairs = [(p["setpoint"], p["measured"]) for p in rp.setpoint_pairs([f"{m.rid}/{n}" for n in names], {})]
    read = lambda i: [np.asarray(v, dtype=np.float64) for v in m.store.signal(i)]          # noqa: E731
    asked = [(c, y, False) for c, y in pairs[:60] if not m.store.is_state(y)]
    from svcore.chain import kind_of, split, split_plain
    leaf = lambda i: split(i.split("/", 1)[1])                                              # noqa: E731
    # what is moved directly - a servo, a shaft, a valve; a speed, a height, an angle that is flown stands still in balance as well
    def moved(i: str) -> bool:
        n = i.split("/", 1)[1]
        g, lf = split_plain(n)
        return m.layer.get(n) == "actuators" or (kind_of(leaf(i)[1], leaf(i)[0]) or kind_of(lf, g)) in (None, "actuator", "throttle")
    made = {x for q in pairs for x in q}
    drives = next((y for c, y in pairs if kind_of(leaf(y)[1]) == "throttle"), None)
    if drives:
        asked += [(drives, f"{m.rid}/{n}", True) for n in names if f"{m.rid}/{n}" not in made and re.fullmatch(r"(.*_)?(thrust|rpm)(_n)?", leaf(f"{m.rid}/{n}")[1])][:4]
    for cid, yid, rule in asked:
        (tc, c), (t, y) = read(cid), read(yid)
        if len(t) < 100 or len(tc) < 20:
            continue
        on = rp.command_at(tc, c, t, m.store.is_state(cid))
        if rule:
            made_ = sp.by_rule(t, on, y)
            if made_ is None:
                continue
            on = made_
        else:
            _c, um = rp.in_command_unit(cid, yid, (t, y))
            y = np.asarray(_c[1], dtype=np.float64)
            per = rp.loop_angle_period(_bare(yid.split("/", 1)[1]), [on, y])
            if per:                                      # a heading: judged by how far it is, not by the turn it is written in
                e = (y - on + per / 2) % per - per / 2
                ok = np.isfinite(y)
                y2 = y.copy()
                y2[ok] = np.unwrap(y[ok], period=per)
                y, on = y2, y2 - e
        name = yid.split("/", 1)[1]
        cname = cid.split("/", 1)[1]
        u = unit_in(m.store, m.rid, name)
        s = iso(_bare(name))
        got = sp.stopped(t, on, y) if rule or moved(yid) else None
        back = None if rule else sp.against(t, on, y)
        if back:
            m.against[name] = {**back, "cmd": cname, "u": u, "stage": m.layer.get(name, "control")}
        stage = m.layer.get(name, "actuators")
        if got and not rule and stage != "actuators" and got["away"] < max(1.0, 0.01 * m.long):
            got = None                                   # a state that is flown stands still for a moment where it turns back
        if got:
            when = m.when(got["t0"], got["t1"])
            if got["end"]:
                when = w["from_end"].format(t=_secs(got["t0"]))
            if got["nothing"] and rule:
                m.add("lost:" + name, "lost", w["lost"].format(s=s), [when, w["lost_more"].format(c=iso(_bare(cname)))], w["lost_what"].format(s=s), CAP, got["t0"], got["t1"], got["t0"], "0", [cname, name], stage=stage)
            elif back and -1.0 <= got["t0"] - back["t0"] <= max(1.0, 0.1 * m.long) and abs(got["v"] - back["y0"]) > 0.5 * back["far"]:      # it did not freeze in its place: it went there by itself
                m.add("stopped:" + name, "stopped", w["ran"].format(s=s, v=_whole_value(_with(num(got["v"]), u), m.lang), t=_secs(back["t0"])),
                      [w["ran_end"] if got["end"] else w["ran_for"].format(d=_dur(got["t1"] - got["t0"])), w["stopped_more"].format(d=_with(num(got["err"]), u))], w["ran_what"].format(s=s), CAP,
                      back["t0"], got["t1"], back["t0"], _with(num(got["err"]), u), [cname, name], stage=stage)
            else:
                m.add("stopped:" + name, "stopped", w["stopped"].format(s=s, v=_with(num(got["v"]), u)), [when, w["stopped_more"].format(d=_with(num(got["err"]), u))], w["stopped_what"].format(s=s), CAP,
                      got["t0"], got["t1"], got["t0"], _with(num(got["err"]), u), [cname, name], stage=stage)
        slow = None if rule or got else sp.slowed(t, on, y)
        if slow:
            m.add("slowed:" + name, "slowed", w["slowed"].format(s=s, v=_with(num(slow["rate"]), u)), [w["from_end"].format(t=_secs(slow["t0"])), w["slowed_more"].format(b=_with(num(slow["before"]), u))],
                  w["slowed_what"].format(s=s), slow["before"] / slow["rate"], slow["t0"], slow["t1"], slow["t0"], _with(num(slow["rate"]), u), [cname, name], stage=stage)


def _kinds(m: _Maker) -> None:
    """One of several of a kind - names that differ by their number alone - that left the others (stopped.odd_one)."""
    from svcore import reportparts as rp, stopped as sp
    names = [n for n, sg in m.store.get(m.rid).run.signals.items() if not sg.labels]
    pairs = {p["measured"][2:]: p["setpoint"][2:] for p in rp.setpoint_pairs([f"r/{n}" for n in names], {})}
    groups: Dict[str, List[str]] = {}
    for n in names:
        b = _bare(n)
        hit = list(re.finditer(r"\d+", b))
        for h in hit[-1:]:
            groups.setdefault(b[:h.start()] + "#" + b[h.end():], []).append(n)
    said: set = set()
    for g in groups.values():
        if not 4 <= len(g) <= 24:
            continue
        rows = [[np.asarray(v, dtype=np.float64) for v in m.store.signal(f"{m.rid}/{n}")] for n in g]
        t = rows[0][0]
        if any(len(r[0]) != len(t) for r in rows):
            continue
        got = sp.odd_one(t, [r[1] for r in rows])
        if not got:
            continue
        n = g[got["k"]]
        if {n, pairs.get(n)} & said or any(n in it["signals"] for it in m.items):
            continue                                     # its command left already: the answer with it
        said |= {n, pairs.get(n)} | {k for k, v in pairs.items() if v == n}
        u = unit_in(m.store, m.rid, n)
        s = iso(_bare(n))
        end = got["t1"] >= m.t1 - 0.02 * m.long
        m.add("odd:" + n, "odd", m.w["odd"].format(s=s, n=len(g) - 1), [m.w["from_end"].format(t=_secs(got["t0"])) if end else m.when(got["t0"], got["t1"]), m.w["odd_more"].format(v=_with(num(got["v"]), u), o=_with(num(got["others"]), u))],
              m.w["odd_what"].format(s=s), got["times"], got["t0"], got["t1"], got["t0"], _with(num(got["v"]), u), [x for x in (pairs.get(n), n) if x], stage="actuators")


def _gaps(m: _Maker) -> None:
    """Every loop away from its command and every navigation solution away from its reference (app/run_gaps.py)."""
    from app.run_gaps import largest, run_gaps
    from app.run_nav import navigation
    w = m.w
    tied = run_gaps(m.store, m.rid, m.lang)["chain"]     # one that keeps following something else is no way of working
    try:
        nav: Dict[str, Any] = navigation(m.store, m.rid, m.lang) or {}
    except FileClosed:
        raise
    except Exception:
        log.warning("the navigation of the recording could not be read", exc_info=True)
        nav = {}
    m.nav = nav
    for q in largest(m.store, m.rid, m.lang, whole=True):
        c = q["channel"]
        came = (q["why"] or {}).get("text") or (q["during"] or {}).get("text") or ""
        e = c["e"]
        rest = e[(e <= c["level"])]
        usual = c.get("rests") or (float(np.percentile(rest, 95)) if len(rest) else 0.0)
        if c["kind"] == "loop":
            sig = c["signals"][-1]
            if c.get("often") and c["id"] not in tied or any(sig in it["signals"] for it in m.items):      # how it works; or it stopped answering: said so already
                continue
            if any(c["signals"][0] == s and a - 1.0 <= q["at"] <= b + 2.0 for s, a, b in m.swept):
                continue                                 # swept past what it can follow, on purpose: judged by its response (the chain's sweep)
            u = unit_in(m.store, m.rid, sig)
            stood = q.get("stood")
            size = _with(num(abs(stood) if stood else q["peak"]), u)
            m.add(q["id"], "loop", w["loop" if not stood else "stood_over" if stood > 0 else "stood_under"].format(m=iso(_bare(sig)), d=size),
                  [m.when(q["t0"], q["t1"], None if stood else q["at"]), w["loop_usual"].format(u=_with(num(usual), u)) if usual > 0 else "",
                   # the largest error of all may be the one a step of the command makes by itself: said, or the table under it contradicts
                   w["loop_step"].format(m=_with(num(c["most"]), u)) if c.get("most") and c["most"] > 1.01 * q["peak"] and not stood else ""], w["loop_what"].format(m=iso(_bare(sig))),
                  q.get("times") or q["peak"] / (usual or c["level"] or 1.0), q["t0"], q["t1"], q["t0"] if stood else q["at"], size, c["signals"], stage=m.layer.get(sig, "control"), came=came, channel=c, stood=stood)
        else:
            name = c["words"]["o"].strip("\u2068\u2069")
            n = next((x for x in nav.get("nav") or [] if x["name"] == name), None)
            if n is None:                                # a receiver's own error, or a solution nothing is said of
                continue
            if not (n["beyond"] if nav["kind"] == "truth" else n["stands"]):
                continue
            from app.run_nav import W as NW, alone, less, own_of, then
            its = own_of(n, nav)
            head = NW[m.lang]["off" if nav["kind"] == "truth" else "from"].format(less=less(n, m.lang, nav), name=iso(name), d=num(n["max"]), t="{t}", ref=iso(its["ref"])).split(", ")[0]
            use = (w["nav_usual"].format(g=iso(its["gnss"]["name"]), n=num(its["gnss"]["m"])) if its["gnss"] else w["nav_own"].format(n=num(its["noise"])) if its["noise"] and not less(n, m.lang, nav) else "")
            j = n.get("judge") or {}
            if j.get("by") in ("sigma", "own"):          # what it was judged by, where that is not the GNSS
                use = NW[m.lang][j["by"]].format(k=num(j["k"]) if j["k"] else "", m=num(j["limit"]) if j["limit"] else "")
            mm = "m" if m.lang == "en" else "מ׳"
            ep = _around(m, c, n["t"])
            others = [x for x in nav["nav"] if x["name"] != name]
            rest_ = (NW[m.lang]["other" if len(others) == 1 else "others"].format(list=", ".join(NW[m.lang]["upto"].format(name=iso(x["name"]), d=num(x["max"])) for x in others[:4])
                                                                                  + (" …" if len(others) > 4 else "")).rstrip(".")) if others else ""
            m.add(q["id"], "nav", head, [m.when(ep["t0"], ep["t1"], n["t"], _metres(m, ep["level"])), use, *(then(n, m.lang) + alone(n.get("far"), m.lang)), rest_[:1].lower() + rest_[1:]], w["nav_what"].format(o=iso(name), r=iso(its["ref"])), n["times"] or q["peak"] / (c["level"] or 1.0),
                  ep["t0"], ep["t1"], n["t"], "%s %s" % (num(n["max"]), mm), c["signals"], stage="navigation", came=came, channel=c, against=nav["said"]["against"], object=name)


def _against(m: _Maker) -> None:
    """A response that went the other way than its command, where no sentence of its loop says it already (svcore/stopped.py `against`)."""
    said = {n for it in m.items for n in it["signals"][-1:]}
    for name, q in m.against.items():
        if name in said or any(q["cmd"] == s and a - 1.0 <= q["at"] <= b + 2.0 for s, a, b in m.swept):
            continue
        s, of = iso(_bare(name)), lambda v: _whole_value(_with(num(v), q["u"]), m.lang)                                            # noqa: B023,E731
        m.add("against:" + name, "against", m.w["against"].format(s=s, t=_secs(q["t0"])), [m.w["against_held" if q["held"] is not None else "against_more"].format(a=of(q["y0"]), b=of(q["v"]), c=of(q["c"]))], m.w["ran_what"].format(s=s),
              min(CAP, 10.0 * q["err"] / q["span"]), q["t0"], q["t1"], q["t0"], of(q["err"]), [q["cmd"], name], stage=q["stage"], limit=None if q["held"] is None else (q["held"], of(q["c"])))


def _left(m: _Maker) -> None:
    """An error that left its place slowly and did not come back (svcore/drift.py): a solution off its reference where nothing says how
    much is much - a judged one is said by its judgement - and a response off its command. A fact: from what to what, when."""
    from app.run_gaps import channels
    from svcore.drift import TIMES, left_and_stayed
    w = m.w
    g, ch = channels(m.store, m.rid)
    mm = "m" if m.lang == "en" else "מ׳"
    judged = {x["name"]: (x.get("judge") or {}).get("verdict") for x in (m.nav or {}).get("nav") or []}
    said = {s for it in m.items for s in it["signals"]} | {it.get("object") for it in m.items}
    for c in ch:
        if c["kind"] == "nav":
            name = c["words"]["o"].strip("\u2068\u2069")
            if c["order"] == 0 or judged.get(name) is not None or name in said:
                continue
            axes = {k: c[k] for k in ("up", "north", "east") if c.get(k) is not None}
            got = {}
            for k, e in axes.items():                    # its other axes, until then, say how far it wanders by itself
                q = left_and_stayed(g, e, least=1.0)
                if q and abs(q["after"] - q["before"]) >= TIMES * max((_wander(x[g < q["t0"]]) for j, x in axes.items() if j != k), default=0.0):
                    got[k] = q
            for k, q in sorted(got.items(), key=lambda x: -abs(x[1]["after"] - x[1]["before"]))[:1]:
                sig = [c["altSignal"].split("/", 1)[1].split("|")[0]] if k == "up" and c.get("altSignal") else [c["signals"][0 if k == "north" else -1]]
                m.add("left:%s:%s" % (k, name), "left", w["left_" + k].format(s=iso(name), r=c["words"]["r"], a="%s %s" % (num(abs(q["before"])), mm), b="%s %s" % (num(abs(q["after"])), mm)),
                      [w["left_still" if q["still"] else "left_when"].format(t0=_secs(q["t0"]), t1=_secs(q["t1"]))], w["left_what"].format(s=iso(name), t=_secs(q["t0"])), q["times"], q["t0"], m.t1, q["t0"],
                      "%s %s" % (num(abs(q["after"])), mm), sig, stage="navigation", object=name)
        elif c["kind"] == "loop" and c.get("signed") is not None and c["signals"][-1] not in said:
            q = left_and_stayed(g, c["signed"], least=0.05 * float(c["level"]) / 0.05 if c["level"] else 0.0)
            if q:
                sig = c["signals"][-1]
                u = unit_in(m.store, m.rid, sig)
                m.add("left:" + sig, "left", w["left_loop"].format(s=iso(_bare(sig)), a=_with(num(abs(q["before"])), u), b=_with(num(abs(q["after"])), u)), [w["left_still" if q["still"] else "left_when"].format(t0=_secs(q["t0"]), t1=_secs(q["t1"]))],
                      w["left_what"].format(s=iso(_bare(sig)), t=_secs(q["t0"])), q["times"], q["t0"], m.t1, q["t0"], _with(num(abs(q["after"])), u), c["signals"], stage=m.layer.get(sig, "control"))


def _wander(e: np.ndarray) -> float:
    """How far the middles of an error's parts go from its middle."""
    p = [np.median(x[np.isfinite(x)]) for x in np.array_split(e, 40) if np.isfinite(x).any()]
    return float(np.percentile(np.abs(np.array(p) - np.median(p)), 90)) if p else 0.0


def _low(s: str) -> str:
    return s[:1].lower() + s[1:]


def _heights(m: _Maker, chain: Dict) -> None:
    """A solution whose height left the truth's: said beside its place on the ground, or by itself."""
    w = m.w
    for el in (chain["stages"].get("navigation") or {}).get("elements") or []:
        v = next((v for c, v in el.get("why") or [] if c.startswith("navHeightOff")), None)
        sp = [s for s in el.get("spans") or [] if s.get("what") == "height"]
        if v is None or not sp:
            continue
        top = max(sp, key=lambda s: s["peak"])
        s = iso(str(el["element"]))
        usual = (w["nav_usual"].format(g=iso(v["name"]), n=num(v["n"])) if v.get("name") else w["height_own"].format(k=num(v["k"])))
        m.add("height:" + str(el["element"]), "height", w["height"].format(s=s, d=num(v["max"])), [m.when(top["t0"], top["t1"], top.get("tPeak")), usual], w["height_what"].format(s=s), v["k"], top["t0"], top["t1"], top.get("tPeak"),
              _metres(m, v["max"]), [i.split("/", 1)[1].split("|")[0] for i in (el.get("ids") or [])[-1:]], stage="navigation", height=el["element"])


def _apart(m: _Maker) -> None:
    """Several solutions and nothing to compare them with: the one that left the others."""
    from app.run_nav import W as NW, alone, navigation
    nav = navigation(m.store, m.rid, m.lang) or {}
    g = nav.get("together")
    if nav.get("kind") != "none" or not g or not g["stands"]:
        return
    w = NW[m.lang]
    names = g["names"]
    if g["alone"]:                                       # nothing but samples that stand alone took them apart: they are what stands out
        top, (text, *rest) = g["far"][0], [x[0].upper() + x[1:] for x in alone(g["far"], m.lang)]
        return m.add("nav:" + top["of"], "nav", text, [*rest, _low(w["within"].format(n=g["n"], d=num(g["max"])).rstrip("."))], text, top["d"] / max(g["usual"], 1.0 / 3), top["t"], top["t"], top["t"],
                     _metres(m, top["d"]), stage="navigation", object=top["of"], against=nav["said"]["against"])
    head = (w["odd"].format(name=iso(g["odd"]), d=num(g["max"]), t="{t}") if g["odd"] else w["apart"].format(list=", ".join(iso(x) for x in names), d=num(g["max"]), t="{t}")).split(", " if m.lang == "en" else ", ")
    text = ", ".join(x for x in head if "{t}" not in x).rstrip(".")
    a, b = g.get("span") or (g["t"], g["t"])
    m.add("nav:" + (g["odd"] or "together"), "nav", text, [m.when(a, b, g["t"], _metres(m, g["level"])), _low((w["odd_rest" if g["all"] else "odd_rest_then"].format(r=num(g["rest"])) if g["odd"] else w["which"]).rstrip("."))], text, g["max"] / max(g["usual"], 1.0 / 3), a, b, g["t"], _metres(m, g["max"]),
          stage="navigation", object=g["odd"] or "", against=nav["said"]["against"])


def _around(m: _Maker, c: Dict[str, Any], at: float) -> Dict[str, float]:
    """How long a solution was away around its farthest moment: over its usual level, or over half of that distance where the
    level itself is higher (an error that grew all the way has no quiet level: "for 0.1 s" of a drift of a minute)."""
    from svcore import gaps
    from svcore.reference import around
    g, e = gaps.clock(m.t0, m.t1), c["e"]
    k = int(np.clip(np.searchsorted(g, at), 0, len(g) - 1))
    k = max(0, k - 3) + int(np.argmax(e[max(0, k - 3):k + 4]))
    level = min(c["level"], 0.5 * float(e[k]))
    a, b = around(e, k, level)
    return {"t0": float(g[a]), "t1": float(g[b]), "level": level}


def _bare(sig: str) -> str:
    from svcore.reportparts import bare
    return bare(sig)


def _standing(m: _Maker, chain: Dict) -> None:
    """An output that stood at the end of its range: how long and what share. Two that stood there together are one
    sentence (the two ailerons). One that eased up to it and rests is at its working point, not at a stop; at zero it is off."""
    w = m.w
    lim = float(chain["options"].get("satShare") or 2.0) / 100
    found: List[Dict[str, Any]] = []
    for stage in ("mixer", "actuators"):
        for el in (chain["stages"].get(stage) or {}).get("elements") or []:
            sat = next((v for c, v in el.get("why") or [] if c == "saturated"), None)
            ids = [i for i in el.get("ids") or [] if i.split("/", 1)[-1].endswith(str(el["element"]))] or (el.get("ids") or [])[-1:]
            if sat is None or not ids or not sat.get("v") or any(f["sid"] == ids[0] for f in found):
                continue
            raw = m.store.signal(ids[0])
            t, y = np.asarray(raw[0], dtype=np.float64), np.asarray(raw[1], dtype=np.float64)
            ok = np.isfinite(y)
            t, y = t[ok], y[ok]
            on = np.abs(y - float(sat["v"])) <= 0.002 * float(np.ptp(y))
            d = np.diff(np.r_[False, on, False].astype(np.int8))
            runs = [(a, b) for a, b in zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()) if t[min(b, len(t) - 1)] - t[a] >= 0.5 and a > 0 and b < len(t)]
            if not runs or not _arrives(y, [a for a, _b in runs]):
                continue
            long = max(t[min(b, len(t) - 1)] - t[a] for a, b in runs)
            spans_ = [(float(t[a]), float(t[min(b, len(t) - 1)])) for a, b in runs]
            # a short time at its end while it answers a step is what an end is for: a limit is met when a loop is away for it, or it stays there
            if long < 0.1 * m.long and not any(it["kind"] == "loop" and any(min(b, it["t1"]) - max(a, it["t0"]) > 0 for a, b in spans_) for it in m.items):
                continue
            found.append({"sid": ids[0], "name": ids[0].split("/", 1)[1], "v": float(sat["v"]), "edge": sat["edge"], "stage": stage,
                          "spans": [(float(t[a]), float(t[min(b, len(t) - 1)])) for a, b in runs]})
    used: set = set()
    for i, f in enumerate(found):
        if i in used:
            continue
        mates = [j for j in range(i, len(found)) if j not in used and _same(f["spans"], found[j]["spans"])]
        used.update(mates)
        both = [found[j] for j in mates]
        total = sum(b - a for a, b in f["spans"])
        a, b = max(f["spans"], key=lambda s: s[1] - s[0])
        u = unit_in(m.store, m.rid, f["name"])
        names = " · ".join(iso(_bare(x["name"])) for x in both)
        val = [_with(num(x["v"]), unit_in(m.store, m.rid, x["name"])) for x in both]
        end = all(_declared(m, x["name"], x["v"]) for x in both)
        head = (w["end1" if end else "stand1"].format(list=names, edge=w[f["edge"]], v=_with(num(f["v"]), u)) if len(both) == 1
                else w["end" if end else "stand"].format(list=", ".join("%s (\u2066%s\u2069)" % (iso(_bare(x["name"])), v) for x, v in zip(both, val))))
        share = total / m.long
        times = len(f["spans"])
        m.add("stand:" + f["name"], "stand", head,
              [w["for"].format(d=_dur(total)) + ", " + w["share"].format(p="%.0f" % (100 * share)) + " (%s)" % (w["span"] if times == 1 else w["longest"].format(s=w["span"])).format(a=_secs(a), b=_secs(b))],
              w[("end_what" if end else "stand_what") + ("s" if len(both) > 1 else "")].format(list=names, d=_dur(total), edge=w[f["edge"]]), share / lim, a, b, a, ", ".join(val), [x["name"] for x in both], stage=f["stage"], share=share, spans=f["spans"], usual=w["share"].format(p="%.0f" % (100 * share)))


def _declared(m: _Maker, name: str, v: float) -> bool:
    """Is a value the end of a range somebody DECLARED - the checks file beside the recording, or a limit the recording itself
    holds (`fin1_max`, `fin1_limit`)? The largest value a signal took is only that."""
    near = lambda lim: abs(abs(v) - abs(lim)) <= 0.01 * abs(lim) + 1e-9                               # noqa: E731
    run = m.store.get(m.rid).run
    base = re.sub(r"\s*\[.*", "", name).lower()
    base = re.sub(r"[_.](cmd|command|sp|setpoint|out|pos)$", "", base)
    for n in run.signals:
        if re.fullmatch(re.escape(base) + r"[_.]?(max|min|lim|limit|upper|lower)([_.]?(max|min))?", re.sub(r"\s*\[.*", "", n).lower()):
            y = np.asarray(m.store.signal(f"{m.rid}/{n}")[1], dtype=np.float64)
            y = y[np.isfinite(y)]
            if len(y) and near(float(np.median(y))):
                return True
    from app.checks import ChecksError, checks_file_for, load_checks
    path = checks_file_for(str(getattr(run, "file_path", "") or ""))
    try:
        items = load_checks(path) if path else []
    except ChecksError:                                  # (the requirements' own part says what is wrong with it)
        return False
    return any(isinstance(c, dict) and c.get("signal") == name and any(isinstance(c.get(k), (int, float)) and near(float(c[k])) for k in ("lo", "hi")) for c in items)


def _arrives(y: np.ndarray, starts: Sequence[int]) -> bool:
    """It came to the end of its range at the speed it was moving (a stop), not easing up to it (where it settled by itself)."""
    d = np.abs(np.diff(y))
    move = d[d > 1e-9 * max(1.0, float(np.max(np.abs(y))))]
    if not len(move):
        return False
    return float(np.median([np.max(d[max(0, a - 3):a], initial=0.0) for a in starts])) >= float(np.median(move))


def _same(a: Sequence[Tuple[float, float]], b: Sequence[Tuple[float, float]]) -> bool:
    if len(a) != len(b):
        return False
    return all(min(x[1], y[1]) - max(x[0], y[0]) >= 0.9 * max(x[1] - x[0], y[1] - y[0]) for x, y in zip(a, b))


def _elements(m: _Maker, chain: Dict) -> None:
    """What the chain found off that no departure over it says: a sensor's bias, a value outside its physical bounds, and any
    other element in its own words."""
    from app.reportparts_chain import why_text
    w = m.w
    said = {s for it in m.items for s in it["signals"]} | {it.get("object") for it in m.items}
    loops = {lp["setpoint"]: lp for lp in (chain.get("plan") or {}).get("loops") or []}
    for stage, st in chain["stages"].items():
        if stage == "model":                             # coefficients of a file, not something the recording did: the chain's table
            continue
        for el in st.get("elements") or []:
            ids = [i.split("/", 1)[1] for i in el.get("ids") or [] if "/" in i]
            if el["status"] not in ("error", "limit") or el["element"] in said or set(ids[-1:]) & said or el["element"] == "waypoints":
                continue
            if (el.get("ids") or [None])[0] in loops and (len(el["ids"]) == 1 or not ((el.get("numbers") or {}).get("usual") or {"off": True})["off"]):
                continue                                 # judged against its own command already (_gaps) - and its command against the motion says it twice
            why = [(c, v) for c, v in el.get("why") or [] if c not in RESPONSE and c != "saturated"
                   and not c.startswith("navHeightOff") and not (c.startswith("navOff") and any(it["kind"] == "nav" for it in m.items))]        # said beside the solution that went farthest
            if not why:
                continue
            c, v = why[0]
            label = iso(str(el.get("label") or el["element"]))
            if c == "posLate":
                m.add("late:" + el["element"], "late", w["late"].format(s=label, v=num(v["v"])), [w["late_more"].format(d=num(v["d"])), w["late_rest"].format(r=num(v["rest"]))], w["late_what"].format(s=label), v["d"] / max(v["rest"], 0.1 * v["d"]), m.t0, m.t1, None,
                      _with(num(v["v"]), "s" if m.lang == "en" else "ש׳"), ids, stage=stage, share=1.0, usual=w["late_rest"].format(r=num(v["rest"])), lag=float(v["v"]), ref=[i.split("/", 1)[1] for i in el.get("ref") or [] if "/" in i])
                continue
            if c == "bias":
                u = v.get("u") or ""
                m.add("bias:" + el["element"], "bias", w["bias"].format(s=label, v=_with(num(abs(v["v"])), u)), [w["bias_lim"].format(lim=_with(num(v["lim"]), u))], w["bias_what"].format(s=label),
                      abs(v["v"]) / (v["lim"] or 1.0), m.t0, m.t1, None, _with(num(abs(v["v"])), u), ids, stage=stage, share=1.0, usual=w["bias_lim"].format(lim=_with(num(v["lim"]), u)))
                continue
            if c == "gap":                               # samples missing: the recording's own holes say it (_holes)
                continue
            if c == "events":
                for kind in v["kinds"]:
                    _bound(m, el, kind, chain["options"])
                continue
            size = next((float(v[k]) for k in ("max", "peak", "d", "v", "rms") if isinstance(v.get(k), (int, float))), None)
            ref = next((float(v[k]) for k in ("n", "lim", "usual") if isinstance(v.get(k), (int, float)) and v[k]), None)
            t = next((float(v[k]) for k in ("t", "tPeak", "t0") if isinstance(v.get(k), (int, float))), None)
            times = v["k"] if isinstance(v.get("k"), (int, float)) and c.startswith("nav") else abs(size / ref) if size is not None and ref else 1.0
            t1 = float(v["t1"]) if isinstance(v.get("t1"), (int, float)) else None
            said_ = why_text(c, v, m.lang)
            if not said_.startswith(str(el.get("label") or el["element"]) + ":"):
                said_ = "%s: %s" % (label, said_)
            m.add("el:%s:%s" % (stage, el["element"]), "element", said_, [], said_.split(" - ")[0].split("; ")[0], times, float(v["t0"]) if t1 is not None and "t0" in v else t, t1, t,
                  "" if size is None else num(size), ids, stage=stage, aim=stage == "mission")      # the site's own points and distances: what it was sent to do


BOUNDS = {"alpha": ("alphaMin", "alphaMax"), "beta": (None, "betaMax"), "nz": ("nzMin", "nzMax"), "roll": (None, "rollMax"), "pitch": (None, "pitchMax")}


def _bound(m: _Maker, el: Dict, kind: str, o: Dict) -> None:
    """A state of the model outside its physical bound: which signal, how far, when."""
    w = m.w
    lo, hi = BOUNDS.get(kind, (None, None))
    top = o.get(hi) if hi else None
    low = (o.get(lo) if lo else -top if top is not None else None)
    head = str(el["element"])
    if kind == "posvel":
        evs = [e for e in el.get("events") or [] if e.get("what") == kind]
        if evs:
            e = max(evs, key=lambda q: abs(q.get("v") or 0.0) * (q["t1"] - q["t0"]))
            m.add("posvel:" + head, "posvel", w["posvel"].format(s=iso(head)), [m.when(e["t0"], e["t1"]), w["posvel_more"].format(d=num(abs(e["v"])))], w["posvel_what"].format(s=iso(head)), CAP / 2, e["t0"], e["t1"], e["t0"], "%s %s" % (num(abs(e["v"])), "m/s" if m.lang == "en" else "מ׳/ש׳"), stage="sixdof", object=head)
        return
    name = next((n for n in m.store.get(m.rid).run.signals if re.split(r"[./]", re.sub(r"\s*\[.*", "", n))[-1].lower() == kind and n.startswith(head)), None)
    if name is None or top is None or low is None:
        ev: Dict[str, Any] = next((e for e in el.get("events") or [] if e.get("what") == kind), {})
        from app.reportparts_chain import EVENT
        words = EVENT.get(m.lang, EVENT["en"]).get(kind, kind)
        m.add("event:" + kind, "element", "%s: %s" % (iso(head), words), [m.when(ev.get("t0"), ev.get("t1"))], "%s: %s" % (iso(head), words), 1.0, ev.get("t0"), ev.get("t1"), stage="sixdof")
        return
    t, y = (np.asarray(v, dtype=np.float64) for v in m.store.signal(f"{m.rid}/{name}"))
    out = np.isfinite(y) & ((y > top) | (y < low))
    if not out.any():
        return
    i = int(np.argmax(np.where(out, np.maximum(y - top, low - y), -np.inf)))
    a = b = i
    while a > 0 and out[a - 1]:
        a -= 1
    while b < len(y) - 1 and out[b + 1]:
        b += 1
    u = unit_in(m.store, m.rid, name) or ("" if kind == "nz" else "deg")
    m.add("bound:" + name, "bound", w["bound"].format(s=iso(_bare(name)), v=_with(num(y[i]), u)),
          [m.when(float(t[a]), float(t[b]), float(t[i])), w["bound_lim"].format(lim="%s … %s" % (num(low), _with(num(top), u)))], w["bound_what"].format(s=iso(_bare(name))),
          abs(y[i] / (top if y[i] > 0 else low or 1.0)), float(t[a]), float(t[b]), float(t[i]), _with(num(y[i]), u), [name], stage="sixdof")


def _holes(m: _Maker) -> None:
    from app.run_gaps import _missing
    from svcore import gaps
    from app.run_nav import meanwhile
    w = m.w
    for c in _missing(m.store, m.rid, gaps.clock(m.t0, m.t1)):
        ep = max(c["episodes"], key=lambda q: q["t1"] - q["t0"])
        d = ep["t1"] - ep["t0"]
        m.add(c["id"], "missing", w["missing"].format(s=c["words"]["s"]), [m.when(ep["t0"], ep["t1"]), *meanwhile(m.nav, ep["t0"], ep["t1"], m.lang)], w["missing_what"].format(s=c["words"]["s"]),
              min(2.0, d / max(2.0, 0.01 * m.long)), ep["t0"], ep["t1"], ep["t0"], "%s %s" % (_dur(d), "s" if m.lang == "en" else "ש׳"), c["signals"], stage="sensors")


def _flags(m: _Maker) -> None:
    """The recording's own flags: a level lost and back, samples missing, a frozen sensor, a spike (svcore/overview.py)."""
    from app.run_line import W as LW, _lasted, _num, _time
    from app.validity import active_window
    from svcore import reportparts as rp
    w, lw = m.w, LW[m.lang]
    names = list(m.store.get(m.rid).run.signals)
    # a signal with a command is judged against it, and the command is what was asked for: neither by its own shape - nor what moves as one of them
    orders = {p[k][2:] for p in rp.setpoint_pairs([f"r/{n}" for n in names], {}) for k in ("setpoint", "measured")}
    said = {s for it in m.items for s in it["signals"]}
    twins = _twins(m, orders | said, [f for f in m.store.overview(m.rid)["flags"] if f["signal"]])
    win = active_window(m.store, m.rid)
    per: Dict[Tuple[str, str], List[Dict]] = {}
    left_out: Dict[Tuple[str, str], int] = {}       # of what came again and again: the times that are not said
    # a hole in every signal is one hole: not said again of the signals whose own rate showed it
    whole = [f for f in m.store.overview(m.rid)["flags"] if f["kind"] == "gap" and not f["signal"]]
    m.items[:] = [q for q in m.items if q["kind"] != "missing" or not any(min(f["b"], q["t1"]) - max(f["a"], q["t0"]) > 0.8 * (q["t1"] - q["t0"]) for f in whole)]
    for f in m.store.overview(m.rid)["flags"]:
        if f["signal"] in orders or (f["signal"], f["a"]) in twins or (f["signal"] and f["signal"] in said) or (win and not (f["b"] >= win["t0"] and f["a"] <= win["t1"])):
            left_out[f["kind"], f["signal"]] = left_out.get((f["kind"], f["signal"]), 0) + 1
            continue                                     # a command's own pulse is what was asked for; a glitch before it worked is none
        if f["kind"] in ("dip", "spike") and f.get("value") is not None and _turned(m, f):
            continue                                     # 0 and 360: one place, written two ways
        per.setdefault((f["kind"], f["signal"]), []).append(f)
    for (kind, sig), fs in per.items():
        f = max(fs, key=lambda q: q.get("score") or 0.0)
        n = int(f.get("times") or 1) - left_out.get((kind, sig), 0)            # it came again and again: how often, and the first of them
        sure = bool(f.get("sure")) and not left_out.get((kind, sig))
        score = float(f.get("score") or 1.0)
        spans: Dict[str, Any] = {}
        if n > 1:
            f = min(fs, key=lambda q: q["a"])
            spans = {"spans": [[q["a"], q["b"]] for q in sorted(fs, key=lambda q: q["a"])]}
        if kind == "saturated" and f["b"] - f["a"] < 0.1 * m.long and not any(it["kind"] == "loop" and min(f["b"], it["t1"]) > max(f["a"], it["t0"]) for it in m.items):
            continue                                     # a moment at its end, and nothing went away for it (as _standing)
        u = unit_in(m.store, m.rid, sig) if sig else ""
        d = f["b"] - f["a"]
        times = d / (0.05 * m.long) if kind in ("stuck", "saturated") else d / max(2.0, 0.01 * m.long) if kind == "gap" else score / 8.0
        if kind == "stuck" and f.get("end") and not f.get("period"):
            head, more = w["frozen"].format(s=iso(_bare(sig)), v=_with(_num(f["value"]), u)), [m.when(f["a"], f["b"])]
        else:
            text = lw["repeats" if f.get("period") else kind + ("s" if sure else "s_least") if n > 1 else kind].format(n=n, m=_num(f.get("most") or 0.0), sig=iso(_bare(sig)), l=_num(f.get("level") or 0.0), v=_num(f.get("value") or 0.0), u=" " + u if u else "", d=_lasted(d, lw), t=_time(f["a"], lw), edge=w[f.get("edge") or "max"])
            head, _sep, tail = text.rpartition(", ")
            more = [tail]
            if not head:
                head, more = text, []
        size = _with(_num(f.get("value") or 0.0), u) if kind != "gap" else "%s %s" % (_dur(d), "s" if m.lang == "en" else "ש׳")
        m.add("%s:%s" % (kind, sig), kind, head, more, w[kind + "_what"].format(s=iso(_bare(sig)), edge=w[f.get("edge") or "max"]), times, f["a"], f["b"], f["a"], size, [sig] if sig else [], stage="recording", **spans)


def _turned(m: _Maker, f: Dict[str, Any]) -> bool:
    from svcore import reportparts as rp
    y = np.asarray(m.store.signal(f"{m.rid}/{f['signal']}")[1], dtype=np.float64)
    per = rp.wraps(f["signal"], y) or rp.loop_angle_period(_bare(f["signal"]), [y])
    if per is None and re.search(r"head|hdg|yaw|cours|crs|track|bearing|azim|psi", f["signal"].lower()):          # noise past the turn: written neither 0 … 360 nor ±180
        per = 360.0 if float(np.nanmax(np.abs(y))) > 6.5 else 2 * math.pi
    return bool(per and abs(abs(float(f["value"]) - float(f.get("level") or 0.0)) - per) < 0.1 * per)


def _twins(m: _Maker, known: set, flags: List[Dict[str, Any]]) -> set:
    """Of the `flags`, those a known signal has too, by (signal, start): the same quantity written again (a truth's rate beside the
    loop's, a thrust beside its throttle), and what it did there the known one did as well. They move together outside the
    flags - a dropout of every column makes any two of them look alike - and a fault of its own is said, whatever it moves with."""
    read = lambda n: [np.asarray(v, dtype=np.float64) for v in m.store.signal(f"{m.rid}/{n}")]                    # noqa: E731
    g = np.linspace(m.t0, m.t1, 1500)

    def on(n: str) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]]:
        t, y = read(n)
        ok = np.isfinite(t) & np.isfinite(y)
        if ok.sum() < 20:
            return None
        if not ok.all():                                 # (a long recording is not held twice)
            t, y = t[ok], y[ok]
        v = np.interp(g, t, y)
        return (v, t, y) if np.std(v) > 0 else None
    asked = sorted({f["signal"] for f in flags} - known)
    have = m.store.get(m.rid).run.signals
    if not asked:
        return set()
    base = [(n, v[0]) for n, v in ((n, on(n)) for n in sorted(known)[:80] if n in have) if v is not None]
    out = set()
    for n in asked[:40]:
        got = on(n)
        if got is None:
            continue
        v, t, y = got
        own = [f for f in flags if f["signal"] == n]
        rest = np.ones(len(g), dtype=bool)
        side = 2 * max(float(g[1] - g[0]), float(np.median(np.diff(t))))       # (between two samples a line is read: it leans to the flag)
        for f in own:
            rest &= (g < f["a"] - side) | (g > f["b"] + side)
        if rest.sum() < 20 or not np.std(v[rest]) > 0:
            rest[:] = True
        for name, b in base:
            if not np.std(b[rest]) > 0 or abs(np.corrcoef(v[rest], b[rest])[0, 1]) <= 0.9:
                continue
            k, c = np.polyfit(b[rest], v[rest], 1)
            _v, tb, yb = on(name) or (b, g, b)
            for f in own:
                if f["kind"] not in ("dip", "spike") or f.get("value") is None:
                    out.add((n, f["a"]))
                    continue
                i, j = np.searchsorted(t, f["a"], "left"), np.searchsorted(t, f["b"], "right")
                at = i + int(np.argmin(np.abs(y[i:j] - f["value"]))) if j > i else min(i, len(t) - 1)      # the sample that is said
                # (it may come a moment later, a filter or a bus behind it: no more than it lasts, nor than a hundredth of the recording)
                late = max(2.5 * side, min(f["b"] - f["a"], 0.01 * m.long))
                p, q = np.searchsorted(tb, [t[at] - late, t[at] + late])
                near = np.r_[yb[p:q], np.interp(t[at], tb, yb)]
                if float(np.min(np.abs(y[at] - (k * near + c)))) < 0.5 * abs(f["value"] - (f.get("level") or 0.0)):
                    out.add((n, f["a"]))
    return out


# said by another item, or not a departure at all
SKIP = ("nonFinite", "noSamples", "tracking", "stepNoSettle", "stepResponse", "noRelation", "oscillationMore", "notJudged", "logWarnings")


def _checks(m: _Maker) -> None:
    from app.reportparts_health import findings, sentence
    from svcore import reportparts as rp
    said = {s for it in m.items for s in it["signals"]}
    loops = {p[k][2:] for p in rp.setpoint_pairs([f"r/{n}" for n in m.store.get(m.rid).run.signals], {}) for k in ("setpoint", "measured")}
    for f in findings(m.store, m.rid)["findings"]:
        if f["level"] not in ("error", "warning") or f["code"] in SKIP:
            continue
        sigs = [s for s in f.get("signals") or [] if s]
        # a swing that was commanded, and its answer, are judged against each other; one that is the same all along is what
        # the signal is, not what stands out in it (Checks still lists it)
        if f["code"] == "oscillation" and (set(sigs) <= loops or (f.get("vals") or {}).get("steady")):
            continue
        if sigs and set(sigs) & said and f["level"] != "error":
            continue
        v = f.get("vals") or {}
        size = next((float(v[k]) for k in ("max", "worst", "pct") if isinstance(v.get(k), (int, float))), None)
        lim = next((float(v[k]) for k in ("warn", "lim", "limit") if isinstance(v.get(k), (int, float)) and v[k]), None)
        times = (size / lim if size is not None and lim else 1.0) * (3.0 if f["level"] == "error" else 1.0)
        sp = [s for s in f.get("spans") or [] if len(s) == 2]
        t = f.get("t") if f.get("t") is not None else sp[0][0] if sp else None
        a, b = (sp[0][0], sp[0][1]) if sp else (t, t)
        text = sentence(f, m.lang)
        when = m.when(a, b) if f["code"] == "oscillation" else m.when(None, None, t) if t is not None else ""       # (it lasts: from when, and until when)
        m.add("check:%s:%s" % (f["code"], ",".join(sigs)), "check", text, [when], text, times, a, b, t, "" if size is None else num(size), sigs, stage="recording",
              share=0.0, level="info" if f["code"] == "oscillation" else f["level"])


RETURN = 10.0               # s after the samples came back: the filter's own jump onto them is part of the same loss


def _lost_and_back(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """What a solution's own consistency shows while its receiver was gone and as it came back (the drift, the jump onto the first
    fix) is that loss, said with it - not a departure before it."""
    holes = [q for q in items if q["kind"] == "missing" and len(q["more"]) > 1 and q["t0"] is not None]
    if not holes:
        return items
    out = []
    for q in items:
        host = next((h for h in holes if q["kind"] == "element" and q["stage"] == "navigation" and q["t0"] is not None and q["t0"] >= h["t0"] - 1.0 and q["t1"] <= h["t1"] + RETURN), None)
        if host is not None:
            host["with"].append(q)
        else:
            out.append(q)
    return out


def _one_stretch(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    both = min(a["t1"], b["t1"]) - max(a["t0"], b["t0"])
    least = min(a["t1"] - a["t0"], b["t1"] - b["t0"])
    most = max(a["t1"] - a["t0"], b["t1"] - b["t0"])
    return both >= 0 and (both >= 0.5 * most or (least <= 2.0 and both >= 0.5 * least and most <= 20.0))


def _moment(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Departures over the same stretch are one moment: the heaviest leads, the others are named with it (a copter's roll,
    pitch and rates in one shake). An aim of the run is always its own."""
    out: List[Dict[str, Any]] = []
    lead = [q for q in items if q["kind"] in BROKE]
    helds = [q for q in items if q["kind"] == "held"]
    for it in items:
        mate = None
        if it["kind"] == "way" and helds:                # the way that went off its line while its course was no longer worked out
            top = next((q for q in out if q["kind"] == "held" and q["t0"] <= it["t1"] and it["t0"] <= q["t1"]), None)
            if top is not None:
                top["with"].append(it)
                continue
        if it["kind"] == "loop" and lead:                # a loop that left its command while something under it had stopped answering: said with it
            top = next((q for q in out if q["kind"] in BROKE and q["t0"] - 1.0 <= it["t0"] <= q["t1"] + 1.0), None)
            if top is not None:
                if not set(it["signals"]) & {n for q in [top] + top["with"] for n in q["signals"]}:
                    top["with"].append(it)
                continue
        # (samples missing are not a departure's size: what they came with says so itself - run_gaps.during)
        if not it["aim"] and it["t0"] is not None and it["kind"] != "missing":
            for q in out:
                if q["aim"] or q["t0"] is None or q["kind"] == "missing":
                    continue
                # what kept coming was off at each of its times: a jump with any one of them is of it
                times = (q.get("channel") or {}).get("episodes") or [] if it["kind"] in ("dip", "spike") else []
                if any(_one_stretch(it, e) for e in [q, *times]):
                    mate = q
                    break
        if mate is not None:
            if not set(it["signals"]) & {n for q in [mate] + mate["with"] for n in q["signals"]}:      # a second reading of the same signal says nothing new
                mate["with"].append(it)
        else:
            out.append({**it, "with": []})
    return out


def _big(q: Dict[str, Any]) -> float:
    """Of one departure in several runs, how large each was: by its own size - what it says - else by its weight."""
    got = re.match(r"-?\d+(\.\d+)?", q["size"] or "")
    return abs(float(got[0])) if got else q["weight"]


def alike(store, rids: Sequence[str]) -> bool:
    """Are these recordings runs of one thing (app/report_kinds.py: the one rule)? What a servo bench and a flight have in common is that
    both are open: "in 1 of 2 runs" says nothing of either."""
    from app.report_kinds import kinds
    return len(kinds(store, rids)) < 2


def across(lists: Sequence[Tuple[str, List[Dict[str, Any]]]], one_kind: bool = True) -> List[Dict[str, Any]]:
    """The departures of several runs as ONE list: the same thing in many of them is one item - its worst run's, with `runs`
    (how many it was in, also where another led that moment) and `run` (the worst). The same tiers as for one run; inside a tier an
    aim missed in the most runs, then the weights added over the runs - what is heavy in one can lead what is slight in all. `one_kind` False (`alike`): recordings
    that have nothing to do with each other - each item is its own file's, and says which."""
    if not one_kind:
        return sorted([{**q, "run": run, "file": run} for run, items in lists for q in items], key=lambda q: (q["tier"], -q["weight"]))
    seen: Dict[str, set] = {}
    total: Dict[str, float] = {}
    best: Dict[str, Tuple[str, Dict[str, Any]]] = {}
    for run, items in lists:
        for q in items:
            for x in [q] + q["with"]:
                seen.setdefault(x["id"], set()).add(run)
                total[x["id"]] = total.get(x["id"], 0.0) + x["weight"]
            if q["id"] not in best or _big(q) > _big(best[q["id"]][1]):
                best[q["id"]] = (run, q)
    out = [{**q, "run": run, "runs": len(seen[k]), "of": len(lists), "weight": total[k]} for k, (run, q) in best.items()]
    return sorted(out, key=lambda q: (q["tier"], -q["runs"] if q["aim"] else 0, -q["weight"]))


def text_of(it: Dict[str, Any], lang: str = "en", bold: bool = True, more: bool = True) -> str:
    """One departure as a sentence: what, how far, when and for how long, against what."""
    w = W.get(lang, W["en"])
    head = it["head"]
    out = ("%s: " % iso(it["file"]) if it.get("file") else "") + ("**%s**" % head if bold else head)
    if it.get("of", 1) > 1:
        out += ", " + w["runs" if it["runs"] > 1 else "runs1"].format(k=it["runs"], n=it["of"], run=iso(it["run"]))
    rest = [x for x in it["more"] if x]
    if rest and more:
        out += ", " + rest[0] + (w["in"].format(p=iso(it["mode"])) if it.get("mode") else "") + ("; " + "; ".join(rest[1:]) if len(rest) > 1 else "")
    out += "."
    if more and it.get("with"):
        names = [q["what"] for q in it["with"]]
        out += " " + w["with"].format(list=", ".join(names[:4]) + (" …" if len(names) > 4 else ""))
    return unit_off(out.replace("….", "…"))


def short_of(it: Dict[str, Any], lang: str = "en") -> str:
    """One departure as one short line: what, how far, when, in which mode; no full stop."""
    from app.run_line import W as LW, with_them
    w = W.get(lang, W["en"])
    them = list(dict.fromkeys(_bare(q["signals"][-1]) for q in it.get("with") or [] if q["signals"]))
    return unit_off(it["head"] + (", " + it["more"][0].split(", ")[0] if it["more"] else "") + with_them(them, LW.get(lang, LW["en"]))
                    + (w["in"].format(p=iso(it["mode"])) if it.get("mode") and it["more"] else ""))


def leads_with(tied: Dict[str, Any], first: Dict[str, Any]) -> bool:
    """Does the "one keeps following the other" sentence (run_gaps) speak of the list's first item?"""
    return bool(tied["head"]) and first["id"] in (tied["chain"] or [tied["links"][0]["a"], tied["links"][0]["b"]])


def unchecked(short: str, said: Optional[Dict[str, Any]], lang: str = "en") -> str:
    """The short line of a recording whose position had nothing to be compared with says so: it reads as checked otherwise."""
    if not said or said["checked"]:
        return short
    return (short + ". " if short else "") + W.get(lang, W["en"])["each" if said.get("each") else "unchecked"]


def departures(store, rid: str, lang: str = "en", chain: Optional[Dict] = None) -> Dict[str, Any]:
    """{items: every departure of the recording, in order (each with what was off `with` it), end: how near the target
    the run came, a sentence or "", against: what the navigation was compared with, or that its error was not checked}."""
    m = _Maker(store, rid, lang)
    if chain is None:
        from app.reportparts import _chain_files
        from app.reportparts_chain import chain_kept
        from app.sites import has_site
        try:
            # (a site beside it, or a structure placed on the map, is judged with one position and no other stage)
            chain = chain_kept(store, rid, None, m.lang) if _chain_files(store, [rid]) or has_site(store, rid) else None      # a bench of two signals has none: not read twice
        except FileClosed:
            raise
        except Exception:
            log.warning("the chain of the recording could not be read", exc_info=True)
    if chain:
        m.swept = [(el["ids"][0].split("/", 1)[1], el["numbers"]["t0"], el["numbers"]["t1"]) for st in chain["stages"].values() for el in st.get("elements") or []
                   if el.get("kind") == "sweep" and el.get("ids") and (el.get("numbers") or {}).get("t0") is not None]
        m.layer = {lp["measured"].split("/", 1)[1]: lp["layer"] for lp in (chain.get("plan") or {}).get("loops") or []}
    steps: List[Tuple[Any, Any]] = ([(_aims, chain), (_targets, chain), (_held, chain)] if chain else []) + [(_stops, None), (_kinds, None), (_gaps, None), (_against, None), (_left, None), (_apart, None)] + ([(_heights, chain)] if chain else []) + ([(_standing, chain)] if chain else []) + [(_holes, None)] + ([(_elements, chain)] if chain else []) + [(_flags, None), (_checks, None)]
    for step, arg in steps:
        try:
            step(m, arg) if arg is not None else step(m)    
        except FileClosed:
            raise
        except Exception:                                # one source that cannot read this recording does not silence the others
            log.warning("departures: %s", step.__name__, exc_info=True)
    from app.tiers import order
    items = _lost_and_back(order(m, m.items, _moment))
    for i, q in enumerate(items):
        q["n"] = i + 1
    end = ""
    e = ((chain or {}).get("answer") or {}).get("end")
    if e and not any(q["id"].startswith("target:") for q in m.items):
        end = m.w["end_closing" if e["closing"] else "end_passed"].format(d="%.0f" % e["d"] if e["d"] >= 10 else num(e["d"]), t=_secs(e["t"]))
    from app.run_nav import navigation
    try:
        nav = navigation(store, rid, m.lang)
    except FileClosed:
        raise
    except Exception:
        nav = None
    return {"items": items, "meanwhile": " ".join(x for x in (_in_order(m, items), _meanwhile(m, items)) if x), "end": end, "note": _note(m, chain), "absent": _absent(m, chain), "against": nav["said"]["against"] if nav else "", "navSaid": nav["said"] if nav else None, "nav": nav}


LINKS = ("stopped", "lost", "slowed", "against", "loop", "odd", "held")       # what went off by itself or its command: a limit it stood at, a check of a check are no moments of it


def _in_order(m: _Maker, items: List[Dict[str, Any]]) -> str:
    """The moments that are linked by their time, as they came: "at 12.4 s A against its command, B against its command; at 12.8 s the command of B at its limit; at 13.7 s
    the target missed" - facts by the clock, no cause. "" for fewer than three: the headline says one and what was with it."""
    first = items[0] if items else None
    if first is None or first["t0"] is None:
        return ""
    # linked: what the list has set beside a finding, and an aim missed while that finding was still on - not everything that overlaps a long one
    base = first if not first["aim"] else next((q for q in items if q["kind"] in LINKS and q["t0"] is not None and q["t0"] <= first["t0"] <= q["t1"]), None)
    if base is None or base["kind"] not in LINKS or base["t1"] - base["t0"] >= 0.9 * m.long:
        return ""
    near = [base, *[x for x in base["with"] if x["kind"] in LINKS and x["t0"] is not None], *[q for q in items if q["aim"] and q["t0"] is not None and base["t0"] <= q["t0"] <= base["t1"]]]
    said = [(x["t0"], x["what"]) for x in near] + [(x["limit"][0], m.w["order_cmd"].format(s=iso(_bare(x["signals"][-1])), v=x["limit"][1])) for x in near if x.get("limit")]
    if len(said) < 3 or len({_secs(t) for t, _w in said}) < 2:
        return ""
    at: Dict[str, List[str]] = {}
    for t, what in sorted(said, key=lambda z: z[0])[:6]:
        at.setdefault(_secs(t), []).append(what)
    return m.w["order"].format(list="; ".join(m.w["order_at"].format(t=t, what=", ".join(ws)) for t, ws in at.items()))


def _meanwhile(m: _Maker, items: List[Dict[str, Any]]) -> str:
    """What else was not as usual while the first item lasted (svcore/alongside.py): the two farthest from their own usual, as facts - never why. Not a
    command (it was asked for), nor what the item names already; "" when nothing was, or the item is of the whole recording."""
    from svcore import reportparts as rp
    from svcore.alongside import beside
    q = items[0] if items else None
    if q is None or q["t0"] is None or not 0.2 <= q["t1"] - q["t0"] <= 0.1 * m.long:
        return ""
    run = m.store.get(m.rid).run
    named = {n for x in [q, *q["with"]] for n in x["signals"]}
    asked = {p["setpoint"].split("/", 1)[1] for p in rp.setpoint_pairs([f"{m.rid}/{n}" for n in run.signals])}
    got = []
    for n, sg in list(run.signals.items())[:400]:
        if n in named or n in asked or sg.labels or not getattr(sg, "loaded", True) or m.store.is_state(f"{m.rid}/{n}"):
            continue
        try:
            t, y = m.store.signal(f"{m.rid}/{n}")
            b = beside(t, y, q["t0"], q["t1"])
        except (KeyError, ValueError, TypeError):
            continue
        if b:
            # far from its usual, and by much of what it is: a supply that sags by 2 % stands behind a winding that heats by half
            got.append((b["times"] * min(1.0, abs(b["v"] - b["usual"]) / max(abs(float(np.nanmedian(y))), 1e-12)), n, b))
    out, seen = [], set()
    leaf = lambda n: ".".join(re.split(r"[./]", _bare(n).lower())[1:]) or _bare(n).lower()                                     # noqa: E731
    for _x, n, b in sorted(got, key=lambda x: -x[0]):
        k = leaf(n)                                      # the truth's and the navigation's own reading of one thing: said once
        if k in seen:
            continue
        seen.add(k)
        u, s = unit_in(m.store, m.rid, n), iso(_bare(n))
        out.append(m.w["mw_stood"].format(s=s, v=_with(num(b["v"]), u), u=num(b["usual"])) if b["how"] == "stood" else m.w["mw_up" if b["v"] > 0 else "mw_down"].format(s=s, v=_with(num(abs(b["v"])), u)))
        if len(out) == 2:
            break
    return m.w["mw"].format(list=m.w["and"].join(out)) if out else ""


_KEPT: "OrderedDict[Any, Dict[str, Any]]" = OrderedDict()
_WAIT: Dict[Any, threading.Lock] = {}


def as_it_is(store, rid: str) -> Tuple[Any, ...]:
    """What an answer about a recording depends on: its data and how it is read, the thresholds and names in force, the files beside it, what
    stands on its map, the ground's heights. An answer kept under this key is never read after any of them changed."""
    run = store.get(rid).run
    files = [(p, os.path.getmtime(p), os.path.getsize(p)) for p in found(run).values() if p and os.path.isfile(p)]      # (written from the app itself: app/beside.py)
    # (the thresholds whole: a file that is broken, or has only a note, changes no value and is said all the same)
    return (id(store), rid, id(run), float(run.time_offset or 0.0), store.data_key(rid), repr(thresholds.for_run(store, rid)), repr(names_of(store, rid)),
            repr(getattr(store, "drawn", None)), repr(getattr(store, "site_models", None)), repr(origin_beside(run.beside or run.file_path)), repr(files),
            basemap.ground_version())


def once(made: "OrderedDict[Any, Dict]", wait: Dict[Any, threading.Lock], most: int, key_of: Callable[[], Any], work: Callable[[], Dict]) -> Dict:
    """`work`'s answer for a recording as it is now (`key_of`): worked out once for all who ask at the same moment, and kept only where
    nothing the key names changed while it was being worked out (a file written, heights that arrived)."""
    key = key_of()
    with wait.setdefault(key, threading.Lock()):
        got = made.get(key)
        if got is None:
            try:
                got = work()
                try:
                    same = key_of() == key
                except (KeyError, OSError):              # closed, or a file beside it taken away, meanwhile
                    same = False
                if same:
                    made[key] = got
                    while len(made) > most:
                        wait.pop(made.popitem(last=False)[0], None)
            finally:
                if key not in made:                      # a check that failed, or an answer not kept, leaves no lock behind
                    wait.pop(key, None)
    return got


def kept(store, rid: str, lang: str = "en") -> Dict[str, Any]:
    """`departures`, worked out once for a recording as it is now: the line over the plots and Checks ask for it at the same moment, and
    each would check the whole chain again."""
    got = once(_KEPT, _WAIT, 32, lambda: (*as_it_is(store, rid), lang), lambda: departures(store, rid, lang))
    return {**got, "items": [{**q, "with": [dict(x) for x in q["with"]]} for q in got["items"]]}


def _note(m: _Maker, chain: Optional[Dict]) -> str:
    """How the recording ended, where it ended on its way: in the air, before the point it was sent to."""
    out = []
    els = [el for st in ((chain or {}).get("stages") or {}).values() for el in st.get("elements") or []]
    end = next((el for el in els if el.get("kind") == "end"), None)
    h = ((chain or {}).get("answer") or {}).get("heights")
    if h and h["ref"] in ("home", "ground") and not h.get("chosen"):
        out.append(m.w["high_corner" if h.get("corner") and h["ref"] == "home" else "high_guess" if h.get("guess") and h["ref"] == "home" else "high_" + h["ref"]].format(c="%.0f" % (h.get("corner") or 0.0)))
        if (h.get("step") or 0) > basemap.COARSE_M:
            out.append(m.w["high_coarse"].format(g=basemap.step_words(h["step"], m.lang)))
    elif h and h.get("corner"):
        out.append(m.w["corner"].format(c="%.0f" % h["corner"]))
    if end and not ((chain or {}).get("plan") or {}).get("objects", {}).get("targets"):          # (one sent to a target ends at it: `end` and the miss say how)
        from app.validity import _flies
        flies = _flies(m.store, m.rid)                   # (a car on a hill does not end in the air)
        if flies is not False:
            out.append(m.w["air" if flies else "above"].format(h=num((end.get("numbers") or {}).get("height") or 0.0)))
    for el in ((chain or {}).get("stages") or {}).get("navigation", {}).get("elements") or []:
        # a height with no receiver and no uncertainty to judge it by: its size alone, where it is the larger of the two
        n = el.get("numbers") or {}
        hh, only = n.get("height") or {}, next((v for c, v in el.get("why") or [] if c == "navNumber"), None)
        if only and hh.get("max") and hh["max"] > max(1.0, 2.0 * only["max"]) and not any(q["id"].startswith("left:") and q.get("object") == str(el["element"]) for q in m.items) and not any(c.startswith("navHeightOff") for c, _v in el.get("why") or []):
            out.append(m.w["height_only"].format(s=iso(str(el["element"])), d=num(hh["max"]), t=_secs(hh["tMax"])))
    un = ((chain or {}).get("plan") or {}).get("unplacedLocal") or []
    if un:
        out.append(m.w["unplaced"].format(list=", ".join(iso(x) for x in un)))
    legs = next(((el.get("numbers") or {}).get("legs") or [] for el in els if el["element"] == "waypoints"), [])
    if legs and legs[-1].get("unfinished"):
        out.append(m.w["ahead"].format(k=legs[-1]["k"]))
    return " ".join(out)


def _absent(m: _Maker, chain: Optional[Dict]) -> str:
    """The stages a run is checked by that this recording has nothing of: one sentence."""
    if not chain:
        return ""
    gone = [k for k in ("sixdof", "sensors", "navigation", "guidance", "control", "actuators") if k not in chain["stages"] and not (k == "actuators" and "mixer" in chain["stages"])]
    return m.w["absent"].format(list=", ".join(m.w["stage_" + k] for k in gone)) if gone else ""


def stage_head(d: Dict[str, Any], stage: str, lang: str = "en") -> Optional[Tuple[str, str, List[str]]]:
    """A stage's own part of the list: (its sentence, the same short, what else is off in it); None: nothing is. The navigation's is how
    far it was from what it is compared with (app/run_nav.py) - a check of it against itself stands after that."""
    mine = [x for it in d["items"] for x in [it, *it["with"]] if x["stage"] == stage]
    if not mine:
        return None
    plain = lambda s: unit_off(s.replace("**", ""))                                                   # noqa: E731
    said = (d.get("navSaid") or {}).get("head") or ""
    if stage == "navigation" and said and mine[0]["kind"] == "element":
        return plain(said), plain(said).rstrip("."), [q["what"] for q in mine]
    head = plain(text_of({**mine[0], "with": []}, lang))
    return head, short_of({**mine[0], "with": []}, lang), [q["what"] for q in mine[1:] if q["head"] not in head]


def beside(d: Dict[str, Any], stage: str, lang: str = "en") -> str:
    """The second thing that is off in a stage, whole: its plot is on the stage's page, and the headline is of the first."""
    mine = [x for it in d["items"] for x in [it, *it["with"]] if x["stage"] == stage]
    return unit_off(text_of({**mine[1], "with": []}, lang).replace("**", "")) if len(mine) > 1 and mine[1]["kind"] != "element" else ""


def listed(store, rid: str, d: Dict[str, Any], lang: str = "en", tied: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The list for every place that counts or marks it (the strip's pill and dots, the rail's badge, Checks): {n, items: [{id,
    kind, text, short, t0, t1, signals, also, stage}], flags: the recording's own flags (store.overview) that are said by one of
    them, by their place there}. `spans`: where it happened - one that kept coming after the same thing, each time. A flag that is not in `flags` is a short event the list does not call unusual."""
    plain = lambda s: unit_off(s.replace("**", ""))                                                   # noqa: E731
    items = [{"id": q["id"], "kind": q["kind"], "text": plain(text_of({**q, "with": []}, lang)), "short": short_of({**q, "with": []}, lang), "t0": q["t0"], "t1": q["t1"], "at": q["at"],
              "spans": [list(s) for s in q.get("spans") or ([[q["t0"], q["t1"]]] if q["t0"] is not None else [])], "signals": list(q["signals"]), "also": list(dict.fromkeys(_bare(x["signals"][-1]) for x in q["with"] if x["signals"])), "stage": q["stage"]} for q in d["items"]]
    every = [(set(x["signals"]), x["kind"], it["spans"]) for q, it in zip(d["items"], items) for x in [q, *q["with"]]]
    if tied is None:
        from app.run_gaps import run_gaps
        tied = run_gaps(store, rid, lang)
    links = [g for g in tied["gaps"] if g["id"] in tied["chain"]] if tied["head"] else []
    lead = next((it for it in items if any(set(it["signals"]) & set(g["signals"]) for g in links)), None)
    if lead:                                             # WA-10: the line says it came again and again: each time is this item's
        first = next(g for g in links if g["id"] == tied["chain"][0])
        lead["spans"][:] = sorted([e["t0"], e["t1"]] for e in first["episodes"])      # (in place: what is with it is marked each time too)
        every.append(({s for g in links for s in g["signals"]}, "loop", lead["spans"]))

    def said(f: Dict[str, Any]) -> bool:
        return any((f["signal"] in sigs or (f["kind"] == "gap" and kind in ("gap", "missing"))) and (not spans or any(a <= f["b"] + 0.5 and b >= f["a"] - 0.5 for a, b in spans))
                   for sigs, kind, spans in every)
    return {"n": len(items), "items": items, "flags": [i for i, f in enumerate(store.overview(rid)["flags"]) if said(f)],
            "named": sorted({n for q in d["items"] for x in [q, *q["with"]] for n in x["signals"]})}


def front(store, rid: str, lang: str = "en", chain: Optional[Dict] = None) -> Dict[str, Any]:
    """The first screen's sentences as plain text, for the line over the app's map: {end, lines (three at most, the heaviest
    first), short (the first alone, "" when nothing stands out), against} - the same list the report opens with."""
    d = departures(store, rid, lang, chain)
    plain = lambda s: unit_off(s.replace("**", ""))                                                   # noqa: E731
    lines = [plain(text_of(q, lang)) for q in d["items"][:3]]
    first = d["items"][0] if d["items"] else None
    short = unchecked(short_of(first, lang) if first else "", d["navSaid"], lang)
    from app.run_gaps import run_gaps
    every = run_gaps(store, rid, lang)
    tied = every if first and leads_with(every, first) else {"head": None}
    none = W.get(lang, W["en"])["none"]
    if not d["items"]:                                   # a level that changed and stayed: said, never "nothing" over it
        none = run_line.changed(store, rid, lang) or none
    if tied["head"]:                                     # WA-10: the first of them keeps following another, or another it, three times or more
        lines, short = ["%s %s" % (tied["head"], tied["lead"] or ""), *lines[:2]], tied["head"].rstrip(".")
        lines = [x.strip() for x in lines]
    stages: Dict[str, Dict[str, Any]] = {}
    for s_ in dict.fromkeys(x["stage"] for it in d["items"] for x in [it, *it["with"]]):           # each step's own line reads the same list
        own = stage_head(d, s_, lang)
        if own:
            stages[s_] = {"head": own[0], "short": own[1], "rest": own[2], "beside": beside(d, s_, lang)}
    from app.departure_marks import first as mark
    from app.stage_cards import cards
    try:
        tables = cards(store, rid, chain, d, lang) if chain else {}
    except FileClosed:
        raise
    except Exception:                                    # the answers stand without their tables
        log.warning("the stages' tables", exc_info=True)
        tables = {}
    return {"mark": mark(store, rid, d["items"]), "cards": tables, "end": plain(d["end"]), "lines": lines, "more": max(0, len(d["items"]) - 3), "short": short or ("" if d["end"] else none.rstrip(".")), "against": d["against"], "none": "" if lines or d["end"] else none,
            "list": listed(store, rid, d, lang, every), "note": d["note"], "meanwhile": d["meanwhile"], "absent": d["absent"], "stage": first["stage"] if first else "", "stages": stages}
