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
from typing import Any, Dict, List, Sequence, Optional, Sequence, Tuple

import numpy as np

from app.reportparts_base import S
from app.reportparts_investigate import answer_sentence, between, change_said, look_first, none_said, nums, short_head, short_said, shift_number, shift_row, story_at, story_sentence, strength, tsec
from app.store import Store
from svcore import verdicts as vd
from svcore.jump_here import GROUPS, Asked, why_here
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
    return "-" if v is None else f"{tsec(v)} s"           # a moment on any clock (epoch seconds too) - the report's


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
    if a.align == "shift" and a.shift_by is None:
        raise RequestError("--align shift needs --shift-by S: A's time = B's time + S (the answer's timeShift.shift).")
    if a.ignore_below is not None and not 0 <= a.ignore_below < 1:
        raise RequestError(f"--ignore-below {a.ignore_below:g}: a share of each signal's range, from 0 to 1 (0.01 = 1 %) - "
                           "at 1 or more nothing could ever part.")
    st, (ra, rb) = open_files([a.a, a.b])
    span = a.t0 is not None or a.t1 is not None
    req = PartedRequest(runsA=[ra._id], runsB=[rb._id], align=a.align, state=a.state, alignSignal=a.align_signal,
                        shiftBy=a.shift_by,
                        range="span" if span else "event" if a.event is not None else "whole",
                        t0=float("-inf") if span and a.t0 is None else a.t0,
                        t1=float("inf") if span and a.t1 is None else a.t1,
                        event=a.event, signals=_names([ra, rb], a.signals), floor=a.ignore_below or 0.0,
                        reference=a.reference)
    if a.plot and os.path.splitext(a.plot)[1].lower() not in (".png", ".svg"):
        raise RequestError(f"--plot {a.plot}: the picture is a .png or an .svg.")
    res = where_parted(st._source(), req)
    res["answer"]["text"] = answer_sentence(res, "en")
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
    settings = {"reference": a.reference, "align": a.align, "state": a.state, "alignSignal": a.align_signal,
                "shiftBy": a.shift_by, "from": a.t0, "to": a.t1,
                "event": a.event, "signals": a.signals, "ignoreBelow": a.ignore_below}
    command = _command("parted", [a.a, a.b], {"--align": a.align if a.align != "start" else None, "--state": a.state,
                                               "--align-signal": a.align_signal, "--shift-by": a.shift_by,
                                               "--from": a.t0, "--to": a.t1,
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
            ax.set_title(f"{i + 1}. {what} - parted {_when(x, (r0, r1))}", fontsize=9, color=th["fg"], loc="left")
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
    if x.get("drift"):
        notes.append("two sums of noise drifting apart")
    if x.get("copy"):
        notes.append("A and B copies of each other until here")
    if x.get("fromStart"):
        notes.append("apart from the first sample")
    return "; ".join(notes)


def _span(inv: Dict[str, Any]) -> Tuple[float, float]:
    return float(inv["range"]["t0"]), float(inv["range"]["t1"])


def _when(x: Dict[str, Any], rng: Optional[Tuple[float, float]] = None) -> str:
    """When a signal parted; uncertain: the window it lies in, in the report's words (the screen's form)."""
    u = float(x.get("tUncertainty") or 0)
    return between(float(x["t"]), u, S["en"], rng) if u > 0 else _t(x["t"])


def _follows(x: Dict[str, Any]) -> str:
    f = x.get("follows")
    if not f:
        return "-"
    return f"{f['name']}, {f['lag']:.3g} s later" if f.get("lag") is not None else f"{f['name']} (the order only)"


def _at(e: Dict[str, Any], rng: Optional[Tuple[float, float]] = None) -> str:
    return story_at(e, "en", rng)


def story_line(e: Dict[str, Any], ref: str, rng: Optional[Tuple[float, float]] = None) -> str:
    """One event as a plain sentence: the report part's English (app/reportparts_investigate.py story_sentence - one
    wording per language for the report and the command line)."""
    return story_sentence(e, ref, "en", rng=rng)


def story_lines(inv: Dict[str, Any], full: bool = False) -> List[str]:
    """*Where to look first* and *What happened, in order*: the brief account (or the full one)."""
    st = inv.get("story") or []
    if not st:
        return []
    ref = inv.get("reference", "A")
    lf = inv.get("lookFirst") or {}
    out = []
    line = look_first(lf, ref, "en", rng=_span(inv))
    if line:
        out.append(line)
    shown = st if full else [e for e in st if e.get("brief")]
    out.append(f"What happened, in order ({ref} is the reference; an order of events, never a cause"
               + ("" if full else f"; {len(shown)} of {len(st)} lines - --full-story for all") + "):")
    if (inv.get("timeShift") or {}).get("explains") == "all":     # IV10: nothing below is a finding of its own
        out.append("  " + S["en"]["st"]["shift_all_note"])
    when = [_at(e, _span(inv)) for e in shown]
    w = max([16] + [len(x) for x in when])                 # a time window ("between 2.92 and 4.4 s") widens the column
    out += [f"  {x:>{w}}  {story_line(e, ref, _span(inv))}" for x, e in zip(when, shown)]
    if inv.get("storyLeft"):
        out.append(f"  ... {inv['storyLeft']} more partings after the cascade (the ranking below has them all)")
    return out + [""]


def parted_lines(inv: Dict[str, Any], full: bool = False) -> List[str]:
    """The table for people: what differs in the inputs, the ranking, then what stayed the same and what was left out."""
    r = inv["range"]
    how = {"start": "lined up from each one's start", "aligned": "lined up as the files' times say",
           "state": f"lined up from the start of {(inv.get('state') or {}).get('name')}",
           "auto": f"lined up by matching {inv.get('alignSignal')}",
           "shift": "lined up by a given shift"}.get(inv["align"], inv["align"])
    shift = f", A moved by {-inv['shift']:.6g} s" if inv.get("shift") else ""
    rng = {"whole": "the whole overlap", "span": "the span", "event": "up to the event"}.get(r["kind"], r["kind"])
    out = [f"Where {inv['a']['name']} (A) and {inv['b']['name']} (B) parted - {how}{shift}; {rng}: "
           f"{tsec(r['t0'])} .. {tsec(r['t1'])} s (B's time)", answer_sentence(inv, "en"), CAVEAT, ""]
    few = inv.get("fewShared")
    if few:                                       # finding 22: probably not runs of one system - said first
        out[3:3] = [S["en"]["pa_few1" if few["common"] == 1 else "pa_few"].format(n=few["common"], a=few["a"], b=few["b"], ta="A", tb="B")]
    differs = inv["inputs"]
    out.append("What differs in the inputs (of every signal both have):")
    if differs:
        out += _table(["constant", "A", "B"], [[x["name"], *nums([x["a"], x["b"]])] if x["a"] is not None and x["b"] is not None
                                               else [x["name"], _num(x["a"]), _num(x["b"])] for x in differs])
    else:
        out.append("  no constant differs")
    if inv.get("timeShift"):                    # IV10: a shift in time differs too - said, never applied
        sh = inv["timeShift"]
        out.append(f"  {shift_row(sh, 'en')} (--align shift --shift-by {sh['shift']:.6g} lines them up that way)")
    if inv.get("stampsDiffer"):                   # M2: part of a time stamp (a date, a week) - not an input
        out.append("  also differ, as any two recordings' dates do: " + ", ".join(
            f"{x['name']} {_num(x['a'])} / {_num(x['b'])}" for x in inv["stampsDiffer"]))
    for side, key in (("A", "onlyA"), ("B", "onlyB")):
        if inv[key]:
            names = ", ".join(inv[key][:8]) + (f", ... ({len(inv[key])} in all)" if len(inv[key]) > 8 else "")
            out.append(f"  only in {side}: {names}")
    if inv.get("pairedAs"):                       # U3: the same signal under a name with / without its unit
        p = inv["pairedAs"]
        out.append(f"  paired apart from a unit or separator in the name ({len(p)}): "
                   + ", ".join(f"{x['a']} = {x['b']}" for x in p[:4]) + (", ..." if len(p) > 4 else ""))
    if inv.get("unitsDiffer"):
        out.append("  not compared, their units differ: " + ", ".join(f"{x['a']} / {x['b']}" for x in inv["unitsDiffer"]))
    out.append("")
    out += story_lines(inv, full)
    ranked = inv["ranked"]
    groups = inv.get("groups") or []
    sh = inv.get("timeShift") or {}
    if ranked and sh.get("explains") == "all":       # IV10: these are the shift's, not findings of their own
        out.append(S["en"]["st"]["shift_before"].format(s=shift_number(sh["later"], sh["uncertainty"])))
    if ranked:
        out.append(f"Parted, earliest first ({len(ranked)}; a tie = the same letter: their order cannot be told):")
        tie = {}
        letters = iter("abcdefghijklmnopqrstuvwxyz")
        for g in groups:
            if len(g["names"]) > 1:
                ch = next(letters, "*")
                for n in g["names"]:
                    tie[n] = ch
        rows = [[str(i + 1), tie.get(x["name"], ""), x["name"], _when(x, _span(inv)),
                 f"{_num((x.get('peak') or {}).get('d'))} at {_t((x.get('peak') or {}).get('t'))}",
                 f"{_words(x.get('regime', '-'))}, {_words(x.get('by', '-'))}", _words(x.get("thresholdFrom", "-")), _follows(x),
                 _note(x)]
                for i, x in enumerate(ranked)]
        out += _table(["#", "tie", "signal", "parted at", "largest A - B", "how found", "threshold from", "follows", "note"], rows)
    else:
        out.append(none_said(inv, S["en"]))
        if short_head(inv, S["en"]):
            out.append(short_head(inv, S["en"]))
    if inv["already"]:
        out += ["", f"Already different at the span's start ({len(inv['already'])}):"]
        out += [f"  {x['name']}  (parted {_when(x)})" for x in inv["already"]]
    out.append("")
    same = [x["name"] for x in inv["same"]]
    out.append(f"The same in the range ({len(same)}): {', '.join(same) if same else 'none'}")
    noise = [x["name"] for x in inv["same"] if x.get("onlyNoise")]
    if noise:
        out.append(f"  of which nothing but noise in both runs - only their level and scatter were compared: {', '.join(noise)}")
    apart = [x["name"] for x in inv["same"] if x.get("unrelated")]
    if apart:
        out.append(f"  of which A and B share no common variation - only their level and spread can be compared: {', '.join(apart)}")
    short = short_said(inv, S["en"])
    if short:
        out.append(short)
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
    got = st._source().span(rid)
    if got is not None and (a.t1 <= got[0] or a.t0 >= got[1]):     # else: "nothing changed", every signal without data
        raise RequestError(f"{a.t0:g} .. {a.t1:g} s is outside {recs[0].name}, which runs from {tsec(got[0])} to {tsec(got[1])} s: "
                           "put --from / --to inside it.")
    sigs = [f"{rid}/{n}" for n in _names(recs, a.signals)]
    if a.about:
        return _about(a, st, recs[0], sigs)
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
        if x["status"] not in ("changed", "same", "unsure") or x.get("skip"):
            continue
        s = x.get("strength")
        rows.append(vd.row(f"what changed · {x['name']}", {"changed": vd.FAIL, "unsure": vd.NOT_EVALUATED}.get(x["status"], vd.PASS),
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
    out = [f"What changed in {inv['name']} between {tsec(inv['from'])} and {tsec(inv['to'])} s - each signal against its "
           f"own behaviour before ({tsec(b0)} .. {tsec(b1)} s, and all it did earlier)", CAVEAT_CHANGED, ""]
    live = [x for x in inv["items"] if x["status"] == "changed" and not x.get("skip")]
    cmp = inv.get("compared")
    if live:
        out.append(f"Changed, earliest first ({len(live)}):")
        head = ["#", "signal", "changed at", "from --from", "what", "stays", "how much"]
        if cmp and cmp.get("items"):
            head.append(f"in {cmp['name']}")
        rows = []
        for i, x in enumerate(live):
            what, size = change_said(x, S["en"])
            r = [str(i + 1), x["name"], _t(x.get("t")), f"{x['rel']:+.3g} s" if x.get("rel") is not None else "-",
                 what, f"{100 * x.get('stay', 0):.0f} %", size if x.get("kind") in ("scatter", "frozen") or x.get("of") == "steps" else size + " x noise"]
            if cmp and cmp.get("items"):
                c = cmp["items"].get(x["name"]) or {"status": "missing"}
                r.append(f"changed at {_t(c.get('t'))}" if c["status"] == "changed" else str(c["status"]))
            rows.append(r)
        out += _table(head, rows)
    else:
        out.append("Nothing changed: every signal went on as it did before.")
    if cmp is not None and not cmp.get("items"):
        out.append(f"{cmp['name']} could not be lined up ({cmp.get('why', '')}): its column is left out.")
    elif cmp:
        out.append(f"{cmp['name']}: the same analysis against its own usual level, lined up "
                   f"{'from the start' if cmp['align'] == 'start' else 'by ' + str((cmp.get('state') or {}).get('name'))} "
                   f"(its time = this one's + {cmp['shift']:.6g} s).")
    same = [x["name"] for x in inv["items"] if x["status"] == "same" and not x.get("skip")]
    out += ["", f"The same ({len(same)}): {', '.join(same) if same else 'none'}"]
    unsure = [x["name"] for x in inv["items"] if x["status"] == "unsure" and not x.get("skip")]
    if unsure:
        out.append(f"Cannot tell, too few samples before the moment ({len(unsure)}): {', '.join(unsure)}")
    if inv["skipped"]:
        out.append("Left out: " + ", ".join(f"{n} {_words(k)}" for k, n in inv["skipped"].items()))
    nodata = [x["name"] for x in inv["items"] if x["status"] == "nodata"]
    if nodata:
        out.append(f"No samples around the moment ({len(nodata)}): {', '.join(nodata)}")
    return out


# ------------------------------------------------------------------ changed --about NAME
CAVEAT_ABOUT = "Before is not because: something not recorded may have moved both."
GROUP_HEADS = (("before", "First seen before it"), ("with", "Moved with it"), ("cannotTell", "Which came first cannot be told"), ("after", "First seen after it"))
MOVED_BEFORE = "Moved before it"


def _moved_before(x: Dict[str, Any]) -> bool:
    """It came before this jump and before every other like it, 3 or more of them, by more than chance. One jump tells no order (docs/dev/reviews/2_0/spread_trial3.md): of all
    else it is said where it was first seen. The app's own rule (movedBefore in frontend/src/jumpHere.ts)."""
    return x["group"] == "before" and x["count"]["every"] and not x["count"].get("close")


def _head(g: str, rows: List[Dict[str, Any]]) -> str:
    """A group's heading: what is said of all its rows."""
    return MOVED_BEFORE if g == "before" and all(map(_moved_before, rows)) else dict(GROUP_HEADS)[g]


def _about(a, st: Store, rec: Recording, sigs: List[str]) -> Tuple[int, Dict[str, Any], List[str]]:
    """Why did this signal jump here (svcore/jump_here.py, as the app's /api/jumphere). Exit 3: there is no jump of it between --from and --to."""
    if a.compare or a.state:
        raise RequestError("--about asks about one signal of one recording: leave --compare and --state out.")
    if a.t1 <= a.t0:
        raise RequestError("--to has to be later than --from.")
    got = _names([rec], a.about)
    if len(got) != 1:
        raise RequestError(f"--about takes one signal; {a.about!r} is {len(got)} of them.")
    sid = f"{rec._id}/{got[0]}"
    res = why_here(st._source(), Asked(sid, a.t0, a.t1, sigs=sigs, runs=[] if sigs else [rec._id]))
    rows = []
    jump = res["jump"]
    if jump:
        rows.append(vd.row(f"jumped · {got[0]}", vd.FAIL, run=rec.name, signal=got[0], kind="changed", measured=jump["size"], at=jump["t"], rule="stays where it was"))
    for g in GROUPS:
        for x in res[g]:
            rows.append(vd.row(f"moved · {x['name']}", vd.FAIL, run=rec.name, signal=x["name"], kind="changed", measured=x["change"]["size"], at=x["change"]["t"],
                               rule=f"{_head(g, [x]).lower()} ({got[0]})"))
    settings = {"from": a.t0, "to": a.t1, "about": got[0], "signals": a.signals}
    command = _command("changed", [a.file], {"--from": a.t0, "--to": a.t1, "--about": got[0], "--signals": a.signals})
    inv = {"file": a.file, "name": rec.name, "from": a.t0, "to": a.t1, **{k: _bare(v) for k, v in res.items()}}
    doc = _doc("jumped", [a.file], rows, settings, command, inv)
    doc["investigation"]["caveat"] = CAVEAT_ABOUT
    t: Sequence[float] = st.signal(sid)[0] if res["none"] == "nodata" else ()
    return (0 if jump else 3), doc, about_lines(doc["investigation"], one=len(t) == 1 and a.t0 <= t[0] <= a.t1)


def _bare(v: Any) -> Any:
    """Without the run ids, which mean nothing outside this call."""
    if isinstance(v, dict):
        return {k: _bare(x) for k, x in v.items() if k != "id"}
    return [_bare(x) for x in v] if isinstance(v, list) else v


def _when_moved(c: Dict[str, Any]) -> str:
    return _t(c["t"]) if c["why"] == "sample" and c["hi"] - c["lo"] < 0.05 else f"{tsec(c['lo'])} .. {tsec(c['hi'])} s"


def _jumped(name: str, j: Dict[str, Any]) -> str:
    how = {"step": f"{name} jumped by {_num(j['size'])} at {_t(j['t'])}", "ramp": f"{name} moved by {_num(j['size'])} in {_num(j['rise'])} s, from {_t(j['t'])}",
           "state": f"{name} went from {_num(j['before'])} to {_num(j['after'])} at {_t(j['t'])}",
           "spike": f"A spike of {j['samples']} sample{'s' if j['samples'] != 1 else ''} in {name}, {_num(j['size'])} high, at {_t(j['t'])}"}
    return how[j["kind"]] + ("" if j["why"] == "sample" else f" (known only to be between {tsec(j['lo'])} and {tsec(j['hi'])} s)")


def _counted(c: Dict[str, Any]) -> str:
    if c["n"] < 2:
        return "-"
    if c.get("same") and not c["more"]:
        before = f", seen first at {c['either'] - c['same']} more" if c["either"] > c["same"] else ""
        return (f"with {c['same']} of {c['n']}{before}" + (", but both repeat by themselves: cannot tell" if c["steady"] else "")
                + f"; {c['without'] or 'never'} without" + (" one" if not c["without"] else ""))
    tail = {"more": ", more often than chance", "every": ", more often than chance", "steady": ", but both repeat by themselves: cannot tell"}.get(c["said"], "")
    return f"{c['k']} of {c['n']}{tail}; {c['without'] or 'never'} without" + (" one" if not c["without"] else "")


WHY_NOT = {"gap": "a gap in the recording", "sample": "recorded too slowly", "noise": "noise or a slow rise hides when it began", "clock": "another file, its clock may differ",
           "smoothed": "may be the signal itself, smoothed", "near": "too near to order for how they were recorded there"}


FIRST = {"more": "Most likely worth a look: {name} moved before it, more often than chance.",
         "moreSeen": "Most likely worth a look: {name} was first seen before it, here and at {k} of {n} jumps like this in all, more often than chance.",
         "moreWith": "Most likely worth a look: {name} moved with it, and was seen first at {k} of {n} jumps like this, more often than chance.",
         "moreUntold": "Most likely worth a look: {name} was seen first at {k} of {n} jumps like this, more often than chance; here which came first cannot be told.",
         "moreAfter": "Most likely worth a look: {name} was seen first at {k} of {n} jumps like this, more often than chance; here it was first seen after it.",
         "with": "Most likely worth a look: {name} changed in the same moment; one jump only, so it may be chance.",
         "before": "Most likely worth a look: {name} changed, first seen {s} s before it; one jump only, so it may be chance.",
         "withFew": "{name} changed in the same moment; in {none} of {n} jumps like this it was not seen to change before or with it.",
         "beforeFew": "{name} changed, first seen {s} s before it; in {none} of {n} jumps like this it was not seen to change before or with it.",
         "withMany": "{name} changed in the same moment, as in {same} of {n} jumps like this.",
         "withManyMore": "{name} changed in the same moment, as in {same} of {n} jumps like this, and it was seen first at {extra} more.",
         "beforeSame": "{name} changed, first seen {s} s before it; it changed with {same} of {n} jumps like this.",
         "beforeSameMore": "{name} changed, first seen {s} s before it; it changed with {same} of {n} jumps like this, and was seen first at {extra} more.",
         "beforeMany": "{name} changed, first seen {s} s before it; it was seen first at {k} of {n} jumps like this, which may be chance.",
         "withSteady": "{name} changed in the same moment; both repeat by themselves, so it cannot be told whether that says anything.",
         "beforeSteady": "{name} changed, first seen {s} s before it; both repeat by themselves, so it cannot be told whether that says anything.",
         "chance": "Nothing was seen before it that can be told from chance.", "untold": "Whether anything came before it cannot be told.",
         "nothing": "No other signal moved in this time.",
         "moving": "No other signal set off in this time; some were on their way already, or moved slowly.", "alone": "Nothing else to set beside it."}     # the app's own words (whFirst_* in frontend/src/i18n/investigate.ts)


def _beside(y: Dict[str, Any]) -> str:
    """Another change of the same signal: by how much, and where beside the jump."""
    where = {"before": f"first seen {abs(y['rel']):.3g} s before it", "after": f"first seen {abs(y['rel']):.3g} s after it", "cannotTell": f"about {abs(y['rel']):.3g} s away"}.get(y["group"] if y["rel"] else "with", "with it")
    return f"by {_num(y['size'])}, {where}"


def _near(name: str, x: Dict[str, Any]) -> str:
    """One of those that could not be ordered: the band between the two times - and never a side alone, which would be an order (bandSaid in frontend/src/jumpHere.ts)."""
    if x["itself"]:
        return f"  {x['name']}: at the same moment; the same course as {name}: as it is, turned over or in another scale"
    before, after = -x["relLo"], x["relHi"]
    most = max(abs(before), abs(after))
    band = f"within {_num(most)} s of it" if not min(before, after) > .01 * most or abs(before - after) < .1 * most else f"between {_num(before)} s before and {_num(after)} s after"
    if x["tier"] == 2:
        why = "a mode or a state changed" if x["change"]["kind"] == "state" else "a value that is set"
    else:
        why = "no scatter to set its move against" if x["scatter"] is None else f"{'more than 1000' if x['scatter'] > 1000 else round(x['scatter'])} times its usual scatter"
    # (what it surely did before the jump is an order, and is said)
    early = [a for a in x["also"] if a["group"] == "before"]
    return f"  {x['name']}: {band}; {why}" + (f"; it may be {name} itself, smoothed" if x["why"] == "smoothed" else "") \
        + (f"; moved also {' and '.join(_beside(a) for a in early)}" if early else "")


def about_lines(inv: Dict[str, Any], one: bool = False) -> List[str]:
    name, jump = inv["about"]["name"], inv["jump"]
    out = [f"Why did {name} jump here? {inv['name']}, {tsec(inv['from'])} .. {tsec(inv['to'])} s", ""]
    if not jump:
        out.append({"none": f"There is no jump in {name} here.", "wrap": f"There is no jump here: {name} is an angle that passed the end of its turn at {_t(inv.get('at'))}.",
                    "slow": f"No jump here: {name} begins a slow climb or fall at {_t(inv.get('at'))}. Mark a longer stretch to ask about it.",
                    "few": f"{name} moved at {_t(inv.get('at'))}, but there is too little before it to know what is usual.", "nodata": f"{name} has one sample here: too little to tell a jump." if one else f"{name} has no samples here.",
                    "shakes": f"There is no jump in {name} here: from about {_t(inv.get('at'))} to {_t(inv.get('until'))} it shakes, up to {_num(inv.get('shakes') or 0)} times more than elsewhere. "
                              "Which sample of a shaking came first says nothing."}[inv["none"]])
        if inv.get("nearest") is not None:
            out.append(f"Its nearest jump is at {_t(inv['nearest'])}.")
        return out
    first = inv["short"]
    out.append(FIRST["moreSeen" if first["said"] == "more" and first["k"] != first["n"] else first["said"]].format(name=first["name"], s=_num(first["s"] or 0), **{x: first[x] for x in ("k", "n", "same", "extra", "none")}))
    near = sorted((x for g in GROUPS for x in inv[g] if x["lead"]), key=lambda x: x["line"])
    if first["said"] in ("untold", "chance") and any(x["group"] == "cannotTell" for x in near) and all((x["group"] == "cannotTell" or x["itself"]) and x["tier"] != 1 for x in near):
        out += ["", "Moved about the same time; which came first cannot be told:", *(_near(name, x) for x in near), ""]
    out.append(_jumped(name, jump) + ".")
    if jump["drift"]:
        out.append(f"It had been drifting since {_t(jump['drift']['from'])}, by {_num(jump['drift']['by'])}, before it jumped.")
    if jump["cameBack"]:
        out.append(f"It came back to the level it had before {_t(jump['cameBack']['t'])}.")
    lk = inv["looked"]
    out.append(f"Looked from {tsec(lk['from'])} to {tsec(lk['to'])} s." + (f" The recording of {name} begins {_num(jump['t'] - lk['begins'])} s before its jump: what it did earlier is not known." if lk["cut"] else ""))
    if inv["made"]:
        out += ["", f"What {name} is made of - each put back to what it was, and the rest worked out again:"]
        out += [f"  {x['name']}: " + ("cannot be worked out" if x["share"] is None else f"{100 * x['share']:.0f} % of the jump") for x in inv["made"]["inputs"]]
    def note(g: str, x: Dict[str, Any]) -> str:
        # said of whichever of the two times is known the worst
        whose = "" if x["why"] in ("", "clock", "smoothed", "near") else f"{x['name'] if x['change']['hi'] - x['change']['lo'] >= jump['hi'] - jump['lo'] else name}: "
        early = "first seen one sample earlier" if x.get("earlier") else "the same course: as it is, turned over or in another scale" if x["itself"] else ""
        also = " and ".join(_beside(y) for y in x["also"]) if x["why"] != "clock" else ""
        return "; ".join(filter(None, [early, whose + WHY_NOT.get(x["why"], ""), f"moved also {also}" if also else "", f"cannot be told from {', '.join(x['together'])}" if x["together"] and g in ("before", "after") else ""]))
    moved = [(g, _head(g, inv[g])) for g, _ in GROUP_HEADS if inv[g]]
    for g, head in moved:
        out += ["", f"{head} ({len(inv[g])}):"]
        rows = [[x["name"], _when_moved(x["change"]), f"{x['rel']:+.3g} s" if x["why"] != "clock" else "-", _num(x["change"]["size"]), _counted(x["count"]), note(g, x)] for x in inv[g]]
        out += _table(["signal", "moved at", "from the jump", "by", "seen first at", "note"], rows)
    out.append("")
    if moved:
        if inv["others"]["n"] < 2:
            rare = f"And it is not rare: at {100 * inv['others']['byChance']:.0f} % of all times some one of these signals had moved in the {_num(lk['seconds'])} s before." if inv["others"]["byChance"] >= .1 else ""
            # (a first sentence that names an event says already that one jump may be chance)
            said = "" if first["said"] in ("with", "before") else "This is its only jump like this here, so what was seen before it may be chance."
            if said or rare:
                out.append(" ".join(filter(None, [said, rare])))
        out.append(CAVEAT_ABOUT)
    out += [f"Changes all the time, says nothing: {x['name']} ({x['n']} times in {_num(x['seconds'])} s)" for x in inv["busy"]]
    for how, said in (("recipe", f"Left out, made from {name}"), ("smoothed", f"Left out, looks like {name} itself, smoothed")):
        xs = [x["name"] for x in inv["madeFrom"] if x["how"] == how]
        if xs:
            out.append(f"{said}: {', '.join(xs)}")
    if inv["moving"]:
        out.append(f"Moved in this time, but did not set off in it: {', '.join(x['name'] for x in inv['moving'])}")
    out.append(f"Did not move: {inv['still']} signals.")
    if inv["noData"]:
        out.append(f"Could not be read: {', '.join(inv['noData'])}")
    o = inv["others"]
    if o["n"] > 1:
        out.append(f"Its {o['n']} jumps like this one: {', '.join(tsec(x['t']) for x in o['jumps'][:20])}{', ...' if o['n'] > 20 else ''} s" + (f" (and {o['against']} the other way)" if o["against"] else ""))
    return out
