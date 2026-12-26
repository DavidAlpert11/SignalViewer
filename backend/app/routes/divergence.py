"""IV5: Where did the runs part - two runs (or files) lined up in time, which signals came apart first, in what order
(svcore/divergence.py). Earlier is a candidate, not a cause: where they parted shows how a change spread.

The request and the answer, for the screen (every time is run B's as shown - its time offset applied - unless named
otherwise; signals are matched by name):

Request (DivergenceRequest):
    runsA, runsB    the run ids of each side: one file, or the files of a joined recording (a member file alone is a
                    run of its own). The difference is A - B.
    align           how A is lined up with B: "start" (the same time from each one's start, default), "aligned" (as
                    shown, the files' time offsets), "state" (from the start of the same occurrence of a state, as What
                    changed's compare), "auto" (from the start, then moved by the best match of one signal, auto_shift),
                    "shift" (IV10: by a given shift - `shiftBy`, A's time = B's time + shiftBy on the files' shown times;
                    the screen's *Line up by ...* asks it with timeShift.shift)
    state           align "state": the state signal's name; stateAt: a moment in B inside the occurrence wanted
                    (default: the span's start, else the event, else B's start)
    alignSignal     align "auto": the signal's name to match (default: the first common one that moves)
    shiftBy         align "shift": the shift (s)
    range           "whole" (the overlap, default), "span" (t0..t1, the cursors), "event" (from the start to `event`)
    t0, t1          range "span"
    event           a moment marked in B: range "event" ends there; with any range the difference there is given
    signals         names to look at (default: every name both sides have)
    k               the threshold's noise part: k x the noise of A - B (default 4)
    floor           OPTIONAL "ignore differences smaller than this share of the signal's range" (default 0 = off): for a
                    simulation whose solver adds numeric chatter. The threshold of each signal, at each sample, is
                    max(k x noise, 1.5 x the step its values are written with at that size (the resolution: rounding
                    alone differs by at most one step), floor x range)
    persist         samples in a row above the threshold that count as parted (default 3; a measured pair: samples of
                    the smoothed difference)
    Each signal is judged in one of two regimes, chosen from its data (`regime`): "noiseFree" (a simulation: both runs'
    noise at the level of their rounding - or the noise of A - B itself there: two runs that carry the same noise, a
    seeded noise model with one parameter changed) - |A - B| sample by sample against the threshold, partings exact;
    "measured" - the noise read from A - B itself (correlated noise counts; noise both runs share is none) - the threshold follows the LOCAL noise (the robust
    scatter of A - B about its level in neighbouring windows, never below the usual noise: noise that grows with the
    signal or in a phase is judged where it is) -, its running median (the level) against the threshold,
    a raw excursion above 2 x the threshold (a short event, the spike rule), and the scatter of A - B rising clearly
    above its usual for 3 windows in a row, not explained by both runs getting noisier alike and not a slow wander
    (a vibration or a limit cycle in one run, the spread rule).
    cols, spark     the heat map's columns over the range (default 400, at most 4000); the A-over-B picture's points
    reference       IV9: "A" (default) or "B" - the run that is fine; the story's events are what the other one does

Answer:
    runsA, runsB, align, shift (A's time = B's time + shift), alignSignal (auto), state {name, value, text} (state),
    range {kind, t0, t1, event, eventA} - the range looked at, the heat map's columns cover [t0, t1] in `cols` equal parts,
    cols, settings {k, floor, persist},
    ranked   the signals that parted inside the range, earliest first; each:
             name, idA, idB (signal ids, to plot), t (when it parted, B's time), tA (A's time), up (A above B there),
             t is the first sample of the run above the threshold (measured: of the smoothed level, of the raw run for
             a spike, of the short-window scatter for a spread); tUncertainty (s): 0 noise-free; measured - a spike: 0,
             a spread: one window, the level: half the smoothing window + the time since the level was last within a
             tenth of the threshold (a step: ~the window; a slow ramp or a drift: its whole climb), or - a lasting step
             far below the noise found by a mean over many samples - the change point's own range; when several rules
             part within one reference window (10 smoothing windows) it covers all of them - the screen says "about";
             by ("level" | "spike" | "spread": which rule found it first),
             regime ("noiseFree" | "measured"),
             stay (the share of the range after it that it stays apart), threshold (its largest over the range: the
             noisiest stretch or the largest size), thresholdAt (at t: what the difference crossed - print it beside t;
             a measured pair's threshold follows the local noise, so the two differ), thresholdFrom ("noise" | "resolution" | "sensitivity": what set it - the screen says it;
             "resolution": noise-free data, any difference beyond the written digits counts), noise (noise-free: the
             runs' white noise; measured: the noise of A - B), range, rate (the coarser
             sample rate), period (an angle), overlap [lo, hi], group (index into `groups`: a tie),
             follows {name, lag, r} (the chain: the earlier signal whose difference this one's follows, by `lag` s;
             lag null = the order only - the match fits about as well at any shift, a ramp on a ramp - show no lag),
             peak {t, d, ratio, threshold}, atEnd {t, d, ratio, threshold} (the threshold at that time),
             atEvent {d, ratio} (d = A - B raw; ratio as heat),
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
    onlyA, onlyB   names only one side has (each side's own names)
    pairedAs  [{name, a, b}] (when any) the pairs whose names differ only by a unit written in the name or a '/' for a
             '.' (svcore/investigate_runs.py `pair_names`): each item is named `name`, read as `a` in A and `b` in B
    unitsDiffer  [{a, b}] (when any) names that match but whose units differ - not compared, listed in onlyA / onlyB
    inputs   [{name, a, b}] what differs in the inputs: of EVERY name both have (whatever `signals` asks), the ones
             constant in both with different values (a, b: A's and B's value) - often the parameter that changed
    stampsDiffer  [{name, a, b}] (when any) constants that differ but are part of a time stamp (a date, a GPS week) -
             not inputs
    reference  the reference run asked
    story    IV9: what happened, in order - the full story [{t, kind, signals, brief, ...}]: the partings (`parted`, a
             tie one line) and the events read from the data (outside, relation, jump, limit, state, runaway, nodata,
             ends, cascade; singular as an explanation; drift - A - B a random walk, two sums of noise: quiet, never first
             when anything else parted, its ranked items `drift: "walk"`); each kind's fields and rules: svcore/divergence_story.py. Each
             line `brief` or not (the brief account: at most 2 E + 1 lines); from the cascade on no parted / outside /
             runaway line
    storyLeft  the partings without a line of their own (from the cascade on)
    lookFirst  {parted, event}: the first parting, and the first thing the other run did that the reference never did;
             shift: the story's `shift` line when that shift explains every parting (said first)
    answer     which signal parted first, in one answer (svcore/parted_answer.py: the earliest to leave its own noise,
               when, how many times its noise, what followed it; signals that cannot be ordered are said together), and
               `text` {en, he}: its sentence - the one the report and `signalviewer-cli parted` print
    timeShift  IV10, only when something parted and one shift in time explains partings (svcore/time_shift.py: estimated
             from up to 24 signals - the parted first, then some that stayed the same -, each its own best match, the
             ones that agree grouped; the parted ones judged again lined up by it). Never applied: the answer above is
             for the lining up asked. Fields: shift (s, as `shift`: give it as shiftBy to line up that way), later (s:
             how much later B is than A as lined up now), uncertainty (s), signals (the names that show it),
             explains ("all": lined up by it nothing parts; "some": fewer part; "none"), partedWith (how many would
             still part - or newly part, of the signals it was read on - lined up by it), partedWithout (how many part
             now), cameTogether (the parted names that no longer part lined up by it), first {name, t, tUncertainty}
             (the first that still parts then, B's time), checked (only the first this many parted were judged again:
             partedWith, explains and cameTogether are of those), groups [{later, uncertainty, signals, shifted}] (when the signals do
             not all agree: these are later by X, the others are not - a delay in part of the chain), drift {start,
             end, t0, t1, rate, signals} (the shift read at the start and the end of the overlap grows evenly - two
             clocks at different rates; rate in s per s). Said once: as lookFirst.shift when it explains every parting
             (the account then holds only the partings of the lining up asked), else as the account's first line -
             either {kind "shift", t (the range's start), signals, later, uncertainty, explains, partedWith,
             partedWithout, first?, groups?, drift?}
    ranked items may also carry: artefact ("singular": an Euler angle's parting where its triple is singular),
             afterCascade (true), pseudo ("attitudeAngle": the angle between the two runs' attitudes from a quaternion
             both have, `of` its four names; idA / idB null - no series of its own)
    ranked and same items may also carry: gaps [{run, t0, t1}] (holes in one run's samples - no data there, never
             compared; the story tells them as nodata, cause "gap"); same items: onlyNoise (true: both
             runs are nothing but noise about one level - only level and scatter were compared), unrelated (true: a measured pair whose
             runs share no common variation - the same only in level and spread); ranked / already items: copy (true:
             the runs carried the very same samples while they moved and stop being copies at t - not a level change);
             any item: times, timesOf (how far out, in times the noise it was found against; "digits": noise-free, times
             the last written digit), few (the samples in common, when too few to know its noise), wanders (same items: a
             slow noise of both runs or a slow difference - not told apart); short {count, t, samples} (differences beyond the threshold for fewer than `persist` samples in a
             row - no parting - before any parting in the range)
"""
from typing import List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.common import fail, heavy
from app.store import store

router = APIRouter()


class DivergenceRequest(BaseModel):
    runsA: List[str]
    runsB: List[str]
    align: str = "start"
    state: Optional[str] = None
    stateAt: Optional[float] = None
    alignSignal: Optional[str] = None
    shiftBy: Optional[float] = None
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
    reference: str = "A"


def divergence_of(req: DivergenceRequest) -> dict:
    """IV8: the lining up, the pairing by name and the range are in svcore/investigate_runs.py, which the command
    line's `parted` calls too."""
    from app.reportparts_investigate import answer_sentence
    from svcore.investigate_runs import PartedRequest, RequestError, where_parted
    try:
        res = where_parted(store._source(), PartedRequest(**req.model_dump()))
        res["answer"]["text"] = {lang: answer_sentence(res, lang) for lang in ("en", "he")}
        return res
    except RequestError as e:
        fail(e.status, str(e))


@router.post("/api/divergence")
async def divergence_route(req: DivergenceRequest):
    """IV5: where two runs parted - the signals ranked by when A - B left its threshold (candidates, not causes)."""
    return await heavy(divergence_of, req, abandon=True)   # IV perf: a newer question stops this one
