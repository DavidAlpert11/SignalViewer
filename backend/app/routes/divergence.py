"""IV5: Where did the runs part - two runs (or files) lined up in time, which signals came apart first, in what order
(svcore/divergence.py). Earlier is a candidate, not a cause: where they parted shows how a change spread.

The request and the answer, for the screen (every time is run B's as shown - its time offset applied - unless named
otherwise; signals are matched by name):

Request (DivergenceRequest):
    runsA, runsB    the run ids of each side: one file, or the files of a joined recording (a member file alone is a
                    run of its own). The difference is A - B.
    align           how A is lined up with B: "start" (the same time from each one's start, default), "aligned" (as
                    shown, the files' time offsets), "state" (from the start of the same occurrence of a state, as What
                    changed's compare), "auto" (from the start, then moved by the best match of one signal, auto_shift)
    state           align "state": the state signal's name; stateAt: a moment in B inside the occurrence wanted
                    (default: the span's start, else the event, else B's start)
    alignSignal     align "auto": the signal's name to match (default: the first common one that moves)
    range           "whole" (the overlap, default), "span" (t0..t1, the cursors), "event" (from the start to `event`)
    t0, t1          range "span"
    event           a moment marked in B: range "event" ends there; with any range the difference there is given
    signals         names to look at (default: every name both sides have)
    k               the threshold's noise part: k x the noise of A - B (default 4)
    floor           OPTIONAL "ignore differences smaller than this share of the signal's range" (default 0 = off): for a
                    simulation whose solver adds numeric chatter. The threshold of each signal, at each sample, is
                    max(k x noise, 2 x the step its values are written with at that size (the resolution), floor x range)
    persist         samples in a row above the threshold that count as parted (default 3; a measured pair: samples of
                    the smoothed difference)
    Each signal is judged in one of two regimes, chosen from its data (`regime`): "noiseFree" (a simulation: both runs'
    noise at the level of their rounding) - |A - B| sample by sample against the threshold, partings exact; "measured" -
    the noise read from A - B itself (correlated noise counts), its running median (the level) against the threshold,
    a raw excursion above 2 x the threshold (a short event, the spike rule), and the scatter of A - B rising clearly
    above its usual for 3 windows in a row, not explained by both runs getting noisier alike and not a slow wander
    (a vibration or a limit cycle in one run, the spread rule).
    cols, spark     the heat map's columns over the range (default 400, at most 4000); the A-over-B picture's points

Answer:
    runsA, runsB, align, shift (A's time = B's time + shift), alignSignal (auto), state {name, value, text} (state),
    range {kind, t0, t1, event, eventA} - the range looked at, the heat map's columns cover [t0, t1] in `cols` equal parts,
    cols, settings {k, floor, persist},
    ranked   the signals that parted inside the range, earliest first; each:
             name, idA, idB (signal ids, to plot), t (when it parted, B's time), tA (A's time), up (A above B there),
             t is the first sample of the run above the threshold (measured: of the smoothed level, of the raw run for
             a spike, of the short-window scatter for a spread); tUncertainty (s): 0 noise-free; measured - a spike: 0,
             a spread: one window, the level: half the smoothing window + the time since the level was last within a
             tenth of the threshold (a step: ~the window; a slow ramp or a drift: its whole climb); when several rules
             part within one reference window (10 smoothing windows) it covers all of them - the screen says "about";
             by ("level" | "spike" | "spread": which rule found it first),
             regime ("noiseFree" | "measured"),
             stay (the share of the range after it that it stays apart), threshold (its largest: at the signal's
             largest size), thresholdFrom ("noise" | "resolution" | "sensitivity": what set it - the screen says it;
             "resolution": noise-free data, any difference beyond the written digits counts), noise (noise-free: the
             runs' white noise; measured: the noise of A - B), range, rate (the coarser
             sample rate), period (an angle), overlap [lo, hi], group (index into `groups`: a tie),
             follows {name, lag, r} (the chain: the earlier signal whose difference this one's follows, by `lag` s;
             lag null = the order only - the match fits about as well at any shift, a ramp on a ramp - show no lag),
             peak {t, d, ratio}, atEnd {t, d, ratio}, atEvent {d, ratio} (d = A - B raw; ratio as heat),
             heat [cols numbers or null: the largest ratio in each column, every sample counted; ratio = |A - B| /
                   threshold (noise-free), max(|level| / threshold, |A - B| / (2 x threshold), the window's scatter /
                   its limit - under 1 outside a run of firing windows) (measured) - so 1 is where a rule fires; up to heatScale.cap - noise-free runs reach 1e6 and more: draw it on
                   heatScale's log scale],
             sparkA, sparkB {t, y} (each run's own samples min/max-decimated, A on B's clock)
    already  range "span": parted before the span's start and still apart there (the same fields, t = when)
    same     never parted in the range (the same fields without t)
    skipped  [{name, skip: constant / constantDiffers / counter / heartbeat, a, b (the constants)}]
    nodata   names with no samples together in the range
    groups   [{t0, t1, names}] ties: parted within half the coarser sample period of the group's first (the same
             sample of the coarser one) or within either one's tUncertainty; a noise-free cascade one sample apart is
             NOT a tie (its order is the answer)
    heatScale {log: true, lo, hi, cap}: colour by log10(ratio) clipped to [log10 lo, log10 hi] (below lo: background;
             1 = the threshold, where the colour turns; hi and above: full); ratios are never above cap
    chain    {nodes: [names], edges: [{a, b, lag (or null: order only), r}]}
    onlyA, onlyB   names only one side has
"""
from typing import Dict, List, Optional, Tuple

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel

from app.common import fail, heavy
from app.routes.analysis import _state_enters
from app.store import store

router = APIRouter()

ALIGNS = ("start", "aligned", "state", "auto")
RANGES = ("whole", "span", "event")


class DivergenceRequest(BaseModel):
    runsA: List[str]
    runsB: List[str]
    align: str = "start"
    state: Optional[str] = None
    stateAt: Optional[float] = None
    alignSignal: Optional[str] = None
    range: str = "whole"
    t0: Optional[float] = None
    t1: Optional[float] = None
    event: Optional[float] = None
    signals: List[str] = []
    k: float = 4.0
    floor: float = 0.0
    persist: int = 3
    cols: int = 400
    spark: int = 120


def _names(rids: List[str]) -> Dict[str, str]:
    """name -> the first of these runs that has it, in the runs' order (a joined recording's files)."""
    out: Dict[str, str] = {}
    for rid in rids:
        lr = store.runs.get(rid)
        if lr is None:
            fail(404, "One of the chosen files is no longer open. Choose the runs again.")
        for n in lr.run.signals:
            out.setdefault(n, rid)
    return out


def _span(rids: List[str]) -> Tuple[float, float]:
    """Where a recording starts and ends as shown (its time offset applied)."""
    lo, hi = [], []
    for rid in rids:
        r = store.runs[rid].run
        if len(r.time):
            off = float(r.time_offset or 0)
            lo.append(float(r.time[0]) + off)
            hi.append(float(r.time[-1]) + off)
    if not lo:
        fail(400, "A chosen file has no samples.")
    return min(lo), max(hi)


def _shift(req: DivergenceRequest, a_names: Dict[str, str], b_names: Dict[str, str], common: List[str]) -> dict:
    """How A is lined up with B: {shift (A's time = B's time + shift), and what it came from}."""
    from svcore.compare import auto_shift
    from svcore.firstchange import compare_shift, uninformative
    (sa, _), (sb, _) = _span(req.runsA), _span(req.runsB)
    if req.align == "state":
        if not req.state:
            fail(400, "Choose the state signal both runs are counted from.")
        at = req.stateAt if req.stateAt is not None else (req.t0 if req.range == "span" else req.event if req.range == "event" else None)
        eb, vb, lb = _state_enters(req.runsB, req.state, at=at if at is not None else sb)
        ea, _, _ = _state_enters(req.runsA, req.state, value=vb, label=lb)
        # B holds the moment; A is the one moved: compare_shift's "event" recording is B
        s = compare_shift("state", at if at is not None else sb, sb, sa, eb, ea)
        if s is None:
            fail(400, f"The runs cannot be lined up on {req.state}: one of them never enters the state B is in there.")
        return {"shift": s, "state": {"name": req.state, "value": vb, "text": lb}}
    s0 = float(compare_shift("aligned" if req.align == "aligned" else "start", sb, sb, sa) or 0.0)
    if req.align != "auto":
        return {"shift": s0}
    pick = req.alignSignal
    if pick is None:
        for n in common:
            tb, yb = store.signal(f"{b_names[n]}/{n}")
            if len(tb) > 2 and uninformative(np.asarray(tb, float), np.asarray(yb, float), float(tb[0]), float(tb[-1])) is None:
                pick = n
                break
    if pick is None or pick not in a_names or pick not in b_names:
        fail(400, "Choose a signal both runs have, to line them up by.")
    ta, ya = store.signal(f"{a_names[pick]}/{pick}")
    tb, yb = store.signal(f"{b_names[pick]}/{pick}")
    # auto_shift: what to ADD to A (on the start-lined clock) to match B
    s = auto_shift((np.asarray(tb), np.asarray(yb)), (np.asarray(ta) - s0, np.asarray(ya)))
    return {"shift": s0 - s, "alignSignal": pick}


def divergence_of(req: DivergenceRequest) -> dict:
    from svcore.divergence import divergence
    if req.align not in ALIGNS:
        fail(400, f"Line up: one of {', '.join(ALIGNS)}.")
    if req.range not in RANGES:
        fail(400, f"Range: one of {', '.join(RANGES)}.")
    if not req.runsA or not req.runsB:
        fail(400, "Choose two runs to compare.")
    a_names, b_names = _names(req.runsA), _names(req.runsB)
    common = [n for n in a_names if n in b_names and (not req.signals or n in req.signals)]
    if not common:
        fail(400, "The two runs have no signal of the same name.")
    lined = _shift(req, a_names, b_names, common)
    shift = float(lined["shift"])
    (sa, ea), (sb, eb) = _span(req.runsA), _span(req.runsB)
    lo, hi = max(sb, sa - shift), min(eb, ea - shift)
    if hi <= lo:
        fail(400, "Lined up this way the runs do not overlap in time. Try another way of lining them up.")
    span0 = None
    if req.range == "span":
        if req.t0 is None or req.t1 is None or req.t1 <= req.t0:
            fail(400, "Put both cursors around the span (the second after the first).")
        r0, r1, span0 = max(lo, req.t0), min(hi, req.t1), max(lo, req.t0)
    elif req.range == "event":
        if req.event is None:
            fail(400, "Mark the moment in run B first.")
        r0, r1 = lo, min(hi, req.event)
    else:
        r0, r1 = lo, hi
    if r1 <= r0:
        fail(400, "The range is outside the time both runs cover.")

    def pairs():
        for n in common:
            try:
                ta, ya = store.signal(f"{a_names[n]}/{n}")
                tb, yb = store.signal(f"{b_names[n]}/{n}")
            except (KeyError, ValueError):
                continue
            yield n, (np.asarray(ta, dtype=np.float64) - shift, ya), (tb, yb)
    k, floor, persist = max(0.5, req.k), min(max(0.0, req.floor), 1.0), max(1, req.persist)
    cols = min(max(req.cols, 1), 4000)
    res = divergence(list(pairs()), r0, r1, span0=span0, event=req.event, k=k, floor=floor, persist=persist, cols=cols,
                     spark_n=min(max(req.spark, 8), 2000))
    for key in ("ranked", "already", "same"):
        for x in res[key]:
            x["idA"], x["idB"] = f"{a_names[x['name']]}/{x['name']}", f"{b_names[x['name']]}/{x['name']}"
            if "t" in x:
                x["tA"] = x["t"] + shift
    return {"runsA": req.runsA, "runsB": req.runsB, "align": req.align, **lined,
            "range": {"kind": req.range, "t0": r0, "t1": r1, "event": req.event,
                      "eventA": req.event + shift if req.event is not None else None},
            "cols": cols, "settings": {"k": k, "floor": floor, "persist": persist}, **res,
            "onlyA": [n for n in a_names if n not in b_names], "onlyB": [n for n in b_names if n not in a_names]}


@router.post("/api/divergence")
async def divergence_route(req: DivergenceRequest):
    """IV5: where two runs parted - the signals ranked by when A - B left its threshold (candidates, not causes)."""
    return await heavy(divergence_of, req)
