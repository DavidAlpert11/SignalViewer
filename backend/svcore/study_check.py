"""E3: a study checked against its schema before a script's change is written (`study-set`).

The schema is `docs/dev/study.schema.json`; `study.schema.json` beside this module is the copy the packages carry (the
docs folder is not in them) - tests/test_study_set.py keeps the two equal. Read here with the few keywords it uses, so
the app needs no JSON Schema package. A key the schema does not know is a problem too (a typo is otherwise accepted in
silence). `problems_of_change` says only what the change brought: a study with keys of a newer version, or an old one
that never fitted, can still be changed.

When a study file is opened (SAVE-1 A8) only two things are asked: a value of the wrong type refuses it (`refuse`), and
a key that is not known but close to one that is - a typed mistake - is named (`typos`). Other unknown keys are a newer
version's, and are kept in silence.
"""
from __future__ import annotations

import difflib
import functools
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "study.schema.json")
Problem = Tuple[str, str]                   # where (dotted), what
NEAR = 0.8                                  # how close an unknown key is to a known one to be a typed mistake
# choices of the top level that are read safely (another value is "not made"): such a file opened before, and still does
READ_SAFELY = ("column_order", "not_counted", "by_number", "left_out", "gone_on_without", "round_notes", "starred", "tables_not_counted", "assumed", "prefer",
               "chosen", "set_aside", "unanswered")

_WORDS = {"object": "an object {...}", "array": "a list [...]", "string": "a text", "boolean": "true or false", "null": "null",
          "integer": "a whole number", "number": "a number"}


def _is(kind: str, v: Any) -> bool:
    if kind in ("integer", "number"):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and (kind == "number" or isinstance(v, int) or v.is_integer())
    return {"object": isinstance(v, dict), "array": isinstance(v, list), "string": isinstance(v, str), "boolean": isinstance(v, bool),
            "null": v is None}[kind]


@functools.lru_cache(maxsize=1)
def schema() -> Dict[str, Any]:
    with open(SCHEMA, encoding="utf-8") as f:
        return json.load(f)


def _short(v: Any) -> str:
    t = json.dumps(v, ensure_ascii=False, default=str)
    return t if len(t) <= 40 else t[:37] + "..."


def _walk(v: Any, sc: Any, at: Tuple[str, ...], out: List[Problem], near: Optional[List[Dict[str, str]]] = None) -> None:
    """near: a list - the study is being opened: types alone are checked (into `out`; null is nothing said), and the
    keys that look like a typed mistake go into it."""
    opening = near is not None
    if not isinstance(sc, dict) or opening and v is None:
        return
    if "$ref" in sc:
        node: Any = schema()
        for k in sc["$ref"].lstrip("#/").split("/"):
            node = node[k]
        sc = {**node, **{k: x for k, x in sc.items() if k != "$ref"}}
    where = ".".join(at)
    if "oneOf" in sc:
        tries: List[List[Problem]] = []
        for one in sc["oneOf"]:
            got: List[Problem] = []
            _walk(v, one, at, got, [] if opening else None)
            tries.append(got)
        if all(tries):
            out.extend(min(tries, key=lambda got: len(got)))
        return
    if not opening and "const" in sc and v != sc["const"]:
        out.append((where, f"is {_short(v)}, must be {_short(sc['const'])}"))
        return
    if not opening and "enum" in sc and v not in sc["enum"]:
        out.append((where, f"is {_short(v)}, must be one of: {', '.join(map(str, sc['enum']))}"))
        return
    kinds = [sc["type"]] if isinstance(sc.get("type"), str) else sc.get("type") or []
    if kinds and not any(_is(k, v) for k in kinds):
        out.append((where, f"is {_short(v)}, must be {' or '.join(_WORDS[k] for k in kinds)}"))
        return
    if opening and _is("number", v):
        return
    if _is("number", v):
        if "minimum" in sc and v < sc["minimum"]:
            out.append((where, f"is {v}, must be at least {sc['minimum']}"))
        if "exclusiveMinimum" in sc and v <= sc["exclusiveMinimum"]:
            out.append((where, f"is {v}, must be more than {sc['exclusiveMinimum']}"))
        if "maximum" in sc and v > sc["maximum"]:
            out.append((where, f"is {v}, must be at most {sc['maximum']}"))
    elif isinstance(v, list):
        if not opening and (len(v) < sc.get("minItems", 0) or len(v) > sc.get("maxItems", len(v))):
            out.append((where, f"has {len(v)} items, must have {sc.get('minItems', 0)}"
                               + (f" to {sc['maxItems']}" if "maxItems" in sc else " or more")))
        for i, x in enumerate(v):
            _walk(x, sc.get("items"), (*at, str(i)), out, near)
    elif isinstance(v, dict):
        known, rest = sc.get("properties") or {}, sc.get("additionalProperties")
        for k in [] if opening else sc.get("required") or []:
            if k not in v:
                out.append((".".join((*at, k)), "is missing"))
        for k, x in v.items():
            if k in known:
                _walk(x, known[k], (*at, k), out, near)
            elif isinstance(rest, dict):
                _walk(x, rest, (*at, k), out, near)
            elif known:
                close = difflib.get_close_matches(str(k), list(known), n=1, cutoff=NEAR if opening else 0.6)
                if near is None:
                    out.append((".".join((*at, str(k))), "is not a field of a study" + (f" (did you mean {'.'.join((*at, close[0]))}?)" if close else "")))
                elif close:
                    near.append({"at": _place((*at, str(k))), "key": str(k), "meant": close[0]})


def _place(at: Tuple[str, ...]) -> str:
    """('tables', '0', 'paths') -> tables[0].paths"""
    return re.sub(r"\.(\d+)(?=\.|$)", r"[\1]", ".".join(at))


def _opening(study: Dict[str, Any]) -> Tuple[List[Problem], List[Dict[str, str]]]:
    out: List[Problem] = []
    near: List[Dict[str, str]] = []
    if isinstance(study.get("history"), list):        # the engine writes the rounds: they are not walked run by run
        study = {**study, "history": []}
    _walk({k: v for k, v in study.items() if k not in READ_SAFELY}, schema(), (), out, near)
    return out, near


def refuse(study: Dict[str, Any], name: str) -> None:
    """A value of the wrong type: ValueError saying where it is and what to write."""
    # (`launcher.results` written as a folder's name was always read as "the defaults": such a file opened, and still does)
    lch = study.get("launcher")
    old = isinstance(lch, dict) and isinstance(lch.get("results"), str)
    bad = [f"{_place(tuple(at.split('.')))} {what}" for at, what in _opening(study)[0] if not (old and at == "launcher.results")]
    if bad:
        raise ValueError(f"{name} cannot be opened: {'; '.join(bad[:3])}{f' (and {len(bad) - 3} more)' if len(bad) > 3 else ''}. "
                         "Correct the file and open it again.")


def typos(study: Dict[str, Any]) -> List[Dict[str, str]]:
    """The keys that look like a typed mistake: [{at, key, meant}] - those the user said to keep (`keys_kept`) aside."""
    kept = study.get("keys_kept")
    return [x for x in _opening(study)[1] if x["at"] not in (kept if isinstance(kept, list) else [])]


def typo_notes(path: str) -> List[str]:
    """`typos` of a study file, in words (the command line says them on opening)."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return []
    return [f"{x['at']}: not known - did you mean {x['meant']}?" for x in typos(d)] if isinstance(d, dict) else []


def problems(study: Dict[str, Any]) -> List[Problem]:
    """Where the study does not fit the schema (a key it does not know included)."""
    out: List[Problem] = []
    _walk(study, schema(), (), out)
    return out


def problems_of_change(before: Dict[str, Any], after: Dict[str, Any]) -> List[Problem]:
    """What does not fit in the changed study and was not already so before."""
    had = set(problems(before))
    return [p for p in problems(after) if p not in had]
