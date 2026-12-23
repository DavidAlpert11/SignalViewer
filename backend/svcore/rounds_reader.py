"""Rule M: which rounds, as a person types it - for the strip's field, the plot's *Show* and `study-rounds --count`.

    1-5, 9 | 1:5 | 1:1:5 | 1:2:9 | 1 to 5 | 1 עד 5 | all | last | last 3
    not 3 | all but 3 | 1-9 not 3 | בלי 3 | הכול חוץ מ-3
    -3                                -> all but round 3, or only the last 3?

Shown one way only, `1-5, 9, 10` (`said`), and that is read back as itself. A range has step 1: no question about it.
The numbers and ranges are read by values_reader's words; a round that is not there is said, never left out quietly."""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from svcore import values_reader as V

_ALL = re.compile(r"(?i)(?:all|everything|every|הכול|הכל|כולם|כל)(?:\s+(?:the\s+)?rounds|\s+הסבבים)?")
_NOT = re.compile(r"(?i)(?<!\w)(?:but\s+not|except(?:\s+for)?|excluding|without|but|not|בלי|ללא|למעט|חוץ\s+מ(?:[-\s]*סבב(?:ים)?)?-?)(?=[\s\d]|$)")
_LAST = re.compile(r"(?i)(?:only\s+)?(?:the\s+)?last(?:\s+(\d+))?(?:\s+rounds?)?|(?:הסבב\s+)?(?:ה)?אחרון|(\d+)\s+(?:הסבבים\s+)?(?:ה)?אחרונים")
_ROUND = re.compile(r"(?i)(?<!\w)(?:rounds?|ה?סבבים|ה?סבב)(?!\w)")
FAR = 10_000                    # a longer range is not listed: only which rounds of it there are

ERRORS = {
    "empty": "Which rounds? For example 1-5, 9.",
    "no_round": "There is no round {missing} (the rounds: {have}).",
    "no_rounds": "There are no rounds yet.",
    "none_left": "That leaves no round: at least one stays counted.",
    "not_understood": "'{part}' is not understood: write rounds, for example 1-5, 9.",
}
ASK = "'-{n}': all but round {n}, or only the last {n}?"


def said(rounds: Iterable[int]) -> str:
    """The one way rounds are shown: `1-5, 9, 10` (three in a row or more are a range)."""
    out: List[str] = []
    run: List[int] = []
    for k in [*sorted(set(rounds)), None]:
        if run and (k is None or k != run[-1] + 1):
            out += [f"{run[0]}-{run[-1]}"] if len(run) > 2 else [str(x) for x in run]
            run = []
        if k is not None:
            run.append(k)
    return ", ".join(out)


def _error(typed: str, of: int, code: str, fix: Optional[str] = None, **args: Any) -> Dict[str, Any]:
    return _answer(typed, of, error={"code": code, "args": args, "text": ERRORS[code].format(**args), "fix": fix})


def _answer(typed: str, of: int, **k: Any) -> Dict[str, Any]:
    return {"typed": typed, "rounds": None, "text": None, "count": None, "runs": None, "of": of, "ask": None, "error": None, **k}


def read(text: str, there: Union[Sequence[int], Mapping[int, int]]) -> Dict[str, Any]:
    """What was typed, over the rounds there are (their numbers, or {round: its runs}) ->
    {typed, rounds, text (canonical), count, runs, of, ask, error}. With an ask or an error the first five are None and
    nothing changes. ask: {code: minus, args, text, choices: [{code: all_but | last, text, count, runs}]};
    error: {code, args, text, fix: the text to put in, or None}."""
    typed = text or ""
    runs = {int(k): int(v) for k, v in there.items()} if isinstance(there, Mapping) else None
    have = sorted({int(k) for k in there})
    n = len(have)

    def good(ks: Iterable[int]) -> Dict[str, Any]:
        ks = sorted(set(ks))
        return {"rounds": ks, "text": said(ks), "count": len(ks), "runs": sum(runs[k] for k in ks) if runs is not None else None}
    t = V._BIDI.sub("", typed).replace("\u00a0", " ").replace("\u2212", "-").strip().strip(",;").strip()
    if not have:
        return _error(typed, n, "no_rounds")
    if not t:
        return _error(typed, n, "empty")
    m = re.fullmatch(r"-\s*(\d+)", t)
    if m:
        k = int(m[1])
        choices = [{"code": c, **{x: v for x, v in good(ks).items() if x != "rounds"}} for c, ks in
                   (("all_but", [x for x in have if x != k] if k in have else []), ("last", have[-k:] if 0 < k <= n else [])) if ks]
        if not choices:
            return _error(typed, n, "no_round", said(have), missing=str(k), have=said(have))
        return _answer(typed, n, ask={"code": "minus", "args": {"n": k}, "text": ASK.format(n=k), "choices": choices})
    cut = _NOT.search(t)
    left, right = (t[:cut.start()].strip().strip(",;").strip(), t[cut.end():].strip()) if cut else (t, None)
    a, bad = (list(have), None) if right is not None and not left else _rounds(left, have)
    b, bad2 = _rounds(right, have) if right is not None else ([], None)
    if a is None or b is None:
        return _error(typed, n, "not_understood", part=(bad or bad2 or t)[:80])
    missing = sorted({x for x in [*a, *b] if x not in have})
    if missing:
        ok = [x for x in a if x in have and x not in b]
        return _error(typed, n, "no_round", said(ok) or None, missing=said(missing), have=said(have))
    got = [x for x in a if x not in b]
    return _answer(typed, n, **good(got)) if got else _error(typed, n, "none_left")


def _rounds(text: str, have: List[int]) -> Tuple[Optional[List[int]], Optional[str]]:
    """A list without a *not* in it: its rounds, whether they are there or not; (None, what was not understood)."""
    if _ALL.fullmatch(text):
        return list(have), None
    m = _LAST.fullmatch(text)
    if m:
        k = int(m[1] or m[2] or 1)
        return (have[-k:], None) if k else (None, text)
    toks = V._tokens(V._HE_JOIN.sub(r"\1 ", _ROUND.sub(" ", text)))
    word = next((w for k, w in toks if k == "word"), None)
    got = V._pieces(toks) if word is None and toks else None
    if got is None:
        return None, word or text
    out: List[int] = []
    for piece in got[0]:
        parts = piece.split(":")
        if not all(re.fullmatch(r"\d+", x) for x in parts):
            return None, piece
        lo, hi, step = int(parts[0]), int(parts[-1]), int(parts[1]) if len(parts) == 3 else 1
        lo, hi = min(lo, hi), max(lo, hi)
        if not step:
            return None, piece
        span = range(lo, hi + 1, step)
        out += span if len(span) <= FAR else [*(k for k in have if k in span), span[-1]]
    return out, None
