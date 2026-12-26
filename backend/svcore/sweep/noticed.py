"""What was noticed in a table when it was read, for as long as it is so: the cells that are no numbers, the rows that are there twice, the title,
the units and the totals that are no runs, by the rows of the file as a spreadsheet counts them. Said by Results (at the side) and by the report, each once."""
from typing import Any, Dict, List, Optional

import pandas as pd

from svcore.sweep.bounds import words_left
from svcore.sweep.by_values import said_of
from svcore.sweep.conclude import said
from svcore.sweep.evaluate import Prepared
from svcore.sweep.naming import stem


def layout_said(at: Any, off: Any = (), roles: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """What of the file is no run, and what was read as a person means it (svcore/sweep/layout.py), each with its row."""
    out: List[Dict[str, Any]] = []
    for x in at.get("layouts") or ([at["layout"]] if at.get("layout") else []):
        if x.get("table") in off:
            continue
        w: Dict[str, Any] = {"where": f" ({stem(x['table'])})" if x.get("table") else ""}
        out += [said("n_names", row=x["header"]["row"], **w)] if x.get("header") else []
        out += [said("n_units", row=x["units"]["row"], **w)] if x.get("units") else []
        out += [said("n_nameless", **w)] if x.get("nameless") else []
        out += [said("n_percent", column=y["column"], shown=y["shown"], read=y["read"], **w) for y in x.get("percent") or [] if roles is None or roles.get(y["column"]) not in (None, "ignore", "id")]
        out += [said("n_sheets", n=x["sheets"]["n"], name=x["sheets"]["name"], **w)] if x.get("sheets") else []
        out += [said("n_second", row=x["second"]["row"], **w)] if x.get("second") else []
        out += [said("n_again", k=x["names_again"]["n"], row=x["names_again"]["row"], **w)] if x.get("names_again") else []
        by: Dict[str, List[Dict[str, Any]]] = {}
        for y in x.get("left") or []:
            by.setdefault({"min": "stat", "max": "stat", "median": "stat", "std": "stat"}.get(y["kind"], y["kind"]), []).append(y)
        out += [said(f"n_{kind}", k=len(ys), row=ys[0]["row"], first=ys[0]["first"], rows=_rows_said([y["row"] for y in ys]), **w) for kind, ys in by.items()]
        out += [said("n_blocks", column=x["blocks"]["column"], **w)] if x.get("blocks") else []
        out += [said({"pm": "n_pm", "paren": "n_paren", "unit": "n_unit_off"}[y["kind"]], column=y["column"], cell=y["cell"], read=y["read"], **w) for y in x.get("undressed") or [] if _used(roles, y["column"])]
        out += [said("n_yesno", column=c, **w) for c in x.get("yesno") or [] if _used(roles, c)]
        out += [said("n_as_words", column=c, **w) for c in x.get("as_words") or [] if _used(roles, c)]
        out += [said("n_missing", k=y["n"], column=y["column"], code_=f"{y['value']:.12g}", row=y["row"], **w) for y in x.get("missing") or [] if _used(roles, y["column"])]
        out += [said("n_joined", n=y["n"], column=y["column"], to=y["to"], was=y["was"], **w) for y in x.get("joined") or [] if _used(roles, y["column"])]
        out += [said("n_words_mark", column=y["column"], cell=y["mark"], **w) if y.get("mark") else said("n_unit_cells", column=y["column"], cell=y["cell"], **w) if y.get("cell") else said("n_words_all", column=y["column"], of=y["of"], **w) if not y["n"] else said("n_words", column=y["column"], n=y["n"], of=y["of"], **w) for y in x.get("words") or []]
        out += [said("n_filled", k=x["filled"]["cells"], columns=x["filled"]["columns"], **w)] if x.get("filled") else []
        out += [said("n_asked", reasons=[q["ask"]], items=[q["options"][q["now"]]["say"]]) for q in questions({"layout": x}, roles)]
    return out


def _rows_said(rows: List[int], most: int = 6) -> str:
    """12, 20-22, 40; the first of many."""
    out: List[List[int]] = []
    for r in rows:
        if out and r == out[-1][1] + 1:
            out[-1][1] = r
        else:
            out.append([r, r])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out[:most]) + (" \u2026" if len(out) > most else "")


def _used(roles: Optional[Dict[str, Any]], column: str) -> bool:
    return roles is None or roles.get(column) not in (None, "ignore", "id")


_OPTIONS = {"q_labels": ("o_same", "o_two"), "q_similar": ("o_same", "o_two"), "q_code": ("o_missing", "o_number"), "q_blocks": ("o_column", "o_repeats"), "q_blanks": ("o_above", "o_blank")}


def questions(at: Any, roles: Optional[Dict[str, Any]] = None, off: Any = ()) -> List[Dict[str, Any]]:
    """Where the file can be read in two ways (svcore/sweep/readings.py), in words: [{ask, options: [{say, read}], now, table}]."""
    out = []
    for x in at.get("layouts") or ([at["layout"]] if at.get("layout") else []):
        for q in x.get("asks") or [] if x.get("table") not in off else []:
            a = q["args"]
            if q["code"] != "q_blocks" and not any(_used(roles, c) for c in a.get("columns") or [a["column"]]):
                continue
            if q["code"] == "q_mark":
                ask = said("q_mark", column=", ".join(a["columns"]), columns=a["columns"], cells=" \u00b7 ".join(a["cells"]))
                says = [said("o_each") if o.get("each") else said("o_values", cells=" \u00b7 ".join(a["thousands" if next(iter(o["marks"].values())) != a["mark"] else "decimals"])) for o in q["options"]]
            else:
                ask = said(q["code"], **{**a, **({"value": f"{a['value']:.12g}"} if "value" in a else {})})
                says = [said(c) for c in _OPTIONS[q["code"]]]
            out.append({"ask": ask, "now": q["now"], "options": [{"say": s, "read": o} for s, o in zip(says, q["options"])], **({"table": x["table"]} if x.get("table") else {})})
    return out


_LEFT = {"total": "r_left_sum", "sum": "r_left_sum", "mean": "r_left_mean", "limit": "r_left_limit", "heading": "r_left_text", "note": "r_left_text"}


def read_as(df: Any, roles: Dict[str, Any], counts: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The one line that is always there: what the app took the file for - so many runs of so many combinations at so many cases - and each thing it did to
    read it so. counts: `summary`'s own, when they are at hand."""
    from svcore.sweep.shape import _counts
    c = counts or _counts(df, roles)
    n, sets, cases = c["rows"], c["sets"], c["combos"]
    holds = [h for h in c["holds"] if df[h].nunique(dropna=False) > 1]
    name = holds[0] if len(holds) == 1 else ", ".join(holds)
    rep = n // (sets * cases) if sets and n % (sets * cases) == 0 else 0
    if not sets or n < 2:
        out = [said("r_runs", n=n)]
    elif c["missing"]:
        out = [said("r_part", n=n, sets=sets, column=name)]
    elif cases > 1 and rep == 1:
        out = [said("r_shape", n=n, sets=sets, k=cases, column=name) if len(holds) == 1 else said("r_cases", n=n, sets=sets, k=cases)]
    elif rep > 1 and (cases == 1 or len(holds) == 1):
        out = [said("r_times", n=n, sets=sets, k=cases, column=name, rep=rep) if cases > 1 else said("r_repeats", n=n, sets=sets, rep=rep)]
    else:
        out = [said("r_sets", n=n, sets=sets)]
    at = df.attrs
    for x in at.get("layouts") or ([at["layout"]] if at.get("layout") else []):
        out += [said("r_names", row=x["header"]["row"])] if x.get("header") else []
        out += [said("r_units", row=x["units"]["row"])] if x.get("units") else []
        out += [said("r_comma")] if x.get("comma") else []
        out += [said("r_mark", cell=y["cell"], columns=y["columns"], read=y["read"]) for y in x.get("marks") or []]
        groups: Dict[str, List[int]] = {}
        for y in x.get("left") or []:
            groups.setdefault(_LEFT.get(y["kind"], "r_left"), []).append(y["row"])
        out += [said(code, k=len(rows), rows=_rows_said(rows)) for code, rows in groups.items()]
        out += [said("r_filled", columns=x["filled"]["columns"])] if x.get("filled") else []
        out += [said("r_joined", column=y["column"]) for y in (x.get("joined") or [])[:2]]
        out += [said("r_missing", code_=v) for v in dict.fromkeys(f"{y['value']:.12g}" for y in x.get("missing") or [])]
    words = sum(x["n"] for x in at.get("not_numbers") or [] if _used(roles, x["column"]))
    out += [said("r_words", n=words)] if words else []
    asks = questions(at, roles)
    out += [said("r_asks", n=len(asks))] if asks else []
    return list({x["text"]: x for x in out}.values())     # (two files read the same way: once)


def noticed(p: Prepared, q: Dict[str, Any]) -> List[Dict[str, Any]]:
    at = (p.asked[0] if p.asked else p.df).attrs
    roles, out = q.get("roles") or {}, []
    off = {str(x) for x in q.get("sources_not_counted") or []}
    out += layout_said(at, off, roles)
    unread, bounds = words_left(at, q)
    asked = {str(c.get("column")) for c in q.get("conditions") or []}
    out += [said("n_bound" if x["column"] in asked else "n_bound_goal", k=x["n"], column=x["column"] + (f" ({stem(x['table'])})" if x.get("table") else ""), cell=x["cell"], row=x["row"]) for x in bounds
            if _used(roles, x["column"]) and not (x.get("table") and x["table"] in off)]
    for x in unread:
        if roles.get(x["column"]) in (None, "ignore", "id") or x.get("table") in off:
            continue
        of = f" ({stem(x['table'])})" if x.get("table") else ""
        out.append(said("n_text", k=x["n"], column=f"{x['column']}{of}", first=x["first"], row=x["row"]))
    twice = at.get("twice_in") or ([at["twice"]] if at.get("twice") else [])
    for x in twice:
        if x.get("table") not in off or not x.get("table"):
            out.append(said("n_twice_in", k=x["n"], row=x["row"], of=x["of"], table=stem(x["table"])) if x.get("table") else said("n_twice", k=x["n"], row=x["row"], of=x["of"]))
    names = [c for c in p.params if len(p.df) >= 4 and not pd.api.types.is_numeric_dtype(p.df[c]) and p.df[c].notna().all() and p.df[c].nunique() == len(p.df)]
    out += [said("n_run_names", column=c) for c in names[:1] if len(p.params) > 1]
    if p.asked:                                       # edits of single runs, kept by a row that may have moved
        out += [said(code, **args) for code, args in said_of(*p.asked)]
    return out
