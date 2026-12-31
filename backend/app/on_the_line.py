"""The answer drawn on the signal (docs/dev/briefs/LEAP.md C): what a requirement marks on its line, met or not, and the words beside
it. Decided here once - the page (frontend/src/answerPlaces.ts) and the report (app/answer_plot.py) draw the same marks and say the same
words. Every place and number is the check's own (`seen`: svcore/requirements.py, svcore/limits.py): nothing is measured again, and no
limit is added.

A picture (`answers`) is one signal with at most two marks: requirements of one signal that were not met over the same stretch stand
together, the others are pictures of their own; what was met is one picture each, after them. A mark is made of parts in the check's values:
    level    {y, spans, text}                    the limit, where it holds
    over     {y, side, spans}                    the part of the line beyond it (side 1: above, -1: below)
    peak     {t, y, from, text}                  how far, measured from the limit, the target or the command
    band     {lo, hi, a, b, text}                where it had to stay
    span     {a, b, tick, text, tickText}        the time it took, the time it had marked on it
    corridor {abs, pct, tol, lo, hi, a, b, text} how far from the command it may be (the larger of the two; tol, from lo to hi: at the farthest)
    apart    {spans}                             the part of the line outside the corridor"""
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.time_axis import is_clock, say_moment
from svcore.units import unit_of

MOST = 2                                   # marks on one picture

W: Dict[str, Dict[str, str]] = {
    "en": {"it": "It ", "of": "{name} ", "and": ", and ",
           "h_over": "overshoots by {v}", "h_late": "settles {v} too late", "h_never": "does not settle by the end ({t})",
           "h_hi": "goes up to {v}, above the limit of {l}", "h_lo": "goes down to {v}, below the limit of {l}", "h_hi_inf": "goes above the limit of {l}",
           "h_lo_inf": "goes below the limit of {l}", "h_for": ", for {s}", "h_times": ", {n} times, {s} in all", "h_times0": ", {n} times",
           "h_track": "strays from {ref} by up to {v}, more than the {l} allowed",
           "k_over": "overshoots by {v}", "k_over0": "does not overshoot", "k_settle": "settles after {v}", "k_hi": "goes up to {v}", "k_lo": "goes down to {v}",
           "k_track": "stays within {v} of {ref}", "k_met": ": met, with {m} to spare", "k_met0": ": met", "k_edge": ": met, exactly at the limit",
           "m_over": "Overshoots by {v}", "m_limit": "limit {l}", "m_settles": "Settles after {v}", "m_never": "Not settled by the end",
           "m_band": "settled: within {v}", "m_hi": "Up to {v}", "m_lo": "Down to {v}", "m_track": "{v} away", "m_corridor": "allowed: {v} from {ref}",
           "more1": "1 more is not met", "bad1": "1 of the {n} requirements is not met", "bad": "{k} of the {n} requirements are not met", "more": "{k} more are not met", "ne": "{k} could not be checked",
           "met_all": "The other {k} are met", "met_1": "The other one is met", "met_too": "The other {k} are met too", "met_1too": "The other one is met too", "met": "{k} are met", "met1": "1 is met",
           "rest": "and {k} more", "atmost": "{said} (at most {l})", "atleast": "{said} (at least {l})", "times": "{said}, {n} times",
           "p_overshoot": "overshoot {v}", "p_settle": "settles in {v}", "p_rise": "rises in {v}", "p_sserror": "steady error {v}", "p_rate": "fastest change {v} per s",
           "p_track": "up to {v} from {ref}", "p_hi": "goes up to {v}", "p_lo": "goes down to {v}", "p_never": "never settles"},
    "he": {"it": "", "of": "{name}: ", "and": ", ו",
           "h_over": "חריגת יתר של {v}", "h_late": "התייצבות באיחור של {v}", "h_never": "אין התייצבות עד הסוף ({t})",
           "h_hi": "עלייה עד {v}, מעל הגבול {l}", "h_lo": "ירידה עד {v}, מתחת לגבול {l}", "h_hi_inf": "עלייה מעל הגבול {l}", "h_lo_inf": "ירידה מתחת לגבול {l}",
           "h_for": ", במשך {s}", "h_times": ", {n} פעמים, {s} בסך הכול", "h_times0": ", {n} פעמים",
           "h_track": "סטייה מ־{ref} עד {v}, יותר מ־{l} המותרים",
           "k_over": "חריגת יתר של {v}", "k_over0": "אין חריגת יתר", "k_settle": "התייצבות אחרי {v}", "k_hi": "עלייה עד {v}", "k_lo": "ירידה עד {v}",
           "k_track": "עד {v} מ־{ref}", "k_met": ": מתקיים, במרווח של {m}", "k_met0": ": מתקיים", "k_edge": ": מתקיים, בדיוק על הגבול",
           "m_over": "חריגת יתר של {v}", "m_limit": "גבול {l}", "m_settles": "מתייצב אחרי {v}", "m_never": "לא התייצב עד הסוף",
           "m_band": "התייצב: בתוך {v}", "m_hi": "עד {v}", "m_lo": "עד {v}", "m_track": "במרחק {v}", "m_corridor": "מותר: עד {v} מ־{ref}",
           "more1": "עוד דרישה אחת לא מתקיימת", "bad1": "דרישה אחת מתוך {n} לא מתקיימת", "bad": "{k} מתוך {n} דרישות לא מתקיימות", "more": "עוד {k} לא מתקיימות", "ne": "{k} לא נבדקו",
           "met_all": "{k} האחרות מתקיימות", "met_1": "האחרת מתקיימת", "met_too": "גם {k} האחרות מתקיימות", "met_1too": "גם האחרת מתקיימת", "met": "{k} מתקיימות", "met1": "אחת מתקיימת",
           "rest": "ועוד {k}", "atmost": "{said} (לכל היותר {l})", "atleast": "{said} (לכל הפחות {l})", "times": "{said}, {n} פעמים",
           "p_overshoot": "חריגת יתר {v}", "p_settle": "התייצבות תוך {v}", "p_rise": "עלייה תוך {v}", "p_sserror": "שגיאה במצב מתמיד {v}", "p_rate": "שינוי מהיר ביותר {v} לשנייה",
           "p_track": "עד {v} מ־{ref}", "p_hi": "עלייה עד {v}", "p_lo": "ירידה עד {v}", "p_never": "לא מתייצב"}}


def _plain(v: float, digits: int) -> str:
    """A number in plain decimals, `digits` figures."""
    s = f"{v:.{digits}g}"
    if "e" in s:
        s = f"{float(s):.{max(0, digits - 1 - int(s.split('e')[1]))}f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s in ("-0", "") else s


def exact(v: float) -> str:
    """A limit as it was written."""
    return _plain(v, 12)


def num(v: float, against: Optional[float] = None) -> str:
    """A number as short as it reads: three figures (a whole number from 100 up), and no more decimals than one beyond its limit's
    (0.005 beside 0.02) - but more where it would read as the limit itself, and one figure where it would read as nothing."""
    lim = None if against is None else exact(against)
    most = 99 if lim is None else len(lim.partition(".")[2]) + 1
    short = f"{v:.0f}" if abs(v) >= 100 else _plain(v, 3)
    if len(short.partition(".")[2]) > most:
        short = _plain(round(v, most), 15)
    if v and float(short) == 0:
        short = _plain(v, 1)
    if lim is None or v == against:
        return "0" if short == "-0" else short
    for digits in range(3, 16):
        if short != lim:
            break
        short = _plain(v, digits)
    return short


def _name(full: str) -> str:
    """A signal as a sentence says it: without its unit."""
    return re.sub(r"\s*\[[^\]]*\]$", "", full) or full


def _iso(s: str) -> str:
    return "\u2068%s\u2069" % s


class _Say:
    """One requirement's words: its numbers with their unit, in the language."""

    def __init__(self, r: Dict[str, Any], c: Dict[str, Any], lang: Optional[str]):
        self.he = lang == "he"
        self.w = W["he" if self.he else "en"]
        kind = r.get("kind") or "range"
        self.unit = {"overshoot": "%", "settle": "s", "rise": "s"}.get(kind) or c.get("unit") or unit_of(str(r.get("signal") or "")) or ""
        self.ref = _iso(_name(r.get("ref") or ""))

    def val(self, text: str, unit: Optional[str] = None) -> str:
        """A number and its unit, one piece: from left to right in Hebrew too, "20.2%" as it is read there; seconds are a word."""
        u = self.unit if unit is None else unit
        if not self.he:
            return f"{text} {u}".strip()
        if u == "s":
            return f"{text} שניות"
        return "\u2066%s%s%s\u2069" % (text, "" if u in ("%", "") else " ", u) if u or text.startswith("-") else text

    def __call__(self, key: str, **kw: Any) -> str:
        return self.w[key].format(ref=self.ref, **kw)


def seen_range(part: Dict[str, Any], wins: Sequence[Tuple[Optional[float], Optional[float]]], parts: Sequence[Dict[str, Any]],
               file: Tuple[float, float]) -> Dict[str, Any]:
    """Where a limit was judged on the signal: the windows it holds in, the farthest sample (met: the closest) and the stretch it is in,
    the parts of each window beyond it. part: the window that decides (svcore/limits.py check_limits), parts: all of them."""
    windows = [[max(file[0], file[0] if a is None else float(a)), min(file[1], file[1] if b is None else float(b))] for a, b in wins]
    bad = not part["pass"]
    return {"file": list(file), "windows": windows, "peak": part.get("peak") if bad else [part["closestT"], part["closest"]] if part.get("closest") is not None else None,
            "stretch": part.get("stretch"), "side": ("hi" if part["worst"] > 0 else "lo") if bad else part.get("near"),
            "sides": sorted({s for p in parts for s in p.get("sides", [])}), "outer": [p["outer"] for p in parts if p.get("outer")]}


def _key(r: Dict[str, Any], c: Dict[str, Any], seen: Dict[str, int]) -> str:
    """What a requirement is known by in a saved tab: as the file names it, in no language of the screen."""
    k = " | ".join(str(x) for x in (c.get("_name", c.get("name")) or "", r.get("kind") or "range", r.get("signal") or ""))
    seen[k] = seen.get(k, 0) + 1
    return k if seen[k] == 1 else f"{k} #{seen[k]}"


Drawn = Tuple[str, List[dict], Tuple[float, float]]


def _met(say: _Say, said: str, room: float, limit: float) -> str:
    """The headline of what was met, and by how much room."""
    return said + (say("k_edge") if room <= 0 else say("k_met", m=say.val(num(room, limit) if num(room, limit) != "0" else num(room))))


def _overshoot(r: Dict[str, Any], c: Dict[str, Any], say: _Say) -> Drawn:
    s, ok = r["seen"], r["status"] == "pass"
    v = say.val(num(r["value"], r["limit"]))
    side = 1 if s["limit"] >= s["target"] else -1
    parts: List[dict] = [{"type": "level", "y": s["limit"], "spans": [[s["left"], s["to"]]], "text": say("m_limit", l=say.val(exact(r["limit"])))}]
    if s["beyond"]:
        parts.append({"type": "over", "y": s["limit"], "side": side, "spans": [s["beyond"]]})
    if s["peak"]:
        parts.append({"type": "peak", "t": s["peak"][0], "y": s["peak"][1], "from": s["target"], "text": say("m_over", v=v)})
    # the step itself is seen too, where the window begins at it
    a, b = s["left"], s["beyond"][1] if s["beyond"] else s["peak"][0] if s["peak"] else s["to"]
    head = say("h_over", v=v) if not ok else _met(say, say("k_over", v=v), r["limit"] - r["value"], r["limit"]) if s["peak"] else say("k_over0") + say("k_met0")
    return head, parts, (s["from"] if a - s["from"] <= b - a else a, b)


def _settle(r: Dict[str, Any], c: Dict[str, Any], say: _Say) -> Drawn:
    s = r["seen"]
    end = s["to"] if s["settled"] is None else s["settled"]
    within = say.val(exact(float(c["band_pct"])), "%") if c.get("band") is None else say.val(exact(s["band"]), c.get("unit") or unit_of(str(r["signal"])) or "")
    v = say("m_never") if s["settled"] is None else say("m_settles", v=say.val(num(r["value"], r["limit"])))
    parts = [{"type": "band", "lo": s["target"] - s["band"], "hi": s["target"] + s["band"], "a": s["from"], "b": s["to"], "text": say("m_band", v=within)},
             {"type": "span", "a": s["from"], "b": end, "tick": s["due"], "text": v, "tickText": say("m_limit", l=say.val(exact(r["limit"])))}]
    if s["settled"] is None:
        head = say("h_never", t=say_moment(end) if is_clock(end) else say.val(num(end)))
    elif r["status"] == "pass":
        head = _met(say, say("k_settle", v=say.val(num(r["value"], r["limit"]))), r["limit"] - r["value"], r["limit"])
    else:
        head = say("h_late", v=say.val(num(r["value"] - r["limit"], r["limit"])))
    return head, parts, (s["from"], max(end, min(s["due"], s["to"])))


def _around(stretch: Optional[Sequence[float]], at: Optional[float], whole: Sequence[float]) -> Tuple[float, float]:
    """What a picture is about when the check is of a long time: the stretch - not so narrow that what is around it is not seen."""
    a, b = (stretch[0], stretch[1]) if stretch else (at, at) if at is not None else (whole[0], whole[1])
    short = (whole[1] - whole[0]) / 25 - (b - a)
    return (a - short / 2, b + short / 2) if short > 0 else (a, b)


def _range(r: Dict[str, Any], c: Dict[str, Any], say: _Say) -> Drawn:
    s, ok = r["seen"], r["status"] == "pass"
    side = s["side"]
    limit = float(c[side])
    v = say.val(num(s["peak"][1], limit)) if s["peak"] else ""
    parts: List[dict] = []
    for one in [side] if ok else [side] + [x for x in s["sides"] if x != side]:
        y = float(c[one])
        parts.append({"type": "level", "y": y, "spans": s["windows"], "text": say("m_limit", l=say.val(exact(y)))})
        if not ok:
            parts.append({"type": "over", "y": y, "side": 1 if one == "hi" else -1, "spans": s["outer"]})
    if s["peak"]:
        parts.append({"type": "peak", "t": s["peak"][0], "y": s["peak"][1], "from": limit, "text": say(f"m_{side}", v=v)})
    if ok:
        head = _met(say, say(f"k_{side}", v=v), abs(limit - s["peak"][1]), limit)
    else:
        head = say(f"h_{side}" if s["peak"] else f"h_{side}_inf", v=v, l=say.val(exact(limit)))
        n, out = int(r["violations"]), float(r["timeOutside"])
        secs = say.val(num(out), "s")
        head += say("h_times" if out > 0 else "h_times0", n=n, s=secs) if n > 1 else say("h_for", s=secs) if out > 0 else ""
    at = s["peak"][0] if s["peak"] else None
    whole = next((w for w in s["windows"] if at is not None and w[0] <= at <= w[1]), s["windows"][0])
    return head, parts, _around(s["stretch"], at, whole)


def _track(r: Dict[str, Any], c: Dict[str, Any], say: _Say) -> Drawn:
    s, ok = r["seen"], r["status"] == "pass"
    v, tol = say.val(num(r["value"], s["tol"])), num(s["tol"]) if s["pct"] else exact(s["tol"])
    allowed = say.val(exact(s["abs"])) if not s["pct"] else say.val(exact(s["pct"]), "%")
    parts: List[dict] = [{"type": "corridor", "abs": s["abs"], "pct": s["pct"], "tol": s["tol"], "lo": s["ref"] - s["tol"], "hi": s["ref"] + s["tol"], "a": s["from"], "b": s["to"], "text": say("m_corridor", v=allowed)}]
    if s["outer"]:
        parts.append({"type": "apart", "spans": [s["outer"]]})
    parts.append({"type": "peak", "t": s["peak"][0], "y": s["peak"][1], "from": s["ref"], "text": say("m_track", v=v)})
    if ok:
        head = _met(say, say("k_track", v=v), s["tol"] - r["value"], s["tol"])
    else:
        head = say("h_track", v=v, l=say.val(tol)) + (say("h_for", s=say.val(num(s["out"]), "s")) if s["out"] > 0 else "")
    return head, parts, _around(s["stretch"], s["peak"][0], (s["from"], s["to"]))


DRAWN = {"overshoot": _overshoot, "settle": _settle, "range": _range, "track": _track}


def card(r: Dict[str, Any], c: Dict[str, Any], lang: Optional[str] = None) -> str:
    """What was measured and what was asked, in a few words - a card's one line; "": no number to say it with."""
    say, kind = _Say(r, c, lang), r.get("kind") or "range"
    if r["status"] not in ("pass", "fail"):
        return ""
    if kind == "range":
        s = r.get("seen")
        if not s or not s["peak"]:
            return ""
        limit = float(c[s["side"]])
        said = say(f"p_{s['side']}", v=say.val(num(s["peak"][1], limit)))
        if r["status"] == "fail" and int(r["violations"]) > 1:
            said = say("times", said=said, n=r["violations"])
        return say("atmost" if s["side"] == "hi" else "atleast", said=said, l=say.val(exact(limit), ""))
    if f"p_{kind}" not in say.w or r.get("limit") is None or (r.get("value") is None and kind != "settle"):
        return ""
    limit = r["seen"]["tol"] if kind == "track" and r.get("seen") else r["limit"]
    said = say("p_never") if r.get("value") is None else say(f"p_{kind}", v=say.val(num(r["value"], limit)))
    return say("atmost", said=said, l=say.val(num(limit) if kind == "track" and r["seen"]["pct"] else exact(limit), ""))


def answers(results: List[Dict[str, Any]], checks: List[Dict[str, Any]], lang: Optional[str] = None) -> List[Dict[str, Any]]:
    """The pictures of a checks file's results, what was not met first: {keys, checks (their places in `results`), met, signal, ref, scale,
    offset, view, head, sub, marks: [{key, kind, ok, parts}]}."""
    w = W["he" if lang == "he" else "en"]
    pages: List[Dict[str, Any]] = []
    seen: Dict[str, int] = {}
    judged = [(r, c) for r, c in zip(results, checks) if r["status"] != "waived"]
    signals = {r.get("signal") for r, _ in judged if r.get("signal")}
    for i, (r, c) in enumerate(zip(results, checks)):
        key, kind, met = _key(r, c, seen), r.get("kind") or "range", r["status"] == "pass"
        if r["status"] not in ("pass", "fail") or kind not in DRAWN or not r.get("seen") or (met and kind == "range" and not r["seen"]["peak"]):
            continue
        head, parts, (a, b) = DRAWN[kind](r, c, _Say(r, c, lang))
        s = r["seen"]
        same = {"signal": r["signal"], "met": met, "scale": s.get("scale", float(c.get("scale", 1) or 1)), "offset": s.get("offset", float(c.get("offset", 0) or 0))}
        page = None if met else next((p for p in pages if len(p["marks"]) < MOST and kind not in {m["kind"] for m in p["marks"]} and all(p[k] == v for k, v in same.items()) and p["_of"][0] < b and a < p["_of"][1]
                                      and not (p["ref"] and r.get("ref") and p["ref"] != r["ref"])), None)
        if page is None:
            page = {"keys": [], "checks": [], **same, "ref": None, "marks": [], "_heads": [], "_of": (a, b), "_file": s["file"]}
            pages.append(page)
        page["keys"].append(key)
        page["checks"].append(i)
        page["ref"] = page["ref"] or r.get("ref")
        page["marks"].append({"key": key, "kind": kind, "ok": met, "parts": parts})
        page["_heads"].append(head)
        page["_of"] = (min(a, page["_of"][0]), max(b, page["_of"][1]))
    pages.sort(key=lambda p: p["met"])
    ne = sum(r["status"] in ("error", "skipped") for r, _ in judged)
    for p in pages:
        a, b = p.pop("_of")
        lo, hi = p.pop("_file")
        p["view"] = [max(lo, a - 0.2 * (b - a)), min(hi, b + 0.6 * (b - a))]       # room before it, and more after: that it stayed there is seen
        p["head"] = (w["it"] if len(signals) == 1 else w["of"].format(name=_iso(_name(p["signal"])))) + w["and"].join(p.pop("_heads"))
        rest = [(r, c) for k, (r, c) in enumerate(zip(results, checks)) if k not in p["checks"] and r["status"] != "waived"]
        p["sub"] = _others(rest, ne, p, w, lang)
    return pages


def _others(rest: List[Tuple[dict, dict]], ne: int, p: Dict[str, Any], w: Dict[str, str], lang: Optional[str]) -> str:
    """The line under the headline: the requirements that are not in the picture - the numbers of those of its own signal, the others counted."""
    bad = sum(r["status"] == "fail" for r, _ in rest)
    met = [(r, c) for r, c in rest if r["status"] == "pass"]
    if p["met"] and bad:
        return (w["bad1"] if bad == 1 else w["bad"]).format(k=bad, n=len(rest) + 1) + "."
    out = ([w["more1"] if bad == 1 else w["more"].format(k=bad)] if bad else []) + ([w["ne"].format(k=ne)] if ne else [])
    if met:
        said = [t for t in (card(r, c, lang) for r, c in met if r.get("signal") == p["signal"]) if t][:3]
        n, too = len(met), "too" if p["met"] else ""
        key = ("met_1" + too if n == 1 else "met_too" if too else "met_all") if not out else "met1" if n == 1 else "met"
        out.append(w[key].format(k=n) + (": " + ", ".join(said + ([w["rest"].format(k=n - len(said))] if n > len(said) else [])) if said else ""))
    return "; ".join(out) + "." if out else ""
