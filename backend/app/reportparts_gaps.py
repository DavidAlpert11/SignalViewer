"""[[gaps]] (WA-13): the debrief - every gap of a recording on one clock and what came and went with it, then the largest
drawn. Made of app/run_gaps.py alone, so it says what the line over the recording says; it fits any recording."""
import re
from typing import Any, Dict, List

import numpy as np

from app.reportparts_base import Part, secs, sig_line, table

W: Dict[str, Dict[str, Any]] = {
     "en": {"head": ["From - to (s)", "What was off", "Largest", "What came and went with it"], "none": "No gap found: no command left behind, no navigation away from its reference, no signal out of its usual level.",
            "nothing": "nothing that can be told", "times": "{n} times; the largest", "intro": "**{f}** - {n} gaps in time order. A match in time is not a proof of a cause.",
            "intro1": "**{f}** - one gap. A match in time is not a proof of a cause.", "more": "{n} smaller ones are not listed.",
            "off": "how far off", "level": "its usual level ends here", "alone": "{t}: {what}, {s} s", "also": "Also in the recording: {list}.", "m": "m"},
     "he": {"head": ["מ־ עד (ש')", "מה חרג", "הגדול ביותר", "מה בא והלך איתו"], "none": "לא נמצא פער: אין פקודה שלא בוצעה, אין ניווט שסטה מהייחוס, ואין סיגנל שיצא מהרמה הרגילה שלו.",
            "nothing": "אין מה לומר בביטחון", "times": "{n} פעמים; הגדול ביותר", "intro": "**{f}** - {n} פערים לפי סדר הזמן. התאמה בזמן אינה הוכחה לסיבה.",
            "intro1": "**{f}** - פער אחד. התאמה בזמן אינה הוכחה לסיבה.", "more": "{n} פערים קטנים יותר לא מופיעים כאן.",
            "off": "גודל הפער", "level": "כאן נגמרת הרמה הרגילה שלו", "alone": "{t}: {what}, {s} ש'", "also": "עוד בהקלטה: {list}.", "m": "מ'"}}
MOST, DRAWN = 12, 3


def gaps_part(p: Part, rids: List[str], arg: str, o: Dict) -> None:
    from app.run_gaps import W as SAY, channels, largest
    w, say = W.get(p.lang, W["en"]), SAY.get(p.lang, SAY["en"])
    said = 0
    for rid in rids:
        found = [q for q in largest(p.store, rid, p.lang, whole=True) if not arg.strip() or arg.strip().lower() in q["id"].lower()]
        if not found:
            continue
        said += 1
        name = p.store.get(rid).name
        top = found[:o.get("top", MOST)]
        p.say(w["intro1"].format(f=name) if len(found) == 1 else w["intro"].format(f=name, n=len(found)))
        rows = []
        for q in sorted(top, key=lambda q: q["t0"]):
            why = (q["why"] or {}).get("text") or (q["during"] or {}).get("text") or w["nothing"]
            sig = q["channel"]["signals"][-1]
            named = re.search(r"\[([^\[\]\d][^\[\]]*)\]\s*$", sig)          # "roll [deg]"
            unit = w["m"] if q["kind"] == "nav" else getattr(p.store.get(rid).run.signals.get(sig), "unit", "") or (named.group(1) if named else "")
            size = ("%.3g %s" % (q["peak"], unit)).strip()
            many = len(q["channel"]["episodes"])
            rows.append(["%s – %s" % (secs(q["t0"]), secs(q["t1"])), q["text"] + (" (%s)" % w["times"].format(n=many) if many > 1 else ""), size, why])
        p.say(table(w["head"], rows))
        if len(found) > len(top):
            p.say(w["more"].format(n=len(found) - len(top)))
        # what was silent or stuck and tied to no gap: a reader of a debrief asks about it
        tied = {(q["during"] or {}).get("id") for q in found}
        g, ch = channels(p.store, rid)
        rest = ["%s (%s)" % (say[c["kind"]].format(**c["words"]), ", ".join("%s–%s" % (secs(e["t0"]), secs(e["t1"])) for e in c["episodes"][:3]))
                for c in ch if c["kind"] in ("missing", "gap", "stuck", "dip", "saturated") and c["id"] not in tied and c["episodes"]]
        if rest:
            p.say(w["also"].format(list="; ".join(rest[:6]) + (" …" if len(rest) > 6 else "")))
        if o.get("table"):
            continue
        one: Dict[str, Dict] = {}                         # one picture per thing that came with it, of the largest gap it came with
        for q in found:
            if q["why"] or q["during"]:
                one.setdefault((q["during"] or {}).get("id") or q["id"], q)
        for q in list(one.values())[:DRAWN]:
            c, d = q["channel"], q["during"]
            t0, t1 = min(q["t0"], d["t0"] if d else q["t0"]), max(q["t1"], d["t1"] if d else q["t1"])
            wide = max(t1 - t0, 0.02 * float(g[-1] - g[0]))
            rng = [float(max(g[0], t0 - wide)), float(min(g[-1], t1 + wide))]
            use = (g >= rng[0]) & (g <= rng[1])
            lines = [sig_line(p.series("%s · %s" % (q["text"], w["off"]), g[use], c["e"][use]), q["text"], 0),
                     sig_line(p.series(w["level"], np.array(rng), np.full(2, c["level"])), w["level"], 3, style="dot")]
            if d and d["t1"] > d["t0"]:                     # when the other was out, as a bar under the gap
                what = say[d["kind"]].format(**next(x["words"] for x in ch if x["id"] == d["id"]))
                lines.append(sig_line(p.series(what, np.array([d["t0"], d["t1"]]), np.full(2, -0.04 * q["peak"])), what, 1, color="#d55e00", width=6))
            p.plot(q["text"], lines, rng=rng, caption=(q["why"] or {}).get("text") or d["text"], ylabel=w["off"])
            if d and d["kind"] in ("dip", "saturated", "stuck") and d["signal"]:      # what came with it, over the same stretch
                p.plot(d["signal"], [sig_line(f"{rid}/{d['signal']}", d["signal"], 1)], rng=rng)
        q = found[0]
        p.hl("warn", 2.5, "%s, %s–%s" % (q["text"], secs(q["t0"]), secs(q["t1"])), key="gap:" + q["id"], weak=True)
    if not said and not o.get("quiet"):
        p.say("*%s*" % w["none"])
