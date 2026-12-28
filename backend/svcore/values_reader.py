"""SF-2 (rules for people 1, 2; D2): what a person types as values, read into the app's own syntax - or one short question.

    20 to 80 step 5 | 20 עד 80 בקפיצות של 5 | 20:5:80  -> `20:5:80`, 13 values
    20,40,60 | 20 40 60 | 1500 ו 2000                    -> `20, 40, 60`, a typed list
    20-80 | 20..80 | מ-20 עד 80 | 50:70                  -> which step? (two or three offered, each as text to put in)
    20 m, 40 m                                           -> an error with a code, and the text without the units

The app's own syntax has one grammar, `run_pool.parse_values` / `axis_of`: whatever is understood here is written in it
and read back by it. This module only turns people's words into that text; it never takes something silently as one value.
"""
from __future__ import annotations

import math
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from svcore import run_pool

PREVIEW = 12                    # the values shown while typing; the count says the rest
MOST_STEPS = 25                 # an offered step gives at most this many values
_NUM = r"[-+]?(?:\d+(?:\.(?!\.)\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
_BIDI = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
# a Hebrew letter joined to its number (מ-20, ל-80, ו-2000): its hyphen is not a minus
_HE_JOIN = re.compile(r"(?<![\u0590-\u05ff])(עד|ועד|בין|של|[מלוב])-(?=[-+.\d])")
_N_VALUES = re.compile(r"(?:,\s*)?(?:in\s+|ב\s*)?(\d+)\s*(?:values|points|ערכים|נקודות)(?!\w)", re.I)
_TOKENS = [(k, re.compile(p, re.I)) for k, p in [
    ("colons", rf"{_NUM}(?:\s*:\s*{_NUM})+"),
    ("num", _NUM),
    ("step", r"(?:[,;]\s*)?(?:(?:in|with|at|by)\s+)?(?:a\s+)?steps?(?:\s+(?:size|of))*(?!\w)|(?:[,;]\s*)?(?:by|every|each)(?!\w)"
             r"|(?:[,;]\s*)?(?:עם\s+)?ב?(?:קפיצות|קפיצה|צעדים|צעד)(?:\s+של)?(?!\w)|(?:[,;]\s*)?כל(?!\w)"),
    ("to", r"(?:up\s+to|to|until|till|through)(?!\w)|ו?עד(?!\w)|ל(?=\s*[-+.\d])|\.{2,3}|…|->|→|[–—]"),
    ("from", r"(?:from|between)(?!\w)|בין(?!\w)|מ(?=\s*[-+.\d])"),
    ("and", r"(?:and|or)(?!\w)|&|ו(?=\s*[-+.\d])|או(?!\w)"),
    ("sep", r"[,;]"),
    ("dash", r"-"),
    ("word", r"[^\s,;:\d+.-][^\s,;:]*|\S"),
]]
_UNITS = {"m", "km", "cm", "mm", "s", "ms", "sec", "min", "h", "deg", "°", "%", "kg", "g", "n", "hz", "khz", "rad", "v", "a", "w", "m/s", "km/h",
          "kn", "kts", "ft", "c", "°c", "k", "pa", "bar", "מטר", "מ'", "מטרים", "שניות", "שנייה", "מעלות", "ק\"ג", "ק\"מ"}

ERRORS = {
    "empty": "No values yet: type them, e.g. 20, 40, 60 or 20 to 80 step 10.",
    "units": "Write the numbers without the unit ('{unit}'): the program gets numbers only.",
    "not_numbers": "'{word}' is not a number: this column takes numbers, e.g. 20, 40, 60 or 20 to 80 step 10.",
    "step_wrong_way": "'{part}': the step goes away from the end - turn its sign or swap the ends.",
    "too_many": "'{part}' is more values than one column can hold: use a larger step.",
    "not_understood": "'{part}' is not understood: write a list (20, 40, 60) or a range (20 to 80 step 10).",
}
ASKS = {
    "which_step": "From {start} to {end}: in which step?",
    "thousands": "'{part}': one number, or a list?",
}


def plain(x: Any) -> Any:
    """A number as a person has it: 80, not 80.0 (text stays text)."""
    if isinstance(x, str) or x is None:
        return x
    v = float(x)
    return int(v) if v.is_integer() and abs(v) < 2 ** 53 else v


def number_text(x: Any) -> str:
    """A number as a person writes it: 80, 0.25 - never 80.0, every digit kept."""
    v = plain(x)
    return str(v) if isinstance(v, int) else f"{v:.12g}"


def _tokens(text: str) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    i = 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        after_num = bool(out) and out[-1][0] == "num"
        m = _N_VALUES.match(text, i)
        if m and any(k in ("to", "dash", "colons") for k, _ in out):               # `20 to 80 in 7 values`
            out.append(("values", m[1]))
            i = m.end()
            continue
        for kind, pat in _TOKENS:
            # `20-80`, `20 - 80`: up to; `20 -80`: two numbers, as in `-20 -10 0`
            if kind in ("num", "colons") and after_num and text[i] in "-+" and (not text[i - 1].isspace() or text[i + 1:i + 2].isspace()):
                continue
            m = pat.match(text, i)
            if m:
                out.append((kind, m[0]))
                i = m.end()
                break
        else:
            i += 1
    return out


def steps_for(a: Any, b: Any, whole: bool = True) -> List[Dict[str, Any]]:
    """Two or three round steps from a to b that end exactly on b, the coarsest first: {step, count, text}. Whole
    numbers get whole steps."""
    lo, hi = Decimal(str(a)), Decimal(str(b))
    span = abs(hi - lo)
    if not span:
        return []
    whole = whole and lo == int(lo) and hi == int(hi)

    def fits(st: Decimal) -> bool:
        return st > 0 and span % st == 0 and (not whole or st == int(st)) and 2 <= span / st + 1 <= MOST_STEPS
    top = span.adjusted()
    good = [st for st in sorted({Decimal(n).scaleb(e) for e in range(top - 3, top + 1) for n in (1, 2, 5)}, reverse=True) if fits(st)]
    good = [st for st in good if span / st >= 2] or good                       # the two ends alone: only when nothing else fits
    if not good and whole:
        good = [Decimal(n) for n in range(int(min(span, Decimal(100_000))), 0, -1) if fits(Decimal(n)) and span / n >= 2] or [Decimal(1)]
    if not good:
        good = [span / 4, span / 10]
    if len(good) > 3:                                                          # about 5, 10 and 20 values
        pick: List[Decimal] = []
        for want in (5, 10, 20):
            pick.append(min((st for st in good if st not in pick), key=lambda st: abs(float(span / st) + 1 - want)))
        good = sorted(pick, reverse=True)
    sign = 1 if hi > lo else -1
    return [{"step": plain(st), "count": int(span / st) + 1, "text": f"{number_text(lo)}:{number_text(sign * st)}:{number_text(hi)}"} for st in good]


def _answer(typed: str, **k: Any) -> Dict[str, Any]:
    return {"typed": typed, "text": None, "kind": None, "whole": None, "values": [], "count": None, "last": None,
            "ask": None, "error": None, **k}


def _error(typed: str, code: str, fix: Optional[str] = None, **args: Any) -> Dict[str, Any]:
    return _answer(typed, error={"code": code, "args": args, "text": ERRORS[code].format(**args), "fix": fix})


def _read_back(typed: str, text: str, kind: str) -> Dict[str, Any]:
    """The app's own reading of the text (run_pool): its values and count - what will run, not what we meant."""
    for part in (p.strip() for p in re.split(r"[,;]", text)):
        x = part.split(":")
        if len(x) != 3:
            continue
        try:
            a, s, b = map(float, x)
        except ValueError:
            continue
        if s == 0 or (b - a) / s < 0:
            fix = text.replace(part, f"{number_text(a)}:{number_text(-s)}:{number_text(b)}", 1) if s else None
            return _error(typed, "step_wrong_way", fix, part=part)
        if (b - a) / s > 1_000_000:
            return _error(typed, "too_many", part=part)
    try:
        vals = run_pool.parse_values(text)
    except run_pool.PoolError:
        return _error(typed, "too_many", part=text)
    if not vals:
        return _error(typed, "empty")
    nums = not any(isinstance(v, str) for v in vals)
    if nums and not all(math.isfinite(v) for v in vals):                        # 1e400
        return _error(typed, "not_numbers", word=text[:80])
    return _answer(typed, text=text, kind=kind if nums else "text", whole=nums and all(float(v).is_integer() for v in vals),
                   values=[plain(v) for v in vals[:PREVIEW]], count=len(vals), last=plain(vals[-1]))


def _open(typed: str, text: str) -> Optional[Dict[str, Any]]:
    """`log 1:100`, `range 0:5`: the app's own words for a range with no step."""
    m = re.fullmatch(rf"(?i)(log|range)\s+({_NUM})\s*:\s*({_NUM})", text)
    if not m:
        return None
    return _answer(typed, text=text, kind="open", whole=False, values=[plain(float(m[2])), plain(float(m[3]))], last=plain(float(m[3])))


def read(text: str, words: bool = False) -> Dict[str, Any]:
    """What was typed -> {typed, text, kind, whole, values, count, last, ask, error}.

    text    in the app's own syntax, ready to keep; None while there is a question or an error
    kind    range (start:step:end) | list (typed values: never refined, D2) | open (`log 1:100`, `range 0:5`: no count) | text
    values  the first PREVIEW of `count`; `last` is the end that is really reached
    ask     {code: which_step | thousands, args, text, choices: [{text, count, step?}]}
    error   {code, args, text, fix: the text to put in, or None}
    words   the column takes text values too (a scenario, a design choice, an input whose kind is not known yet)"""
    typed = text or ""
    t = _BIDI.sub("", typed).replace("\u00a0", " ").replace("\u2212", "-").strip()
    if not t:
        return _error(typed, "empty")
    c = _open(typed, t)
    if c:
        return c
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", t) and ",0" in t:           # 1,000 is a thousand, or 1 and 0
        many = ", ".join(number_text(float(x)) for x in t.split(","))
        return _answer(typed, ask={"code": "thousands", "args": {"part": t}, "text": ASKS["thousands"].format(part=t),
                                   "choices": [{"text": t.replace(",", ""), "count": 1}, {"text": many, "count": t.count(",") + 1}]})
    toks = _tokens(_HE_JOIN.sub(r"\1 ", t))
    if any(k == "word" for k, _ in toks):
        return _with_words(typed, t, toks, words)
    got = _pieces(toks)
    if got is None:
        return _error(typed, "not_understood", part=t[:80])
    pieces, missing, single = got
    if missing is not None:                                          # a range said with no step: ask, never guess
        a, b = pieces[missing].split(":")
        whole = all(float(x).is_integer() for p in pieces for x in p.split(":"))
        choices = []
        for s in steps_for(a, b, whole):
            full = ", ".join([*pieces[:missing], s["text"], *pieces[missing + 1:]])
            count = _read_back(typed, full, "range")["count"] if len(pieces) > 1 else s["count"]
            choices.append({"text": full, "step": s["step"], "count": count})
        if not choices:                                              # 20 to 20
            return _read_back(typed, a, "list")
        args = {"start": a, "end": b}
        return _answer(typed, ask={"code": "which_step", "args": args, "text": ASKS["which_step"].format(**args), "choices": choices})
    # a text that was in the app's syntax already is kept as it was typed
    own = bool(re.fullmatch(rf"(?:{_NUM}(?::{_NUM}){{0,2}})(?:\s*[,;]\s*{_NUM}(?::{_NUM}){{0,2}})*", t))
    return _read_back(typed, t if own else ", ".join(pieces), "range" if single else "list")


def _pieces(toks: List[Tuple[str, str]]) -> Optional[Tuple[List[str], Optional[int], bool]]:
    """The tokens as pieces of the app's syntax; the place of the first range with no step; whether all of it is one
    range. None: not understood. `8:10` among others keeps the syntax's own meaning (step 1)."""
    out: List[str] = []
    missing: Optional[int] = None
    ranges, i, n = 0, 0, len(toks)

    def kind(k: int) -> str:
        return toks[k][0] if k < n else ""

    def num(k: int) -> str:
        return number_text(Decimal(toks[k][1]))
    try:
        while i < n:
            if kind(i) in ("sep", "and"):
                if not out or (kind(i) == "and" and i + 1 >= n):
                    return None
                i += 1
                continue
            opened = kind(i) == "from"
            between = opened and toks[i][1].lower() in ("between", "בין")
            i += opened
            st: Optional[str] = None
            bare = False
            if kind(i) == "colons" and not opened:
                parts = [number_text(Decimal(x.strip())) for x in toks[i][1].split(":")]
                if len(parts) > 3:
                    return None
                a, b, st, bare = parts[0], parts[-1], parts[1] if len(parts) == 3 else None, len(parts) == 2
                i += 1
            elif kind(i) == "num":
                a = num(i)
                i += 1
                if not (kind(i) in ("to", "dash") or (between and kind(i) == "and")):
                    if opened:                                       # `from 20`: to where?
                        return None
                    out.append(a)
                    continue
                if kind(i + 1) != "num":
                    return None
                b = num(i + 1)
                i += 2
            else:
                return None
            if st is None and kind(i) == "step" and kind(i + 1) == "num":
                d = Decimal(toks[i + 1][1])
                st = number_text(-abs(d) if Decimal(b) < Decimal(a) else d)
                i += 2
            elif st is None and kind(i) == "values":
                k = int(toks[i][1])
                if k < 2:
                    return None
                st = number_text((Decimal(b) - Decimal(a)) / (k - 1))
                i += 1
            ranges += 1
            if st is None and missing is None and not (bare and n > 1):
                missing = len(out)
            out.append(f"{a}:{b}" if st is None else f"{a}:{st}:{b}")
    except InvalidOperation:
        return None
    return (out, missing, ranges == 1 and len(out) == 1) if out else None


def _with_words(typed: str, t: str, toks: List[Tuple[str, str]], words: bool) -> Dict[str, Any]:
    """Something that is not a number is in it: units left behind, text values, or a mistake."""
    parts = [p.strip() for p in re.split(r"[,;]", t) if p.strip()]
    rest: List[Tuple[str, str]] = []
    units: List[str] = []
    for k, w in toks:
        if k == "word" and rest and rest[-1][0] in ("num", "colons"):
            units.append(w)
        else:
            rest.append((k, w))
    bare = bool(units) and not any(k == "word" for k, _ in rest)        # only numbers, each followed by its unit
    if bare and (not words or all(u.lower() in _UNITS for u in units)):
        got = _pieces(rest)
        return _error(typed, "units", ", ".join(got[0]) if got else None, unit=units[0])
    if words:
        return _read_back(typed, ", ".join(parts), "text")
    bad = next((p for p in parts if not re.fullmatch(_NUM, p)), t)
    out = _error(typed, "not_numbers", word=bad[:80])
    if len(parts) > 1 and all(re.match(r"[^\W\d]", p) for p in parts):         # words alone, one after another: values a parameter or a design choice may have (study_edit._read_values)
        out["choice"] = ", ".join(parts)
    return out
