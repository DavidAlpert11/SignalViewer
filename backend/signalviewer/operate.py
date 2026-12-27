"""`signalviewer-cli operations`: the operations on signals (svcore/operations: a card each) listed, and one of them made
of a recording's signals into a file. It names no operation: a new card is a new operation here too."""
import json
from typing import Any, Dict, List, Tuple

import numpy as np

from svcore.operations import CARDS, Card, Option, card, public, recipe

# what the engine asks beside a card's own options (svcore/analysis.py), by the kind of operation or its rule
ALIGNMENT = Option("alignment", {"en": "Other signals between their samples", "he": ""}, kind="choice", default="linear",
                   choices=(("linear", {"en": "interpolated", "he": ""}), ("nearest", {"en": "the nearest sample", "he": ""})))
MISSING = Option("nan", {"en": "Missing values", "he": ""}, kind="choice", default="propagate",
                 choices=(("propagate", {"en": "stay missing", "he": ""}), ("skip", {"en": "left out (an integral: bridged by a line)", "he": ""})))


def _options(c: Card) -> List[Option]:
    return [*c.options, *([ALIGNMENT] if c.takes != "one" else []), *([MISSING] if "nan" in c.rules else [])]


def _said(o: Option) -> str:
    """One option in a line: seconds=NUMBER  Window (s); default: 10 samples of the signal"""
    if o.kind == "update":
        return f"{o.key}=HZ or NAME  only the signal's updates: their rate, or a signal that is 1 at each (default: every sample)"
    value = "|".join([*([str(o.default)] if o.kind == "toggle" else []), *(v for v, _w in o.choices)]) or ("NUMBER" if o.kind == "number" else "TEXT")
    start = {"window": "10 samples of the signal", "cutoff": "10, or a tenth of a slow signal's rate"}.get(o.auto or "", o.default)
    label = o.label["en"] if not o.unit or "(" in o.label["en"] else f"{o.label['en']} ({o.unit})"
    return f"{o.key}={value}  {label}; default: {start}"


def _auto(o: Option, t: np.ndarray) -> Any:
    """Where Create starts from the signal's own: a window of 10 samples, a cut-off below half its rate."""
    d = np.diff(t)
    d = d[d > 0]
    hz = 1 / float(np.median(d)) if len(d) else 0.0
    if o.auto == "window" and hz:
        return float(f"{10 / hz:.2g}")
    if o.auto == "cutoff" and hz and o.default >= hz / 2:
        return float(f"{hz / 10:.2g}")
    return o.default


def _given(c: Card, pairs: List[str]) -> Dict[str, str]:
    """--set key=value, each a thing this operation has."""
    known = [o.key for o in _options(c)]
    out: Dict[str, str] = {}
    for p in pairs:
        k, eq, v = p.partition("=")
        if not eq or k.strip() not in known:
            raise ValueError(f"--set {p}: {c.id} takes " + (", ".join(f"{k}=..." for k in known) if known else "nothing to set") + f" (signalviewer-cli operations {c.id}).")
        out[k.strip()] = v.strip()
    return out


def _params(c: Card, given: Dict[str, str], t: np.ndarray, resolve) -> Tuple[Dict[str, Any], List[str]]:
    """The recipe's params - what was given, else where Create starts - and the source an option brings (a flag of updates)."""
    params: Dict[str, Any] = {}
    more: List[str] = []
    for o in _options(c):
        v = given.get(o.key)
        if o.kind == "update":
            if v:
                try:
                    params[o.key] = {"hz": float(v)}
                except ValueError:
                    params[o.key] = {"flag": True}
                    more.append(resolve(v))
        elif v is None:
            if o.key not in (ALIGNMENT.key, MISSING.key):
                params[o.key] = _auto(o, t)
        elif o.kind == "number":
            try:
                params[o.key] = int(v) if v.lstrip("+-").isdigit() else float(v)      # (2, not 2.0, in the name it gets)
            except ValueError:
                raise ValueError(f"--set {o.key}={v}: a number is needed.") from None
        else:
            allowed = [x for x, _w in o.choices] + ([str(o.default)] if o.kind == "toggle" else [])
            if allowed and v not in allowed:
                raise ValueError(f"--set {o.key}={v}: use {' or '.join(allowed)}.")
            params[o.key] = v
    return params, more


def _asked(op: str) -> Card:
    c = card(op)
    if c is None:
        raise ValueError(f"No operation {op!r}: {', '.join(CARDS)}.")
    return c


def _list(a) -> int:
    if a.json:
        print(json.dumps({"operations": public()}, ensure_ascii=False))
        return 0
    for takes, head in (("one", "of one signal (several: one new signal from each)"), ("two", "of two signals, A and B"), ("many", "of several signals")):
        print(head)
        for c in CARDS.values():
            if c.takes == takes:
                print(f"  {c.id:<11} {c.label['en']}" + (f"  [{', '.join(o.key for o in c.options)}]" if c.options else ""))
    print("its options: signalviewer-cli operations ID; make one: operations FILE --op ID --signals A,B --set key=value --out made.csv")
    return 0


def _one(c: Card, as_json: bool) -> int:
    if as_json:
        print(json.dumps(next(x for x in public() if x["id"] == c.id), ensure_ascii=False))
        return 0
    print(f"{c.id}: {c.label['en']}" + (f" - {c.hint['en']}" if c.hint else ""))
    for o in _options(c):
        print("  --set " + _said(o))
    return 0


def cmd_operations(a) -> int:
    if not a.op:
        if a.signals or a.set or a.out:
            raise ValueError("Which operation? --op ID (signalviewer-cli operations lists them).")
        return _one(_asked(a.file), a.json) if a.file else _list(a)
    c = _asked(a.op)
    if not a.file:
        return _one(c, a.json)
    if not a.signals or not a.out:
        raise ValueError("Making one needs --signals (names, commas between) and --out (.csv, .parquet, .mat or .h5).")
    from signalviewer import load
    from svcore import subset
    from svcore.naming import resolve_signal_name
    if not a.out.lower().endswith((*subset.FORMATS, ".hdf5")):
        raise ValueError(f"--out must end with {', '.join(subset.FORMATS)}")
    given = _given(c, a.set or [])
    rec = load(a.file)
    st = rec._store

    def resolve(n: str) -> str:
        return f"{rec._id}/{resolve_signal_name(rec.signals, n, rec.name)}"
    ids = [resolve(s.strip()) for s in a.signals.split(",") if s.strip()]
    if c.components and not c.components[0] <= len(ids) <= c.components[1]:
        raise ValueError((c.needs or c.label)["en"])
    if c.takes == "two" and len(ids) != 2:
        raise ValueError(f"{c.id} takes exactly two signals, A and B: --signals A,B.")
    made = []
    for sources, more in ([([i], {}) for i in ids] if c.takes == "one" else [(ids, {"axis": k}) for k in range(len(ids))] if c.components else [(ids, {})]):
        params, extra = _params(c, given, st.signal(sources[0])[0], resolve)
        op, params = recipe(c, {**params, **more}, st.short_name(sources[0]))
        made.append(st.add_derived(op, [*sources, *extra], params, None, False, "auto"))
    sub = subset.from_store(st, [{"id": f"derived/{d.name}", "label": d.name} for d in made])
    subset.write(a.out, sub, {"source": rec.path})
    if a.json:
        print(json.dumps({"out": a.out, "rows": len(sub.t), "made": [
            {"name": d.name, "op": c.id, "sources": [s.split("/", 1)[1] for s in d.sources], "params": d.params, "report": d.report} for d in made]}, ensure_ascii=False, default=lambda v: v.tolist()))
        return 0
    print(f"{a.out}: {len(sub.t)} rows")
    for d in made:
        kept = {k: v for k, v in d.params.items() if k in given or k in {o.key for o in c.options}}
        print(f"  {d.name}" + (f"  ({', '.join(f'{k}={v}' for k, v in kept.items())})" if kept else ""))
    return 0
