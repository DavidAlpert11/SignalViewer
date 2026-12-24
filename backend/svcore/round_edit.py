"""RN-2: the round that is about to be sent, as a table of its runs that can be changed by hand (the owner, 2026-12-23:
"once I define what to run, show a table of the parameters that are about to run in the round, and maybe let the user
edit it"). The round itself is proposed by svcore/loop.py (`upcoming`: nothing written); here are the changes the user
made to it - kept in the study file as `next.edited_runs`:

    {"round": 2, "proposal": "<fingerprint>", "set": {"9": {"azimuth": 42}}, "off": [12], "add": [{"values": {...}}]}

by the run's number ({{run_index}}), the columns by their common names. They belong to one round and to the proposal
they were made on: when either is another, they are not used (the page says so), and a round that is sent drops them.
The envelope does not change; the next rounds learn from the results as from any others."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import ran_before
from svcore import study as studies

KEY = "edited_runs"
EDIT_CAP = 2000                      # a bigger round is shown and sent as proposed, not edited run by run
BUILD_CAP = 20000                    # the runs of a round listed for the table; a bigger one: its first runs
TABLE, RUN, COMMAND = "table", "run", "command"          # the CSV's own columns, beside the inputs


@dataclass
class Row:
    """One run of the round: the proposed one with the user's changes, or one added by hand."""
    n: int
    table: str
    values: Dict[str, Any]                                  # by the columns' common names
    reason: str = "manual"
    changed: List[str] = field(default_factory=list)
    was: Dict[str, Any] = field(default_factory=dict)       # the changed ones, as proposed
    added: bool = False
    off: bool = False
    ran: Optional[int] = None                               # K7: it came back in this round, which is not counted: off until ticked
    problem: Optional[Dict[str, Any]] = None                # {code: empty | number | whole | same, column, value, other}


def block(s: studies.Study) -> Optional[Dict[str, Any]]:
    v = s.next.extra.get(KEY)
    return v if isinstance(v, dict) and (v.get("set") or v.get("off") or v.get("on") or v.get("add")) else None


def _names(s: studies.Study, table: str) -> Dict[str, str]:
    """A table's own column name -> the study's."""
    t = next((x for x in s.tables if x.id == table), None)
    return dict(t.rename) if t else {}


def plain(v: Any) -> Any:
    return v.item() if isinstance(v, np.generic) else v


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _same_key(table: str, values: Dict[str, Any]) -> Any:
    return table, tuple(sorted((n, repr(round(float(v), 9)) if _number(v) else repr(v)) for n, v in values.items() if v is not None))


def fingerprint(k: int, runs: Sequence[studies.Proposal], total: int) -> str:
    """What was proposed: the round's number and its runs' values (never the study's name or anything of the runs' ids)."""
    h = hashlib.sha1(f"{k}|{total}".encode())
    for p in runs:
        h.update(repr(_same_key(p.table, {n: plain(v) for n, v in p.values.items()})).encode("utf-8"))
    return h.hexdigest()[:12]


def columns(s: studies.Study, runs: Sequence[studies.Proposal]) -> List[Dict[str, Any]]:
    """The round's input columns by their common names, in the order the runs hold them; numeric: every proposed value is
    a number (a word is then refused); blank: some run has none (an input of another branch of the design choices)."""
    from svcore import montecarlo
    mc = montecarlo.settings(s)
    out: Dict[str, Dict[str, Any]] = {}
    of: Dict[str, set] = {}
    maps = {t.id: _names(s, t.id) for t in s.tables}
    for p in runs:
        of.setdefault(p.table, set())
        for own, v in p.values.items():
            name = maps.get(p.table, {}).get(own, own)
            c = out.setdefault(name, {"name": name, "numeric": True, "blank": False, "seed": mc is not None and name == mc.column})
            of[p.table].add(name)
            if v is None:
                c["blank"] = True
            elif not _number(plain(v)):
                c["numeric"] = False
    for c in out.values():                                  # an input only some of the tables have
        c["tables"] = [t for t, names in of.items() if c["name"] in names]
    return list(out.values())


def fits(s: studies.Study, k: int, proposal: str) -> bool:
    b = block(s)
    return bool(b and b.get("round") == k and b.get("proposal") == proposal)


def rows(s: studies.Study, runs: Sequence[studies.Proposal], edits: Optional[Dict[str, Any]]) -> List[Row]:
    """The round's runs with the changes in them, each checked."""
    maps = {t.id: _names(s, t.id) for t in s.tables}
    out = [Row(n=studies.run_index(p) or i + 1, table=p.table, reason=p.reason,
               values={maps.get(p.table, {}).get(own, own): plain(v) for own, v in p.values.items()}, ran=p.extra.get(ran_before.MARK)) for i, p in enumerate(runs)]
    if not edits:
        for r, p in zip(out, runs):
            r.off = ran_before.held(p)
        return out
    cols = columns(s, runs)
    first = s.tables[0].id if s.tables else ""
    off = {int(x) for x in edits.get("off") or [] if _number(x)}
    on = {int(x) for x in edits.get("on") or [] if _number(x)}
    off |= {r.n for r, p in zip(out, runs) if ran_before.held(p) and r.n not in on}
    change = edits["set"] if isinstance(edits.get("set"), dict) else {}
    for r in out:
        for c, v in (change.get(str(r.n)) or {}).items():
            if c in r.values and r.values[c] != v:
                r.was[c] = r.values[c]
                r.values[c] = v
                r.changed.append(c)
    n = max((r.n for r in out), default=0)
    for a in edits.get("add") or []:
        n += 1
        if isinstance(a, dict):
            t = str(a.get("table") or first)
            given: Dict[str, Any] = a["values"] if isinstance(a.get("values"), dict) else {}
            out.append(Row(n=n, table=t, added=True, values={c["name"]: plain(given.get(c["name"])) for c in cols if t in c["tables"]}))
    by = {c["name"]: c for c in cols}
    seen: Dict[Any, Row] = {}
    for r in out:
        r.off = r.n in off
        if r.off:
            continue
        if r.changed or r.added:
            r.problem = _check(r, by)
            if not r.problem:                               # a number as the proposed ones are (a seed stays whole)
                r.values = {c: (int(v) if by[c]["seed"] else float(v)) if c in by and by[c]["numeric"] and v is not None else v
                            for c, v in r.values.items()}
        key = _same_key(r.table, r.values)
        was = seen.setdefault(key, r)
        if was is not r and not r.problem and (r.changed or r.added or was.changed or was.added):
            r.problem = {"code": "same", "other": was.n}
    return out


def _check(r: Row, by: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for c, v in r.values.items():
        col = by.get(c)
        if v is None or (isinstance(v, str) and not v.strip()):
            if not (col and col["blank"]) or (c in r.changed):
                return {"code": "empty", "column": c}
        elif col and col["numeric"] and not (_number(v) and math.isfinite(v)):
            return {"code": "number", "column": c, "value": str(v)}
        elif col and col["seed"] and (not float(v).is_integer() or v < 0):
            return {"code": "whole", "column": c, "value": str(v)}
    return None


def said(r: Row) -> str:
    """A run's problem in words (the page has its own, in its language)."""
    p = r.problem or {}
    return {"empty": f"Run {r.n}: {p.get('column')} has no value.",
            "number": f"Run {r.n}: {p.get('column')} takes a number, not '{p.get('value')}'.",
            "whole": f"Run {r.n}: {p.get('column')} is a seed - a whole number, not '{p.get('value')}'.",
            "same": f"Run {r.n} is the same as run {p.get('other')}: change a value, or untick one of them."}.get(str(p.get("code")), "")


def refuse(rs: Sequence[Row]) -> None:
    from svcore.launcher import LauncherError
    bad = [said(r) for r in rs if r.problem]
    if bad:
        raise LauncherError(" ".join(bad[:5]) + (f" ({len(bad)} runs in all.)" if len(bad) > 5 else ""))
    if not any(not r.off for r in rs) and rs and all(r.ran is not None for r in rs):
        raise LauncherError(f"These combinations came back in round {', '.join(str(k) for k in sorted({r.ran for r in rs if r.ran}))}, which is not counted: "
                            "count it again, or tick the runs to run them again.")
    if not any(not r.off for r in rs):
        raise LauncherError("No run is ticked: tick at least one run of the round, or go back to the proposal.")


def counts(rs: Sequence[Row]) -> Dict[str, int]:
    return {"changed": sum(1 for r in rs if r.changed and not r.off), "added": sum(1 for r in rs if r.added and not r.off),
            "off": sum(1 for r in rs if r.off and r.ran is None)}


def proposals(s: studies.Study, k: int, rs: Sequence[Row], everyone: bool = False) -> List[studies.Proposal]:
    """The runs as the study's history holds them (under each table's own column names), the unticked ones left out."""
    from svcore import next_sets
    own = {t.id: {c: o for o, c in t.rename.items()} for t in s.tables}
    out = []
    for r in rs:
        if r.off and not everyone:
            continue
        vals = {own.get(r.table, {}).get(c, c): v for c, v in r.values.items()}
        out.append(studies.Proposal(run_id=next_sets.run_id(s.name, k, r.table, vals), table=r.table, values=vals, state="pending",
                                    reason="manual" if r.changed or r.added else r.reason, extra={"run_index": r.n}))
    return out


def exact_rows(s: studies.Study, given: Sequence[Any], template: Sequence[studies.Proposal]) -> List[Row]:
    """An exact list of runs ({table, values} each, `manual: {"runs": [...]}`), checked as the table's rows are.
    template: some runs of the study, for the columns a run must have."""
    from svcore.launcher import LauncherError
    if not given:
        raise LauncherError("No run was given for the round.")
    ids = {t.id for t in s.tables}
    known = {c["name"] for c in columns(s, template)}
    for i, g in enumerate(given):
        if not isinstance(g, dict) or not isinstance(g.get("values"), dict):
            raise LauncherError(f"Run {i + 1} of the list is not {{table, values}}: {g!r}.")
        if g.get("table") and g["table"] not in ids:
            raise LauncherError(f"Run {i + 1}: the study has no table {g['table']} (its tables: {', '.join(sorted(ids))}).")
        extra = [c for c in g["values"] if c not in known]
        if extra:
            raise LauncherError(f"Run {i + 1}: {', '.join(extra)} is no input of this study ({', '.join(sorted(known))}).")
    off = [studies.run_index(p) or i + 1 for i, p in enumerate(template)]
    out = [r for r in rows(s, template, {"off": off, "add": list(given)}) if r.added]
    first = max(studies.run_index(p) or i + 1 for i, p in enumerate(template)) + 1
    for r in out:                                           # numbered as a round of their own
        r.n += min(off) - first
        if r.problem and r.problem.get("other"):
            r.problem["other"] += min(off) - first
    return out


# ------------------------------------------------------------------ the table as a file

def export_csv(rs: Sequence[Row], cols: Sequence[str], tables: bool, commands: Optional[Dict[int, str]] = None) -> str:
    """The runs that will be sent: their number, (the table,) the inputs, the whole command of each (H5: to run or check by
    hand). Read again by `import_csv`, the command not."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    say = commands if commands and COMMAND not in cols else None
    w.writerow([RUN, *([TABLE] if tables else []), *cols, *([COMMAND] if say else [])])
    for r in rs:
        if not r.off:
            w.writerow([r.n, *([r.table] if tables else []), *("" if r.values.get(c) is None else _text(r.values[c]) for c in cols),
                        *([say.get(r.n, "")] if say else [])])
    return out.getvalue()


def _text(v: Any) -> str:
    return repr(int(v)) if isinstance(v, float) and v.is_integer() and abs(v) < 1e15 else str(v)


def typed(text: str) -> Any:
    t = text.strip()
    if not t:
        return None
    try:
        v = float(t)
    except ValueError:
        return t
    return int(v) if v.is_integer() and "." not in t and "e" not in t.lower() and abs(v) < 1e15 else v


def import_csv(s: studies.Study, k: int, proposal: str, runs: Sequence[studies.Proposal], text: str) -> Dict[str, Any]:
    """A CSV of runs as changes to the proposed round (`next.edited_runs`): a row with a run's number is that run, one
    without is a new run; a file without a `run` column goes by its order. The proposed runs it does not hold are
    unticked. An unknown or missing column, a short row: refused with its line."""
    from svcore.launcher import LauncherError
    head = text.lstrip("\ufeff").split("\n", 1)[0]
    delim = max(",;\t", key=head.count)
    lines = [(i + 1, x) for i, x in enumerate(csv.reader(io.StringIO(text.lstrip("\ufeff")), delimiter=delim))]
    lines = [(i, x) for i, x in lines if any(c.strip() for c in x)]
    if len(lines) < 2:
        raise LauncherError("The file has no runs: its first line names the columns, then one line per run.")
    at, names = lines[0][0], [x.strip() for x in lines[0][1]]
    base = rows(s, runs, None)
    cols = columns(s, runs)
    want = [c["name"] for c in cols]
    low = {c.lower(): c for c in want}
    use = [n if n in want else low.get(n.lower(), n) for n in names]
    # the file's own columns, unless an input has that name
    is_run = [i for i, n in enumerate(use) if n.lower() == RUN and n not in want]
    is_table = [i for i, n in enumerate(use) if n.lower() == TABLE and n not in want]
    is_said = [i for i, n in enumerate(use) if n.lower() == COMMAND and n not in want]      # (made from the values: not read)
    unknown = [n for i, n in enumerate(use) if n not in want and i not in is_run + is_table + is_said]
    if unknown:
        raise LauncherError(f"Line {at}: {', '.join(x or '(an empty name)' for x in unknown)} is no input of this study. "
                            f"Its inputs: {', '.join(want)}.")
    missing = [c for c in want if c not in use]
    if missing:
        raise LauncherError(f"Line {at}: there is no column {', '.join(missing)}. The file needs one for each input: {', '.join(want)}.")
    twice = [n for n in want if use.count(n) > 1]
    if twice:
        raise LauncherError(f"Line {at}: the column {twice[0]} is there twice.")
    if len(lines) - 1 > EDIT_CAP:
        raise LauncherError(f"The file has {len(lines) - 1} runs; at most {EDIT_CAP} can be listed by hand. Change the envelope instead.")
    ids = [t.id for t in s.tables]
    by_n = {r.n: r for r in base}
    left = dict(by_n)
    here: List[int] = []
    change: Dict[str, Dict[str, Any]] = {}
    add: List[Dict[str, Any]] = []
    for i, (line, cells) in enumerate(lines[1:]):
        if len(cells) != len(names):
            raise LauncherError(f"Line {line} has {len(cells)} values and the first line names {len(names)} columns.")
        vals = {n: typed(cells[j]) for j, n in enumerate(use) if n in want}
        table = cells[is_table[0]].strip() if is_table else ""
        if table and table not in ids:
            raise LauncherError(f"Line {line}: the study has no table {table} (its tables: {', '.join(ids)}).")
        n = typed(cells[is_run[0]]) if is_run else base[i].n if i < len(base) else None
        r = left.pop(n, None) if isinstance(n, int) else None
        if r is None or (table and table != r.table):
            if r is not None:
                left[r.n] = r
            add.append({**({"table": table} if table else {}), "values": vals})
            continue
        if r.ran is not None:                               # in the file: wanted
            here.append(r.n)
        diff = {c: v for c, v in vals.items() if c in r.values and r.values[c] != v}
        if diff:
            change[str(r.n)] = diff
    out: Dict[str, Any] = {"round": k, "proposal": proposal}
    if change:
        out["set"] = change
    left = {n: r for n, r in left.items() if r.ran is None}          # (those are off by themselves)
    if left:
        out["off"] = sorted(left)
    if here:
        out["on"] = sorted(here)
    if add:
        out["add"] = add
    return out


def as_json(rs: Sequence[Row]) -> List[Dict[str, Any]]:
    return [{"n": r.n, "table": r.table, "values": r.values, **({"changed": r.changed, "was": r.was} if r.changed else {}), **({"added": True} if r.added else {}),
             **({"off": True} if r.off else {}), **({"ran": r.ran} if r.ran is not None else {}), **({"problem": r.problem} if r.problem else {})} for r in rs]


def key_of(d: Dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(d, sort_keys=True, default=str).encode("utf-8")).hexdigest()
