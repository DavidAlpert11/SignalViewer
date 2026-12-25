"""What was noticed in a table when it was read, for as long as it is so: the cells that are no numbers and the rows that are there twice, by the
rows of the file as a spreadsheet counts them. Said by Results (at the side) and by the report, each once."""
from typing import Any, Dict, List

from svcore.sweep.by_values import said_of
from svcore.sweep.conclude import said
from svcore.sweep.evaluate import Prepared
from svcore.sweep.naming import stem


def noticed(p: Prepared, q: Dict[str, Any]) -> List[Dict[str, Any]]:
    at = (p.asked[0] if p.asked else p.df).attrs
    roles, out = q.get("roles") or {}, []
    off = set(q.get("sourcesNotCounted") or [])
    for x in at.get("not_numbers") or []:
        if roles.get(x["column"]) in (None, "ignore", "id") or x.get("table") in off:
            continue
        of = f" ({stem(x['table'])})" if x.get("table") else ""
        out.append(said("n_text", k=x["n"], column=f"{x['column']}{of}", first=x["first"], row=x["row"]))
    twice = at.get("twice_in") or ([at["twice"]] if at.get("twice") else [])
    for x in twice:
        if x.get("table") not in off or not x.get("table"):
            out.append(said("n_twice_in", k=x["n"], row=x["row"], of=x["of"], table=stem(x["table"])) if x.get("table") else said("n_twice", k=x["n"], row=x["row"], of=x["of"]))
    if p.asked:                                       # edits of single runs, kept by a row that may have moved
        out += [said(code, **args) for code, args in said_of(*p.asked)]
    return out
