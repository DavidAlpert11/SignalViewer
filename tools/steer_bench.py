"""How well the next runs are chosen, on problems with a known answer (`backend/tests/steer_cases.py`; SWP-1).

    python tools/steer_bench.py                       this engine: near the best, genetic, and random choice
    python tools/steer_bench.py --how near --case edge --seeds 3
    python tools/steer_bench.py --backend ../old/backend --json old.json        the same cases with another checkout's engine
    python tools/steer_bench.py --against old.json    the table with that engine beside it

Every engine gets the same first round and the same number of runs; the seeds move the first round. Medians over the seeds."""
import argparse
import json
import math
import os
import statistics
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def setup(backend):
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    warnings.filterwarnings("ignore")
    sys.path[:0] = [backend, os.path.join(HERE, "..", "backend", "tests")]


def one(job):
    backend, name, how, seed = job
    setup(backend)
    import steer_cases as C
    c = next(x for x in C.cases() if x.name == name)
    t = time.time()
    p = C.play(c, {"near": C.by_near, "genetic": C.by_genetic, "chance": C.by_chance}[how], seed, how if how != "chance" else "near")
    return {"case": name, "how": how, "seed": seed, "valid": p.first_valid, "closest": p.closest, "gap": [p.gap(c, k) for k in range(len(p.best))],
            "stopped": p.stopped, "seconds": time.time() - t, "rounds": c.rounds}


def mid(v):
    return statistics.median(v) if v else math.nan


def said(rows):
    """valid in n of m seeds, the median round of the first valid one, the distance left, the gap from the best."""
    n = len(rows)
    ok = [r["valid"] for r in rows if r["valid"]]
    end = [r["closest"][-1] for r in rows]
    gap = mid([r["gap"][-1] for r in rows])
    stop = sum(1 for r in rows if r["stopped"])
    return (f"{len(ok)}/{n}", f"{mid([r['valid'] or 99 for r in rows]):.0f}" if len(ok) * 2 > n else "-", f"{mid(end):.3f}",
            f"{100 * gap:.2f}%" if math.isfinite(gap) else "-", f"{stop}" if stop else "")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--backend", default=os.path.join(HERE, "..", "backend"))
    a.add_argument("--how", nargs="*", default=["near", "genetic", "chance"])
    a.add_argument("--case", nargs="*")
    a.add_argument("--seeds", type=int, default=8)
    a.add_argument("--json")
    a.add_argument("--against")
    a.add_argument("--rounds", action="store_true", help="the distance and the gap after each round too")
    o = a.parse_args()
    back = os.path.abspath(o.backend)
    setup(back)
    import steer_cases as C
    names = [c.name for c in C.cases() if not o.case or c.name in o.case]
    jobs = [(back, n, h, s) for n in names for h in o.how for s in range(o.seeds)]
    with ProcessPoolExecutor() as pool:
        got = list(pool.map(one, jobs))
    if o.json:
        with open(o.json, "w", encoding="utf-8") as f:
            json.dump(got, f)
    hows = list(o.how)
    if o.against:
        with open(o.against, encoding="utf-8") as f:
            old = json.load(f)
        got += [{**r, "how": f"old {r['how']}"} for r in old if r["how"] != "chance"]
        hows = [h for h in ("near", "old near", "genetic", "old genetic", "chance") if any(r["how"] == h for r in got)]
    print("| case | engine | meets all, seeds | first round that does | distance left | from the best | stopped early | s |\n|---|---|---|---|---|---|---|---|")
    for n in names:
        for h in hows:
            rows = [r for r in got if r["case"] == n and r["how"] == h]
            if not rows:
                continue
            print(f"| {n} | {h} | " + " | ".join(said(rows)) + f" | {mid([r['seconds'] for r in rows]):.1f} |")
            if o.rounds:
                top = max(len(r["closest"]) for r in rows)
                print("    distance " + " ".join(f"{mid([r['closest'][min(k, len(r['closest']) - 1)] for r in rows]):.2f}" for k in range(top)))
                print("    gap %    " + " ".join(f"{100 * mid([r['gap'][min(k, len(r['gap']) - 1)] for r in rows]):.1f}" for k in range(top)))


if __name__ == "__main__":
    main()
