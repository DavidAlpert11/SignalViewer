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

import numpy as np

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
                        event=a.event, signals=_names([ra, rb], a.signals), floor=a.ignore_below or 0.0,
                        reference=a.reference)
    if a.plot and os.path.splitext(a.plot)[1].lower() not in (".png", ".svg"):
        raise RequestError(f"--plot {a.plot}: the picture is a .png or an .svg.")
    res = where_parted(st._source(), req)
    picture = parted_plot(st, res, a.plot, max(1, a.plot_top)) if a.plot else None
    for key in ("ranked", "already", "same"):
        res[key] = [_quiet({k: v for k, v in x.items() if k not in ("idA", "idB")}) for x in res[key]]
    pair = f"{ra.name} vs {rb.name}"
    rows = []
    for key, verdict in (("ranked", vd.FAIL), ("already", vd.FAIL), ("same", vd.PASS)):
        for x in res[key]:
            pk = x.get("peak") or {}
            d = abs(pk["d"]) if pk.get("d") is not None else None
            lim = pk.get("threshold", x.get("threshold"))         # the threshold where the largest difference is
            rows.append(vd.row(f"where they parted · {x['name']}", verdict, run=pair, signal=x["name"], kind="parted",
                               measured=d, limit=lim, margin=None if d is None or lim is None else lim - d,
                               at=x.get("t", pk.get("t")), rule="|A - B| within its threshold",
                               reason="already apart at the span's start" if key == "already" else ""))
    inv = {"a": {"file": a.a, "name": ra.name}, "b": {"file": a.b, "name": rb.name},
           **{k: v for k, v in res.items() if k not in ("runsA", "runsB", "cols", "heatScale")},
           **({"plot": picture} if picture else {})}
    settings = {"reference": a.reference, "align": a.align, "state": a.state, "alignSignal": a.align_signal, "from": a.t0, "to": a.t1,
                "event": a.event, "signals": a.signals, "ignoreBelow": a.ignore_below}
    command = _command("parted", [a.a, a.b], {"--align": a.align if a.align != "start" else None, "--state": a.state,
                                               "--align-signal": a.align_signal, "--from": a.t0, "--to": a.t1,
                                               "--event": a.event, "--signals": a.signals, "--ignore-below": a.ignore_below,
                                               "--plot": a.plot, "--plot-top": a.plot_top if a.plot else None,
                                               "--reference": a.reference if a.reference != "A" else None})
    doc = _doc("parted", [a.a, a.b], rows, settings, command, inv)
    return (0 if res["ranked"] else 3), doc, parted_lines(doc["investigation"], bool(a.full_story))


def parted_plot(st: Store, res: Dict[str, Any], path: str, top: int) -> Optional[str]:
    """--plot: the first `top` ranked signals, one row each in the ranking's order - A and B together (A on B's clock),
    and A - B (on both runs' samples, as the analysis) - around the parting time, which is marked (with its uncertainty
    shaded). Drawn by the app's own drawing (the `plot` command's): min / max per pixel, every point counts. None when
    nothing parted (no picture is written)."""
    from app.report import FIG_THEME, _pyplot, draw_axes, figure_bytes, plot_data
    from svcore.divergence import difference
    from . import _COLORS, _PUSHED, _pushed_run
    ranked = [x for x in res["ranked"] if x.get("idA")][:top]      # the attitudes' angle has no series of its own
    if not ranked:
        return None
    shift, r0, r1 = float(res["shift"]), float(res["range"]["t0"]), float(res["range"]["t1"])
    plt = _pyplot()
    th = FIG_THEME["light"]
    fig, axes = plt.subplots(len(ranked), 2, figsize=(13, 2.6 * len(ranked) + 0.6), dpi=110, squeeze=False)
    fig.patch.set_facecolor(th["bg"])
    for i, x in enumerate(ranked):
        t, u = float(x["t"]), float(x.get("tUncertainty") or 0)
        rate = float(x.get("rate") or 0)
        w = max(0.1 * (r1 - r0), 3 * u, 50 / rate if rate > 0 else 0.0)
        rng = [max(r0, t - w), min(r1, t + w)]
        ta, ya = st.signal(x["idA"])
        tb, yb = st.signal(x["idB"])
        ta = np.asarray(ta, dtype=np.float64) - shift
        lo, hi = max(float(ta[0]), float(tb[0])), min(float(ta[-1]), float(tb[-1]))
        _, grid, _, _, d = difference(ta, np.asarray(ya, dtype=np.float64), np.asarray(tb, dtype=np.float64),
                                      np.asarray(yb, dtype=np.float64), lo, hi, x["name"])
        did = st.add_pushed(f"A - B {x['name']}", _pushed_run(f"A - B: {x['name']}", grid, d))[0].id
        pair = [{"id": x["idA"], "label": "A", "color": _COLORS[0], "tOffset": -shift},
                {"id": x["idB"], "label": "B", "color": _COLORS[1]}]
        diff = [{"id": f"{did}/{_PUSHED}", "label": "A - B", "color": _COLORS[2]}]
        for ax, sigs, what in ((axes[i, 0], pair, x["name"]), (axes[i, 1], diff, f"A - B: {x['name']}")):
            draw_axes(ax, plot_data(st, {"mode": "time", "range": rng, "signals": sigs}, for_html=False, points=4000))
            ax.set_xlim(*rng)
            if sigs is diff:
                ax.set_ylabel("A - B", color=th["axis"], fontsize=8)
            if u > 0:
                ax.axvspan(t - u, t + u, color=th["grid"], alpha=0.6, linewidth=0)
            ax.axvline(t, color="#E5534B", linewidth=1.2, linestyle="--")
            for e in res.get("story") or []:              # IV9: the account's other events on this signal, marked
                if e["kind"] != "parted" and x["name"] in e["signals"] and rng[0] <= e["t"] <= rng[1]:
                    ax.axvline(e["t"], color=th["axis"], linewidth=1.0, linestyle=":")
                    ax.annotate(_words(e["kind"]), (e["t"], 1.0), xycoords=("data", "axes fraction"), fontsize=7,
                                color=th["axis"], rotation=90, va="top", ha="right")
            ax.set_title(f"{i + 1}. {what} - parted {_when(x)}", fontsize=9, color=th["fg"], loc="left")
    fig.suptitle("Where they parted (B's time) - earlier is a candidate, not a cause", fontsize=11, weight="bold", color=th["fg"])
    fig.tight_layout()
    data = figure_bytes(fig, "svg" if path.lower().endswith(".svg") else "png")
    with open(path, "wb") as f:
        f.write(data)
    return path


def _note(x: Dict[str, Any]) -> str:
    notes = []
    if x.get("pseudo") == "attitudeAngle":
        notes.append("the two runs' attitudes compared")
    if x.get("artefact"):
        notes.append("an artefact of the angles")
    if x.get("afterCascade"):
        notes.append("after the cascade")
    return "; ".join(notes)


def _when(x: Dict[str, Any]) -> str:
    u = x.get("tUncertainty") or 0
    return f"about {x['t']:.6g} s (± {u:.2g} s)" if u > 0 else _t(x["t"])


def _follows(x: Dict[str, Any]) -> str:
    f = x.get("follows")
    if not f:
        return "-"
    return f"{f['name']}, {f['lag']:.3g} s later" if f.get("lag") is not None else f"{f['name']} (the order only)"


def _bare(name: str) -> str:
    return re.sub(r"\s*\[[^\]]*\]\s*$", "", name)


def _names_said(names: Sequence[str], most: int = 6) -> str:
    said = ", ".join(_bare(n) for n in names[:most])
    return said + (f" and {len(names) - most} more" if len(names) > most else "")


def _at(e: Dict[str, Any]) -> str:
    u = e.get("tUncertainty") or 0
    return f"about {e['t']:.4g} s" if u > 0 else f"{e['t']:.4g} s"


def _said(e: Dict[str, Any], names: Sequence[str], most: int = 6) -> str:
    """Signals for a sentence: a vector's components by their group's label."""
    groups = e.get("vgroups") or []
    inside = {n for g in groups for n in g["names"]}
    rest = [_bare(n) for n in names if n not in inside]
    told = [g["label"] for g in groups] + rest
    said = ", ".join(told[:most])
    return said + (f" and {len(told) - most} more" if len(told) > most else "")


def _after(e: Dict[str, Any], ref: str) -> str:
    """What an event comes after (an order, never a cause)."""
    a = e.get("after")
    if not a:
        return ""
    what = {"parted": "parted", "outside": f"left {ref}'s range", "state": "switched", "limit": "came to rest on its limit",
            "runaway": "ran away", "relation": "stopped tracking", "jump": "jumped", "singular": "became singular",
            "nodata": "lost its data"}.get(a["kind"], _words(a["kind"]))
    return f"; {a['dt']:.3g} s after {_names_said(a['signals'], 2)} {what}"


def story_line(e: Dict[str, Any], ref: str) -> str:
    """One event as a plain sentence (English; the screen and the report make their own from the same numbers)."""
    k, sig = e["kind"], e["signals"]
    oth = "B" if e.get("run") == "A" else "A"
    if k == "parted":
        word = " first" if e.get("first") else ""
        if len(sig) == 1:
            text = f"{_said(e, sig)} parted{word} ({'A above B' if e['up'][0] else 'B above A'})"
        else:
            text = f"{_said(e, sig)} parted{word}, together (their order cannot be told)"
        if e.get("artefact"):
            text += f" - {_names_said(e['artefact'])}: an artefact of the angles"
        if e.get("then"):
            text += "; then " + ", ".join(f"{_said(x, x['signals'], 3)} ({x['t']:.4g} s)" for x in e["then"][:4])
            text += f" and {len(e['then']) - 4} more" if len(e["then"]) > 4 else ""
        return text
    if k == "outside":
        lo, hi = e["refRange"]
        back = f", back inside at {e['back']:.4g} s" if e.get("back") is not None else ""
        return (f"{_said(e, sig)} left everything {ref} did: {e['value']:.4g} ({ref} stayed within {lo:.4g} .. {hi:.4g}); "
                f"at most {e['extreme']:.4g}, {100 * e['beyond']:.0f} % of {ref}'s range beyond it{back}{_after(e, ref)}")
    if k == "limit":
        until = f"until {e['until']:.4g} s" if e.get("until") is not None else "to the end"
        return (f"{_names_said(sig)} rests on its {e['side']} limit {e['value']:.4g} in {e['run']} only ({until})"
                f"{_after(e, ref)}")
    if k == "singular":
        tr = e["triple"]
        return (f"{_bare(tr['roll'])}, {_bare(tr['pitch'])}, {_bare(tr['yaw'])}: the angles are singular here in {e['run']} "
                f"({_bare(tr['pitch'])} {e['value']:.4g} deg, within {e['margin']:g} of 90) - {_bare(tr['roll'])} and "
                f"{_bare(tr['yaw'])} are not defined; their differences from here on are an artefact"
                + "".join(f" ({_names_said(x['signals'])} {'jumped' if x['kind'] == 'jump' else 'parted'} at {x['t']:.4g} s: "
                          "that artefact)" for x in e.get("artefacts") or []))
    if k == "nodata":
        what = "not a number" if e.get("cause") == "nan" else "no more samples"
        return f"{_names_said(sig)}: {what} in {e['run']} from here, while {oth} has them"
    if k == "ends":
        return f"{e['run']} ends here, {e['by']:.3g} s before {oth}"
    if k == "state":
        val = {"A": e.get("textA") or _num(e.get("a")), "B": e.get("textB") or _num(e.get("b"))}
        run = e.get("run", "B")
        o = "A" if run == "B" else "B"
        text = (f"{_names_said(sig, 3)} {'is' if len(sig) == 1 else 'are'} {val[run]} in {run} from here, where {o} has {val[o]}"
                + (" - the first parting" if e.get("first") else ""))
        if e.get("otherSwitch") is not None:
            lag = e["lag"]
            text += f" ({o} switches to it at {e['otherSwitch']:.4g} s, {abs(lag):.3g} s {'later' if lag > 0 else 'earlier'})"
        else:
            text += f" ({o} does not take this value then)"
        if e.get("back") is not None:
            text += f"; the same again from {e['back']:.4g} s"
        sch = e.get("scheduledBy")
        if sch:
            at = sorted({round(lv["at"], 3) for lv in sch["levels"]})
            text += f"; it switches when {_bare(sch['name'])} crosses {', '.join(f'{x:.4g}' for x in at)} in both runs"
        return text + _after(e, ref)
    if k == "relation":
        a, b = (_bare(n) for n in sig[:2])
        lo, hi = e["refRange"]
        also = [f"{_bare(p[0])} / {_bare(p[1])}" for p in (e.get("pairs") or [])[1:]]
        return (f"{a} no longer tracks {b} in {e['run']}: {a} - {b} = {e['value']:.4g}, where {ref} kept it within "
                f"{lo:.3g} .. {hi:.3g}" + (f" (also {', '.join(also[:3])}{' and more' if len(also) > 3 else ''})" if also else "")
                + _after(e, ref))
    if k == "jump":
        more = f" ({_names_said(sig[1:], 4)} with it)" if len(sig) > 1 else ""
        return (f"{_bare(sig[0])} jumps in {e['run']} only: {e['from']:.4g} -> {e['to']:.4g} in one sample ({ref}'s "
                f"largest step {e['refMaxStep']:.3g}){more}{_after(e, ref)}")
    if k == "runaway":
        return (f"{_bare(sig[0])}: A - B runs away, doubling every {e['doubling']:.2g} s ({e['run']} moves away)"
                f"{_after(e, ref)}")
    if k == "cascade":
        return (f"{e['count']} of {e['of']} signals not yet apart part within {e['window']:.2g} s: the cascade - what "
                f"parts after it is a consequence")
    return f"{_names_said(sig)}: {_words(k)}"                          # a kind added later: said by its name


def story_lines(inv: Dict[str, Any], full: bool = False) -> List[str]:
    """*Where to look first* and *What happened, in order*: the brief account (or the full one)."""
    st = inv.get("story") or []
    if not st:
        return []
    ref = inv.get("reference", "A")
    lf = inv.get("lookFirst") or {}
    out = []
    if lf.get("parted"):
        p, e2 = lf["parted"], lf.get("event")
        verb = "switched" if p["kind"] == "state" else "parted"
        line = f"Where to look first: {_names_said(p['signals'], 3)} {verb} first ({_at(p)})"
        if e2:
            what = _words(e2["kind"]) + (f" of {_names_said(e2['signals'], 3)}" if e2.get("signals") else "")
            line += f"; the first thing {e2.get('run', '')} did that {ref} never did: {what} ({_at(e2)})"
        out.append(line)
    shown = st if full else [e for e in st if e.get("brief")]
    out.append(f"What happened, in order ({ref} is the reference; an order of events, never a cause"
               + ("" if full else f"; {len(shown)} of {len(st)} lines - --full-story for all") + "):")
    out += [f"  {_at(e):>16}  {story_line(e, ref)}" for e in shown]
    if inv.get("storyLeft"):
        out.append(f"  ... {inv['storyLeft']} more partings after the cascade (the ranking below has them all)")
    return out + [""]


def parted_lines(inv: Dict[str, Any], full: bool = False) -> List[str]:
    """The table for people: what differs in the inputs, the ranking, then what stayed the same and what was left out."""
    r = inv["range"]
    how = {"start": "lined up from each one's start", "aligned": "lined up as the files' times say",
           "state": f"lined up from the start of {(inv.get('state') or {}).get('name')}",
           "auto": f"lined up by matching {inv.get('alignSignal')}"}.get(inv["align"], inv["align"])
    shift = f", A moved by {-inv['shift']:.6g} s" if inv.get("shift") else ""
    rng = {"whole": "the whole overlap", "span": "the span", "event": "up to the event"}.get(r["kind"], r["kind"])
    out = [f"Where {inv['a']['name']} (A) and {inv['b']['name']} (B) parted - {how}{shift}; {rng}: "
           f"{r['t0']:.6g} .. {r['t1']:.6g} s (B's time)", CAVEAT, ""]
    differs = inv["inputs"]
    out.append("What differs in the inputs (of every signal both have):")
    if differs:
        out += _table(["constant", "A", "B"], [[x["name"], _num(x["a"]), _num(x["b"])] for x in differs])
    else:
        out.append("  no constant differs")
    for side, key in (("A", "onlyA"), ("B", "onlyB")):
        if inv[key]:
            names = ", ".join(inv[key][:8]) + (f", ... ({len(inv[key])} in all)" if len(inv[key]) > 8 else "")
            out.append(f"  only in {side}: {names}")
    out.append("")
    out += story_lines(inv, full)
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
                 f"{_words(x.get('regime', '-'))}, {_words(x.get('by', '-'))}", _words(x.get("thresholdFrom", "-")), _follows(x),
                 _note(x)]
                for i, x in enumerate(ranked)]
        out += _table(["#", "tie", "signal", "parted at", "largest A - B", "how found", "threshold from", "follows", "note"], rows)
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
