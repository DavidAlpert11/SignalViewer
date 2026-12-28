"""How long, how many (U4): what a round takes and when it ends, from the runs of it, of the earlier rounds, or of the one tried -
and waiting for it, with a disk that may be full."""
from __future__ import annotations

import json
import os
import statistics
import time
from typing import Any, Dict, List, Optional

from svcore import night
from svcore.launch import outside, basics, processes, results, sending

SLOW_TIMES, SLOW_FROM = 5.0, 5          # a run this many times the median of at least so many is marked


def wait(s: Any, **kw: Any) -> Any:
    """results.wait - and when the disk is full under it (nothing can be read or kept any more), the round's runs end too: no
    pool goes on behind a loop that has stopped."""
    try:
        return results.wait(s, **kw)
    except OSError as e:
        key = os.path.abspath(basics.round_dir(s, s.history[-1])) if s.history else ""
        if not night.is_full(e) or key not in night.WATCHES:
            raise
        night.WATCHES[key].halted = "disk_full"
        night.WATCHES[key].stop.set()
        for proc in list(basics._PROCS.get(key, {}).values()):
            processes._end(proc)
        th = basics._RUNNING.get(key)
        if th is not None:
            th.join(10)
        raise


def _took(rec_times: Dict[str, Any], codes: Dict[str, Any]) -> List[float]:
    return [float(t[1]) - float(t[0]) for k, t in rec_times.items() if t and t[0] and t[1] and codes.get(k, 0) == 0]


_NOW: Dict[str, Any] = {}               # a big round's last look: {its folder: (when, how long it took, the answer)}


def now_of(s: Any) -> Optional[Dict[str, Any]]:
    """`_now_of`, asked by the page every second: of a big round (a look takes long) the same answer for a while - four times what the
    look took - as long as the round runs."""
    if not s.history:
        return None
    r = processes.running_round(s)
    key = os.path.abspath(basics.round_dir(s, r)) if r is not None else ""
    if key and (had := _NOW.get(key)) is not None and time.perf_counter() - had[0] < 4 * had[1]:
        return had[2]
    t0 = time.perf_counter()
    out = _now_of(s)
    took = time.perf_counter() - t0
    _NOW.clear()
    if key and took > results.LOOK_LONG_S:
        _NOW[key] = (time.perf_counter(), took, out)
    return out


def _now_of(s: Any) -> Optional[Dict[str, Any]]:
    """The round that runs - the last one, or an earlier one whose failed runs are sent again: {round, sent, done, failed, running, waiting, known, paused, slow, estimate}. known False:
    a farm's or a wrapper's runs - what runs and what waits is not seen from here."""
    if not s.history:
        return None
    r = processes.running_round(s) or s.history[-1]
    rdir = basics.round_dir(s, r)
    st = results.status(s, r.round, collect=False, save=False)
    j = night.read(rdir)
    known = any(k in {p.run_id for p in r.proposals} for k in j["runs"]) or bool(basics.workers(s))
    open_ = [x for x in st["runs"] if x["state"] == "submitted"]
    going = [x for x in open_ if x["live"] == "running"]
    # its program ended and no result is there (its state says so at the round's end only): it does not wait any more
    ended = [x for x in open_ if x["live"] not in ("running", "queued", "submitted", "pending")]
    open_ = [x for x in open_ if x not in ended]
    took = [t[1] - t[0] for k, t in night.times(rdir).items() if t[0] and t[1] and j["runs"][k].get("code") == 0]
    mid = statistics.median(took) if len(took) >= SLOW_FROM else None
    slow = [{"run_index": x["run_index"], "run_id": x["run_id"], "seconds": x["seconds"], "median_s": round(mid, 2)}
            for x in going if mid and x["seconds"] and x["seconds"] > SLOW_TIMES * mid]
    out: Dict[str, Any] = {"round": r.round, "sent": len(st["runs"]), "done": st["counts"]["done"], "failed": st["counts"]["failed"] + st["counts"]["missing"] + sum(1 for x in ended if (j["runs"].get(x["run_id"]) or {}).get("code")),
                           "running": len(going) if known else len(open_), "waiting": len(open_) - len(going) if known else 0, "known": known,
                           "paused": j["paused"], "slow": slow}
    out["estimate"] = estimate(s, len(open_), going if known else None)
    return out


def estimate(s: Any, left: Optional[int] = None, going: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """{basis: this_round | rounds | test_run, per_run_s, at_once, left_s, ends_at}; None without a basis. left: how many runs
    there are to do (None: only what one takes); going: those that run now, with their seconds."""
    at_once = basics.workers(s)
    per, basis = None, ""
    rounds = list(s.history)
    if going is not None or left is not None:
        for i, r in enumerate(reversed(rounds)):
            rdir = basics.round_dir(s, r)
            rec = basics._read_record(rdir)
            now = i == 0 and going is not None
            j = night.read(rdir) if now else None
            got = _took(night.times(rdir), {k: v.get("code") for k, v in j["runs"].items()}) if j else _took(rec.get("times") or {}, rec.get("exit_codes") or {})
            if now and len(got) < min(3, len(r.proposals)):
                continue
            if got:
                per, basis = statistics.fmean(got), "this_round" if now else "rounds"
                break
        if per is None and rounds and going is None and left and not at_once:              # a farm, a wrapper: by its pace so far
            rec = basics._read_record(basics.round_dir(s, rounds[-1]))
            done = len(rounds[-1].proposals) - left
            if done >= 3 and rec.get("started") and not rec.get("finished"):
                gone = outside.now() - float(rec["started"])
                left_s = left * gone / done
                return {"basis": "this_round", "per_run_s": None, "at_once": None, "left_s": round(left_s), "ends_at": round(outside.now() + left_s)}
    if per is None:
        t = tried(s)
        if t is None:
            return None
        per, basis = t, "test_run"
    out: Dict[str, Any] = {"basis": basis, "per_run_s": round(per, 3), "at_once": at_once, "left_s": None, "ends_at": None}
    if left is not None and at_once:
        have = [max(per - float(x["seconds"] or 0), 0.1 * per) for x in going or []]
        waits = left - len(have)
        # the runs share the workers: never less than one whole run when some still wait
        out["left_s"] = round(max((sum(have) + waits * per) / at_once, per if waits > 0 else 0, *have, 0))
        out["ends_at"] = round(outside.now() + out["left_s"])
    return out


TRIED = "try.json"


def keep_tried(s: Any, seconds: float) -> None:
    """How long the test run took, beside its folder: the first estimate there is."""
    try:
        with open(os.path.join(s.folder, os.path.dirname(sending.TRY_FOLDER), TRIED), "w", encoding="utf-8") as f:
            json.dump({"seconds": seconds, "command": list(s.launcher.submit), "at": outside.now()}, f)
    except OSError:
        pass


def tried(s: Any) -> Optional[float]:
    try:
        with open(os.path.join(s.folder, os.path.dirname(sending.TRY_FOLDER), TRIED), encoding="utf-8") as f:
            d = json.load(f)
        return float(d["seconds"]) if d.get("command") == list(s.launcher.submit) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
