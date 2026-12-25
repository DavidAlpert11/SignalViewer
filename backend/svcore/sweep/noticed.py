"""What was noticed in a table when it was read, for as long as it is so: the cells that are no numbers, the rows that are there twice, the title,
the units and the totals that are no runs, by the rows of the file as a spreadsheet counts them. Said by Results (at the side) and by the report, each once."""
from typing import Any, Dict, List, Optional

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
        out += [said("n_total", k=x["totals"]["n"], row=x["totals"]["row"], first=x["totals"]["first"], **w)] if x.get("totals") else []
        if x.get("commas") and (roles is None or roles.get(x["commas"]["column"]) not in (None, "ignore", "id")):
            out.append(said("n_commas_dec" if x["commas"]["as"] == "," else "n_commas_tho", cell=x["commas"]["cell"], columns=[x["commas"]["column"]], **w))
        out += [said("n_unit_cells", column=y["column"], cell=y["cell"], **w) if y.get("cell") else said("n_words_all", column=y["column"], of=y["of"], **w) if not y["n"] else said("n_words", column=y["column"], n=y["n"], of=y["of"], **w) for y in x.get("words") or []]
        if (x.get("blanks") or {}).get("columns"):
            out.append(said("n_blanks", k=x["blanks"]["cells"], columns=x["blanks"]["columns"], **w))
        out += [said("n_filled", k=x["filled"]["cells"], columns=x["filled"]["columns"], **w)] if x.get("filled") else []
    return out


def noticed(p: Prepared, q: Dict[str, Any]) -> List[Dict[str, Any]]:
    at = (p.asked[0] if p.asked else p.df).attrs
    roles, out = q.get("roles") or {}, []
    off = {str(x) for x in q.get("sources_not_counted") or []}
    out += layout_said(at, off, roles)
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
