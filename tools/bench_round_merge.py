"""B3: how long a round's results take to collect - many small result files, several rows each.

    python tools/bench_round_merge.py [--files 10000] [--rows 10] [--latency-ms 0] [--profile]

Writes a study with one round of FILES runs into a temporary folder; each run writes RESULTS_DIR/<run_id>.csv with
ROWS rows (a Monte Carlo run: one row per sample, a `run_id` column). Then times
  read  - launcher.read_small_csvs over every file (the bytes read, parsed once),
  merge - launcher.merge (Merge again / study merge): the files read, each row given to its run, the round's table
          and the whole table written.
--latency-ms adds that much sleep to every open() of a result file (a network share or a farm's disk).
--profile prints the top of cProfile for the merge (the per-row Python step must not be in it).
Not part of pytest (backend/tests/test_launcher_collect.py guards correctness on a small set)."""
import argparse
import builtins
import cProfile
import json
import os
import pstats
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))

from svcore import launcher as L          # noqa: E402
from svcore import study as S             # noqa: E402


def make(folder: str, n: int, rows: int, names: str = "run") -> str:
    props = [{"run_id": f"r{i:05d}", "table": "T1", "values": {"a": i, "b": i % 7}, "state": "submitted"} for i in range(n)]
    d = {"version": 1, "name": "bench", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                    "roles": {"y": "output"}, "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}, {"name": "b"}], "search": {"params": {"a": {"text": "0:1"}, "b": {"text": "0:1"}}},
         "launcher": {"submit": [sys.executable, "-c", "pass"], "submit_mode": "run",
                      "params_template": "{}", "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}},
         "history": [{"round": 1, "proposals": props}]}
    path = os.path.join(folder, "bench.svstudy.json")
    with open(path, "w") as f:
        json.dump(d, f)
    s = S.load(path)
    rdir = L.round_dir(s, s.history[-1])
    res = os.path.join(rdir, "results")
    os.makedirs(res, exist_ok=True)
    for p in props:
        name = p["run_id"] if names == "run" else f"statistics_{p['values']['a'] + 1}"
        with open(os.path.join(res, name + ".csv"), "w", newline="\n") as f:
            f.write("a,b,sample,y,run_id\n" + "".join(
                f"{p['values']['a']},{p['values']['b']},{k},{p['values']['a'] * 0.5 + k * 0.01},{p['run_id']}\n" for k in range(rows)))
    rec = {"started": time.time() - 10, "mode": "run", "commands": [], "finished": time.time() - 5,
           "exit_codes": {p["run_id"]: 0 for p in props}}
    with open(os.path.join(rdir, L.SUBMIT_JSON), "w") as f:
        json.dump(rec, f)
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--files", type=int, default=10000)
    ap.add_argument("--rows", type=int, default=10)
    ap.add_argument("--latency-ms", type=float, default=0.0)
    ap.add_argument("--profile", action="store_true")
    ap.add_argument("--names", choices=["run", "program"], default="run",
                    help="run: <run_id>.csv (matched by name); program: statistics_<n>.csv (matched by the run_id column)")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = make(tmp, a.files, a.rows, a.names)
        s = S.load(path)
        res = os.path.join(L.round_dir(s, s.history[-1]), "results")
        files = sorted(os.path.join(res, n) for n in os.listdir(res))
        if a.latency_ms:
            real = builtins.open

            def slow(f, *args, **kw):          # every open of a result file waits, as on a network share
                if isinstance(f, str) and f.startswith(res):
                    time.sleep(a.latency_ms / 1000)
                return real(f, *args, **kw)
            builtins.open = slow               # type: ignore[assignment]
        t0 = time.perf_counter()
        df = L.read_small_csvs(files, source=True)
        t_read = time.perf_counter() - t0
        prof = cProfile.Profile() if a.profile else None
        t0 = time.perf_counter()
        if prof:
            prof.enable()
        rep = L.merge(S.load(path))
        if prof:
            prof.disable()
        t_merge = time.perf_counter() - t0
        out = os.path.join(L.round_dir(s, s.history[-1]), "collected_T1.csv")
        with open(out) as f:
            n_out = sum(1 for _ in f) - 1
        print(f"names {a.names}, files {a.files}, rows {len(df)}, latency {a.latency_ms:g} ms/open: read {t_read:.2f} s, "
              f"merge {t_merge:.2f} s; back {rep['back']} of {rep['sent']}, collected rows {n_out}")
        if prof:
            pstats.Stats(prof).sort_stats("tottime").print_stats(15)


if __name__ == "__main__":
    main()
