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
           "h_lo_inf": "goes below the limit of {l}", "h_for": ", for {s} from {a}", "h_all": ", for {s} in all, from {a} to {b}", "h_at": ", at {a}", "h_and": ", and ", "at": "{t} s",
           "just_hi": "just over {v}", "just_lo": "just under {v}", "h_just": "settles just too late",
           "h_track": "strays from {ref} by up to {v}, more than the {l} allowed", "h_track_pct": "strays from {ref} by {v} where {l} is allowed",
           "k_over": "overshoots by {v}", "k_over0": "does not overshoot", "k_settle": "settles after {v}", "k_hi": "goes up to {v}", "k_lo": "goes down to {v}",
           "k_track": "stays within {v} of {ref}", "k_met": ": met, with {m} to spare", "k_met0": ": met", "k_tight": ": met, with {m} to spare where it is tightest", "either": "{a} or {b}", "k_edge": ": met, exactly at the limit",
           "m_over": "Overshoots by {v}", "m_limit": "limit {l}", "m_settles": "Settles after {v}", "m_never": "Not settled by the end",
           "m_band": "settled: within {v}", "m_hi": "Up to {v}", "m_lo": "Down to {v}", "m_track": "{v} away", "m_corridor": "allowed: {v} from {ref}",
           "more1": "1 more is not met", "bad1": "1 of the {n} requirements is not met", "bad": "{k} of the {n} requirements are not met", "more": "{k} more are not met", "ne": "{k} could not be checked",
           "met_all": "The other {k} are met", "met_1": "The other one is met", "met_too": "The other {k} are met too", "met_1too": "The other one is met too", "met": "{k} are met", "met1": "1 is met",
           "rest": "and {k} more", "atmost": "{said} (at most {l})", "atleast": "{said} (at least {l})", "first": "{said}, first at {a}",
           "p_overshoot": "overshoot {v}", "p_settle": "settles in {v}", "p_rise": "rises in {v}", "p_sserror": "steady error {v}", "p_rate": "fastest change {v} per s",
           "p_track": "up to {v} from {ref}", "p_track_pct": "{v} from {ref}", "p_hi": "goes up to {v}", "p_lo": "goes down to {v}", "p_never": "never settles"},
    "he": {"it": "", "of": "{name}: ", "and": ", ו",
           "h_over": "חריגת יתר של {v}", "h_late": "התייצבות באיחור של {v}", "h_never": "אין התייצבות עד הסוף ({t})",
           "h_hi": "עלייה עד {v}, מעל הגבול {l}", "h_lo": "ירידה עד {v}, מתחת לגבול {l}", "h_hi_inf": "עלייה מעל הגבול {l}", "h_lo_inf": "ירידה מתחת לגבול {l}",
           "h_for": ", במשך {s} מ{a}", "h_all": ", במשך {s} בסך הכול, מ{a} עד {b}", "h_at": ", ב{a}", "h_and": ", ו", "at": "שנייה {t}",
           "just_hi": "קצת מעל {v}", "just_lo": "קצת מתחת ל־{v}", "h_just": "התייצבות באיחור קל",
           "h_track": "סטייה מ־{ref} עד {v}, יותר מ־{l} המותרים", "h_track_pct": "סטייה של {v} מ־{ref} במקום שמותר בו {l}",
           "k_over": "חריגת יתר של {v}", "k_over0": "אין חריגת יתר", "k_settle": "התייצבות אחרי {v}", "k_hi": "עלייה עד {v}", "k_lo": "ירידה עד {v}",
           "k_track": "עד {v} מ־{ref}", "k_met": ": מתקיים, במרווח של {m}", "k_met0": ": מתקיים", "k_tight": ": מתקיים, במרווח של {m} במקום הצמוד ביותר", "either": "{a} או {b}", "k_edge": ": מתקיים, בדיוק על הגבול",
           "m_over": "חריגת יתר של {v}", "m_limit": "גבול {l}", "m_settles": "מתייצב אחרי {v}", "m_never": "לא התייצב עד הסוף",
           "m_band": "התייצב: בתוך {v}", "m_hi": "עד {v}", "m_lo": "עד {v}", "m_track": "במרחק {v}", "m_corridor": "מותר: עד {v} מ־{ref}",
           "more1": "עוד דרישה אחת לא מתקיימת", "bad1": "דרישה אחת מתוך {n} לא מתקיימת", "bad": "{k} מתוך {n} דרישות לא מתקיימות", "more": "עוד {k} לא מתקיימות", "ne": "{k} לא נבדקו",
           "met_all": "{k} האחרות מתקיימות", "met_1": "האחרת מתקיימת", "met_too": "גם {k} האחרות מתקיימות", "met_1too": "גם האחרת מתקיימת", "met": "{k} מתקיימות", "met1": "אחת מתקיימת",
           "rest": "ועוד {k}", "atmost": "{said} (לכל היותר {l})", "atleast": "{said} (לכל הפחות {l})", "first": "{said}, לראשונה ב{a}",
           "p_overshoot": "חריגת יתר {v}", "p_settle": "התייצבות תוך {v}", "p_rise": "עלייה תוך {v}", "p_sserror": "שגיאה במצב מתמיד {v}", "p_rate": "שינוי מהיר ביותר {v} לשנייה",
           "p_track": "עד {v} מ־{ref}", "p_track_pct": "{v} מ־{ref}", "p_hi": "עלייה עד {v}", "p_lo": "ירידה עד {v}", "p_never": "לא מתייצב"}}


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


def rounded(v: float, like: Optional[float] = None) -> str:
    """A number as short as it reads: three figures (a whole number from 100 up) and no more decimals than one beyond those `like` was
    written with (0.005 beside 0.02) - one figure where it would read as nothing."""
    decimals = None if like is None else len(exact(like).partition(".")[2])
    if abs(v) >= 100:
        short = f"{v:.{min(decimals or 0, 12)}f}"
        short = short.rstrip("0").rstrip(".") if "." in short else short
    else:
        short = _plain(v, 3)
        if decimals is not None and len(short.partition(".")[2]) > decimals + 1:
            short = _plain(round(v, decimals + 1), 15)
    if v and float(short) == 0:
        short = _plain(v, 1)
    return "0" if short == "-0" else short


def pair(v: float, allowed: float) -> Tuple[str, str]:
    """What was measured and what was allowed there, where that is a number worked out too (a share of the command): with as many figures as
    it takes to tell them apart, the same for both."""
    a, b = rounded(v), rounded(allowed)
    for digits in range(3, 18):
        if dust(v, allowed) or (float(a) - float(b)) * (v - allowed) > 0:
            break
        a, b = _plain(v, digits), _plain(allowed, digits)
    return a, b


def dust(v: float, limit: float) -> bool:
    """Nothing but the last bits of a sum apart: 0.1 + 0.2 beside 0.3."""
    return abs(v - limit) <= 1e-9 * max(abs(v), abs(limit))


def num(v: float, against: Optional[float] = None) -> str:
    """A number beside its limit: `rounded`, and more figures until it stands on its own side of the limit (101.4 over 101.325 is no 101)."""
    short = rounded(v, against)
    if against is None or v == against:
        return short
    if dust(v, against):
        return exact(against)
    for digits in range(max(3, len(re.sub(r"\D", "", short).lstrip("0")) + 1), 19):
        if (float(short) - against) * (v - against) > 0:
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
        self.met = r.get("status") == "pass"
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

    def beside(self, v: float, limit: float, side: str = "hi") -> str:
        """What was measured, beyond its limit: "just over 10 %" where no figure tells the two apart."""
        said = self.val(num(v, limit))
        return self.w["just_" + side].format(v=said) if not self.met and v != limit and dust(v, limit) else said

    def when(self, first: float, last: float, out: float, times: int) -> str:
        """For how long and when: one stretch from its first moment, several from the first to the end of the last - never how many: noise
        crosses a line again and again."""
        if out <= 0:
            return self("h_at", a=self.at(first))
        secs = self.val(rounded(out), "s")
        if times == 1:
            return self("h_for", s=secs, a=self.at(first))
        n = next((k for k in range(3, 17) if _plain(first, k) != _plain(last, k)), 17)
        return self("h_all", s=secs, a=self.at(first, n), b=self.at(last, n))

    def at(self, t: float, digits: int = 3) -> str:
        if is_clock(t):
            return ("־\u2066%s\u2069" if self.he else "%s") % say_moment(t)
        return self("at", t=rounded(t) if digits == 3 else _plain(t, max(digits, len(str(int(abs(t)))))))

    def __call__(self, key: str, **kw: Any) -> str:
        return self.w[key].format(ref=self.ref, **kw)


def seen_range(part: Dict[str, Any], wins: Sequence[Tuple[Optional[float], Optional[float]]], sides: Sequence[Dict[str, Dict[str, Any]]],
               file: Tuple[float, float]) -> Dict[str, Any]:
    """Where a limit was judged on the signal: the windows it holds in, and for each side that was passed (`per`) its farthest sample, the
    stretch that one is in, the parts of each window beyond it, for how long and when; met: the sample closest to a limit. part: the window
    that decides (svcore/limits.py check_limits), sides: what was passed in each window that failed (passed_sides)."""
    windows = [[max(file[0], file[0] if a is None else float(a)), min(file[1], file[1] if b is None else float(b))] for a, b in wins]
    out: Dict[str, Any] = {"file": list(file), "windows": windows}
    if part["pass"]:
        return {**out, "side": part.get("near"), "peak": [part["closestT"], part["closest"]] if part.get("closest") is not None else None, "per": {}}
    per: Dict[str, Any] = {}
    for side in ("hi", "lo"):
        of = [p[side] for p in sides if side in p]
        if of:
            far = max(of, key=lambda q: q["by"])
            per[side] = {"peak": far["peak"], "stretch": far["stretch"], "outer": [q["outer"] for q in of], "times": sum(q["times"] for q in of),
                         "out": sum(q["out"] for q in of), "first": min(q["first"] for q in of), "last": max(q["last"] for q in of)}
    side = "hi" if part["worst"] > 0 else "lo"
    return {**out, "side": side, "peak": per[side]["peak"], "per": per}


def _key(r: Dict[str, Any], c: Dict[str, Any], seen: Dict[str, int]) -> str:
    """What a requirement is known by in a saved tab: as the file names it, in no language of the screen."""
    k = " | ".join(str(x) for x in (c.get("_name", c.get("name")) or "", r.get("kind") or "range", r.get("signal") or ""))
    seen[k] = seen.get(k, 0) + 1
    return k if seen[k] == 1 else f"{k} #{seen[k]}"


Drawn = Tuple[str, List[dict], Tuple[float, float]]


def _met(say: _Say, said: str, room: float, limit: float, key: str = "k_met") -> str:
    """The headline of what was met, and by how much room."""
    return said + (say("k_edge") if room <= 0 or dust(limit - room, limit) else say(key, m=say.val(rounded(room, limit))))


def _overshoot(r: Dict[str, Any], c: Dict[str, Any], say: _Say) -> Drawn:
    s, ok = r["seen"], r["status"] == "pass"
    v = say.beside(r["value"], r["limit"])
    side = 1 if s["target"] >= s["start"] else -1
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
    v = say("m_never") if s["settled"] is None else say("m_settles", v=say.beside(r["value"], r["limit"]))
    parts = [{"type": "band", "lo": s["target"] - s["band"], "hi": s["target"] + s["band"], "a": s["from"], "b": s["to"], "text": say("m_band", v=within)},
             {"type": "span", "a": s["from"], "b": end, "tick": s["due"], "text": v, "tickText": say("m_limit", l=say.val(exact(r["limit"])))}]
    if s["settled"] is None:
        head = say("h_never", t=say_moment(end) if is_clock(end) else say.val(num(end)))
    elif r["status"] == "pass":
        head = _met(say, say("k_settle", v=say.val(num(r["value"], r["limit"]))), r["limit"] - r["value"], r["limit"])
    else:
        head = say("h_just") if dust(r["value"], r["limit"]) else say("h_late", v=say.val(rounded(r["value"] - r["limit"], r["limit"])))
    return head, parts, (s["from"], max(end, min(s["due"], s["to"])))


def _around(stretch: Optional[Sequence[float]], at: Optional[float], whole: Sequence[float]) -> Tuple[float, float]:
    """What a picture is about when the check is of a long time: the stretch - not so narrow that what is around it is not seen."""
    a, b = (stretch[0], stretch[1]) if stretch else (at, at) if at is not None else (whole[0], whole[1])
    short = (whole[1] - whole[0]) / 25 - (b - a)
    return (a - short / 2, b + short / 2) if short > 0 else (a, b)


def _range(r: Dict[str, Any], c: Dict[str, Any], say: _Say) -> Drawn:
    s, ok, main = r["seen"], r["status"] == "pass", r["seen"]["side"]
    parts: List[dict] = []
    heads: List[str] = []
    for side in [main] if ok else [main] + [x for x in s["per"] if x != main]:
        limit, of = float(c[side]), s["per"].get(side, {})
        peak = s["peak"] if ok else of["peak"]
        v = say.beside(peak[1], limit, side) if peak else ""
        parts.append({"type": "level", "y": limit, "spans": s["windows"], "text": say("m_limit", l=say.val(exact(limit)))})
        if not ok:
            parts.append({"type": "over", "y": limit, "side": 1 if side == "hi" else -1, "spans": of["outer"]})
        if peak:
            parts.append({"type": "peak", "t": peak[0], "y": peak[1], "from": limit, "text": say(f"m_{side}", v=v)})
        if ok:
            heads.append(_met(say, say(f"k_{side}", v=v), abs(limit - peak[1]), limit))
        else:
            heads.append(say(f"h_{side}" if peak else f"h_{side}_inf", v=v, l=say.val(exact(limit))) + say.when(of["first"], of["last"], of["out"], of["times"]))
    at = s["peak"][0] if s["peak"] else None
    whole = next((w for w in s["windows"] if at is not None and w[0] <= at <= w[1]), s["windows"][0])
    return say("h_and").join(heads), parts, _around(s["per"].get(main, {}).get("stretch"), at, whole)


def _allowed(s: Dict[str, Any], say: _Say) -> str:
    """How far from its command it may be, as the file says it."""
    a, p = say.val(exact(s["abs"])), say.val(exact(s["pct"]), "%")
    return a if not s["pct"] else say("either", a=a, b=p) if s["abs"] else p


def _track(r: Dict[str, Any], c: Dict[str, Any], say: _Say) -> Drawn:
    s, ok = r["seen"], r["status"] == "pass"
    away = abs(s["peak"][1] - s["ref"]) if s["pct"] else r["value"]
    v, tol = say.beside(away, s["tol"]), exact(s["tol"])
    if s["pct"] and not dust(away, s["tol"]):
        v, tol = pair(away, s["tol"])
        v = say.val(v)
    elif s["pct"]:
        tol = rounded(s["tol"])
    parts: List[dict] = [{"type": "corridor", "abs": s["abs"], "pct": s["pct"], "tol": s["tol"], "lo": s["ref"] - s["tol"], "hi": s["ref"] + s["tol"], "a": s["from"], "b": s["to"], "text": say("m_corridor", v=_allowed(s, say))}]
    if s["outer"]:
        parts.append({"type": "apart", "spans": [s["outer"]]})
    parts.append({"type": "peak", "t": s["peak"][0], "y": s["peak"][1], "from": s["ref"], "text": say("m_track", v=v)})
    if ok and s["pct"]:
        head = _met(say, say("k_track", v=_allowed(s, say)), s["room"], s["tol"], "k_tight")
    elif ok:
        head = _met(say, say("k_track", v=v), s["room"], s["tol"])
    else:
        head = say("h_track_pct" if s["pct"] else "h_track", v=v, l=say.val(tol)) + say.when(s["first"], s["last"], s["out"], s["times"])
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
        said = say("atmost" if s["side"] == "hi" else "atleast", said=say(f"p_{s['side']}", v=say.beside(s["peak"][1], limit, s["side"])), l=say.val(exact(limit), ""))
        return said if r["status"] == "pass" else say("first", said=said, a=say.at(s["per"][s["side"]]["first"]))
    if kind == "track" and r.get("seen") and r["seen"]["pct"]:           # what is allowed moves with the command
        s = r["seen"]
        return say("atmost", said=say("p_track_pct", v=say.val(pair(abs(s["peak"][1] - s["ref"]), s["tol"])[0])), l=_allowed(s, say))
    if f"p_{kind}" not in say.w or r.get("limit") is None or (r.get("value") is None and kind != "settle"):
        return ""
    said = say("p_never") if r.get("value") is None else say(f"p_{kind}", v=say.beside(r["value"], r["limit"]))
    return say("atmost", said=said, l=say.val(exact(r["limit"]), ""))


def answers(results: List[Dict[str, Any]], checks: List[Dict[str, Any]], lang: Optional[str] = None) -> List[Dict[str, Any]]:
    """The pictures of a checks file's results, what was not met first: {keys, checks (their places in `results`), met, signal, ref, scale,
    offset, unit (the one it was judged in, where it is not the signal's own), view, head, sub, marks: [{key, kind, ok, parts}]}."""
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
        same = {"signal": r["signal"], "met": met, "scale": s.get("scale", float(c.get("scale", 1) or 1)), "offset": s.get("offset", float(c.get("offset", 0) or 0)), "unit": s.get("unit")}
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
