"""The answer drawn on the signal (docs/dev/briefs/LEAP.md C): what a requirement that was not met marks on its line, and the words
beside it. Decided here once - the page (frontend/src/answerPlaces.ts) and the report draw the same marks and say the same words.
Every place and number is the check's own (svcore/requirements.py `seen`): nothing is measured again, and no limit is added.

A picture (`answers`) is one signal with at most two marks: requirements of one signal that were not met over the same stretch
stand together, the others are pictures of their own. A mark is made of parts in the check's own values:
    level {y, a, b, text}                      the limit, where it holds
    over  {y, side, a, b}                      the part of the line beyond it (side 1: above, -1: below)
    peak  {t, y, from, text}                   how far, measured from the target
    band  {lo, hi, a, b, text}                 where it had to stay
    span  {a, b, tick, text, tickText}         the time it took, the time it had marked on it"""
import re
from typing import Any, Dict, List, Optional, Tuple

from svcore.time_axis import is_clock, say_moment

MOST = 2                                   # marks on one picture

W: Dict[str, Dict[str, str]] = {
    "en": {"it": "It ", "of": "{name} ", "and": ", and ",
           "h_over": "overshoots by {v} %", "h_late": "settles {v} s too late", "h_never": "does not settle by the end ({t})", "sec": "{t} s",
           "m_over": "Overshoots by {v} %", "m_limit": "limit {v} %", "m_settles": "Settles after {v} s", "m_never": "Not settled by the end",
           "m_due": "limit {v} s", "m_band": "settled: within {v}",
           "bad": "{k} of {n} requirements are not met", "bad1": "{k} of {n} requirements is not met",
           "ne": "; {k} could not be checked", "met": "Met: {list}.", "more": "and {k} more",
           "p_overshoot": "overshoot {v} % (at most {l})", "p_settle": "settles in {v} s (at most {l})", "p_rise": "rises in {v} s (at most {l})",
           "p_sserror": "steady error {v} (at most {l})", "p_rate": "fastest change {v} per s (at most {l})", "p_track": "at most {v} from {ref} (at most {l})"},
    "he": {"it": "", "of": "{name}: ", "and": ", ו",
           "h_over": "חריגת יתר של {v} %", "h_late": "התייצבות באיחור של {v} שניות", "h_never": "אין התייצבות עד הסוף ({t})", "sec": "{t} שניות",
           "m_over": "חריגת יתר של {v} %", "m_limit": "גבול {v} %", "m_settles": "מתייצב אחרי {v} שניות", "m_never": "לא התייצב עד הסוף",
           "m_due": "גבול {v} שניות", "m_band": "התייצב: בתוך {v}",
           "bad": "{k} מתוך {n} דרישות לא מתקיימות", "bad1": "דרישה אחת מתוך {n} לא מתקיימת",
           "ne": "; {k} לא נבדקו", "met": "מתקיימות: {list}.", "more": "ועוד {k}",
           "p_overshoot": "חריגת יתר {v} % (לכל היותר {l})", "p_settle": "התייצבות תוך {v} שניות (לכל היותר {l})", "p_rise": "עלייה תוך {v} שניות (לכל היותר {l})",
           "p_sserror": "שגיאה במצב מתמיד {v} (לכל היותר {l})", "p_rate": "שינוי מהיר ביותר {v} לשנייה (לכל היותר {l})", "p_track": "עד {v} מ־{ref} (לכל היותר {l})"}}


def num(v: float, against: Optional[float] = None) -> str:
    """A number as short as it reads (three figures, a whole number from 100 up) - and longer where that would read as the limit it is over."""
    other = None if against is None or against == v else num(against)
    s = ""
    for digits in range(3, 16):
        s = f"{v:.0f}" if abs(v) >= 100 and digits == 3 else f"{v:.{digits}g}"
        if "e" in s:
            s = f"{float(s):.{max(0, digits - 1 - int(s.split('e')[1]))}f}"
        s = s.rstrip("0").rstrip(".") if "." in s else s
        if s != other:
            break
    return "0" if s in ("-0", "") else s


def _name(full: str) -> str:
    """A signal as a sentence says it: without its unit."""
    return re.sub(r"\s*\[[^\]]*\]$", "", full) or full


def _iso(s: str) -> str:
    return "\u2068%s\u2069" % s


def _key(r: Dict[str, Any], c: Dict[str, Any], seen: Dict[str, int]) -> str:
    """What a requirement is known by in a saved tab: as the file names it, in no language of the screen."""
    k = " | ".join(str(x) for x in (c.get("_name", c.get("name")) or "", r.get("kind") or "range", r.get("signal") or ""))
    seen[k] = seen.get(k, 0) + 1
    return k if seen[k] == 1 else f"{k} #{seen[k]}"


def _overshoot(r: Dict[str, Any], c: Dict[str, Any], w: Dict[str, str]) -> Tuple[str, List[dict], Tuple[float, float]]:
    s, v = r["seen"], num(r["value"], r["limit"])
    side = 1 if s["limit"] >= s["target"] else -1
    parts = [{"type": "level", "y": s["limit"], "a": s["left"], "b": s["to"], "text": w["m_limit"].format(v=num(r["limit"], r["value"]))},
             {"type": "over", "y": s["limit"], "side": side, "a": s["beyond"][0], "b": s["beyond"][1]},
             {"type": "peak", "t": s["peak"][0], "y": s["peak"][1], "from": s["target"], "text": w["m_over"].format(v=v)}]
    # the step itself is seen too, where the window begins at it
    a, b = s["left"], s["beyond"][1]
    return w["h_over"].format(v=v), parts, (s["from"] if a - s["from"] <= b - a else a, b)


def _settle(r: Dict[str, Any], c: Dict[str, Any], w: Dict[str, str]) -> Tuple[str, List[dict], Tuple[float, float]]:
    s = r["seen"]
    end = s["to"] if s["settled"] is None else s["settled"]
    within = f"{num(float(c['band_pct']))} %" if c.get("band") is None else num(s["band"])
    parts = [{"type": "band", "lo": s["target"] - s["band"], "hi": s["target"] + s["band"], "a": s["from"], "b": s["to"], "text": w["m_band"].format(v=within)},
             {"type": "span", "a": s["from"], "b": end, "tick": s["due"], "tickText": w["m_due"].format(v=num(r["limit"], r["value"])),
              "text": w["m_never"] if s["settled"] is None else w["m_settles"].format(v=num(r["value"], r["limit"]))}]
    t = say_moment(end) if is_clock(end) else w["sec"].format(t=num(end))
    head = w["h_never"].format(t=t) if s["settled"] is None else w["h_late"].format(v=num(r["value"] - r["limit"]))
    return head, parts, (s["from"], max(end, min(s["due"], s["to"])))


DRAWN = {"overshoot": _overshoot, "settle": _settle}


def _met(r: Dict[str, Any], w: Dict[str, str], of: str) -> str:
    """One that was met, in a few words; the name its file gives it where there is no measured number to say."""
    k = f"p_{r.get('kind')}"
    if k not in w or r.get("value") is None or r.get("limit") is None:
        return _iso(r["name"])
    said = w[k].format(v=num(r["value"], r["limit"]), l=num(r["limit"], r["value"]), ref=_iso(_name(r.get("ref") or "")))
    return said if r.get("signal") == of else f"{_iso(_name(r['signal']))} {said}"


def answers(results: List[Dict[str, Any]], checks: List[Dict[str, Any]], lang: Optional[str] = None) -> List[Dict[str, Any]]:
    """The pictures of what was not met, in the checks file's order: {keys, checks (their places in `results`), signal, ref, scale, offset,
    view, head, sub, marks: [{key, kind, parts}]}. Empty: nothing failed that is drawn on a line."""
    w = W["he" if lang == "he" else "en"]
    pages: List[Dict[str, Any]] = []
    seen: Dict[str, int] = {}
    judged = [r for r in results if r["status"] != "waived"]
    signals = {r.get("signal") for r in judged if r.get("signal")}
    for i, (r, c) in enumerate(zip(results, checks)):
        key = _key(r, c, seen)
        if r["status"] != "fail" or r.get("kind") not in DRAWN or not r.get("seen"):
            continue
        head, parts, (a, b) = DRAWN[r["kind"]](r, c, w)
        same = {"signal": r["signal"], "scale": float(c.get("scale", 1) or 1), "offset": float(c.get("offset", 0) or 0)}
        page = next((p for p in pages if len(p["marks"]) < MOST and all(p[k] == v for k, v in same.items()) and p["_of"][0] < b and a < p["_of"][1]), None)
        if page is None:
            page = {"keys": [], "checks": [], **same, "ref": None, "marks": [], "_heads": [], "_of": (a, b), "_file": r["seen"]["file"]}
            pages.append(page)
        page["keys"].append(key)
        page["checks"].append(i)
        page["ref"] = page["ref"] or r.get("ref")
        page["marks"].append({"key": key, "kind": r["kind"], "parts": parts})
        page["_heads"].append(head)
        page["_of"] = (min(a, page["_of"][0]), max(b, page["_of"][1]))
    bad, ne = sum(r["status"] == "fail" for r in judged), sum(r["status"] in ("error", "skipped") for r in judged)
    for p in pages:
        a, b = p.pop("_of")
        lo, hi = p.pop("_file")
        p["view"] = [max(lo, a - 0.2 * (b - a)), min(hi, b + 0.6 * (b - a))]       # room before it, and more after: that it stayed there is seen
        p["head"] = (w["it"] if len(signals) == 1 else w["of"].format(name=_iso(_name(p["signal"])))) + w["and"].join(p.pop("_heads"))
        met = [_met(r, w, p["signal"]) for r in judged if r["status"] == "pass"]
        said = met[:3] + ([w["more"].format(k=len(met) - 3)] if len(met) > 3 else [])
        p["sub"] = (w["bad1"] if bad == 1 else w["bad"]).format(k=bad, n=len(judged)) + (w["ne"].format(k=ne) if ne else "") + "." \
            + (" " + w["met"].format(list=", ".join(said)) if met else "")
    return pages
