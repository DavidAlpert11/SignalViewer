"""IV8: the command line's `parted` (where two runs parted) and `changed` (what changed between two moments) - the app's
own analyses (svcore/investigate_runs.py, the functions /api/divergence and /api/firstchange call) on files read here,
a table for people and, with --json, a results document (docs/results.schema.json: one row per signal, observations
only, and the analysis itself under "investigation").

Earlier is a candidate, not a cause: where two runs parted shows how a change spread, not what caused it."""
import contextlib
import os
import re
import shlex
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.store import Store
from svcore import verdicts as vd
from svcore.investigate_runs import ChangedRequest, PartedRequest, RequestError, what_changed, where_parted

from . import Recording, explore

CAVEAT = "Earlier is a candidate, not a cause: where they parted shows how a change spread, not what caused it."
CAVEAT_CHANGED = "Earlier is a candidate, not a cause: what moved first is where to look, not proof of what caused it."
PICTURE = ("heat", "sparkA", "sparkB", "spark")      # the screen's pictures: not in the command line's answer


def open_files(paths: Sequence[str]) -> Tuple[Store, List[Recording]]:
    """The files in one store (as the app holds them: each with its own run id), the readers' words on stderr."""
    st = Store()
    recs = []
    with contextlib.redirect_stdout(sys.stderr):
        for p in paths:
            recs.append(Recording(st, st.open_file(p).id))
    return st, recs


def _names(recs: Sequence[Recording], text: Optional[str]) -> List[str]:
    """--signals as the first file's names (the unit may be left out, globs)."""
    return explore.resolve(recs[0], explore.split_names(text)) if text else []


def _quiet(x: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in x.items() if k not in PICTURE}


def _words(code: Any) -> str:
    """A code of the answer for people, whatever its value: "constantDiffers" -> "constant differs"."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(code)).lower()


def _t(v: Optional[float]) -> str:
    return "-" if v is None else f"{v:.6g} s"


def _num(v: Optional[float]) -> str:
    return "-" if v is None else f"{v:.4g}"


def _table(head: Sequence[str], rows: Sequence[Sequence[str]], indent: str = "  ") -> List[str]:
    w = [max(len(str(r[i])) for r in [head, *rows]) for i in range(len(head))]
    return [indent + "  ".join(str(c).ljust(w[i]) for i, c in enumerate(r)).rstrip() for r in [head, *rows]]


def _doc(kind: str, paths: Sequence[str], rows: List[Dict[str, Any]], settings: Dict[str, Any], command: str,
         investigation: Dict[str, Any]) -> Dict[str, Any]:
    from app.version import __version__
    doc = vd.results_doc(rows, vd.configuration(list(paths), __version__, settings={"analysis": kind, **settings}), command)
    doc["opening"] = []
    doc["investigation"] = {"kind": kind, "caveat": CAVEAT if kind == "parted" else CAVEAT_CHANGED, **investigation}
    return explore.jsonable(doc)


def _command(cmd: str, args: Sequence[str], flags: Dict[str, Any]) -> str:
    out = ["signalviewer-cli", cmd, *args]
    for k, v in flags.items():
        if v is None or v is False:
            continue
        out += [k] if v is True else [k, str(v)]
    return " ".join(shlex.quote(str(x)) for x in out)


# ------------------------------------------------------------------ parted
def parted(a) -> Tuple[int, Dict[str, Any], List[str]]:
    """(exit code, the results document, the table's lines). Exit 0: something parted in the range; 3: nothing did."""
    if a.align == "state" and not a.state:
        raise RequestError("--align state needs --state NAME: the state signal both runs are counted from.")
    st, (ra, rb) = open_files([a.a, a.b])
    span = a.t0 is not None or a.t1 is not None
    req = PartedRequest(runsA=[ra._id], runsB=[rb._id], align=a.align, state=a.state, alignSignal=a.align_signal,
                        range="span" if span else "event" if a.event is not None else "whole",
                        t0=float("-inf") if span and a.t0 is None else a.t0,
                        t1=float("inf") if span and a.t1 is None else a.t1,
                        event=a.event, signals=_names([ra, rb], a.signals), floor=a.ignore_below or 0.0)
    res = where_parted(st._source(), req)
    for key in ("ranked", "already", "same"):
        res[key] = [_quiet({k: v for k, v in x.items() if k not in ("idA", "idB")}) for x in res[key]]
    pair = f"{ra.name} vs {rb.name}"
    rows = []
    for key, verdict in (("ranked", vd.FAIL), ("already", vd.FAIL), ("same", vd.PASS)):
        for x in res[key]:
            pk = x.get("peak") or {}
            d = abs(pk["d"]) if pk.get("d") is not None else None
            rows.append(vd.row(f"where they parted · {x['name']}", verdict, run=pair, signal=x["name"], kind="parted",
                               measured=d, limit=x.get("threshold"),
                               margin=None if d is None or x.get("threshold") is None else x["threshold"] - d,
                               at=x.get("t", pk.get("t")), rule="|A - B| within its threshold",
                               reason="already apart at the span's start" if key == "already" else ""))
    inv = {"a": {"file": a.a, "name": ra.name}, "b": {"file": a.b, "name": rb.name}, "asked": req.signals,
           **{k: v for k, v in res.items() if k not in ("runsA", "runsB", "cols", "heatScale")}}
    settings = {"align": a.align, "state": a.state, "alignSignal": a.align_signal, "from": a.t0, "to": a.t1,
                "event": a.event, "signals": a.signals, "ignoreBelow": a.ignore_below}
    command = _command("parted", [a.a, a.b], {"--align": a.align if a.align != "start" else None, "--state": a.state,
                                               "--align-signal": a.align_signal, "--from": a.t0, "--to": a.t1,
                                               "--event": a.event, "--signals": a.signals, "--ignore-below": a.ignore_below})
    doc = _doc("parted", [a.a, a.b], rows, settings, command, inv)
    return (0 if res["ranked"] else 3), doc, parted_lines(doc["investigation"])


def _when(x: Dict[str, Any]) -> str:
    u = x.get("tUncertainty") or 0
    return f"about {x['t']:.6g} s (± {u:.2g} s)" if u > 0 else _t(x["t"])


def _follows(x: Dict[str, Any]) -> str:
    f = x.get("follows")
    if not f:
        return "-"
    return f"{f['name']}, {f['lag']:.3g} s later" if f.get("lag") is not None else f"{f['name']} (the order only)"


def parted_lines(inv: Dict[str, Any]) -> List[str]:
    """The table for people: what differs in the inputs, the ranking, then what stayed the same and what was left out."""
    r = inv["range"]
    how = {"start": "lined up from each one's start", "aligned": "lined up as the files' times say",
           "state": f"lined up from the start of {(inv.get('state') or {}).get('name')}",
           "auto": f"lined up by matching {inv.get('alignSignal')}"}.get(inv["align"], inv["align"])
    shift = f", A moved by {-inv['shift']:.6g} s" if inv.get("shift") else ""
    rng = {"whole": "the whole overlap", "span": "the span", "event": "up to the event"}.get(r["kind"], r["kind"])
    out = [f"Where {inv['a']['name']} (A) and {inv['b']['name']} (B) parted - {how}{shift}; {rng}: "
           f"{r['t0']:.6g} .. {r['t1']:.6g} s (B's time)", CAVEAT, ""]
    differs = [x for x in inv["skipped"] if x.get("skip") == "constantDiffers"]
    out.append("What differs in the inputs:")
    if differs:
        out += _table(["constant", "A", "B"], [[x["name"], _num(x.get("a")), _num(x.get("b"))] for x in differs])
    else:
        out.append("  no constant differs" + (" among the signals asked (--signals)" if inv.get("asked") else ""))
    for side, key in (("A", "onlyA"), ("B", "onlyB")):
        if inv[key]:
            names = ", ".join(inv[key][:8]) + (f", ... ({len(inv[key])} in all)" if len(inv[key]) > 8 else "")
            out.append(f"  only in {side}: {names}")
    out.append("")
    ranked = inv["ranked"]
    groups = inv.get("groups") or []
    if ranked:
        out.append(f"Parted, earliest first ({len(ranked)}; a tie = the same letter: their order cannot be told):")
        tie = {}
        letters = iter("abcdefghijklmnopqrstuvwxyz")
        for g in groups:
            if len(g["names"]) > 1:
                ch = next(letters, "*")
                for n in g["names"]:
                    tie[n] = ch
        rows = [[str(i + 1), tie.get(x["name"], ""), x["name"], _when(x),
                 f"{_num((x.get('peak') or {}).get('d'))} at {_t((x.get('peak') or {}).get('t'))}",
                 f"{_words(x.get('regime', '-'))}, {_words(x.get('by', '-'))}", _words(x.get("thresholdFrom", "-")), _follows(x)]
                for i, x in enumerate(ranked)]
        out += _table(["#", "tie", "signal", "parted at", "largest A - B", "how found", "threshold from", "follows"], rows)
    else:
        out.append("Nothing parted in the range: every signal compared stayed within its threshold.")
    if inv["already"]:
        out += ["", f"Already different at the span's start ({len(inv['already'])}):"]
        out += [f"  {x['name']}  (parted {_when(x)})" for x in inv["already"]]
    out.append("")
    same = [x["name"] for x in inv["same"]]
    out.append(f"The same in the range ({len(same)}): {', '.join(same) if same else 'none'}")
    left = inv["skipped"]
    if left:
        out.append(f"Left out ({len(left)}): " + ", ".join(f"{x['name']} ({_words(x['skip'])})" for x in left))
    if inv.get("nodata"):
        out.append(f"No samples together in the range ({len(inv['nodata'])}): {', '.join(inv['nodata'])}")
    return out


# ------------------------------------------------------------------ changed
def changed(a) -> Tuple[int, Dict[str, Any], List[str]]:
    """(exit code, the results document, the table's lines). Exit 0: something changed; 3: nothing did."""
    paths = [a.file] + ([a.compare] if a.compare else [])
    st, recs = open_files(paths)
    rid = recs[0]._id
    sigs = [f"{rid}/{n}" for n in _names(recs, a.signals)]
    other = [recs[1]._id] if a.compare else []
    req = ChangedRequest(a=a.t0, b=a.t1, sigs=sigs, runs=[] if sigs else [rid], recording=[rid], compare=other,
                         align="state" if a.state else "start", state=a.state)
    res = what_changed(st._source(), req)
    if res["noRoom"]:
        raise RequestError(f"Nothing in {recs[0].name} before {a.t0:g} s to learn each signal's usual level from: "
                           "put --from later, after the recording has run a while.")
    names = {x["id"]: x["name"] for x in res["items"]}
    items = [_quiet({k: v for k, v in x.items() if k != "id"}) for x in res["items"]]
    live = [x for x in items if x["status"] == "changed" and not x.get("skip")]
    rows = []
    k = max(1.0, req.k)
    for x in items:
        if x["status"] not in ("changed", "same") or x.get("skip"):
            continue
        s = x.get("strength")
        rows.append(vd.row(f"what changed · {x['name']}", vd.FAIL if x["status"] == "changed" else vd.PASS,
                           run=recs[0].name, signal=x["name"], kind="changed", measured=s, unit="x noise", limit=k,
                           margin=None if s is None else k - s, at=x.get("t"),
                           rule=f"within {k:g} x its usual noise"))
    cmp = res.get("compared")
    if cmp:
        cmp = {**{k2: v for k2, v in cmp.items() if k2 != "runs"}, "file": a.compare, "name": recs[1].name,
               "items": {n: {k2: v for k2, v in c.items() if k2 != "id"} for n, c in cmp["items"].items()}}
    inv = {"file": a.file, "name": recs[0].name, "from": a.t0, "to": a.t1, "base": res["base"], "items": items,
           "clusters": [{**c, "names": [names.get(i, i) for i in c["ids"]], "first": names.get(c["first"], c["first"])}
                        for c in res["clusters"]],
           "event": names.get(res["event"], res["event"]) if res.get("event") else None,
           "chain": {"nodes": [{**n, "name": names.get(n["id"], n["id"])} for n in res["chain"]["nodes"]],
                     "edges": [{**e, "a": names.get(e["a"], e["a"]), "b": names.get(e["b"], e["b"])} for e in res["chain"]["edges"]]},
           "skipped": res["skipped"], "weights": res["weights"], "compared": cmp}
    for c in inv["clusters"]:
        c.pop("ids", None)
    for n in inv["chain"]["nodes"]:
        n.pop("id", None)
        n["cluster"] = names.get(n.get("cluster"), n.get("cluster"))
    settings = {"from": a.t0, "to": a.t1, "compare": os.path.basename(a.compare) if a.compare else None,
                "state": a.state, "signals": a.signals}
    command = _command("changed", [a.file], {"--from": a.t0, "--to": a.t1, "--compare": a.compare, "--state": a.state,
                                             "--signals": a.signals})
    doc = _doc("changed", paths, rows, settings, command, inv)
    return (0 if live else 3), doc, changed_lines(doc["investigation"])


def changed_lines(inv: Dict[str, Any]) -> List[str]:
    """The table for people: the signals that changed, earliest first, then the compared file's column."""
    b0, b1 = inv["base"]
    out = [f"What changed in {inv['name']} between {inv['from']:.6g} and {inv['to']:.6g} s - each signal against its "
           f"own usual level before ({b0:.6g} .. {b1:.6g} s)", CAVEAT_CHANGED, ""]
    live = [x for x in inv["items"] if x["status"] == "changed" and not x.get("skip")]
    cmp = inv.get("compared")
    if live:
        out.append(f"Changed, earliest first ({len(live)}):")
        head = ["#", "signal", "changed at", "from --from", "direction", "stays", "strength"]
        if cmp and cmp.get("items"):
            head.append(f"in {cmp['name']}")
        rows = []
        for i, x in enumerate(live):
            r = [str(i + 1), x["name"], _t(x.get("t")), f"{x['rel']:+.3g} s" if x.get("rel") is not None else "-",
                 "up" if x.get("up") else "down", f"{100 * x.get('stay', 0):.0f} %",
                 f"{x.get('strength', 0):.3g} x noise"]
            if cmp and cmp.get("items"):
                c = cmp["items"].get(x["name"]) or {"status": "missing"}
                r.append(f"changed at {_t(c.get('t'))}" if c["status"] == "changed" else str(c["status"]))
            rows.append(r)
        out += _table(head, rows)
    else:
        out.append("Nothing changed: every signal stayed within its usual level.")
    if cmp is not None and not cmp.get("items"):
        out.append(f"{cmp['name']} could not be lined up ({cmp.get('why', '')}): its column is left out.")
    elif cmp:
        out.append(f"{cmp['name']}: the same analysis against its own usual level, lined up "
                   f"{'from the start' if cmp['align'] == 'start' else 'by ' + str((cmp.get('state') or {}).get('name'))} "
                   f"(its time = this one's + {cmp['shift']:.6g} s).")
    same = [x["name"] for x in inv["items"] if x["status"] == "same" and not x.get("skip")]
    out += ["", f"The same ({len(same)}): {', '.join(same) if same else 'none'}"]
    if inv["skipped"]:
        out.append("Left out: " + ", ".join(f"{n} {_words(k)}" for k, n in inv["skipped"].items()))
    nodata = [x["name"] for x in inv["items"] if x["status"] == "nodata"]
    if nodata:
        out.append(f"No samples around the moment ({len(nodata)}): {', '.join(nodata)}")
    return out
