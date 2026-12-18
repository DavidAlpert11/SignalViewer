"""IV8: What changed and Where they parted as requests - the lining up of two recordings, the pairing of their signals
by name, the range - over a `Source` (svcore/investigate.py). The app's routes (/api/firstchange, /api/divergence) and
the command line (`signalviewer-cli changed` / `parted`) call these: one implementation, read through whatever holds the
files (the app's store, or the files the command line opened). Moved from app/routes/analysis.py and
app/routes/divergence.py with their behaviour unchanged; the fields of each request and answer are described there.

Earlier is a candidate, not a cause: where two runs parted shows how a change spread, not what caused it."""
import os
import pickle
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from svcore.investigate import Source, change_clusters, first_changes
from svcore.memcache import CACHE

ALIGNS = ("start", "aligned", "state", "auto", "shift")
RANGES = ("whole", "span", "event")


class RequestError(ValueError):
    """Something the asker has to change; `status` is the HTTP status the app answers with (404: a file not open)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ------------------------------------------------------------------ the recordings, by run ids
def find(src: Source, rids: List[str], name: str) -> Optional[str]:
    """The first of these runs that has a signal of this name."""
    for rid in rids:
        have = src.signals(rid)
        if have is not None and name in have:
            return rid
    return None


def rec_start(src: Source, rids: List[str]) -> Optional[float]:
    """Where a recording starts as shown (its time offset applied), as /api/runs says."""
    got = [s[0] for s in (src.span(r) for r in rids) if s is not None]
    return min(got) if got else None


def state_enters(src: Source, rids: List[str], name: str, at: Optional[float] = None,
                 value: Optional[float] = None, label: Optional[str] = None) -> Tuple[List[float], Optional[float], Optional[str]]:
    """When the state `name` enters a value in this recording: the value it holds at `at` (A), or the value with the
    same text / number (B - the codes of two files may differ, their texts not). Returns (enters, value, its text)."""
    from svcore.firstchange import state_starts, value_at
    rid = find(src, rids, name)
    if rid is None:
        return [], None, None
    try:
        t, y = src.signal(f"{rid}/{name}")
    except (KeyError, ValueError):
        return [], None, None
    labels = (src.signals(rid) or {}).get(name) or {}
    if at is not None:
        value = value_at(t, y, at)
    elif label is not None:
        value = next((float(c) for c, x in labels.items() if x == label), value)
    if value is None:
        return [], None, None
    return state_starts(t, y, value), value, labels.get(int(value)) if float(value).is_integer() else None


# ------------------------------------------------------------------ What changed (/api/firstchange)
@dataclass
class ChangedRequest:
    a: float
    b: float
    sigs: List[str] = field(default_factory=list)
    runs: List[str] = field(default_factory=list)
    baseA: Optional[float] = None
    baseB: Optional[float] = None
    k: float = 4.0
    persist: int = 3
    refs: List[str] = field(default_factory=list)
    event: Optional[str] = None
    recording: List[str] = field(default_factory=list)
    compare: List[str] = field(default_factory=list)
    align: str = "start"
    state: Optional[str] = None


def _compared(src: Source, req: ChangedRequest, items: List[dict], given: Optional[Tuple[float, float]]) -> dict:
    """MR7: the same analysis on the compared recording, in a window lined up with the event's."""
    from svcore.firstchange import ALIGNS as CMP_ALIGNS, compare_shift, compared_column
    align = req.align if req.align in CMP_ALIGNS else "start"
    out: dict = {"runs": req.compare, "align": align, "shift": None, "items": {}}
    mine = req.recording or list(dict.fromkeys(req.runs + [s.partition("/")[0] for s in req.sigs]))
    ea = eb = None
    if align == "state":
        if not req.state:
            out["why"] = "nostate"
            return out
        ea, va, la = state_enters(src, mine, req.state, at=req.a)
        eb, _, _ = state_enters(src, req.compare, req.state, value=va, label=la)
        out["state"] = {"name": req.state, "value": va, "text": la}
    shift = compare_shift(align, req.a, rec_start(src, mine), rec_start(src, req.compare), ea, eb)
    if shift is None:
        out["why"] = "nostate" if align == "state" else "nostart"
        return out
    names = [str(x["name"]) for x in items if not x.get("skip")]
    sigs = [f"{rid}/{n}" for n in names for rid in [find(src, req.compare, n)] if rid]
    base = (given[0] + shift, given[1] + shift) if given else None
    theirs = first_changes(src, sigs, [], req.a + shift, req.b + shift, base, max(1.0, req.k), max(1, req.persist))
    out.update(shift=shift, items=compared_column(theirs, names))
    return out


def what_changed(src: Source, req: ChangedRequest) -> dict:
    """Which signals changed first around [a, b] (candidates, not causes) - the answer of /api/firstchange."""
    from svcore.firstchange import WEIGHTS
    if req.b <= req.a:
        raise RequestError("Put both cursors around the moment (the second after the first).")
    given: Optional[Tuple[float, float]] = None
    if req.baseA is not None and req.baseB is not None and req.baseB > req.baseA:
        given = (req.baseA, req.baseB)
    items = first_changes(src, req.sigs, req.runs, req.a, req.b, given, max(1.0, req.k), max(1, req.persist))
    # the baseline shown: the one most signals used (the default is fitted to where each one's data starts)
    used = Counter(tuple(x["base"]) for x in items if x.get("base"))
    base = list(used.most_common(1)[0][0]) if used else [req.a, req.a]
    # nothing before the span to learn the usual level from: say so (it is not "nothing changed")
    no_room = bool(items) and all(x["status"] == "nodata" for x in items) and base[1] - base[0] <= 0
    more = change_clusters(src, items, req.a, req.b, [r for r in req.refs if r not in req.runs], max(1.0, req.k),
                           max(1, req.persist), req.event)
    skipped: Dict[str, int] = {}
    for x in items:
        if x.get("skip"):
            skipped[x["skip"]] = skipped.get(x["skip"], 0) + 1
    compared = _compared(src, req, items, given) if req.compare else None
    return {"items": items, "base": base, "noRoom": no_room, **more, "weights": WEIGHTS, "skipped": skipped, "compared": compared}


# ------------------------------------------------------------------ Where they parted (/api/divergence)
@dataclass
class PartedRequest:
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
    signals: List[str] = field(default_factory=list)
    k: float = 4.0
    floor: float = 0.0
    persist: int = 3
    cols: int = 400
    spark: int = 120
    reference: str = "A"


def _names(src: Source, rids: List[str]) -> Dict[str, str]:
    """name -> the first of these runs that has it, in the runs' order (a joined recording's files)."""
    out: Dict[str, str] = {}
    for rid in rids:
        have = src.signals(rid)
        if have is None:
            raise RequestError("One of the chosen files is no longer open. Choose the runs again.", 404)
        for n in have:
            out.setdefault(n, rid)
    return out


def few_shared(na: int, nb: int, both: int) -> bool:
    """Two recordings that share few signal names are probably not runs of one system (the owner's decision, finding
    22): under half of the smaller side's names in common - the Join question's own test of "runs of one system"
    (frontend recGroups.ts looksLikeRuns: shared >= 0.5 of the smaller set). The analysis still runs; the answer says it."""
    return both < 0.5 * min(na, nb)


def _span(src: Source, rids: List[str]) -> Tuple[float, float]:
    """Where a recording starts and ends as shown (its time offset applied)."""
    got = [s for s in (src.span(r) for r in rids) if s is not None]
    if not got:
        raise RequestError("A chosen file has no samples.")
    return min(s[0] for s in got), max(s[1] for s in got)


def _shift(src: Source, req: PartedRequest, a_names: Dict[str, str], b_names: Dict[str, str], common: List[str]) -> dict:
    """How A is lined up with B: {shift (A's time = B's time + shift), and what it came from}."""
    from svcore.compare import auto_shift
    from svcore.firstchange import compare_shift, uninformative
    (sa, _), (sb, _) = _span(src, req.runsA), _span(src, req.runsB)
    if req.align == "state":
        if not req.state:
            raise RequestError("Choose the state signal both runs are counted from.")
        at = req.stateAt if req.stateAt is not None else (req.t0 if req.range == "span" else req.event if req.range == "event" else None)
        eb, vb, lb = state_enters(src, req.runsB, req.state, at=at if at is not None else sb)
        ea, _, _ = state_enters(src, req.runsA, req.state, value=vb, label=lb)
        # B holds the moment; A is the one moved: compare_shift's "event" recording is B
        s = compare_shift("state", at if at is not None else sb, sb, sa, eb, ea)
        if s is None:
            raise RequestError(f"The runs cannot be lined up on {req.state}: one of them never enters the state B is in there.")
        return {"shift": s, "state": {"name": req.state, "value": vb, "text": lb}}
    if req.align == "shift":                     # IV10: a given shift (the one found by itself, Line up by ...)
        if req.shiftBy is None or not np.isfinite(req.shiftBy):
            raise RequestError("Line up by a shift: give the shift (A's time = B's time + shift, in seconds).")
        return {"shift": float(req.shiftBy)}
    s0 = float(compare_shift("aligned" if req.align == "aligned" else "start", sb, sb, sa) or 0.0)
    if req.align != "auto":
        return {"shift": s0}
    pick = req.alignSignal
    if pick is None:
        for n in common:
            tb, yb = src.signal(f"{b_names[n]}/{n}")
            if len(tb) > 2 and uninformative(np.asarray(tb, float), np.asarray(yb, float), float(tb[0]), float(tb[-1])) is None:
                pick = n
                break
    if pick is None or pick not in a_names or pick not in b_names:
        raise RequestError("Choose a signal both runs have, to line them up by.")
    ta, ya = src.signal(f"{a_names[pick]}/{pick}")
    tb, yb = src.signal(f"{b_names[pick]}/{pick}")
    # auto_shift: what to ADD to A (on the start-lined clock) to match B
    s = auto_shift((np.asarray(tb), np.asarray(yb)), (np.asarray(ta) - s0, np.asarray(ya)))
    return {"shift": s0 - s, "alignSignal": pick}


def where_parted(src: Source, req: PartedRequest) -> dict:
    """Where two runs parted - the signals ranked by when A - B left its threshold (candidates, not causes): the answer
    of /api/divergence."""
    from svcore.divergence import heat_again
    from svcore.divergence_story import story
    if req.align not in ALIGNS:
        raise RequestError(f"Line up: one of {', '.join(ALIGNS)}.")
    if req.range not in RANGES:
        raise RequestError(f"Range: one of {', '.join(RANGES)}.")
    if not req.runsA or not req.runsB:
        raise RequestError("Choose two runs to compare.")
    a_names, b_names = _names(src, req.runsA), _names(src, req.runsB)
    both = [n for n in a_names if n in b_names]
    common = [n for n in both if not req.signals or n in req.signals]
    if not both:
        raise RequestError(no_common(list(a_names), list(b_names)))
    if not common:
        raise RequestError(f"None of the signals asked is in both runs ({', '.join(req.signals[:5])}). "
                           f"Both have {_few(both)}: ask for some of those.")
    lined = _shift(src, req, a_names, b_names, common)
    shift = float(lined["shift"])
    (sa, ea), (sb, eb) = _span(src, req.runsA), _span(src, req.runsB)
    lo, hi = max(sb, sa - shift), min(eb, ea - shift)
    if hi <= lo:
        raise RequestError("Lined up this way the runs do not overlap in time. Try another way of lining them up.")
    span0 = None
    if req.range == "span":
        if req.t0 is None or req.t1 is None or req.t1 <= req.t0:
            raise RequestError("Put both cursors around the span (the second after the first).")
        r0, r1, span0 = max(lo, req.t0), min(hi, req.t1), max(lo, req.t0)
    elif req.range == "event":
        if req.event is None:
            raise RequestError("Mark the moment in run B first.")
        if not lo < req.event <= hi:          # never silently the whole run (an event at 500 s of a 40 s run)
            raise RequestError(f"The moment {req.event:g} s is outside the time both runs cover ({lo:.6g} .. {hi:.6g} s on B's clock). "
                               "Mark a moment inside it.")
        r0, r1 = lo, req.event
    else:
        r0, r1 = lo, hi
    if r1 <= r0:
        raise RequestError(f"The range is outside the time both runs cover ({lo:.6g} .. {hi:.6g} s on B's clock). "
                           "Choose a span inside it.")

    labels = {n: ((src.signals(a_names[n]) or {}).get(n) or {}, (src.signals(b_names[n]) or {}).get(n) or {}) for n in common}

    told_labels = dict(labels)                                # as the files give them (`pairs` replaces a state's)

    def pairs(at: float, names: List[str], labs: Dict[str, Tuple[dict, dict]]):
        """(name, A on B's clock - lined up by `at`, B) of these names; `labs` gets a state's texts in common."""
        from svcore.divergence import by_text
        on_b: Dict[int, Tuple[np.ndarray, np.ndarray]] = {}   # A's time on B's clock, once per time vector (IV perf)
        for n in names:
            try:
                ta, ya = src.signal(f"{a_names[n]}/{n}")
                tb, yb = src.signal(f"{b_names[n]}/{n}")
            except (KeyError, ValueError):
                continue
            if told_labels[n][0] or told_labels[n][1]:  # a state with texts: compared by its texts, not its codes
                ya, yb, both_texts = by_text(np.asarray(ya, dtype=np.float64), told_labels[n][0],
                                             np.asarray(yb, dtype=np.float64), told_labels[n][1])
                labs[n] = (both_texts, both_texts)
            # the signals of one file share their time vector: one copy of it moved, not one per signal (300
            # signals of a million samples: 2.4 GB)
            if id(ta) not in on_b:
                on_b[id(ta)] = (ta, np.asarray(ta, dtype=np.float64) - at)
            yield n, (on_b[id(ta)][1], ya), (tb, yb)
    if req.reference not in ("A", "B"):
        raise RequestError("Reference: A or B - the run that is fine.")
    k, floor, persist = max(0.5, req.k), min(max(0.0, req.floor), 1.0), max(1, req.persist)
    cols = min(max(req.cols, 1), 4000)
    got = list(pairs(shift, common, labels))
    kinds: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
    prepared = _kept(src, a_names, b_names, shift, labels, kinds)
    # IV perf: the same question but the heat map's width (a resize): the answer kept, its heat rows made again
    ask = _asked(src, req, a_names, b_names, both)
    kept = CACHE.get(ask) if ask else None
    if kept is not None:
        out = pickle.loads(kept[0])
        if kept[1] != cols:
            by = {n: (a, b) for n, a, b in got}
            for key in ("ranked", "already", "same"):
                for x in out[key]:
                    if "heat" in x and x["name"] in by:
                        x["heat"] = heat_again(prepared(x["name"], *by[x["name"]]), *by[x["name"]], x["name"], k, floor, (r0, r1, cols))
            out["cols"] = cols
            blob = pickle.dumps(out)
            CACHE.put(ask, (blob, cols), "parted", nbytes=len(blob))
        return out
    # IV perf: the judged pairs do not depend on which run is the reference - only the story does: kept apart, so
    # switching it tells the story again and judges nothing again
    judged = _asked(src, req, a_names, b_names, both, drop="reference")
    hit = CACHE.get(judged) if judged else None
    if hit is not None:
        res, ts, told_kinds = pickle.loads(hit)
        kinds.update(told_kinds)                      # what `inputs` would otherwise read again
    else:
        res, ts = _judged(src, req, got, prepared, a_names, b_names, told_labels, pairs, shift, r0, r1, span0, k, floor,
                          persist, cols)
        if judged:
            blob = pickle.dumps((res, ts, kinds))         # before the story marks the ranked items
            CACHE.put(judged, blob, "parted", nbytes=len(blob))
    states = {n for n in common if labels[n][0] or labels[n][1] or src.discrete(f"{a_names[n]}/{n}")
              or src.discrete(f"{b_names[n]}/{n}")}
    told = story(got, res, r0, r1, reference=req.reference, persist=persist, labels=labels, states=states,
                 ends={"A": ea - shift, "B": eb}, k=k, floor=floor)
    if ts:
        line = {"t": float(r0), "kind": "shift", "signals": ts["signals"], "brief": True,
                **{key: ts[key] for key in ("later", "uncertainty", "explains", "partedWith", "partedWithout", "first",
                                            "groups", "drift") if key in ts}}
        # said once: where to look first when it explains every parting (the account below it is then the shift's,
        # not a finding - the screen, the report and the CLI say so in one line); else the account's first line, which
        # the partings after it need
        if ts["explains"] == "all":
            told["lookFirst"] = {**(told.get("lookFirst") or {}), "shift": line}
        else:
            told["story"] = [line] + list(told.get("story") or [])
    out = {"runsA": req.runsA, "runsB": req.runsB, "align": req.align, **lined, "reference": req.reference,
           **({"timeShift": ts} if ts else {}),
           **told, "inputs": inputs(src, both, a_names, b_names, shift, kinds),
           "range": {"kind": req.range, "t0": r0, "t1": r1, "event": req.event,
                     "eventA": req.event + shift if req.event is not None else None},
           "cols": cols, "settings": {"k": k, "floor": floor, "persist": persist}, **res,
           "onlyA": [n for n in a_names if n not in b_names], "onlyB": [n for n in b_names if n not in a_names],
           **({"fewShared": {"common": len(both), "a": len(a_names), "b": len(b_names)}}
              if few_shared(len(a_names), len(b_names), len(both)) else {})}
    if ask:
        blob = pickle.dumps(out)
        CACHE.put(ask, (blob, cols), "parted", nbytes=len(blob))
    return out


def _judged(src: Source, req: PartedRequest, got: list, prepared, a_names: Dict[str, str], b_names: Dict[str, str],
            labels: Dict[str, Tuple[dict, dict]], pairs, shift: float, r0: float, r1: float, span0: Optional[float],
            k: float, floor: float, persist: int, cols: int) -> Tuple[dict, Optional[dict]]:
    """Every pair judged (`divergence`), the attitudes' angle, each item's signal ids, and whether one shift in time
    explains the partings - what does not depend on the reference."""
    from svcore.divergence import divergence
    from svcore.divergence_story import attitude_angles
    res = divergence(got, r0, r1, span0=span0, event=req.event, k=k, floor=floor, persist=persist, cols=cols,
                     spark_n=min(max(req.spark, 8), 2000), prepared=prepared)
    res["range"] = {"t0": r0, "t1": r1}
    attitude_angles(got, res)                     # IV9: the angle between the two runs' attitudes, ranked as a signal
    del res["range"]
    for key in ("ranked", "already", "same"):
        for x in res[key]:
            if x.get("pseudo"):
                x["idA"] = x["idB"] = None
            else:
                x["idA"], x["idB"] = f"{a_names[x['name']]}/{x['name']}", f"{b_names[x['name']]}/{x['name']}"
            if "t" in x:
                x["tA"] = x["t"] + shift
    ts = None
    if res["ranked"] or res["already"]:          # IV10: does one shift in time explain the partings? said, never applied
        ts = time_shift(src, got, res, shift, a_names, b_names, labels, pairs, r0, r1, span0,
                        dict(k=k, floor=floor, persist=persist))
    return res, ts


RECHECK = 16        # IV10: the signals judged again lined up by the shift found - the parted first, then those that stayed
                    # the same and say they are not shifted (they would part: a group); judging one again costs what
                    # reading it did, so bounded whatever the number of signals (`checked` says so)


def time_shift(src: Source, got: list, res: dict, shift: float, a_names: Dict[str, str], b_names: Dict[str, str],
               labels: Dict[str, Tuple[dict, dict]], pairs, r0: float, r1: float, span0: Optional[float],
               how: dict) -> Optional[dict]:
    """IV10: whether one shift in time explains the partings (svcore/time_shift.py estimates it from the parted signals
    and some that stayed the same; here the parted ones - and those voters - are judged again lined up by it, kept in
    the memory cache by that lining up so *Line up by* reads nothing again). None when no shift is found, or lined up
    by it fewer than MIN_SUPPORT parted signals come together and the clocks do not drift. The fields: the route's
    docstring (app/routes/divergence.py, `timeShift`)."""
    from svcore.divergence import judge
    from svcore.time_shift import MIN_SUPPORT, VOTERS, estimate
    by = {n: (a, b) for n, a, b in got}
    parted = [x["name"] for x in res["ranked"] + res["already"] if not x.get("pseudo") and x["name"] in by]
    moving = [x["name"] for x in res["same"] if not x.get("pseudo") and x["name"] in by]
    voters = (parted + moving)[:VOTERS]
    est = estimate([(n, *by[n]) for n in voters], r0, r1)
    if est is None:
        return None
    at = shift - est["later"]                    # B later by `later`: A's time = B's time + shift - later
    still_same = {n for g in est["groups"] if not g["shifted"] for n in g["signals"]} - set(parted)
    check = (parted + [n for n in voters if n in still_same])[:RECHECK]
    kinds: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
    prepared = _kept(src, a_names, b_names, at, {n: labels[n] for n in check}, kinds)
    still = []
    for n, a, b in pairs(at, check, {}):
        x = judge(prepared(n, a, b), a, b, n, r0, r1, span0=span0, **how)
        if x["status"] in ("parted", "already"):
            still.append(x)
    still.sort(key=lambda x: x["t"])
    gone = [n for n in check if n in parted and n not in {x["name"] for x in still}]
    # the shift is a finding only when the signals that show it come together lined up by it (signals that merely
    # stop parting in a shorter overlap say nothing about it)
    if len([n for n in gone if n in est["signals"]]) < MIN_SUPPORT and "drift" not in est:
        return None
    # of the signals judged again: how many would part lined up by it, against how many of them part now
    left, now = len(still), min(len(parted), RECHECK)
    out = {"shift": at, "later": est["later"], "uncertainty": est["uncertainty"], "signals": est["signals"],
           "explains": "all" if left == 0 else "some" if left < now else "none",
           "partedWith": left, "partedWithout": len(parted), "cameTogether": gone,
           **({"first": {"name": still[0]["name"], "t": still[0]["t"], "tUncertainty": still[0].get("tUncertainty", 0.0)}}
              if still else {}),
           **({"checked": RECHECK} if len(parted) > RECHECK else {}),
           **({"groups": est["groups"]} if len(est["groups"]) > 1 else {}),
           **({"drift": est["drift"]} if "drift" in est else {})}
    return out


def _asked(src: Source, req: PartedRequest, a_names: Dict[str, str], b_names: Dict[str, str],
           both: List[str], drop: str = "cols") -> Optional[tuple]:
    """IV perf: the key of a Where they parted answer whatever its heat map's width - the request but `cols`, and the
    version of every signal the answer reads (each name both runs have: `inputs` reads them all); `drop`
    "reference": of its judged pairs, whatever the reference. None when a version is unknown (not kept)."""
    vs = []
    for n in both:
        va, vb = src.version(f"{a_names[n]}/{n}"), src.version(f"{b_names[n]}/{n}")
        if va is None or vb is None:
            return None
        vs.append((n, va, vb))
    asked = {key: tuple(v) if isinstance(v, list) else v for key, v in asdict(req).items() if key != drop}
    return ("parted-answer" if drop == "cols" else "parted-judged", tuple(sorted(asked.items())), tuple(vs))


def _kept(src: Source, a_names: Dict[str, str], b_names: Dict[str, str], shift: float,
          labels: Dict[str, Tuple[dict, dict]], kinds: Dict[str, Tuple[Optional[str], Optional[str]]]):
    """IV perf: `divergence`'s `prepared` - what is read of each pair whatever is asked of it (svcore/divergence.py
    `prepare`), kept in the memory cache by both signals' versions and the lining up, so a question asked again (the
    heat map's width, the sensitivity, the range, the reference, Show all) judges it again without reading it again.
    Within the cache's budget: one question keeps at most half of it (300 signals of a million samples do not push
    everything else out, nor themselves). A stopped request stops here, between two signals. `kinds`: filled with
    what `uninformative` said of each pair compared by its values (for `inputs`)."""
    from svcore.divergence import prepare
    from svcore.load_common import check_cancelled
    from svcore.memcache import nbytes_of
    room = [CACHE.limit // 2]

    def prepared(name: str, a, b) -> dict:
        check_cancelled()
        va, vb = src.version(f"{a_names[name]}/{name}"), src.version(f"{b_names[name]}/{name}")
        key = ("parted", name, va, vb, shift) if va is not None and vb is not None else None
        p = CACHE.get(key) if key else None
        if p is None:
            p = prepare(a, b, name)
            kept = {k: v for k, v in p.items() if k != "_lined"}     # the lined-up pair is for this judge only
            nb = nbytes_of(kept)
            if key and nb <= room[0]:
                room[0] -= nb
                CACHE.put(key, kept, "parted", nbytes=nb)
        if "kinds" in p and not (labels[name][0] or labels[name][1]):      # a state by its texts: read as values there
            kinds[name] = p["kinds"]
        return p
    return prepared


def inputs(src: Source, names: List[str], a_names: Dict[str, str], b_names: Dict[str, str], shift: float,
           kinds: Optional[Dict[str, Tuple[Optional[str], Optional[str]]]] = None) -> List[dict]:
    """What differs in the inputs: of EVERY name both runs have (whatever signals were asked), the ones constant in
    both with different values - often the parameter that was changed. [{name, a, b}] (the same rule as the analysis'
    `constantDiffers`: svcore/divergence.py `constants`). `kinds`: what `uninformative` said of some pairs already."""
    from svcore.divergence import constants
    from svcore.firstchange import uninformative
    out = []
    for n in names:
        try:
            ta, ya = src.signal(f"{a_names[n]}/{n}")
            tb, yb = src.signal(f"{b_names[n]}/{n}")
        except (KeyError, ValueError):
            continue
        ta, ya, tb, yb = (np.asarray(x, dtype=np.float64) for x in (ta, ya, tb, yb))
        ta = ta - shift
        if len(ta) < 2 or len(tb) < 2:
            continue
        lo, hi = max(float(ta[0]), float(tb[0])), min(float(ta[-1]), float(tb[-1]))
        if hi <= lo:
            continue
        ka, kb = (kinds or {}).get(n) or (uninformative(ta, ya, lo, hi), uninformative(tb, yb, lo, hi))
        if not ka == kb == "constant":
            continue
        va, vb = constants(ta, ya, tb, yb, lo)
        if abs(va - vb) > 1e-9 * max(1.0, abs(va), abs(vb)):
            out.append({"name": n, "a": va, "b": vb})
    return out


def _few(names: List[str], n: int = 5) -> str:
    return ", ".join(names[:n]) + (f", ... ({len(names)} in all)" if len(names) > n else f" ({len(names)})")


def _affix(names: List[str], end: bool) -> str:
    """What every name starts (end: ends) with, up to a separator ("sim." of sim.x, sim.y); '' when nothing is."""
    if len(names) < 2:
        return ""
    rev = [x[::-1] for x in names] if end else names
    p = os.path.commonprefix(rev)
    cut = max((i + 1 for i, c in enumerate(p) if not c.isalnum()), default=0)
    p = p[:cut]
    return p[::-1] if end else p


def no_common(a: List[str], b: List[str]) -> str:
    """Why two runs have no signal of the same name, and what to do: what each side has, and whether the names look
    alike but for their case or a prefix / suffix (a name map is not supported yet - only said)."""
    msg = (f"The two runs have no signal of the same name: A has {_few(a)}; B has {_few(b)}.")
    alike = ""
    if {x.lower() for x in a} & {x.lower() for x in b}:
        alike = " The names look alike except for upper / lower case."
    else:
        for end, word in ((False, "prefix"), (True, "suffix")):
            pa, pb = _affix(a, end), _affix(b, end)
            if not (pa or pb) or pa == pb:
                continue
            strip = (lambda x, p: x[:-len(p)] if p else x) if end else (lambda x, p: x[len(p):])
            if {strip(x, pa) for x in a} & {strip(x, pb) for x in b}:
                said = " and ".join(f"'{p}' in {side}" for p, side in ((pa, "A"), (pb, "B")) if p)
                alike = f" The names look alike except for the {word} {said}."
                break
    return (msg + alike + " Signals are paired by their exact names: give them the same names in both files (rename "
            "the columns, or write the files with matching names) - pairing different names (a name map) is not "
            "supported yet. Or check that these are the two runs you meant.")
