"""N16: the guidance-navigation-control chain in the app and the report - one recording's chain (svcore/chain.py) run on
the Store, its reasons in words (en / he: the app shows the server's words, so the two cannot differ), and the report's
part `[[chain STAGE]]` (sixdof, model, sensors, navigation, guidance, control, actuators, mixer, table; none: every
stage and the final table)."""
import math
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import chain as ch
from svcore import reportparts as rp
from app.reportparts_base import Part, PartError, _name, secs, sig_line, table

STATUS = {"en": {"ok": "✔ sound", "limit": "◐ limitation", "doubt": "? doubtful", "error": "✖ error", "inactive": "– not active", "none": "– not checked"},
          "he": {"ok": "✔ תקין", "limit": "◐ מגבלה", "doubt": "? מפוקפק", "error": "✖ שגיאה", "inactive": "– לא פעיל", "none": "– לא נבדק"}}
STAGE = {"en": {"sixdof": "6-DOF on its own", "model": "Model data", "sensors": "Sensors", "navigation": "Navigation", "guidance": "Guidance",
                "control": "Control", "actuators": "Actuators (servos)", "mixer": "Mixer"},
         "he": {"sixdof": "ה-6DOF לבדו", "model": "נתוני המודל", "sensors": "חיישנים", "navigation": "ניווט", "guidance": "הנחיה",
                "control": "בקרה", "actuators": "מפעילים (סרווים)", "mixer": "מיקסר"}}
KIND = {"en": {"accel": "acceleration", "altitude": "altitude", "climb": "climb", "speed": "speed", "course": "course", "path": "path",
               "attitude": "attitude", "rate": "rate", "throttle": "throttle", "actuator": "servo", "other": "loop", "target": "target",
               "speedweight": "speed weight"},
        "he": {"accel": "תאוצה", "altitude": "גובה", "climb": "טיפוס", "speed": "מהירות", "course": "כיוון", "path": "מסלול",
               "attitude": "זווית", "rate": "קצב", "throttle": "מצערת", "actuator": "סרוו", "other": "חוג", "target": "מטרה",
               "speedweight": "משקל מהירות"}}
ELEMENT_HE = {"static margin": "שולי יציבות סטטית", "thrust vs throttle": "דחף מול מצערת", "thrust vs speed": "דחף מול מהירות",
              "thrust ≥ 0": "דחף ≥ 0", "inertia (Ixx + Iyy ≥ Izz …)": "אינרציה (Ixx + Iyy ≥ Izz …)", "cg.x ahead of the neutral point": "cg.x לפני הנקודה הנייטרלית",
              "waypoints": "נקודות ציון", "end of the recording": "סוף ההקלטה", "target": "מטרה", "type": "סוג", "model": "מודל"}
HOLDS = {"en": {"height": "pitch holds the height, throttle the speed", "speed": "pitch holds the speed", "both": "both shared"},
         "he": {"height": "העלרוד מחזיק גובה, המצערת מהירות", "speed": "העלרוד מחזיק מהירות", "both": "משותף"}}
EVENT = {"en": {"nan": "missing values", "gap": "time gaps", "jump": "jumps", "roll": "roll", "pitch": "pitch", "alpha": "alpha", "beta": "beta",
                "nz": "load factor", "rate": "body rate", "speed": "speed", "below": "below the start", "mass": "mass growing",
                "energy": "energy gained at idle", "posvel": "position vs velocity",
                "thrust": "negative thrust", "inertia": "inertia not physical", "cg": "CG out of its limits"},
         "he": {"nan": "ערכים חסרים", "gap": "פערי זמן", "jump": "קפיצות", "roll": "גלגול", "pitch": "עלרוד", "alpha": "זווית התקפה", "beta": "זווית החלקה",
                "nz": "מקדם עומס", "rate": "קצב זוויתי", "speed": "מהירות", "below": "מתחת לנקודת ההתחלה", "mass": "מסה גדלה",
                "energy": "אנרגיה שנצברה בסרק", "posvel": "מיקום מול מהירות",
                "thrust": "דחף שלילי", "inertia": "אינרציה לא פיזיקלית", "cg": "מרכז כובד מחוץ לגבולות"}}

WHY: Dict[str, Dict[str, str]] = {
    "en": {
        "unreadable": "could not be checked: {e}",
        "poor": "off its command {n}× for {time} s in all - first {t0}–{t1} s, largest {peak} at {tPeak} s",
        "closing": "closes on its command steadily ({rate}/s on average; {n}×, first {t0}–{t1} s): a slow response or its own rate limit, not a failure",
        "brief": "behind its command's steps for a moment ({n}×, at most {longest} s): slower than its steps",
        "rate": "held back by its rate limit",
        "overshoot": "overshoots its steps by up to {v} % (at {t} s)",
        "saturated": "at its {edge} ({v}) {share} of the time",
        "ratelimit": "moves at most {rate}/s - held back by it {share} of the time",
        "inactive": "not in control in {modes} (not counted)",
        "follows": "follows its command: RMS {rms}, delay {delay} s",
        "spdweight": "{modes}",
        "wpMissed": "waypoint {k} passed {d} m away at {t} s (more than {lim} m)",
        "xtrack": "the leg to waypoint {k} is {d} m off its line at {t} s (more than {lim} m)",
        "wpOk": "{n} waypoints, each passed within {max} m",
        "orbit": "{n} leg(s) flown as an orbit - not judged against a line",
        "miss": "miss distance {d} m at {t} s (limit {lim} m)",
        "events": "{n} abnormal event(s): {kinds} - first at {t} s",
        "sound": "sound: {n} checks, no abnormal event",
        "noThrust": "energy not checked - record the throttle (act.throttle) or the thrust",
        "mass": "the mass must be > 0",
        "positive": "a moment of inertia must be > 0",
        "triangle": "each moment of inertia at most the sum of the other two",
        "ixz": "|Ixz| small against Ixx and Izz ({r} of the smaller)",
        "cla": "CLα: 2…7 per radian",
        "perdeg": "CLα looks per degree - the model wants per radian",
        "cd0": "CD0 > 0, usually {lo}…{hi}",
        "k": "induced drag k > 0, usually {lo}…{hi}",
        "cma": "Cmα < 0 - static stability in pitch",
        "cmq": "Cmq < 0 - pitch damping",
        "clp": "Clp < 0 - roll damping",
        "cnr": "Cnr < 0 - yaw damping",
        "cnb": "Cnβ > 0 - weathercock (directional) stability",
        "clb": "Clβ < 0 - dihedral effect",
        "cyb": "CYβ < 0 - side force against the sideslip",
        "margin": "2…35 % of the chord; at or below 0 the aircraft is unstable",
        "cg": "between {lo} and {hi}",
        "np": "ahead of the neutral point ({np})",
        "thrust_thr": "the thrust rises with the throttle",
        "thrust_speed": "the thrust falls with speed (a propeller)",
        "thrust_neg": "negative thrust in the table",
        "bias": "bias {v} (more than {lim})",
        "gap": "no samples for {v} s at {t} s",
        "lag": "{v} s late",
        "sensor_ok": "bias {bias}, noise {noise}, {rate} Hz",
        "pos_ok": "{rms} m RMS from the truth, {rate} Hz",
        "posErr": "{v} m RMS from the truth (more than {lim} m), up to {max} m",
        "noTruth": "no truth to compare with - record the 6-DOF (6dof.*)",
        "imu_ok": "{n} channels at {rate} Hz, no gaps - what they measure is checked by the navigation's consistency",
        "navNoLla": "no latitude / longitude - not compared",
        "navErr": "off the truth by more than {lim} m: up to {max} m, from {t0} s",
        "navcheck": "{check} disagrees {n}× from {t0} s (up to {max} {unit})",
        "insFar": "the IMU + GPS track goes up to {max} m from it (at {t} s)",
        "noImu": "no IMU - its consistency with the IMU not checked",
        "navNoTruth": "no truth to compare with",
        "nav_ok": "{rms} m RMS from the truth; consistent with itself and its IMU",
        "mixFit": "R² {r2}: not a fixed mix of the inputs",
        "mix_ok": "a fixed mix of the inputs (R² {r2})",
        "mixType": "a {type} mixer of {axes}",
        "noFeedback": "no feedback recorded - only its saturation checked",
        "notRecorded": "not in the recording",
        "modelEmpty": "no model data recognised",
        "cut": "the recording ends in the air at {t} s, {h} m above its start: flown on ballistically ({drag}) it reaches the ground {fall} s later, {d} m further, at {v} m/s - a prediction: no lift, no thrust",
    },
    "he": {
        "unreadable": "לא ניתן לבדוק: {e}",
        "poor": "סוטה מהפקודה {n} פעמים, {time} ש' בסך הכול - לראשונה {t0}–{t1} ש', הגדולה {peak} ב-{tPeak} ש'",
        "closing": "נסגר על הפקודה בהתמדה ({rate}/ש' בממוצע; {n} פעמים, לראשונה {t0}–{t1} ש'): תגובה איטית או גבול הקצב שלו, לא כשל",
        "brief": "מפגר רגע אחרי מדרגות הפקודה ({n} פעמים, לכל היותר {longest} ש'): איטי מהמדרגות",
        "rate": "מוגבל בגבול הקצב שלו",
        "overshoot": "חורג מעבר למדרגות עד {v} % (ב-{t} ש')",
        "saturated": "ב{edge} שלו ({v}) {share} מהזמן",
        "ratelimit": "נע לכל היותר {rate}/ש' - מעוכב בגללו {share} מהזמן",
        "inactive": "לא בשליטה ב-{modes} (לא נספר)",
        "follows": "עוקב אחרי הפקודה: RMS {rms}, השהיה {delay} ש'",
        "spdweight": "{modes}",
        "wpMissed": "נקודת ציון {k} נחלפה במרחק {d} מ' ב-{t} ש' (יותר מ-{lim} מ')",
        "xtrack": "הרגל לנקודה {k} סוטה {d} מ' מהקו ב-{t} ש' (יותר מ-{lim} מ')",
        "wpOk": "{n} נקודות ציון, כל אחת נחלפה בתוך {max} מ'",
        "orbit": "{n} רגליים טוסו כהקפה - לא נשפטו מול קו",
        "miss": "מרחק החטאה {d} מ' ב-{t} ש' (גבול {lim} מ')",
        "events": "{n} אירועים חריגים: {kinds} - לראשונה ב-{t} ש'",
        "sound": "תקין: {n} בדיקות, אין אירוע חריג",
        "noThrust": "האנרגיה לא נבדקה - הקליטו את המצערת (act.throttle) או את הדחף",
        "mass": "המסה חייבת להיות > 0",
        "positive": "מומנט התמד חייב להיות > 0",
        "triangle": "כל מומנט התמד לכל היותר סכום שני האחרים",
        "ixz": "|Ixz| קטן ביחס ל-Ixx ול-Izz ({r} מהקטן)",
        "cla": "CLα: 2…7 לרדיאן",
        "perdeg": "CLα נראה למעלה - המודל צריך לרדיאן",
        "cd0": "CD0 > 0, בדרך כלל {lo}…{hi}",
        "k": "מקדם גרר מושרה k > 0, בדרך כלל {lo}…{hi}",
        "cma": "Cmα < 0 - יציבות סטטית בעלרוד",
        "cmq": "Cmq < 0 - ריסון עלרוד",
        "clp": "Clp < 0 - ריסון גלגול",
        "cnr": "Cnr < 0 - ריסון סבסוב",
        "cnb": "Cnβ > 0 - יציבות כיוונית (שבשבת)",
        "clb": "Clβ < 0 - אפקט דיהדרלי",
        "cyb": "CYβ < 0 - כוח צד נגד ההחלקה",
        "margin": "2…35 % מהמיתר; ב-0 ומטה המטוס אינו יציב",
        "cg": "בין {lo} ל-{hi}",
        "np": "לפני הנקודה הנייטרלית ({np})",
        "thrust_thr": "הדחף עולה עם המצערת",
        "thrust_speed": "הדחף יורד עם המהירות (מדחף)",
        "thrust_neg": "דחף שלילי בטבלה",
        "bias": "הטיה {v} (יותר מ-{lim})",
        "gap": "אין דגימות {v} ש' ב-{t} ש'",
        "lag": "מאחר {v} ש'",
        "sensor_ok": "הטיה {bias}, רעש {noise}, {rate} Hz",
        "pos_ok": "{rms} מ' RMS מהאמת, {rate} Hz",
        "posErr": "{v} מ' RMS מהאמת (יותר מ-{lim} מ'), עד {max} מ'",
        "noTruth": "אין אמת להשוות אליה - הקליטו את ה-6DOF (6dof.*)",
        "imu_ok": "{n} ערוצים ב-{rate} Hz, ללא פערים - מה שהם מודדים נבדק בעקביות הניווט",
        "navNoLla": "אין קו רוחב / אורך - לא הושווה",
        "navErr": "רחוק מהאמת יותר מ-{lim} מ': עד {max} מ', מ-{t0} ש'",
        "navcheck": "{check} אינו מתיישב {n} פעמים מ-{t0} ש' (עד {max} {unit})",
        "insFar": "מסלול ה-IMU + GPS מתרחק ממנו עד {max} מ' (ב-{t} ש')",
        "noImu": "אין IMU - העקביות מול ה-IMU לא נבדקה",
        "navNoTruth": "אין אמת להשוות אליה",
        "nav_ok": "{rms} מ' RMS מהאמת; עקבי עם עצמו ועם ה-IMU שלו",
        "mixFit": "R² {r2}: אינו ערבוב קבוע של הכניסות",
        "mix_ok": "ערבוב קבוע של הכניסות (R² {r2})",
        "mixType": "מיקסר {type} של {axes}",
        "noFeedback": "לא הוקלט משוב - נבדקה רק הרוויה",
        "notRecorded": "לא בהקלטה",
        "modelEmpty": "לא זוהו נתוני מודל",
        "cut": "ההקלטה נגמרת באוויר ב-{t} ש', {h} מ' מעל נקודת ההתחלה: בהמשך בליסטי ({drag}) היא מגיעה לקרקע {fall} ש' אחר כך, {d} מ' הלאה, ב-{v} מ'/ש' - חיזוי: בלי עילוי, בלי דחף",
    },
}
EDGE = {"en": {"max": "maximum", "min": "minimum"}, "he": {"max": "מקסימום", "min": "מינימום"}}
SHARES = ("share",)


def _v(x: Any) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        f = float(x)
        if not math.isfinite(f):
            return "—"
        a = abs(f)
        return "%.0f" % f if a >= 100 else "%.1f" % f if a >= 10 else "%.2f" % f if a >= 0.1 else "%.2g" % f
    return str(x)


def why_text(code: str, v: Dict[str, Any], lang: str) -> str:
    """one reason in words"""
    W = WHY.get(lang, WHY["en"])
    t = W.get(code)
    if t is None:
        return code
    vals: Dict[str, str] = {}
    for k, x in v.items():
        if k in SHARES or k == "share":
            vals[k] = "%.1f %%" % (100 * float(x)) if x is not None else "—"
        elif k == "edge":
            vals[k] = EDGE.get(lang, EDGE["en"]).get(str(x), str(x))
        elif k == "kinds":
            vals[k] = ", ".join(EVENT.get(lang, EVENT["en"]).get(z, z) for z in x)
        elif k == "modes" and code == "spdweight":
            vals[k] = "; ".join(f"{m['mode'] or '—'} {_v(m['weight'])} ({HOLDS.get(lang, HOLDS['en'])[m['holds']]})" for m in x)
        elif k == "modes" or k == "axes":
            vals[k] = ", ".join(str(z) for z in x)
        elif k == "drag":
            vals[k] = (("drag of the model: {bc} kg/m²" if lang == "en" else "גרר המודל: {bc} ק\"ג/מ'²").format(bc=_v(v.get("bc")))
                       if x == "bc" else ("no drag" if lang == "en" else "בלי גרר"))
        elif k in ("t", "t0", "t1", "tPeak", "time", "longest", "delay", "fall") or (k == "v" and code in ("gap", "lag")):
            vals[k] = secs(x) if isinstance(x, (int, float)) else "—"
        else:
            vals[k] = _v(x)
    try:
        return t.format(**vals)
    except (KeyError, IndexError):
        return t


def whys(ws: Sequence, lang: str) -> str:
    return "; ".join(why_text(c, v, lang) for c, v in ws)


def element_name(name: str, lang: str) -> str:
    return ELEMENT_HE.get(name, name) if lang == "he" else name


# ------------------------------------------------------------------------------------------------ on the Store

def run_chain(store, rid: str, opts: Optional[Dict] = None, lang: str = "en", model_path: Optional[str] = None) -> Dict:
    """One open file's chain: the plan from its names, every stage checked, the reasons in words. The bounds: the
    user's Settings, `opts` over them (the page's own copy), the recording's thresholds file over both (app/thresholds.py)."""
    from app import thresholds
    from app.reportparts import state_signals
    from svcore.objects import detect, resolve_frames
    lr = store.get(rid)
    ids = [f"{rid}/{n}" for n in lr.run.signals]

    def read(sid):
        t, y = store.signal(sid)
        return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)
    objs = resolve_frames(detect([(i, i.split("/", 1)[1]) for i in ids], rid, lr.name)["candidates"], read)
    sts = state_signals(store, [rid])
    states = list(dict.fromkeys([i for i in ids if store.labels(i)] + list(sts)))
    p = ch.plan(ids, objs, states)
    modes = None
    if sts:
        t, y = read(sts[0])
        lab = store.labels(sts[0]) or {}
        ok = np.isfinite(y)
        modes = (t[ok], [lab.get(int(v), str(int(v)) if float(v).is_integer() else str(v)) for v in y[ok]])
    mf = model_path or ch.find_model_file(lr.run.file_path if not lr.run.file_path.startswith("python:") else None)
    model = None
    model_err = None
    if mf:
        try:
            model = ch.model_from_file(mf)
            p["modelFile"] = mf
        except (OSError, ValueError) as e:
            model_err = f"{os.path.basename(mf)}: {e}"
    lim = thresholds.for_run(store, rid, opts)
    r = ch.check(p, read, store.is_state, modes, lim["values"], model, ids)
    r["thresholds"] = thresholds.public(lim)
    r["thresholdsWords"] = thresholds.words(lim, lang)
    p["stages"] = ch.found_stages(p) if not model else sorted(set(ch.found_stages(p)) | {"model"}, key=ch.STAGES.index)
    for stg in r["stages"].values():
        for el in stg["elements"]:
            el["text"] = whys(el["why"], lang)
            el["label"] = element_name(el["element"], lang)
    for row in r["table"]:
        row["text"] = whys(row["why"], lang)
        row["label"] = element_name(row["element"], lang)
        if row.get("record"):
            row["text"] += " - " + ("record: " if lang == "en" else "להקליט: ") + record_words(row["record"], lang)
    return {"runId": rid, "file": lr.name, "stages": r["stages"], "table": r["table"], "options": r["options"],
            "thresholds": r["thresholds"], "thresholdsWords": r["thresholdsWords"],
            "plan": {"stages": p["stages"], "loops": p["loops"], "outputs": p["outputs"], "mixer": p["mixer"], "speedWeight": p["speedWeight"],
                     "sensors": [{k: v for k, v in s.items()} for s in p["sensors"]],
                     "objects": {k: [o["name"] for o in p[k]] for k in ("navigation", "receivers", "waypoints", "targets")},
                     "truth": p["truth"]["name"] if p.get("truth") else None, "modelFile": p.get("modelFile"), "modelError": model_err},
            "mode": sts[0] if sts else None, "statusWords": STATUS.get(lang, STATUS["en"]), "stageWords": STAGE.get(lang, STAGE["en"]),
            "kindWords": KIND.get(lang, KIND["en"])}


# ------------------------------------------------------------------------------------------------ the report part

_RECORD_HE = (("a parameters file beside the recording:", "קובץ פרמטרים ליד ההקלטה:"), ("and the truth:", "והאמת:"),
              ("and the outputs", "והיציאות"))


def record_words(text: str, lang: str) -> str:
    """What to record for a missing stage (`chain.RECORD`: the guide's names) with its few words in the report's language."""
    if lang == "he":
        for en, he in _RECORD_HE:
            text = text.replace(en, he)
    return text


PART_STAGES = ch.STAGES + ("table",)
H: Dict[str, Dict[str, Any]] = {"en": {"title": "The chain end to end - {f}", "intro": "**{f}**: {n} of 8 stages recorded ({list}); each checked on its own, on every sample. "
                                                             "A loop not in control in a mode is not counted there.",
            "table": "Every stage, every element", "head": ["Stage", "Element", "Status", "Why"],
            "stage_none": "*Not in the recording - record: {r}*", "none": "No stage of the guidance-navigation-control chain found in the open files (names: Help ▸ Name your signals ▸ What to record at each stage).",
            "verdict_ok": "**Verdict: ✔ every stage recorded is sound.**", "verdict": "**Verdict: {list}** - in {where}.",
            "v_err": ["1 error", "{n} errors"], "v_lim": ["1 limitation", "{n} limitations"], "v_dbt": ["1 doubtful", "{n} doubtful"],
            "plot": "{m} vs its command", "hl": "{s} · {e}: {w}", "event_plot": "{s} - {w}", "model_file": "From {file}.",
            "events_head": ["From (s)", "To (s)", "What", "Signal", "Value"], "sens_head": ["Sensor", "Status", "Bias", "Noise", "Delay (s)", "Rate (Hz)", "Longest gap (s)"],
            "loop_head": ["Loop", "Kind", "Status", "RMS", "Delay (s)", "Overshoot", "Why"], "model_head": ["Datum", "Value", "Status", "Rule"],
            "mix_head": ["Output", "Status", "R²", "Saturated", "Coefficients"]},
     "he": {"title": "השרשרת מקצה לקצה - {f}", "intro": "**{f}**: {n} מתוך 8 שלבים הוקלטו ({list}); כל אחד נבדק לבדו, על כל דגימה. "
                                                          "חוג שאינו בשליטה במוד אינו נספר בו.",
            "table": "כל שלב, כל רכיב", "head": ["שלב", "רכיב", "מצב", "למה"],
            "stage_none": "*לא בהקלטה - להקליט: {r}*", "none": "לא נמצא אף שלב של שרשרת ההנחיה-ניווט-בקרה בקבצים הפתוחים (שמות: עזרה ▸ תנו שמות לאותות ▸ מה להקליט בכל שלב).",
            "verdict_ok": "**שורה תחתונה: ✔ כל שלב שהוקלט תקין.**", "verdict": "**שורה תחתונה: {list}** - ב{where}.",
            "v_err": ["שגיאה אחת", "{n} שגיאות"], "v_lim": ["מגבלה אחת", "{n} מגבלות"], "v_dbt": ["מפוקפק אחד", "{n} מפוקפקים"],
            "plot": "{m} מול הפקודה", "hl": "{s} · {e}: {w}", "event_plot": "{s} - {w}", "model_file": "מתוך {file}.",
            "events_head": ["מ- (ש')", "עד (ש')", "מה", "אות", "ערך"], "sens_head": ["חיישן", "מצב", "הטיה", "רעש", "השהיה (ש')", "קצב (Hz)", "הפער הארוך (ש')"],
            "loop_head": ["חוג", "סוג", "מצב", "RMS", "השהיה (ש')", "חריגה", "למה"], "model_head": ["נתון", "ערך", "מצב", "כלל"],
            "mix_head": ["יציאה", "מצב", "R²", "ברוויה", "מקדמים"]}}


def chain_files(store, rids: Sequence[str]) -> List[str]:
    """the open files with at least two stages of the chain (the library offers the part, the ready report, for them)"""
    from svcore.objects import detect
    out = []
    for rid in rids:
        lr = store.get(rid)
        ids = [f"{rid}/{n}" for n in lr.run.signals]
        objs = detect([(i, i.split("/", 1)[1]) for i in ids], rid, lr.name)["candidates"]
        p = ch.plan(ids, objs, [i for i in ids if store.labels(i)])
        n = len(p["stages"]) + (1 if "model" not in p["stages"] and ch.find_model_file(lr.run.file_path) else 0)
        if n >= 2:
            out.append(rid)
    return out


def chain(p: Part, rids: List[str], arg: str, o: Dict):
    """[[chain]] / [[chain STAGE]]: per file with the chain - the stage's section (or every stage and the final table)"""
    L = p.lang if p.lang in H else "en"
    W = H[L]
    want = arg.strip().lower()
    if want and want not in PART_STAGES:
        raise PartError("[[chain %s]]: no such stage - %s." % (want, ", ".join(PART_STAGES)))
    files = chain_files(p.store, rids)
    if not files:
        p.say("*%s*" % W["none"])
        return
    for rid in files:
        r = run_chain(p.store, rid, None, L)
        f = _name(p.store, rid)
        stages = [want] if want and want != "table" else ([] if want == "table" else list(ch.STAGES))
        if not want:
            found = [s for s in ch.STAGES if s in r["stages"]]
            p.say(W["intro"].format(f=f, n=len(found), list=", ".join(STAGE[L][s] for s in found)))
        for line in r["thresholdsWords"]:                    # which thresholds judged, when they are not the defaults
            p.say("*%s*" % line)
        for s in stages:
            _stage(p, r, s, o, L, many=not want)
        if not want or want == "table":
            _table(p, r, L, f, heading=not want)
        for row in r["table"]:                           # what to look at: the stages this part writes
            if want and want != "table" and row["stage"] != want:
                continue
            if row["status"] in ("error", "limit", "doubt"):
                lvl = "fail" if row["status"] == "error" else "warn"
                p.hl(lvl, 20 if lvl == "fail" else 5, ("%s · " % f if len(files) > 1 else "") + W["hl"].format(s=STAGE[L][row["stage"]], e=row["label"], w=row["text"]))


def _stage(p: Part, r: Dict, s: str, o: Dict, L: str, many: bool):
    W = H[L]
    st = r["stages"].get(s)
    if many:
        p.say("### %s%s" % (STAGE[L][s], "" if not st else " - " + STATUS[L][st["status"]]))
    if not st:
        p.say(W["stage_none"].format(r=record_words(ch.RECORD[s], p.lang)))
        return
    els = st["elements"]
    sw = r["statusWords"]
    if s == "sixdof":
        e = els[0]
        p.say("**%s** - %s: %s" % (e["label"], sw[e["status"]], e["text"]))
        for x in els[1:]:                                # the end of the recording, continued to the ground
            p.say("**%s** - %s: %s" % (x["label"], sw[x["status"]], x["text"]))
        if e.get("events"):
            p.say(table(W["events_head"], [[secs(x["t0"]), secs(x["t1"]), EVENT[L].get(x["what"], x["what"]), x["sig"], _v(x.get("v"))] for x in e["events"][:30]]))
            if not o.get("table"):                       # each signal with an event, around its first one
                by_name = {i.split("/", 1)[1]: i for i in e.get("ids") or []}
                for name in list(dict.fromkeys(x["sig"] for x in e["events"]))[:int(o.get("top", 3))]:
                    sid = by_name.get(name)
                    ev = next(x for x in e["events"] if x["sig"] == name)
                    if sid and ev.get("t0") is not None:
                        lines = [sig_line(sid, name, 0)]
                        if r.get("mode"):
                            lines.append(sig_line(r["mode"], rp.bare(r["mode"].split("/", 1)[1]), 4, state=True))
                        p.plot(W["event_plot"].format(s=name, w=EVENT[L].get(ev["what"], ev["what"])), lines,
                               rng=[ev["t0"] - 15.0, (ev["t1"] or ev["t0"]) + 15.0])
        return
    if s == "model":
        if r["plan"].get("modelFile"):
            p.say(W["model_file"].format(file="`%s`" % os.path.basename(r["plan"]["modelFile"])))
        p.say(table(W["model_head"], [[e["label"], _v(e.get("value")), sw[e["status"]], e["text"]] for e in els]))
        return
    if s == "sensors":
        rows = []
        for e in els:
            n = e.get("numbers") or {}
            rows.append([e["label"], sw[e["status"]], _v(n.get("bias")), _v(n.get("noise")), _v(n.get("lag")), _v(n.get("rate")), _v(n.get("longest"))])
        p.say(table(W["sens_head"], rows))
        p.say("\n".join("- **%s**: %s" % (e["label"], e["text"]) for e in els))
        return
    if s == "mixer":
        head = els[0]
        p.say("**%s**" % head["text"])
        rows = []
        for e in els[1:]:
            n = e.get("numbers") or {}
            co = ", ".join("%s %s" % (a, _v(c)) for a, c in (n.get("coef") or {}).items())
            rows.append([e["label"], sw[e["status"]], _v(n.get("r2")), "%.1f %%" % (100 * (n.get("saturated") or 0)), co])
        p.say(table(W["mix_head"], rows))
        return
    if s == "navigation":
        p.say("\n".join("- **%s** - %s: %s" % (e["label"], sw[e["status"]], e["text"]) for e in els))
        return
    # loops: guidance, control, actuators
    rows = []
    for e in els:
        n = e.get("numbers") or {}
        kind = r["kindWords"].get(e.get("kind") or "", e.get("kind") or "")
        rows.append([e["label"], kind, sw[e["status"]], _v(n.get("rms")), _v(n.get("delay")),
                     ("%.0f %%" % n["overshoot"]) if isinstance(n.get("overshoot"), (int, float)) else "—", e["text"]])
    p.say(table(W["loop_head"], rows))
    if o.get("table"):
        return
    bad = sorted([e for e in els if e["status"] in ("error", "limit") and len(e.get("ids") or []) == 2],
                 key=lambda e: -ch.RANK.get(e["status"], 0))[:int(o.get("top", 3))]
    for e in bad:
        sp_, ms = e["ids"]
        lines = [sig_line(ms, rp.bare(ms.split("/", 1)[1]), 0), sig_line(sp_, rp.bare(sp_.split("/", 1)[1]), 1, style="dash")]
        if r.get("mode"):
            lines.append(sig_line(r["mode"], rp.bare(r["mode"].split("/", 1)[1]), 4, state=True))
        p.plot(W["plot"].format(m=e["label"]), lines, caption="%s: %s" % (r["statusWords"][e["status"]], e["text"]))


def _table(p: Part, r: Dict, L: str, f: str, heading: bool):
    W = H[L]
    if heading:
        p.say("### %s" % W["table"])
    rows = [[STAGE[L][x["stage"]], x["label"] or "—", r["statusWords"][x["status"]], x["text"]] for x in r["table"]]
    p.say(table(W["head"], rows))
    bad = [x for x in r["table"] if x["status"] == "error"]
    lim = [x for x in r["table"] if x["status"] == "limit"]
    dbt = [x for x in r["table"] if x["status"] == "doubt"]
    if not (bad or lim or dbt):
        p.say(W["verdict_ok"])
    else:
        where = ", ".join(dict.fromkeys(STAGE[L][x["stage"]] for x in bad + dbt + lim))
        said = ", ".join((W[k][0] if len(x) == 1 else W[k][1].format(n=len(x))) for k, x in (("v_err", bad), ("v_lim", lim), ("v_dbt", dbt)))
        p.say(W["verdict"].format(list=said, where=where))
