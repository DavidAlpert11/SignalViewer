"""Compare runs: similarity, the comparison table, time shift, sync suggestions."""

import asyncio
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel

from app.common import atomic_write, fail
from app.routes.data import _windowed
from app.store import store
from svcore.compare import auto_shift
from svcore.ops import compute_signal_stats
from svcore import reportparts as rp
from svcore.sync import suggest as sync_suggest_fn
from svcore import against_noise
from svcore import tolerances as tolmod
from svcore import units as un

router = APIRouter()




# =============================================================================
# COMPARE (phase 4)
# =============================================================================

class CompareRequest(BaseModel):
    signals: List[str]               # the same signal in several runs
    baseline: str = "mean"           # a signal id from `signals`, or "mean"
    alignment: str = "linear"
    tolAbs: Optional[float] = None
    tolPct: Optional[float] = None
    tolTime: Optional[float] = None  # 1.21: seconds a run may be early / late (Simulink Data Inspector)
    windows: Optional[Dict[str, List[float]]] = None    # T10b: per run [t0, t1] - compared on time since t0
    trace: int = 0                   # U5: > 0 - each run's difference over time (about this many points) with the band
    traceOf: Optional[List[float]] = None         # CMP-1: the trace of [t0, t1] alone (a zoomed plot)
    tolerances: Optional[Dict[str, Any]] = None   # 26.U5: cli compare's tolerances file (replaces tolAbs / tolPct / tolTime)


def _tolerances(req) -> Dict[str, Any]:
    """26.U5: the request's tolerances - the file's format, or the older one-tolerance fields."""
    try:
        return tolmod.parse(req.tolerances) if req.tolerances is not None else tolmod.from_fields(req.tolAbs, req.tolPct, req.tolTime)
    except ValueError as e:
        fail(400, f"Tolerances: {e}.")


def _files(ids: List[str], windows: Optional[Dict[str, List[float]]]) -> Optional[Tuple[float, float]]:
    """The time the files of these signals (or runs) all cover; None over segments - each has its own times - and for a made
    signal, which is no file's."""
    rids = list(dict.fromkeys(i.split("/")[0] for i in ids))
    return store.covers(rids) if not windows and all(r in store.runs for r in rids) else None


@router.post("/api/compare")
def compare(req: CompareRequest):
    try:
        series = [(sid, *_windowed(sid, req.windows)) for sid in req.signals]
        base = req.baseline if req.baseline in req.signals else req.signals[0]
        t = tolmod.for_signal(_tolerances(req), base.split("/", 1)[-1])     # the row's name is the baseline's
        return tolmod.compared(series, req.baseline, t, req.alignment, base.split("/", 1)[-1], _files(req.signals, req.windows),
                               min(max(req.trace, 0), 4000), req.traceOf)
    except KeyError:
        fail(404, "One of the chosen signals is no longer open.")
    except ValueError as e:
        fail(400, str(e))
    except IndexError:
        fail(400, "A run has no samples of this signal inside its segment.")



class CompareAllRequest(BaseModel):
    points: int = 50_000              # per signal; the similarity list asks for fewer
    runs: List[str]
    baselineRun: str = "mean"        # a run id, or "mean"
    alignment: str = "linear"
    tolAbs: Optional[float] = None
    tolPct: Optional[float] = None
    tolTime: Optional[float] = None
    windows: Optional[Dict[str, List[float]]] = None    # T10b: per run [t0, t1] - compared on time since t0
    tolerances: Optional[Dict[str, Any]] = None   # 26.U5: cli compare's tolerances file (replaces tolAbs / tolPct / tolTime)



def compare_table(ca: "CompareAllRequest", progress=None) -> list:
    """Every signal name present in AT LEAST TWO of the chosen files: the spread between
    files (mean, std), the differences against the baseline (RMS, max, mean, std of the
    difference, correlation, tolerance) and per-file statistics over the common time range."""
    from collections import OrderedDict
    from svcore.naming import without_unit
    # C13: a signal matches across files by its name, with or without its unit ("ATT.Roll" in a
    # simulation's .mat, "ATT.Roll [deg]" in the flight log) when that bare name is one signal in each
    # file; "sigs" says which signal of each file a row is (the name shown is the baseline's)
    present: "OrderedDict[str, Dict[str, str]]" = OrderedDict()
    for rid in ca.runs:
        names_of = list(store.get(rid).run.signals.keys())
        bare_count: Dict[str, int] = {}
        for nm in names_of:
            bare_count[without_unit(nm)] = bare_count.get(without_unit(nm), 0) + 1
        for nm in names_of:
            key = without_unit(nm) if bare_count[without_unit(nm)] == 1 else nm
            present.setdefault(key, {})[rid] = nm
    tol = _tolerances(ca)
    _pair_by_tolerances(present, tol, ca.baselineRun if ca.baselineRun in ca.runs else ca.runs[0])
    groups = [g for key, g in present.items() if len(g) >= 2 and not _time_vector(key, g)]
    out: list = []
    covers = _files(ca.runs, ca.windows)
    for k, sigs in enumerate(groups):
        rids = list(sigs)
        name = sigs.get(ca.baselineRun) or sigs[rids[0]]
        ids = [f"{rid}/{sigs[rid]}" for rid in rids]
        base = f"{ca.baselineRun}/{sigs[ca.baselineRun]}" if ca.baselineRun in rids else "mean"
        # OR-N6: every file's signal in the shown name's unit when both name one of a kind ("[deg]" against "[rad]")
        how = {rid: un.match(name, sigs[rid], rp.units_of(rid)) for rid in rids}

        tkey = tolmod.entry_key(tol, name)
        stol = tolmod.for_signal(tol, name, tkey)
        paired = {rid for rid in rids if rid != ca.baselineRun and stol.get("as") and sigs[rid] != name}

        def win(sid: str) -> Tuple[np.ndarray, np.ndarray]:
            t, y = _windowed(sid, ca.windows)
            rid = sid.split("/")[0]
            h = how[rid]
            if rid in paired:                   # M2: a signal paired by hand, on the baseline's scale (gain, offset)
                g, o = float(stol.get("gain", 1) or 1), float(stol.get("offset", 0) or 0)
                return (t, np.asarray(y, dtype=np.float64) * g + o) if (g, o) != (1.0, 0.0) else (t, y)
            return (t, un.convert(np.asarray(y, dtype=np.float64), h["b"], h["a"])) if h["how"] == "converted" else (t, y)
        unit_note = next(({"how": k, **{x: h[x] for x in ("a", "b")}} for k in ("different", "one", "converted")
                          for rid, h in how.items() if h["how"] == k and rid not in paired), None)
        try:
            r = tolmod.compared([(sid, *win(sid)) for sid in ids], base, stol, ca.alignment, name, covers)
        except (ValueError, IndexError) as e:       # IndexError: no sample inside a run's segment
            out.append({"name": name, "runs": rids, "sigs": sigs, "error": str(e) or "No samples in the segment."})
            continue
        said = _against_noise(name, {rid: win(sid) for rid, sid in zip(rids, ids)},
                              ca.baselineRun if ca.baselineRun in rids else rids[0], {rid: store.labels(sid) or {} for rid, sid in zip(rids, ids)})
        lo, hi = r["overlap"]
        files: List[Dict[str, Any]] = []
        period: Optional[float] = None
        for rid, sid in zip(rids, ids):
            t, y = win(sid)
            tt = np.asarray(t, dtype=np.float64)
            inw = (tt >= lo) & (tt <= hi)
            st = rp.with_circular(name, tt[inw], np.asarray(y)[inw], compute_signal_stats(t, y, lo, hi))
            period = st.get("circular") or period
            files.append({"run": rid, "mean": st.get("mean"), "std": st.get("std"), "min": st.get("min"),
                          "max": st.get("max"), "rms": st.get("rms")})
        for x in r["rows"]:
            rid = x["id"].split("/")[0]
            if rid in said:
                said[rid] = against_noise.with_missing(said[rid], x.get("missingPct"))
        diffs = [{"run": x["id"].split("/")[0], "noise": said.get(x["id"].split("/")[0]), **{kk: x.get(kk) for kk in
                  ("rmsDiff", "rmsPct", "matchPct", "maxAbsDiff", "meanDiff", "stdDiff", "correlation", "withinPct", "pass", "outsidePct", "within", "missingPct", "belowNoise", "brief")}}
                 for x in r["rows"] if x.get("valid")]
        # against an all-zero baseline there is no percent: any difference is before those that have one
        share = lambda d: np.inf if d["rmsPct"] is None else d["rmsPct"]                                       # noqa: E731
        worst = max((x for x in r["rows"] if x.get("valid")), key=share, default=None)
        within = [d["within"] for d in diffs if d.get("within")]
        means = [f["mean"] for f in files if f["mean"] is not None]
        stds = [f["std"] for f in files if f["std"] is not None]
        out.append({
            "name": name, "runs": rids, "sigs": sigs, "baseline": "mean" if base == "mean" else ca.baselineRun,
            "meanSpread": rp.circular_spread(means, period) if means else None,   # an angle: the short way round
            "stdSpread": (max(stds) - min(stds)) if stds else None,
            "worstRmsDiff": max((d["rmsDiff"] for d in diffs), default=None),
            "worstRmsPct": max(diffs, key=share)["rmsPct"] if diffs else None,
            "matchPct": max(diffs, key=share)["matchPct"] if diffs else None,       # the least similar file
            "noise": against_noise.worst(list(said.values())),                      # different / same / unknown, and by how much
            "profile": worst.get("profile") if worst else None,                     # where it diverges
            "worstMaxAbs": max((d["maxAbsDiff"] for d in diffs), default=None),
            "minCorrelation": min((d["correlation"] for d in diffs), default=None),
            # CMP-1: three answers - one file that cannot be told makes the row one, unless another is outside
            "within": next((w for w in ("fail", "unknown", "pass") if w in within), None),
            "pass": None if not within else False if "fail" in within else None if "unknown" in within else True,
            # 26.U5: the tolerance this signal is judged by, and the entry of its own (None: the default)
            "tol": stol, "tolKey": tkey, "skipped": bool(stol.get("skip")),
            "files": files, "diffs": diffs, "units": unit_note,
            **({"paired": {rid: sigs[rid] for rid in paired}} if paired else {}),
        })
        if progress:
            progress((k + 1) / max(1, len(groups)), name)
    out.sort(key=lambda x: -(np.inf if x.get("worstRmsPct") is None and (x.get("worstRmsDiff") or 0) > 0 else x.get("worstRmsPct") or -1))
    return out



class ProposeRequest(BaseModel):
    runs: List[str]                                     # the good runs
    names: List[Dict[str, str]]                         # each signal of the list: {run id: its name there}
    windows: Optional[Dict[str, List[float]]] = None


@router.post("/api/compare/propose")
def compare_propose(req: ProposeRequest):
    """CMP-1 (d): for each signal the tolerance these runs teach (svcore/against_noise.py `propose`): [{name, abs, by, n}] -
    nothing is set: the person accepts. A state with texts, and a signal in another unit in one of them, has none."""
    out = []
    try:
        for sigs in req.names:
            ids = [f"{rid}/{sigs[rid]}" for rid in req.runs if rid in sigs]
            if len(ids) < 2 or any(store.labels(i) for i in ids):
                continue
            name = ids[0].split("/", 1)[1]
            if any(un.match(name, sigs[i.split("/")[0]], rp.units_of(i.split("/")[0]))["how"] in ("converted", "different") for i in ids):
                continue
            try:
                got = against_noise.propose([_windowed(i, req.windows) for i in ids], name)
            except (ValueError, IndexError):
                got = None
            if got:
                out.append({"name": name, **got})
    except KeyError:
        fail(404, "One of the chosen files is no longer open.")
    return {"proposed": out}


def _against_noise(name: str, series: Dict[str, Tuple[np.ndarray, np.ndarray]], base: str,
                   labels: Dict[str, Dict[int, str]]) -> Dict[str, Dict[str, Any]]:
    """Each run's verdict against the baseline run (svcore/against_noise.py): beyond the signal's own noise or not, or that
    it cannot be told; with five runs or more also whether a run that differs is any further than the others are from
    each other. (Against the mean of the runs: against the first of them - a mean has no noise of its own.)"""
    from svcore.divergence import by_text
    out: Dict[str, Dict[str, Any]] = {}
    tb, yb = series[base]
    for rid, (t, y) in series.items():
        if rid == base:
            continue
        ya, yo = np.asarray(yb), np.asarray(y)
        if labels[base] or labels[rid]:                   # a state with texts: by its texts, not each file's codes
            ya, yo, _ = by_text(ya.astype(np.float64), {**labels[rid], **labels[base]}, yo.astype(np.float64), {**labels[base], **labels[rid]})
        try:
            out[rid] = against_noise.verdict((tb, ya), (t, yo), name)
        except (ValueError, IndexError):
            out[rid] = {"verdict": "unknown", "why": "nodata"}
    if not any(labels.values()):
        against_noise.against_others(out, series, base)
    return out


def compare_shifts(ca: "CompareAllRequest", rows: list) -> Dict[str, Any]:
    """IV10: each file that looks like the baseline file shifted in time (svcore/time_shift.py `between`, on the rows
    that differ most, at most VOTERS) - {run id: {later (s: how much later it is than the baseline), uncertainty,
    signals}}. Said beside the list, never applied (the panel's *Align* moves the file). Only against a baseline file
    over the times as shown (not the mean, not segments: their times are each one's own)."""
    from svcore.time_shift import VOTERS, between
    base = ca.baselineRun
    if base not in ca.runs or ca.windows:
        return {}
    out: Dict[str, Any] = {}
    for rid in ca.runs:
        if rid == base:
            continue
        mine = [x for x in rows if not x.get("error") and rid in x["sigs"] and base in x["sigs"]
                and any(d["run"] == rid and (d.get("rmsDiff") or 0) > 0 for d in x["diffs"])][:VOTERS]
        pairs = [(x["name"], store.signal(f"{base}/{x['sigs'][base]}"), store.signal(f"{rid}/{x['sigs'][rid]}")) for x in mine]
        got = between(pairs)
        if got:
            out[rid] = {k: got[k] for k in ("later", "uncertainty", "signals")}
    return out


def _pair_by_tolerances(present: Dict[str, Dict[str, str]], tol: Dict[str, Any], base_run: str) -> None:
    """M2 (student review): an entry {"as": "name in the other file"} pairs the baseline's signal with a signal named
    differently in the other files (y in a simulation, pitch_deg in a measurement) - the rule `cli compare` reads."""
    from svcore.naming import without_unit
    for key, entry in (tol.get("signals") or {}).items():
        other = entry.get("as")
        if not other:
            continue
        home = next((k for k in (key, without_unit(key)) if k in present and base_run in present[k]), None)
        far = next((k for k in (str(other), without_unit(str(other))) if k in present), None)
        if home is None or far is None or far == home:
            continue
        for rid, nm in list(present[far].items()):
            if rid != base_run and rid not in present[home]:
                present[home][rid] = nm
                del present[far][rid]


_TIME_LEAVES = {"time", "t", "tout", "timestamp", "time_s", "times", "t_s"}


def _time_vector(key: str, sigs: Dict[str, str]) -> bool:
    """A time vector kept as a signal (Simulink's tout, a .mat's time): the same in every file, "100 %" - noise in the
    similarity list (M2)."""
    from svcore.naming import without_unit
    return without_unit(key).split(".")[-1].lower() in _TIME_LEAVES


@router.post("/api/compare/all")
async def compare_all(req: CompareAllRequest):
    try:
        return {"signals": await asyncio.to_thread(compare_table, req)}
    except KeyError:
        fail(404, "One of the chosen files is no longer open.")



class ShiftRequest(BaseModel):
    base: str
    other: str



@router.post("/api/compare/shift")
def compare_shift(req: ShiftRequest):
    try:
        return {"shift": auto_shift(store.signal(req.base), store.signal(req.other))}
    except KeyError:
        fail(404, "One of the chosen signals is no longer open.")



class LineUpRequest(BaseModel):
    runs: List[str]                # the open files, the first keeps its time
    new: List[str]                 # those just opened


@router.post("/api/sync/line_up")
async def sync_line_up(req: LineUpRequest):
    """NC2-D: which of the files opened do not start together with the others, and by how much (svcore/sync.py line_up)."""
    from svcore.sync import line_up
    runs = [(i, store.runs[i].run) for i in req.runs[:12] if i in store.runs]
    return await asyncio.to_thread(line_up, runs, req.new)


class SyncRequest(BaseModel):
    ref: str                       # the reference file (its time stays)
    other: str                     # the file to move
    refSignal: Optional[str] = None     # optional: a signal pair to correlate (names)
    otherSignal: Optional[str] = None
    feature: Optional[dict] = None      # with the pair: align a recognised moment {kind, levelPct, occurrence}
    maxLag: Optional[float] = None      # with the pair: search only within +-maxLag s of the current alignment



@router.post("/api/sync/suggest")
async def sync_suggest(req: SyncRequest):
    """Ways to align two recordings of the same flight (boot clock, matching events, signal
    correlation), each with the time offset to give the other file."""
    a, b = store.runs.get(req.ref), store.runs.get(req.other)
    if a is None or b is None:
        fail(404, "File is no longer open.")
    cands = await asyncio.to_thread(sync_suggest_fn, a.run, b.run, req.refSignal, req.otherSignal, req.feature, req.maxLag)
    return {"candidates": cands}


# =============================================================================
# 26.U5: the tolerances file (the format `signalviewer-cli compare --tolerances` reads)
# =============================================================================

class TolFile(BaseModel):
    path: str
    tolerances: Optional[Dict[str, Any]] = None


@router.post("/api/compare/tolerances/load")
def tolerances_load(req: TolFile):
    import json
    path = os.path.abspath(os.path.expanduser(req.path))
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    except OSError as e:
        fail(400, f"Cannot read the tolerances file {path}: {e.strerror or e}.")
    except ValueError as e:
        fail(400, f"The tolerances file {path} is not valid JSON: {e}.")
    try:
        return {"path": path, "tolerances": tolmod.parse(d)}
    except ValueError as e:
        fail(400, f"{os.path.basename(path)}: {e}.")


@router.post("/api/compare/tolerances/save")
def tolerances_save(req: TolFile):
    import json
    from app.routes.export import _check_target
    try:
        t = tolmod.parse(req.tolerances)
    except ValueError as e:
        fail(400, f"Tolerances: {e}.")
    path = _check_target(req.path, ".json")
    atomic_write(path, json.dumps(t, indent=2, ensure_ascii=False) + "\n", "utf-8", "")
    return {"path": path}
