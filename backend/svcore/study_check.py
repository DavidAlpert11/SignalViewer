"""E3: a study checked against its schema before a script's change is written (`study-set`).

The schema is `docs/dev/study.schema.json`; `study.schema.json` beside this module is the copy the packages carry (the
docs folder is not in them) - tests/test_study_set.py keeps the two equal. Read here with the few keywords it uses, so
the app needs no JSON Schema package. A key the schema does not know is a problem too (a typo is otherwise accepted in
silence). `problems_of_change` says only what the change brought: a study with keys of a newer version, or an old one
that never fitted, can still be changed.
"""
from __future__ import annotations

import difflib
import functools
import json
import os
from typing import Any, Dict, List, Tuple

SCHEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "study.schema.json")
Problem = Tuple[str, str]                   # where (dotted), what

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


def _walk(v: Any, sc: Any, at: Tuple[str, ...], out: List[Problem]) -> None:
    if not isinstance(sc, dict):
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
            _walk(v, one, at, got)
            tries.append(got)
        if all(tries):
            out.extend(min(tries, key=lambda got: len(got)))
        return
    if "const" in sc and v != sc["const"]:
        out.append((where, f"is {_short(v)}, must be {_short(sc['const'])}"))
        return
    if "enum" in sc and v not in sc["enum"]:
        out.append((where, f"is {_short(v)}, must be one of: {', '.join(map(str, sc['enum']))}"))
        return
    kinds = [sc["type"]] if isinstance(sc.get("type"), str) else sc.get("type") or []
    if kinds and not any(_is(k, v) for k in kinds):
        out.append((where, f"is {_short(v)}, must be {' or '.join(_WORDS[k] for k in kinds)}"))
        return
    if _is("number", v):
        if "minimum" in sc and v < sc["minimum"]:
            out.append((where, f"is {v}, must be at least {sc['minimum']}"))
        if "exclusiveMinimum" in sc and v <= sc["exclusiveMinimum"]:
            out.append((where, f"is {v}, must be more than {sc['exclusiveMinimum']}"))
        if "maximum" in sc and v > sc["maximum"]:
            out.append((where, f"is {v}, must be at most {sc['maximum']}"))
    elif isinstance(v, list):
        if len(v) < sc.get("minItems", 0) or len(v) > sc.get("maxItems", len(v)):
            out.append((where, f"has {len(v)} items, must have {sc.get('minItems', 0)}"
                               + (f" to {sc['maxItems']}" if "maxItems" in sc else " or more")))
        for i, x in enumerate(v):
            _walk(x, sc.get("items"), (*at, str(i)), out)
    elif isinstance(v, dict):
        known, rest = sc.get("properties") or {}, sc.get("additionalProperties")
        for k in sc.get("required") or []:
            if k not in v:
                out.append((".".join((*at, k)), "is missing"))
        for k, x in v.items():
            if k in known:
                _walk(x, known[k], (*at, k), out)
            elif isinstance(rest, dict):
                _walk(x, rest, (*at, k), out)
            elif known:
                near = difflib.get_close_matches(str(k), list(known), n=1, cutoff=0.6)
                out.append((".".join((*at, str(k))), "is not a field of a study" + (f" (did you mean {'.'.join((*at, near[0]))}?)" if near else "")))


def problems(study: Dict[str, Any]) -> List[Problem]:
    """Where the study does not fit the schema (a key it does not know included)."""
    out: List[Problem] = []
    _walk(study, schema(), (), out)
    return out


def problems_of_change(before: Dict[str, Any], after: Dict[str, Any]) -> List[Problem]:
    """What does not fit in the changed study and was not already so before."""
    had = set(problems(before))
    return [p for p in problems(after) if p not in had]
