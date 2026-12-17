"""IV7: the report's parts of the two investigations across files - computed again each time the report is built (a
LIVE case: "this analysis with these settings"), by the same functions the app's routes and the command line call
(svcore/investigate_runs.py: `where_parted` for /api/divergence and `signalviewer-cli parted`, `what_changed` for
/api/firstchange and `signalviewer-cli changed`) - no second implementation.

    [[parted]]                     where the first two open recordings parted (A = the first, B = the second)
    [[parted A B]]                 ... these two, by name or tag ("a name with spaces" in quotes)
    | align start|aligned|auto [SIGNAL]|state SIGNAL      how A is lined up with B (default: from each one's start)
    | from T0, to T1               a span (B's time, s); | event T: from the start up to a moment of B
    | signals NAME; NAME           only these (default: every signal both have; the unit may be left out, globs)
    | ignore 2%                    the sensitivity: ignore differences smaller than this share of a signal's range
    | top N, table                 rows in the table (default 15); no heat map

    [[changed FILE | from T0, to T1]]                     what changed first in FILE between two moments
    | compare OTHER, state SIGNAL  the same analysis on another recording, lined up from its start (or a state's)
    | signals NAME; NAME, top N    (default: every signal of FILE; 20 rows)

The parts write only Markdown and their picture (a PNG in the text): what `freeze` stores as a FROZEN case is the
same text, its picture kept as the session's asset. Earlier is a candidate, not a cause: where two runs parted shows
how a change spread, not what caused it - both parts say so.
"""
import base64
import fnmatch
import io
import re
import shlex
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.reportparts_base import Part, PartError, PALETTE, fmt, run_tag, secs, table

PARTED_TOP, CHANGED_TOP = 15, 20
HEAT_COLS = 600            # the heat map's columns: fewer than the picture's pixels across, so no column is lost
HEAT_DPI = 150
HEAT_WIDTH = 9.0           # inches: 1350 pixels, the plot area about 1000 of them


# ------------------------------------------------------------------ the recordings a part names
def pick(store, rids: Sequence[str], want: str, S_: Dict[str, Any]) -> str:
    """A recording as the text names it: its name (any case, the extension may be left out), its tag (A, B ...) or a
    part of its name that only it has."""
    w = want.strip().strip('"').lower()
    names = {r: store.get(r).name for r in rids}
    for key in (lambda r: names[r].lower(), lambda r: re.sub(r"\.[A-Za-z0-9]{1,8}$", "", names[r]).lower(),
                lambda r: run_tag(store, r).lower()):
        hit = [r for r in rids if key(r) == w]
        if len(hit) == 1:
            return hit[0]
    hit = [r for r in rids if w and w in names[r].lower()]
    if len(hit) == 1:
        return hit[0]
    raise PartError(S_["pa_no_rec"].format(name=want, list=", ".join(names[r] for r in rids)))


def _words(arg: str, S_: Dict[str, Any]) -> List[str]:
    try:
        got = shlex.split(arg)
    except ValueError:
        raise PartError(S_["pa_args"]) from None
    return [x for x in got if x.lower() not in ("vs", "against")]


def _signals(store, rid: str, want: Sequence[str]) -> List[str]:
    """`signals` as the file names them: the exact name, without its unit, any case, or a pattern."""
    from svcore.naming import SignalNameError, resolve_signal_name
    have = list(store.get(rid).run.signals)
    out: List[str] = []
    for n in want:
        if any(c in n for c in "*?") and n not in have:
            got = [x for x in have if fnmatch.fnmatchcase(x.lower(), n.lower())]
            if not got:
                raise PartError("No signal of %s matches \"%s\"." % (store.get(rid).name, n))
            out += got
            continue
        try:
            out.append(resolve_signal_name(have, n, store.get(rid).name))
        except SignalNameError as e:
            raise PartError(str(e)) from None
    return list(dict.fromkeys(out))


def _ask(fn, src, req):
    from svcore.investigate_runs import RequestError
    try:
        return fn(src, req)
    except RequestError as e:
        raise PartError(str(e)) from None


# ------------------------------------------------------------------ Where they parted
def parted_request(store, rids: Sequence[str], arg: str, o: Dict, S_: Dict[str, Any]):
    """The part's text and options -> (the request where_parted answers, A's run, B's run). The same request the
    app's screen sends to /api/divergence."""
    from svcore.investigate_runs import PartedRequest
    names = _words(arg, S_)
    if len(names) > 2:
        raise PartError(S_["pa_args"])
    a = pick(store, rids, names[0], S_) if names else (rids[0] if rids else None)
    b = pick(store, rids, names[1], S_) if len(names) > 1 else next((r for r in rids if r != a), None)
    if a is None or b is None:
        return None, a, b
    if a == b:
        raise PartError(S_["pa_same_rec"].format(name=store.get(a).name))
    align, by = o.get("align", "start"), o.get("alignName")
    span = o.get("t0") is not None or o.get("t1") is not None
    if span and o.get("event") is not None:
        raise PartError(S_["pa_span_event"])
    req = PartedRequest(runsA=[a], runsB=[b], align=align, state=by if align == "state" else None,
                        alignSignal=by if align == "auto" else None,
                        range="span" if span else "event" if o.get("event") is not None else "whole",
                        t0=o.get("t0", float("-inf")) if span else None, t1=o.get("t1", float("inf")) if span else None,
                        event=o.get("event"), signals=_signals(store, a, o.get("signals") or []),
                        floor=float(o.get("ignore") or 0.0), cols=HEAT_COLS)
    return req, a, b


def parted_result(store, rids: Sequence[str], arg: str, o: Dict, S_: Dict[str, Any]) -> Optional[Tuple[Dict, str, str]]:
    req, a, b = parted_request(store, rids, arg, o, S_)
    if req is None:
        return None
    from svcore.investigate_runs import where_parted
    return _ask(where_parted, store._source(), req), a, b


def parted(p: Part, rids: List[str], arg: str, o: Dict):
    st, S_ = p.store, p.S
    got = parted_result(st, rids, arg, o, S_)
    if got is None:
        p.say("*%s*" % S_["pa_need"])
        return
    res, a, b = got
    na, nb = st.get(a).name, st.get(b).name
    rng = res["range"]
    how = S_["pa_how"][res["align"]].format(state=(res.get("state") or {}).get("name", ""),
                                            value=_state_value(res.get("state")), signal=res.get("alignSignal") or "")
    shift = S_["pa_shift"].format(s=fmt(-res["shift"])) if abs(float(res.get("shift") or 0.0)) > 1e-12 else ""
    where = S_["pa_rng"][rng["kind"]].format(e=tsec(rng.get("event")))
    p.say(S_["pa_intro"].format(a=na, b=nb, how=how, shift=shift, rng=where, t0=tsec(rng["t0"]), t1=tsec(rng["t1"])))
    p.say("*%s*" % S_["pa_caveat"])
    # what the reader asks first: what was changed between the runs
    if res["inputs"]:
        p.say(S_["pa_inputs"])
        p.say(table(S_["pa_inputs_head"], [[x["name"], fmt(x["a"]), fmt(x["b"])] for x in res["inputs"]]))
    else:
        p.say(S_["pa_inputs_none"])
    only = [S_["pa_only"].format(side=side, n=len(res[k]), list=_list(res[k], 8)) for side, k in (("A", "onlyA"), ("B", "onlyB")) if res[k]]
    if only:
        p.say(" ".join(only))
    ranked = res["ranked"]
    top = max(1, int(o.get("top") or PARTED_TOP))
    shown = ranked[:top]
    if ranked:
        ties = _ties(res.get("groups") or [])
        m = len(ranked) + len(res["already"]) + len(res["same"])
        p.say(S_["pa_ranked"].format(n=len(ranked), m=m, tie=S_["pa_tie"] if any(x["name"] in ties for x in shown) else ""))
        p.say(table(S_["pa_head"], [parted_row(x, i, ties, S_) for i, x in enumerate(shown)]))
        if len(ranked) > len(shown):
            p.say("*%s*" % S_["pa_more"].format(n=len(ranked) - len(shown), list=_list([x["name"] for x in ranked[len(shown):]], 20)))
        if not o.get("table"):
            png = heat_png(shown, rng["t0"], rng["t1"], p.lang, event=rng.get("event"))
            p.say("![%s](data:image/png;base64,%s)" % (S_["pa_heat_alt"], base64.b64encode(png).decode("ascii")))
            p.say("*%s*" % S_["pa_heat_cap"])
        x = ranked[0]
        p.hl("warn", 2.0, S_["pa_hl"].format(a=na, b=nb, name=x["name"], t=_when(x, S_), n=len(ranked)),
             key="parted", t=(float(x["t"]), float(x["t"])), run=b)
    else:
        p.say("*%s*" % S_["pa_none"])
    if res["already"]:
        p.say(S_["pa_already"].format(n=len(res["already"]), list="; ".join(
            S_["pa_already_one"].format(name=x["name"], t=_when(x, S_)) for x in res["already"])))
    same = [x["name"] for x in res["same"]]
    p.say(S_["pa_same"].format(n=len(same), list=_list(same, 12) if same else "—"))
    if res["skipped"]:
        p.say(S_["pa_left"].format(n=len(res["skipped"]), list="; ".join(
            "%s (%s)" % (x["name"], S_["pa_skip"].get(x["skip"], x["skip"])) for x in res["skipped"])))
    if res.get("nodata"):
        p.say(S_["pa_nodata"].format(n=len(res["nodata"]), list=_list(res["nodata"], 12)))


def _state_value(state: Optional[Dict]) -> str:
    if not state:
        return ""
    return str(state.get("text") or fmt(state.get("value")))


def _list(names: Sequence[str], most: int) -> str:
    return ", ".join(names[:most]) + (" …" if len(names) > most else "")


def _ties(groups: Sequence[Dict]) -> Dict[str, str]:
    """A tie's signals -> its letter (a, b ...): parted together, their order cannot be told."""
    out: Dict[str, str] = {}
    letters = iter("abcdefghijklmnopqrstuvwxyz")
    for g in groups:
        if len(g["names"]) > 1:
            ch = next(letters, "*")
            for n in g["names"]:
                out[n] = ch
    return out


def tsec(v: Optional[float]) -> str:
    """A moment in seconds as precisely as the recordings say it (291.717, not 291.7): where to put a cursor."""
    return "—" if v is None else "%.6g" % v


def _when(x: Dict, S_: Dict[str, Any]) -> str:
    u = float(x.get("tUncertainty") or 0.0)
    return S_["pa_about"].format(t=tsec(x["t"]), u="%.2g" % u) if u > 0 else tsec(x["t"])


def parted_row(x: Dict, i: int, ties: Dict[str, str], S_: Dict[str, Any]) -> List[str]:
    """One ranked signal as the table says it: rank (and its tie's letter), the signal, when it parted ("about" with
    the uncertainty), the largest A - B and when, A above / below B where it parted, the threshold and what set it,
    which it follows - a lag only as "the same shape, behind" (never read as the time between two partings)."""
    pk = x.get("peak") or {}
    f = x.get("follows")
    if not f:
        fol = "—"
    elif f.get("lag") is not None:
        fol = S_["pa_follows_lag"].format(name=f["name"], lag=secs(f["lag"]))
    else:
        fol = S_["pa_follows_order"].format(name=f["name"])
    rank = "%d" % (i + 1) + (" (%s)" % ties[x["name"]] if x["name"] in ties else "")
    return [rank, x["name"], _when(x, S_), S_["pa_at"].format(d=fmt(pk.get("d")), t=tsec(pk.get("t"))),
            S_["pa_up"] if x.get("up") else S_["pa_down"],
            S_["pa_thr"].format(v=fmt(x.get("threshold")), by=S_["pa_by"].get(x.get("thresholdFrom"), x.get("thresholdFrom") or "")), fol]


# ------------------------------------------------------------------ the heat map, as a picture
HEAT_LO, HEAT_HI = 0.1, 1000.0      # svcore/divergence.py's heatScale: below a tenth of the threshold - background


def heat_matrix(rows: Sequence[Dict]) -> np.ndarray:
    """The picture's data: one row per signal (the ranking's order), each column the largest |A - B| / threshold
    in it over every sample (the analysis' `heat`); NaN where the two runs have no samples together."""
    return np.array([[np.nan if v is None else float(v) for v in x["heat"]] for x in rows], dtype=np.float64).reshape(len(rows), -1)


def heat_png(rows: Sequence[Dict], t0: float, t1: float, lang: str = "en", event: Optional[float] = None) -> bytes:
    """The heat map: one row per ranked signal in the ranking's order, colour = |A - B| / threshold on the
    analysis' log scale (white below a tenth of it, a cool grey up to it, warm above it: 1 = the threshold, where
    the colour turns), the parting time marked with its uncertainty, a legend. Every column is a pixel or more wide:
    no column - so no sample - is lost. Time runs left to right in either language."""
    from matplotlib.colors import LinearSegmentedColormap, Normalize
    from matplotlib.lines import Line2D

    from app.report import FIG_THEME, _bidi, _pyplot, figure_bytes
    from app.reportparts_base import S
    W = S.get(lang, S["en"])
    words = lambda k: _bidi(W[k], rtl=lang == "he")                      # noqa: E731
    th = FIG_THEME["light"]
    m = heat_matrix(rows)
    lo, hi = np.log10(HEAT_LO), np.log10(HEAT_HI)
    turn = (0.0 - lo) / (hi - lo)                                     # where the threshold (ratio 1) sits
    cmap = LinearSegmentedColormap.from_list("parted", [(0.0, "#ffffff"), (turn - 1e-3, "#b9c7d6"), (turn, "#f2c14e"),
                                                        ((turn + 1) / 2, PALETTE[1]), (1.0, "#5c1300")]
                                            ).with_extremes(bad="#e9ecef", under="#ffffff")
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.log10(np.clip(m, HEAT_LO * 0.999, HEAT_HI))
    plt = _pyplot()
    n = max(1, len(rows))
    fig, ax = plt.subplots(figsize=(HEAT_WIDTH, 0.34 * n + 1.5), dpi=HEAT_DPI)
    fig.patch.set_facecolor(th["bg"])
    img = ax.imshow(np.ma.masked_invalid(z), aspect="auto", interpolation="nearest", cmap=cmap,
                    norm=Normalize(vmin=lo, vmax=hi), extent=(t0, t1, n, 0))
    for i, x in enumerate(rows):
        t, u = x.get("t"), float(x.get("tUncertainty") or 0.0)
        if t is None:
            continue
        if u > 0:
            ax.plot([max(t0, t - u), min(t1, t + u)], [i + 0.5, i + 0.5], color="#1f2a36", linewidth=1.0, solid_capstyle="butt")
        ax.plot([t, t], [i + 0.08, i + 0.92], color="#1f2a36", linewidth=2.0)
    if event is not None and t0 <= event <= t1:
        ax.axvline(event, color="#1f2a36", linestyle="--", linewidth=1.0)
    ax.set_yticks([i + 0.5 for i in range(n)])
    ax.set_yticklabels(["%d. %s" % (i + 1, x["name"]) for i, x in enumerate(rows)], fontsize=8, color=th["fg"])
    ax.set_ylim(n, 0)
    ax.set_xlim(t0, t1)
    ax.set_xlabel(words("pa_heat_axis"), fontsize=8, color=th["axis"])
    ax.tick_params(axis="x", labelsize=8, colors=th["axis"])
    for s in ax.spines.values():
        s.set_color(th["grid"])
    bar = fig.colorbar(img, ax=ax, pad=0.015, fraction=0.04, extend="min")
    ticks = [-1.0, 0.0, 1.0, 2.0, 3.0]
    bar.set_ticks(ticks)
    bar.set_ticklabels(["0.1", _bidi("1 " + W["pa_heat_thr"]), "10", "100", "≥1000"])
    bar.ax.tick_params(labelsize=7, colors=th["axis"])
    bar.set_label(words("pa_heat_bar"), fontsize=8, color=th["axis"])
    marks = [Line2D([0], [0], color="#1f2a36", linewidth=2.0, marker="|", markersize=8, linestyle="none", label=words("pa_heat_mark")),
             Line2D([0], [0], color="#e9ecef", linewidth=6, label=words("pa_heat_nodata"))]
    if event is not None:
        marks.append(Line2D([0], [0], color="#1f2a36", linestyle="--", linewidth=1.0, label=words("pa_heat_event")))
    ax.legend(handles=marks, loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=len(marks), fontsize=7, frameon=False,
              borderaxespad=0.0, handlelength=1.6)
    fig.tight_layout()
    width = ax.get_window_extent().width                             # every column at least a pixel: none dropped
    assert m.shape[1] <= width, "the heat map has more columns than pixels"
    return figure_bytes(fig, "png")


# ------------------------------------------------------------------ What changed
def changed_result(store, rids: Sequence[str], arg: str, o: Dict, S_: Dict[str, Any]) -> Optional[Tuple[Dict, str, Optional[str]]]:
    """The part's text and options -> (what_changed's answer, the recording looked at, the compared one). The same
    request the app's What changed sends to /api/firstchange."""
    from svcore.investigate_runs import ChangedRequest, what_changed
    names = _words(arg, S_)
    if len(names) > 1:
        raise PartError(S_["wc_args"])
    if not rids:
        return None
    rid = pick(store, rids, names[0], S_) if names else rids[0]
    if o.get("t0") is None or o.get("t1") is None:
        raise PartError(S_["wc_need_span"])
    other = pick(store, [r for r in rids if r != rid], o["compare"], S_) if o.get("compare") else None
    sigs = ["%s/%s" % (rid, n) for n in _signals(store, rid, o.get("signals") or [])]
    req = ChangedRequest(a=float(o["t0"]), b=float(o["t1"]), sigs=sigs, runs=[] if sigs else [rid], recording=[rid],
                         compare=[other] if other else [], align="state" if o.get("alignName") else "start",
                         state=o.get("alignName"))
    return _ask(what_changed, store._source(), req), rid, other


def changed(p: Part, rids: List[str], arg: str, o: Dict):
    """What changed between two moments - as the app's What changed adds it to the report (its frozen text,
    WhatChanged.tsx changedText): the moment and the recording, the sentence of its verdict, the signals with their
    first change; with `compare`, the other recording's column."""
    st, S_ = p.store, p.S
    got = changed_result(st, rids, arg, o, S_)
    if got is None:
        p.say("*%s*" % S_["pa_need"])
        return
    res, rid, other = got
    name = st.get(rid).name
    a, b = float(o["t0"]), float(o["t1"])
    if res["noRoom"]:
        p.say("*%s*" % S_["wc_noroom"].format(rec=name, a=tsec(a)))
        return
    p.say(S_["wc_head"].format(a=tsec(a), b=tsec(b), rec=name))
    items = [x for x in res["items"] if not x.get("skip")]
    live = sorted([x for x in items if x["status"] == "changed" and x.get("t") is not None], key=lambda x: x["t"])
    timed = [x for x in live if not x.get("isEvent")]
    rel = lambda v: ("+" if v - a >= 0 else "") + "%.4g" % (v - a)                # noqa: E731
    if timed:
        first, likely = timed[0], max(timed, key=lambda x: x.get("score") or 0.0)
        p.say(S_["wc_summary1" if len(live) == 1 else "wc_summary"].format(
            n=len(live), first=first["name"], abs=tsec(first["t"]), at=rel(first["t"]), likely=likely["name"]))
    b0, b1 = res["base"]
    p.say(S_["wc_base"].format(b0=tsec(b0), b1=tsec(b1)) + " *%s*" % S_["wc_caveat"])
    ev = [x for x in live if x.get("isEvent")]
    if ev:
        p.say(S_["wc_event"].format(list=", ".join("%s (%s)" % (x["name"], S_["wc_at"].format(t=tsec(x["t"]))) for x in ev)))
    cmp = res.get("compared")
    top = max(1, int(o.get("top") or CHANGED_TOP))
    shown = timed[:top]
    if shown:
        head = list(S_["wc_cols"])
        with_cmp = bool(cmp and cmp.get("items"))
        if with_cmp and other:
            head.append(S_["wc_col_in"].format(name=st.get(other).name))
        rows = []
        for x in shown:
            r = [x["name"], rel(x["t"]), S_["wc_up"] if x.get("up") else S_["wc_down"], fmt(x.get("strength")),
                 "—" if x.get("score") is None else "%d" % round(100 * float(x["score"]))]
            if with_cmp and cmp:
                c = cmp["items"].get(x["name"]) or {"status": "missing"}
                r.append(S_["wc_in"].get(c["status"], c["status"]).format(rel=("+" if (c.get("rel") or 0) >= 0 else "") + ("—" if c.get("rel") is None else "%.4g" % c["rel"])))
            rows.append(r)
        p.say(table(head, rows))
        if len(timed) > len(shown):
            p.say("*%s*" % S_["wc_more"].format(n=len(timed) - len(shown), list=_list([x["name"] for x in timed[len(shown):]], 20)))
        x = shown[0]
        p.hl("info", 1.5, S_["wc_hl"].format(rec=name, n=len(live), a=tsec(a), b=tsec(b), name=x["name"], t=tsec(x["t"])),
             key="changed", t=(float(x["t"]), float(x["t"])), run=rid)
    elif not ev:
        p.say("*%s*" % S_["wc_none"])
    if cmp is not None and other:
        oname = st.get(other).name
        if not cmp.get("items"):
            p.say(S_["wc_cmp_failed"].format(name=oname, why=S_["wc_why"].get(cmp.get("why") or "", cmp.get("why") or "")))
        else:
            how = S_["wc_cmp_how"]["state" if cmp.get("align") == "state" else "start"].format(state=(cmp.get("state") or {}).get("name", ""))
            p.say(S_["wc_cmp"].format(name=oname, how=how, s=fmt(cmp.get("shift"))))
    same = [x["name"] for x in items if x["status"] == "same"]
    p.say(S_["wc_same"].format(n=len(same), list=_list(same, 12) if same else "—"))
    if res["skipped"]:
        p.say(S_["wc_left"].format(list=", ".join("%s: %d" % (S_["pa_skip"].get(k, k), n) for k, n in res["skipped"].items())))
    nodata = [x["name"] for x in items if x["status"] == "nodata"]
    if nodata:
        p.say(S_["wc_nodata"].format(n=len(nodata), list=_list(nodata, 12)))


# ------------------------------------------------------------------ a frozen case
def _fnv(data: bytes) -> str:
    """The asset id the app gives a picture (reportPaste.ts: FNV-1a over its bytes, 8 hex digits)."""
    x = 2166136261
    for c in data:
        x = ((x ^ c) * 16777619) & 0xFFFFFFFF
    return "%08x" % x


def freeze(store, ref: str, runs: Optional[Sequence[str]] = None, lang: str = "en") -> Dict[str, Any]:
    """A case FROZEN: the part `ref` as written between [[ ]] ("parted A B | from 2, to 8", "changed run.csv | from
    2, to 8") built once now, for a closed investigation - its Markdown as a delivered report says it (no editing
    hints), each picture moved out of the text into an asset the session keeps (`![...](asset:<id>)`,
    ws.report.assets). Returns {"markdown", "assets": {id: {name, mime, data (base64), w, h}}}.
    Raises PartError (its message is the reader's) when the part cannot be built."""
    from PIL import Image

    from app.reportparts import expand_all
    target, _, rest = ref.partition("|")
    head = target.strip().split()[0].lower() if target.strip() else ""
    if head not in ("parted", "changed"):
        raise PartError("freeze: a case is [[parted ...]] or [[changed ...]], not \"%s\"." % ref.strip())
    items: List[Dict[str, Any]] = [{"kind": "part", "part": head, "arg": target.strip()[len(head):].strip(),
                                    "opts": [x.strip() for x in rest.split(",") if x.strip()], "runs": list(runs) if runs else None}]
    md, _ = expand_all(store, "\u27e60\u27e7", items, lang, final=True)
    if items[0].get("kind") == "error":
        raise PartError(str(items[0].get("error")))
    assets: Dict[str, Dict[str, Any]] = {}

    def keep(m: "re.Match[str]") -> str:
        data = m.group(2)
        raw = base64.b64decode(data)
        aid = _fnv(raw)
        w, h = Image.open(io.BytesIO(raw)).size
        assets[aid] = {"name": m.group(1) or head, "mime": "image/png", "data": data, "w": w, "h": h}
        return "![%s](asset:%s)" % (m.group(1), aid)
    md = re.sub(r"!\[([^\]]*)\]\(data:image/png;base64,([A-Za-z0-9+/=]+)\)", keep, md)
    return {"markdown": md.strip() + "\n", "assets": assets}
