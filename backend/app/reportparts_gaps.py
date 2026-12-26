"""[[gaps]] (WA-13): the departures of a recording - everything off its command, its reference, its aims or its own usual, on
one clock, and what came and went with it; then the largest drawn. Made of app/departures.py alone: the report's first screen,
its scene and the line over the app's map read the same list, so they say the same. It fits any recording."""
from typing import Any, Dict, List, Optional

import numpy as np

from app.reportparts_base import Part, secs, sig_line, table

W: Dict[str, Dict[str, Any]] = {
     "en": {"head": ["From - to (s)", "What was off", "Largest", "Against", "What came and went with it"], "none": "Nothing departs from its command, its reference or its own usual level.",
            "intro": "**{f}** - {n} departures in time order. A match in time is not a proof of a cause.",
            "intro1": "**{f}** - one departure. A match in time is not a proof of a cause.", "more": "{n} smaller ones are not listed.",
            "off": "how far off", "level": "its usual level ends here", "whole": "all along", "until": "{t} – the end", "same": "at the same time: {list}", "unit": "A size with no unit: the recording names none.", "mode": "{s}"},
     "he": {"head": ["מ־ עד (ש')", "מה חרג", "הגדול ביותר", "מול מה", "מה בא והלך איתו"], "none": "שום דבר לא חורג מהפקודה שלו, מהייחוס שלו או מהרמה הרגילה שלו.",
            "intro": "**{f}** - {n} חריגות לפי סדר הזמן. התאמה בזמן אינה הוכחה לסיבה.",
            "intro1": "**{f}** - חריגה אחת. התאמה בזמן אינה הוכחה לסיבה.", "more": "{n} חריגות קטנות יותר לא מופיעות כאן.",
            "off": "גודל החריגה", "level": "כאן נגמרת הרמה הרגילה שלו", "whole": "לאורך הכול", "until": "{t} – הסוף", "same": "באותו זמן: {list}", "unit": "גודל בלי יחידה: ההקלטה לא נותנת לו יחידה.", "mode": "{s}"}}
MOST, DRAWN = 14, 3
PAIR = ("stopped", "slowed", "against", "left")          # said of a command and its response: both are drawn


def pair_lines(rid: str, cmd: str, resp: str) -> List[Dict[str, Any]]:
    """A command and its response as every other plot of the report, and the screen, draws them: the response first and whole, its command dashed."""
    return [sig_line(f"{rid}/{resp}", resp, 0), sig_line(f"{rid}/{cmd}", cmd, 1, style="dash")]


def anchor(rid: str, q: Dict[str, Any]) -> str:
    """The place of a departure's row in the page: its recording and its number in the recording's list."""
    return "dep-%s-%d" % (rid, q["n"])


def modes_on(p: Part, rid: str) -> Optional[str]:
    """The recording's mode signal, to draw its stretches over a plot (reportdoc draws a state beside values as a band)."""
    ov = p.store.overview(rid)
    ph = ov.get("phaseSignal")
    return ph if ph and len(ov.get("phases") or []) > 1 else None


def mode_line(p: Part, rid: str, k: int = 9) -> List[Dict[str, Any]]:
    ph = modes_on(p, rid)
    return [sig_line(f"{rid}/{ph}", ph, k, state=True)] if ph else []


def draw(p: Part, rid: str, q: Dict[str, Any]) -> bool:
    """One departure's picture: how far off it was against its usual level, or the signal itself, around its moment with the
    modes over it; what came with it as a bar under it. False: nothing of it can be drawn (a waypoint: the scene shows it)."""
    from app.run_gaps import W as SAY
    w, say = W.get(p.lang, W["en"]), SAY.get(p.lang, SAY["en"])
    if q["t0"] is None or not q["signals"]:
        return False
    run = p.store.get(rid).run
    lo, hi = float(run.start_time) + float(run.time_offset or 0.0), float(run.end_time) + float(run.time_offset or 0.0)
    wide = max(2.0 * (q["t1"] - q["t0"]), 0.03 * (hi - lo))
    rng = [float(max(lo, q["t0"] - wide)), float(min(hi, q["t1"] + wide))]
    c = q.get("channel")
    if c is not None:
        from svcore import gaps
        g = gaps.clock(lo, hi)
        use = (g >= rng[0]) & (g <= rng[1])
        lines = [sig_line(p.series("%s · %s" % (q["what"], w["off"]), g[use], c["e"][use]), q["what"], 0)]
        if float(np.nanmax(c["e"][use], initial=0.0)) > c["level"]:          # a line nothing crosses is no end of anything
            lines.append(sig_line(p.series(w["level"], np.array(rng), np.full(2, c["level"])), w["level"], 3, style="dot"))
        d = c.get("with")
        if d and d["t1"] > d["t0"]:                       # when the other was out, as a bar under it
            what = say[d["kind"]].format(**d["words"])
            lines.append(sig_line(p.series(what, np.array([d["t0"], d["t1"]]), np.full(2, -0.04 * float(np.max(c["e"][use], initial=0.0)))), what, 1, color="#d55e00", width=6))
        unit = q["size"].split(" ", 1)[1] if " " in q["size"] else ""
        p.plot(q["what"], lines + mode_line(p, rid), rng=rng, caption=q["came"], ylabel=w["off"] + (" [%s]" % unit if unit else ""))
        return True
    if q["kind"] == "late" and q.get("ref"):
        return _late(p, rid, q)
    if q["kind"] in PAIR and len(q["signals"]) == 2 and all(n in run.signals for n in q["signals"]):
        p.plot(q["what"], pair_lines(rid, *q["signals"]) + mode_line(p, rid), rng=rng)
        return True
    lines = [sig_line(f"{rid}/{n}", n, k) for k, n in enumerate(q["signals"][:3]) if n in run.signals]
    for x in q["with"][:2]:
        lines += [sig_line(f"{rid}/{n}", n, len(lines), axis="right") for n in x["signals"][:1] if n in run.signals and n not in q["signals"]][:1] if len(lines) < 2 else []
    if not lines:
        return False
    p.plot(q["what"], lines + mode_line(p, rid), rng=rng)
    return True


def _late(p: Part, rid: str, q: Dict[str, Any]) -> bool:
    """A receiver that is late: its place beside the one it is late against, where that moves fastest - the lag is seen between the two lines."""
    best = None
    for a, b in list(zip(q["signals"], q["ref"]))[:2]:   # (north, east: a height hardly moves)
        t, y = (np.asarray(v, dtype=np.float64) for v in p.store.signal(f"{rid}/{b}"))
        ok = np.isfinite(t) & np.isfinite(y)
        t, y = t[ok], y[ok]
        if len(t) < 20:
            continue
        g = np.linspace(t[0], t[-1], 400)
        k = max(2, int(np.ceil(10.0 * q["lag"] / float(g[1] - g[0]))))
        if k >= len(g):
            k = len(g) - 1
        v = np.interp(g, t, y)
        d = np.abs(v[k:] - v[:-k])
        i = int(np.argmax(d))
        if best is None or d[i] > best[0]:
            best = (float(d[i]), a, b, [float(g[i]), float(g[i + k])])
    if best is None:
        return False
    _d, a, b, rng = best
    p.plot(q["what"], [sig_line(f"{rid}/{a}", a, 0), sig_line(f"{rid}/{b}", b, 1, style="dash")], rng=rng)
    return True


def gaps_part(p: Part, rids: List[str], arg: str, o: Dict) -> None:
    from app.reportparts_verdicts import doc_departures
    w = W.get(p.lang, W["en"])
    said = 0
    for rid in rids:
        got = [q for q in doc_departures(p, rid)["items"] if not arg.strip() or arg.strip().lower() in (q["id"] + " " + q["what"]).lower()]
        if not got:
            continue
        said += 1
        name = p.store.get(rid).name
        top = got[:o.get("top", MOST)]
        p.say(w["intro1"].format(f=name) if len(got) == 1 else w["intro"].format(f=name, n=len(got)))
        whole = float(p.store.get(rid).run.end_time - p.store.get(rid).run.start_time)
        rows = []
        for q in sorted(top, key=lambda q: (q["t0"] is None, q["t0"] if q["t0"] is not None else 0.0)):
            when = "—" if q["t0"] is None else w["whole"] if q["t1"] - q["t0"] >= 0.999 * whole else secs(q["t0"]) if q["t1"] - q["t0"] < 0.05 else w["until"].format(t=secs(q["t0"])) if q["open"] else "%s – %s" % (secs(q["t0"]), secs(q["t1"]))
            came = [q["came"]] if q["came"] else []
            if q["with"]:
                came.append(w["same"].format(list=", ".join(x["what"] + (" (%s)" % x["size"] if x["size"] else "") for x in q["with"][:6]) + (" …" if len(q["with"]) > 6 else "")))
            rows.append(["{#%s}%s" % (anchor(rid, q), when), q["what"], q["size"] or "—", q["usual"] or "—", "; ".join(came) or "—"])
        keep = [k for k in range(len(w["head"])) if k < 3 or any(r_[k] != "—" for r_ in rows)]      # a column of dashes says nothing
        p.say(table([w["head"][k] for k in keep], [[r_[k] for k in keep] for r_ in rows]))
        if any(q["size"] and q["kind"] in ("loop", "stand") and " " not in q["size"].split(", ")[0] for q in top):
            p.say("*%s*" % w["unit"])
        if len(got) > len(top):
            p.say(w["more"].format(n=len(got) - len(top)))
        if not o.get("table"):
            first = 1 if "bottomline" in p.doc_parts and "trajectory" not in p.doc_parts else 0       # the opening drew the first
            drawn = 0
            for q in [*got[first:], *[x for q_ in got for x in q_["with"] if x["kind"] in PAIR]]:      # (what went off beside one is a finding as well)
                if drawn >= DRAWN - first:
                    break
                drawn += draw(p, rid, q)
        for q in got[:3]:
            p.hl("warn", 2.5, "%s, %s" % (q["what"], secs(q["t0"])) if q["t0"] is not None else q["what"], key="gap:" + q["id"], weak=True)
    if not said and not o.get("quiet"):
        p.say("*%s*" % w["none"])
