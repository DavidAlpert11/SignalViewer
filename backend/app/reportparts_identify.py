"""[[chain identify]] (IN6): the vehicle's physical model fitted from the recording itself (svcore/identify.py) - one
recording: the values it flies with; the model's simulation first and a flight after it: the factor to put on each
parameter of the model, and the corrections as data."""
from __future__ import annotations

import json
from typing import Any, Dict, List

from app.reportparts_base import Part, table
from svcore import identify as idn

W: Dict[str, Dict[str, Any]] = {
    "en": {
        "none": "*Nothing to fit in {f}: record the body's attitude and velocity (a truth or a navigation solution) with the mixer's inputs "
                "(`mix.thrust`, `mix.roll` ...), or loops with their commands (`ctrl.roll_cmd`, `ctrl.roll`).*",
        "one": "**{f}** - the physical relations this recording holds both sides of, each a straight line fitted on every sample ({src}). "
               "± is the 95 % interval; R² is how much of the motion the relation explains, on all the recording and on the stretches the fit did not see.",
        "src_imu": "the body's motion from **{s}**, the forces from the accelerometers", "src_vel": "the body's motion from **{s}**, the forces from its velocity's derivative",
        "src_none": "no attitude and velocity recorded: the loops' responses only",
        "head1": ["Parameter", "Value", "±", "Unit", "R²", "R² unseen"],
        "two": "**{a}** is taken as the model's simulation and **{b}** as the flight. The same relations are fitted in both, so the simulation's value is what "
               "the model really flies with, whatever its own parameters are called; the flight's value over it is the factor to put on the model's parameter. "
               "A parameter counts as different when the two values are apart by more than both 95 % intervals and by more than 10 %.",
        "head2": ["Parameter", "Simulation", "Flight", "±", "Unit", "Factor on the model", "R² (sim. / flight)", "What to change in the model"],
        "same": "agrees", "agree_all": "**Every parameter found in both recordings agrees: nothing to correct.**",
        "verdict": "**{n} of {of} parameters found in both recordings differ** - the corrections below.",
        "notfound": "Looked for and not found ({list}): the recording does not move enough along the relation to fit it, or the relation is not a straight line "
                    "for this vehicle. To find it, fly a short excitation (steps in roll, pitch, yaw and climb, a few seconds each) and record faster.",
        "missing": "Not recorded, so not fitted: {list}.",
        "miss": {"thrust": "the mixer's thrust input (`mix.thrust`)", "roll": "`mix.roll`", "pitch": "`mix.pitch`", "yaw": "`mix.yaw`",
                 "state": "the body's attitude and velocity"},
        "corr": "The corrections, as data (multiply the model's parameter behind each relation by `multiply`, simulate the same mission again, and run this part again: the factors should come back as 1):",
        "caution": "*A fit says what the flight did, not why: a factor on the thrust can be the mass, the propellers or the battery. One flight corrects the "
                   "model for that day's vehicle and weather; keep a correction only when a second flight gives the same factor.*",
        "name": {"thrust.gain": "Thrust per unit of command", "thrust.hover": "Command that holds the weight (hover)", "drag.x": "Drag, forward (deceleration per m/s)",
                 "drag.y": "Drag, sideways (deceleration per m/s)", "gain": "{ax} authority (acceleration per unit of the mixer's input)",
                 "damping": "{ax} damping", "lag": "Time constant - {n}", "lags": "Time constant - {k} actuators ({n})",
                 "roll": "Roll", "pitch": "Pitch", "yaw": "Yaw", "noise": "Noise (1 sigma) - {n}"},
        "hint": {"thrust.gain-": "less thrust per unit of command than modelled: a heavier vehicle (payload, battery), weaker propellers or motors, a sagging battery - the mass or the thrust constant",
                 "thrust.gain+": "more thrust per unit of command than modelled: the mass is too large or the thrust constant too small in the model",
                 "thrust.hover+": "hovers at a higher command than the model: the mass is too small or the thrust constant too large in the model (less margin to the stop than planned)",
                 "thrust.hover-": "hovers at a lower command than the model: the mass is too large or the thrust constant too small in the model",
                 "drag+": "more drag than modelled: the drag coefficient (the camera, the gimbal, the landing gear are often not in it) - or a steady wind, which also shows as a bias",
                 "drag-": "less drag than modelled: lower the drag coefficient",
                 "gain-": "turns less per unit of command than modelled: a larger moment of inertia (the payload away from the centre), shorter arms or weaker motors",
                 "gain+": "turns more per unit of command than modelled: a smaller moment of inertia, or stronger motors than in the model",
                 "damping+": "the rates die faster than modelled: raise the model's rotational damping", "damping-": "the rates die slower than modelled: lower the model's rotational damping",
                 "lag+": "answers slower than the model: raise this time constant in the model (a motor, a filter, a delay in the loop)",
                 "lag-": "answers faster than the model: lower this time constant in the model",
                 "noise+": "noisier than its model: set the sensor model's noise to the flight's value (its mounting, vibration or electrical noise are not in the model)",
                 "noise-": "quieter than its model: the sensor model's noise can be set lower - the simulation is pessimistic about it"}},
    "he": {
        "none": "*אין מה להתאים ב-{f}: הקליטו את הזווית והמהירות של הגוף (אמת או פתרון ניווט) עם כניסות המיקסר "
                "(`mix.thrust`, `mix.roll` ...), או חוגים עם הפקודות שלהם (`ctrl.roll_cmd`, `ctrl.roll`).*",
        "one": "**{f}** - הקשרים הפיזיקליים שבהקלטה הזו יש את שני צדיהם, כל אחד קו ישר שהותאם על כל דגימה ({src}). "
               "± הוא רווח 95 %; R² הוא כמה מהתנועה הקשר מסביר, על כל ההקלטה ועל הקטעים שההתאמה לא ראתה.",
        "src_imu": "תנועת הגוף מתוך **{s}**, הכוחות ממדי התאוצה", "src_vel": "תנועת הגוף מתוך **{s}**, הכוחות מנגזרת המהירות",
        "src_none": "לא הוקלטו זווית ומהירות: רק תגובות החוגים",
        "head1": ["פרמטר", "ערך", "±", "יחידה", "R²", "R² על מה שלא נראה"],
        "two": "**{a}** נלקחת כסימולציה של המודל ו-**{b}** כטיסה. אותם קשרים מותאמים בשתיהן, ולכן הערך של הסימולציה הוא מה שהמודל באמת טס איתו, "
               "לא משנה איך הפרמטרים שלו נקראים; היחס בין ערך הטיסה לערך הזה הוא המקדם שיש לשים על הפרמטר של המודל. "
               "פרמטר נחשב שונה כששני הערכים רחוקים זה מזה יותר משני רווחי ה-95 % וביותר מ-10 %.",
        "head2": ["פרמטר", "סימולציה", "טיסה", "±", "יחידה", "מקדם על המודל", "R² (סימ' / טיסה)", "מה לשנות במודל"],
        "same": "תואם", "agree_all": "**כל פרמטר שנמצא בשתי ההקלטות תואם: אין מה לתקן.**",
        "verdict": "**{n} מתוך {of} פרמטרים שנמצאו בשתי ההקלטות שונים** - התיקונים למטה.",
        "notfound": "חיפשנו ולא נמצא ({list}): ההקלטה לא זזה מספיק לאורך הקשר כדי להתאים אותו, או שהקשר אינו קו ישר בכלי הזה. "
                    "כדי למצוא אותו טוסו עירור קצר (מדרגות בגלגול, עלרוד, סבסוב וטיפוס, כמה שניות כל אחת) והקליטו בקצב גבוה יותר.",
        "missing": "לא הוקלט ולכן לא הותאם: {list}.",
        "miss": {"thrust": "כניסת הדחף של המיקסר (`mix.thrust`)", "roll": "`mix.roll`", "pitch": "`mix.pitch`", "yaw": "`mix.yaw`",
                 "state": "הזווית והמהירות של הגוף"},
        "corr": "התיקונים, כנתונים (הכפילו את הפרמטר של המודל שמאחורי כל קשר ב-`multiply`, הריצו שוב את אותה משימה בסימולציה, והריצו שוב את החלק הזה: המקדמים צריכים לחזור ל-1):",
        "caution": "*התאמה אומרת מה הטיסה עשתה, לא למה: מקדם על הדחף יכול להיות המסה, המדחפים או הסוללה. טיסה אחת מתקנת את המודל לכלי ולמזג האוויר "
                   "של אותו יום; שמרו תיקון רק כשטיסה שנייה נותנת אותו מקדם.*",
        "name": {"thrust.gain": "דחף ליחידת פקודה", "thrust.hover": "הפקודה שמחזיקה את המשקל (ריחוף)", "drag.x": "גרר, קדימה (האטה לכל מ'/ש')",
                 "drag.y": "גרר, הצידה (האטה לכל מ'/ש')", "gain": "סמכות {ax} (תאוצה ליחידת כניסת מיקסר)",
                 "damping": "ריסון {ax}", "lag": "קבוע זמן - {n}", "lags": "קבוע זמן - {k} מפעילים ({n})",
                 "roll": "גלגול", "pitch": "עלרוד", "yaw": "סבסוב", "noise": "רעש (סיגמא אחת) - {n}"},
        "hint": {"thrust.gain-": "פחות דחף ליחידת פקודה מהמודל: כלי כבד יותר (מטען, סוללה), מדחפים או מנועים חלשים יותר, סוללה שצונחת - המסה או קבוע הדחף",
                 "thrust.gain+": "יותר דחף ליחידת פקודה מהמודל: המסה במודל גדולה מדי או קבוע הדחף קטן מדי",
                 "thrust.hover+": "מרחף בפקודה גבוהה מהמודל: המסה במודל קטנה מדי או קבוע הדחף גדול מדי (פחות מרווח עד הרוויה מהמתוכנן)",
                 "thrust.hover-": "מרחף בפקודה נמוכה מהמודל: המסה במודל גדולה מדי או קבוע הדחף קטן מדי",
                 "drag+": "יותר גרר מהמודל: מקדם הגרר (המצלמה, הגימבל וכן הנחיתה לרוב לא נכללים בו) - או רוח קבועה, שנראית גם כהטיה",
                 "drag-": "פחות גרר מהמודל: להקטין את מקדם הגרר",
                 "gain-": "מסתובב פחות ליחידת פקודה מהמודל: מומנט התמד גדול יותר (מטען רחוק מהמרכז), זרועות קצרות יותר או מנועים חלשים יותר",
                 "gain+": "מסתובב יותר ליחידת פקודה מהמודל: מומנט התמד קטן יותר או מנועים חזקים יותר מבמודל",
                 "damping+": "הקצבים דועכים מהר מהמודל: להגדיל את הריסון הסיבובי במודל", "damping-": "הקצבים דועכים לאט מהמודל: להקטין את הריסון הסיבובי במודל",
                 "lag+": "מגיב לאט מהמודל: להגדיל את קבוע הזמן הזה במודל (מנוע, מסנן, השהיה בחוג)",
                 "lag-": "מגיב מהר מהמודל: להקטין את קבוע הזמן הזה במודל",
                 "noise+": "רועש יותר מהמודל שלו: לקבוע את הרעש במודל החיישן לערך של הטיסה (ההרכבה, הרעידות או הרעש החשמלי אינם במודל)",
                 "noise-": "שקט יותר מהמודל שלו: אפשר להקטין את הרעש במודל החיישן - הסימולציה פסימית לגביו"}},
}


def _g(x: float) -> str:
    return "%.3g" % x


def _unit(r: Dict) -> str:
    return "\u200e" + r["unit"] + "\u200e"            # left to right also inside a Hebrew table ("1/s", not "s/1")


def _name(r: Dict, L: str) -> str:
    N = W[L]["name"]
    k = r["key"]
    if k in N:
        return N[k]
    if k.startswith("noise."):
        return N["noise"].format(n=r.get("name") or k[6:])
    if k.startswith("moment."):
        _m, ax, what = k.split(".")
        return N[what].format(ax=N[ax])
    names = r.get("names") or [k[4:]]
    return N["lag"].format(n=names[0]) if len(names) == 1 else N["lags"].format(k=len(names), n=", ".join(names[:2]) + (" …" if len(names) > 2 else ""))


def _hint(key: str, up: bool, L: str) -> str:
    kind = key if key.startswith("thrust.") else "drag" if key.startswith("drag.") else "lag" if key.startswith("lag.") \
        else "noise" if key.startswith("noise.") else key.rsplit(".", 1)[-1]
    return W[L]["hint"].get(kind + ("+" if up else "-"), "")


def _fit(p: Part, rid: str, L: str) -> Dict[str, Any]:
    from app.reportparts_chain import run_chain
    r = run_chain(p.store, rid, None, L, series=True)
    out = idn.fit(r["_plan"], r["_read"])
    out["file"] = r["file"]
    return out


def _source(f: Dict, L: str) -> str:
    return W[L]["src_none"] if not f["state"] else W[L]["src_imu" if f["imu"] else "src_vel"].format(s=f["state"])


def _tail(p: Part, fits: List[Dict], lost: List[str], L: str):
    if lost:
        p.say(W[L]["notfound"].format(list=", ".join(dict.fromkeys(lost))))
    miss = list(dict.fromkeys(m for f in fits for m in f["missing"]))
    if miss:
        p.say(W[L]["missing"].format(list=", ".join(W[L]["miss"][m] for m in miss)))


def identify(p: Part, files: List[str], L: str):
    V = W[L]
    a = _fit(p, files[0], L)
    if len(files) < 2:
        if not a["rows"]:
            p.say(V["none"].format(f=a["file"]))
            return
        p.say(V["one"].format(f=a["file"], src=_source(a, L)))
        good = [r for r in a["rows"] if r["found"]]
        if good:
            p.say(table(V["head1"], [[_name(r, L), _g(r["value"]), "%.2g" % r["ci"], _unit(r), "%.2f" % r["r2"], "%.2f" % r["r2test"]] for r in good]))
        _tail(p, [a], [_name(r, L) for r in a["rows"] if not r["found"]], L)
        return
    for rid in files[1:3]:
        b = _fit(p, rid, L)
        rows = idn.compare(a["rows"], b["rows"])
        if not rows:
            p.say(V["none"].format(f=b["file"] if not b["rows"] else a["file"]))
            continue
        p.say(V["two"].format(a=a["file"], b=b["file"]))
        both = sorted([r for r in rows if r["both"]], key=lambda r: -abs((r["factor"] or 1.0) - 1.0) if r["differs"] else 1.0)
        diff = [r for r in both if r["differs"]]
        p.say(V["verdict"].format(n=len(diff), of=len(both)) if diff else V["agree_all"])
        if both:
            p.say(table(V["head2"], [[_name(r["real"], L), _g(r["model"]["value"]), _g(r["real"]["value"]), "%.2g" % r["real"]["ci"], _unit(r["real"]),
                                      "×%.2f ± %s" % (r["factor"], "%.2g" % max(r["factorCi"], 0.001)) if r["differs"] else V["same"],
                                      "%.2f / %.2f" % (r["model"]["r2"], r["real"]["r2"]),
                                      _hint(r["key"], r["factor"] > 1.0, L) if r["differs"] else ""] for r in both]))
        for r in diff[:6]:
            p.hl("warn", 6 + 4 * min(1.0, abs(r["factor"] - 1.0)), "%s: %s → %s (×%.2f). %s" % (
                _name(r["real"], L), _g(r["model"]["value"]), _g(r["real"]["value"]), r["factor"], _hint(r["key"], r["factor"] > 1.0, L)))
        if diff:
            p.say(V["corr"])
            fix = idn.corrections(rows)                    # one parameter a line: read by eye, parsed as JSON
            p.say("```json\n{%s}\n```" % ",\n ".join("%s: %s" % (json.dumps(k), json.dumps(v)) for k, v in fix.items()))
            p.say(V["caution"])
        _tail(p, [a, b], [_name(r["real"], L) for r in rows if not r["both"]], L)
