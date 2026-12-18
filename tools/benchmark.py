"""
Signal Viewer - performance benchmark against the targets in the requirements
document (section 6). Writes a Markdown report.

    python tools/benchmark.py FILE.csv [--signals 4] [--out benchmark.md]
    python tools/benchmark.py --synthetic [--samples 5000000] [--out bench26.md] [--json bench26.json]

Each measurement that depends on a cold start runs in a fresh process.

--synthetic (P5, round of 2026-11-08) needs no file: it builds its own data and measures what that
round changed - a plot request with and without a run time offset, 30 signals x N samples on a zoom
step, a pan burst (each step waited for, and only the last one - what cancelling the older ones
gives), the memory of a large ArduPilot log with changed signals against the memory cache's budget,
and a live append on a wide CSV; and (IV perf, round of 2026-12-18) a made signal of made signals with steps, and
Where they parted at three sizes - its first ask, a resize, the sensitivity, the story, the reference switched. Each row
has a target; --json
writes the numbers for CI (T3).
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..", "backend")


def rss_mb() -> float:
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    return float("nan")


def child(mode: str, path: str, cache: str, nsig: int) -> dict:
    """Runs inside a fresh process."""
    os.environ["SV_CACHE_DIR"] = cache
    os.environ["SV_CACHE_MIN_MB"] = "1"
    sys.path.insert(0, BACKEND)
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app, base_url="http://127.0.0.1")     # the server answers only requests to localhost
    out = {"runtime_mb": rss_mb()}     # Python + libraries, before any data
    t = time.perf_counter()
    r = c.post("/api/files/open", json={"paths": [path]}).json()
    out["open_s"] = time.perf_counter() - t
    run = r["opened"][0]
    out["samples"] = run["samples"]
    out["signals_in_file"] = len(run["signals"])
    data_bytes = (1 + len(run["signals"])) * run["samples"] * 8
    out["data_mb"] = data_bytes / 1048576
    sigs = [s["id"] for s in run["signals"][:nsig]]
    if mode == "warm":
        # touch the displayed data like the UI would, then measure resident memory
        c.post("/api/data", json={"signals": sigs, "points": 3200})
        out["rss_mb"] = rss_mb()
        lat = {}
        def timed(name, fn, n=5):
            ts = []
            for _ in range(n):
                t0 = time.perf_counter(); res = fn(); ts.append(time.perf_counter() - t0)
            lat[name] = sorted(ts)[n // 2]
            return res
        span = run["end"] - run["start"]
        full = timed("redraw_full", lambda: c.post("/api/data", json={"signals": sigs, "points": 3200}))
        out["payload_kb_per_signal"] = len(full.content) / 1024 / len(sigs)
        timed("redraw_zoom", lambda: c.post("/api/data", json={"signals": sigs, "x0": run["start"] + span * .4, "x1": run["start"] + span * .41, "points": 3200}))
        timed("redraw_deep_zoom", lambda: c.post("/api/data", json={"signals": sigs, "x0": run["start"] + span * .5, "x1": run["start"] + span * .5001, "points": 3200}))
        timed("cursor", lambda: c.post("/api/cursor", json={"signals": sigs, "t": run["start"] + span * .3}), 20)
        timed("stats_region", lambda: c.post("/api/stats", json={"signals": sigs, "t0": run["start"] + span * .2, "t1": run["start"] + span * .7}))
        out["latency_s"] = lat
        # live mode: append 1000 rows and measure until they are readable
        with open(path, "rb") as f:              # last complete row (rows can be very long)
            size = f.seek(0, 2); back = 4096
            while True:
                f.seek(max(0, size - back)); lines = f.read().splitlines()
                if len(lines) >= 2 or back >= size:
                    break
                back *= 4
            last = lines[-1].decode()
        ncol = len(last.split(","))
        t_last = float(last.split(",")[0]); dt = span / max(1, run["samples"] - 1)
        rows = "".join(",".join([f"{t_last + (i + 1) * dt:.6f}"] + ["0"] * (ncol - 1)) + "\n" for i in range(1000))
        with open(path, "a") as f:
            f.write(rows)
        t0 = time.perf_counter(); c.post("/api/stream/poll").json(); out["stream_append_s"] = time.perf_counter() - t0
        out["stream_rows_seen"] = (c.get("/api/runs").json()[0]["samples"] - run["samples"])
    return out


def synthetic(samples: int, cache: str) -> dict:
    """P5: the round's benchmarks on generated data (runs inside a fresh process)."""
    os.environ["SV_CACHE_DIR"] = cache
    sys.path.insert(0, BACKEND)
    import numpy as np
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    from svcore.memcache import CACHE
    from svcore.models import Run, Signal
    c0 = TestClient(app, base_url="http://127.0.0.1")    # the server answers only requests to localhost

    class Checked:                                       # a refused request must not be timed as fast
        def post(self, url, **kw):
            r = c0.post(url, **kw)
            assert r.status_code == 200, (url, r.status_code, r.text[:200])
            return r

        def get(self, url, **kw):
            r = c0.get(url, **kw)
            assert r.status_code == 200, (url, r.status_code, r.text[:200])
            return r
    c = Checked()
    out: dict = {"samples": samples}

    def med(fn, n=7):
        fn()
        ts = []
        for _ in range(n):
            t0 = time.perf_counter(); fn(); ts.append(time.perf_counter() - t0)
        return sorted(ts)[n // 2]

    def run_of(name, k, n):
        t = np.arange(n) / 1000.0
        r = Run(file_path=name, csv_display_name=name, time=t)
        for i in range(k):
            r.signals[f"s{i}"] = Signal(name=f"s{i}", data=np.sin(t * (1 + i / 10)).astype(np.float32), time=t)
        r.compute_metadata()
        return store.add_pushed(name, r)[0], n / 1000.0

    # 1. one signal, a zoomed window, without and with a run time offset (P1)
    lr, span = run_of("offset", 1, samples)
    body = {"signals": [f"{lr.id}/s0"], "x0": span * .5, "x1": span * .501, "points": 3200, "format": "bin"}
    out["data_no_offset_s"] = med(lambda: c.post("/api/data", json=body))
    store.set_time_offset(lr.id, 12.5)
    out["data_offset_s"] = med(lambda: c.post("/api/data", json=body))
    store.remove(lr.id)
    # 2. 30 signals on a zoom step (P3: binary answer)
    lr, span = run_of("thirty", 30, samples)
    ids = [f"{lr.id}/s{i}" for i in range(30)]
    zoom = {"signals": ids, "x0": span * .4, "x1": span * .41, "points": 3200, "format": "bin"}
    out["zoom30_s"] = med(lambda: c.post("/api/data", json=zoom), 5)
    out["zoom30_kb"] = len(c.post("/api/data", json=zoom).content) / 1024
    # 3. a pan burst of 10 steps: every step waited for, against only the last (the older ones cancelled)
    w = span * .01
    steps = [{**zoom, "x0": span * .4 + k * w * .2, "x1": span * .4 + k * w * .2 + w} for k in range(10)]
    t0 = time.perf_counter()
    for s in steps:
        c.post("/api/data", json=s)
    out["pan_all_s"] = time.perf_counter() - t0
    out["pan_last_s"] = med(lambda: c.post("/api/data", json=steps[-1]), 5)
    store.remove(lr.id)
    # 4. a large ArduPilot log with 10 changed signals: memory against the cache's budget (P2)
    log = os.path.join(cache, "big.bin")
    os.makedirs(cache, exist_ok=True)
    subprocess.check_call([sys.executable, os.path.join(HERE, "make_test_bin.py"), log, "--seconds", "1800", "--imu-hz", "400"])
    before = rss_mb()
    r = c.post("/api/files/open", json={"paths": [log]}).json()["opened"][0]
    out["bin_mb"] = os.path.getsize(log) / 1048576
    out["bin_open_rss_mb"] = rss_mb() - before
    sigs = [s["id"] for s in r["signals"] if s["id"].split("/", 1)[1].startswith("IMU")][:10]
    c.post("/api/transforms", json={"signals": sigs, "transform": {"scale": 2.0}})
    for sid in sigs:
        c.post("/api/stats", json={"signals": [sid]})
    out["bin_transforms_rss_mb"] = rss_mb() - before
    out["memcache_mb"] = CACHE.info()["bytes"] / 1048576
    out["memcache_limit_mb"] = CACHE.limit / 1048576
    for rid in list(store.order):
        store.remove(rid)
    # 5. live append on a wide CSV (300 columns): 1,000 new rows until readable
    wide = os.path.join(cache, "wide.csv")
    k, n0 = 300, 20000
    with open(wide, "w") as f:
        f.write("time," + ",".join(f"c{i}" for i in range(k)) + "\n")
        f.writelines(f"{i / 100:.2f}," + ",".join("0.5" for _ in range(k)) + "\n" for i in range(n0))
    c.post("/api/files/open", json={"paths": [wide]})
    c.post("/api/stream/start", json={})
    c.post("/api/stream/poll")
    with open(wide, "a") as f:
        f.writelines(f"{(n0 + i) / 100:.2f}," + ",".join("0.5" for _ in range(k)) + "\n" for i in range(1000))
    t0 = time.perf_counter()
    c.post("/api/stream/poll")
    out["live_wide_s"] = time.perf_counter() - t0
    out["live_wide_rows"] = c.get("/api/runs").json()[0]["samples"] - n0
    c.post("/api/stream/stop", json={})
    for rid in list(store.order):
        store.remove(rid)
    investigation(out, c, store, med)
    return out


def investigation(out: dict, c, store, med) -> None:
    """IV perf (round of 2026-12-18): made signals of made signals with steps naming each other, and Where they
    parted - its first ask, a resize (only the heat map's width), the sensitivity, and the story - at two sizes; and at
    300 signals x 100,000 samples the first ask, the sensitivity and the reference switched (IV perf 3)."""
    import numpy as np
    from svcore import divergence_story as ds
    from svcore.memcache import CACHE
    from svcore.models import Run, Signal
    # 6. a lattice of made signals 14 deep, each of two of the level below, a step naming another on every other level
    t = np.arange(20000) / 100.0
    r = Run(file_path="chain", csv_display_name="chain", time=t)
    for i in range(3):
        r.signals[f"s{i}"] = Signal(name=f"s{i}", data=np.sin(t * (i + 1)), time=t)
    r.compute_metadata()
    lr = store.add_pushed("chain", r)[0]
    names = [store.add_derived("affine", [f"{lr.id}/s{k}"], {"gain": 2.0, "bias": 0.0}, name=f"m{k}_0").name for k in range(3)]
    for level in range(1, 14):
        names = [store.add_derived("add", [f"derived/{names[k]}", f"derived/{names[(k + 1) % 3]}"], {}, name=f"m{k}_{level}").name
                 for k in range(3)]
        if level % 2:
            store.set_transforms({f"derived/{names[0]}": {"expr": "x + {" + names[1] + "}"}})
    deep = f"derived/{names[0]}"
    out["made_version_s"] = med(lambda: store.version(deep))
    body = {"signals": [deep], "x0": 50.0, "x1": 150.0, "points": 3200, "format": "bin"}
    out["made_plot_s"] = med(lambda: c.post("/api/data", json=body), 5)
    for name in list(store.derived):
        store.remove_derived(name)
    for rid in list(store.order):
        store.remove(rid)

    # 7. Where they parted: two runs, half the signals part (drifts, jumps, a limit; level signals switch earlier)
    def pair(nsig: int, n: int):
        tt = np.arange(n) / 100.0
        ids = []
        for which in ("A", "B"):
            run = Run(file_path=which, csv_display_name=which, time=tt)
            for i in range(nsig):
                if i % 10 == 9:
                    y = np.floor((tt + (0.03 * tt[-1] if which == "B" and i % 20 == 9 else 0.0)) / (tt[-1] / 5))
                else:
                    y = np.sin(tt * (1 + i / 37.0)) * (1 + i % 3) + 0.001 * np.cos(tt * 7.3 * (1 + i % 5))
                    if which == "B" and i % 2 == 0:
                        at = tt[-1] * (0.3 + 0.4 * i / nsig)
                        y = (y + np.where(tt > at, 0.05 * (tt - at), 0.0) if i % 4 == 0 else
                             y + np.where(tt > at, 3.0, 0.0) if i % 8 == 2 else np.where(tt > at, np.minimum(y, 0.2), y))
                run.signals[f"s{i:04d} [{'m V A'.split()[i % 3]}]"] = Signal(name=f"s{i:04d} [{'m V A'.split()[i % 3]}]", data=y, time=tt)
            run.compute_metadata()
            ids.append(store.add_pushed(which, run)[0].id)
        return ids
    told = [0.0]
    real_story = ds.story

    def timed_story(*x, **kw):
        t0 = time.perf_counter()
        try:
            return real_story(*x, **kw)
        finally:
            told[0] = time.perf_counter() - t0
    ds.story = timed_story
    try:
        for size, (nsig, n) in (("small", (40, 20000)), ("large", (120, 50000))):
            a, b = pair(nsig, n)
            ask = {"runsA": [a], "runsB": [b], "cols": 600}
            CACHE.clear()
            t0 = time.perf_counter()
            c.post("/api/divergence", json=ask)
            out[f"parted_{size}_first_s"] = time.perf_counter() - t0
            out[f"parted_{size}_story_s"] = told[0]
            k = iter(range(10 ** 6))
            out[f"parted_{size}_cols_s"] = med(lambda: c.post("/api/divergence", json={**ask, "cols": 601 + next(k)}), 3)
            out[f"parted_{size}_floor_s"] = med(lambda: c.post("/api/divergence", json={**ask, "floor": 1e-4 * (1 + next(k))}), 3)
            for rid in list(store.order):
                store.remove(rid)
        # a larger first ask, and what a re-ask costs there: every pair kept (compact), the reference judging nothing again
        a, b = pair(300, 100000)
        ask = {"runsA": [a], "runsB": [b], "cols": 600}
        CACHE.clear()
        t0 = time.perf_counter()
        c.post("/api/divergence", json=ask)
        out["parted_big_first_s"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        c.post("/api/divergence", json={**ask, "floor": 1e-4})
        out["parted_big_floor_s"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        c.post("/api/divergence", json={**ask, "floor": 1e-4, "reference": "B"})
        out["parted_big_reference_s"] = time.perf_counter() - t0
        for rid in list(store.order):
            store.remove(rid)
    finally:
        ds.story = real_story


# P5: (key, label, target text, pass test) - the targets T3 checks in CI (with a tolerance there)
SYNTH_ROWS = [
    ("offset_ratio", "Plot request with a run time offset / without (one signal, zoomed)", "≤ 2×", lambda v: v <= 2),
    ("zoom30_s", "Zoom step, 30 signals (server, binary answer)", "< 500 ms", lambda v: v < .5),
    ("zoom30_kb", "Data sent for that step", "≤ 2 MB", lambda v: v <= 2048),
    ("pan_last_s", "Pan burst of 10 steps: the last answer (older ones cancelled)", "< 300 ms", lambda v: v < .3),
    ("pan_all_s", "... every step waited for (before cancelling)", "—", None),
    ("cache_vs_limit", "Large .bin with 10 changed signals: memory cache / its budget", "≤ 1", lambda v: v <= 1),
    ("live_wide_s", "Live append, 300-column CSV: 1,000 rows readable", "< 1 s", lambda v: v < 1),
    # IV perf (round of 2026-12-18): made signals 14 deep with steps; Where they parted at two sizes, half the signals parting
    ("made_version_s", "Made signal 14 deep (each of two below, steps naming others): its version", "< 10 ms", lambda v: v < .01),
    ("made_plot_s", "... a plot request of it", "< 300 ms", lambda v: v < .3),
    ("parted_small_first_s", "Where they parted, 40 signals x 20,000 samples: first ask", "< 3 s", lambda v: v < 3),
    ("parted_small_cols_s", "... a resize (only the heat map's width)", "< 300 ms", lambda v: v < .3),
    ("parted_small_floor_s", "... the sensitivity changed", "< 2.5 s", lambda v: v < 2.5),
    ("parted_large_first_s", "Where they parted, 120 signals x 50,000 samples: first ask", "< 8 s", lambda v: v < 8),
    ("parted_large_story_s", "... of which the story", "< 1.5 s", lambda v: v < 1.5),
    ("parted_large_cols_s", "... a resize", "< 1 s", lambda v: v < 1),
    ("parted_large_floor_s", "... the sensitivity changed", "< 4 s", lambda v: v < 4),
    ("parted_resize_share", "... a resize / the first ask", "≤ 0.2", lambda v: v <= .2),
    ("parted_big_first_s", "Where they parted, 300 signals x 100,000 samples: first ask", "< 20 s", lambda v: v < 20),
    ("parted_big_floor_s", "... the sensitivity changed (every pair kept)", "< 8 s", lambda v: v < 8),
    ("parted_big_reference_s", "... the reference switched (only the story told again)", "< 3 s", lambda v: v < 3),
    ("parted_reask_share", "... the sensitivity / the first ask", "≤ 0.5", lambda v: v <= .5),
]


# T3: what a slower machine (CI) may stretch - times by the slack given, a ratio of two times by half of
# it (both slow down), sizes not at all (they do not depend on the machine)
TIMES = {"zoom30_s", "pan_last_s", "live_wide_s", "made_version_s", "made_plot_s", "parted_small_first_s", "parted_small_cols_s",
         "parted_small_floor_s", "parted_large_first_s", "parted_large_story_s", "parted_large_cols_s", "parted_large_floor_s",
         "parted_big_first_s", "parted_big_floor_s", "parted_big_reference_s"}
RATIOS = {"offset_ratio", "parted_resize_share", "parted_reask_share"}
LIMITS = {"offset_ratio": 2.0, "zoom30_s": 0.5, "zoom30_kb": 2048.0, "pan_last_s": 0.3, "cache_vs_limit": 1.0, "live_wide_s": 1.0,
          "made_version_s": 0.01, "made_plot_s": 0.3, "parted_small_first_s": 3.0, "parted_small_cols_s": 0.3,
          "parted_small_floor_s": 2.5, "parted_large_first_s": 8.0, "parted_large_story_s": 1.5, "parted_large_cols_s": 1.0,
          "parted_large_floor_s": 4.0, "parted_resize_share": 0.2, "parted_big_first_s": 20.0, "parted_big_floor_s": 8.0,
          "parted_big_reference_s": 3.0, "parted_reask_share": 0.5}


def derived(r: dict) -> dict:
    r = dict(r)
    r["offset_ratio"] = r["data_offset_s"] / max(r["data_no_offset_s"], 1e-6)
    r["cache_vs_limit"] = r["memcache_mb"] / max(r["memcache_limit_mb"], 1e-6)
    r["parted_resize_share"] = r["parted_large_cols_s"] / max(r["parted_large_first_s"], 1e-6)
    r["parted_reask_share"] = r["parted_big_floor_s"] / max(r["parted_big_first_s"], 1e-6)
    return r


def misses(r: dict, slack: float) -> list:
    """T3: the rows outside their target, each stretched by the slack for its kind."""
    r = derived(r)
    out = []
    for key, lim in LIMITS.items():
        f = slack if key in TIMES else max(1.0, slack / 2) if key in RATIOS else 1.0
        if not r[key] <= lim * f:
            out.append(f"{key} = {r[key]:.4g} (target {lim:g}, allowed {lim * f:.4g} with --check {slack:g})")
    return out


def synthetic_report(r: dict) -> str:
    r = derived(r)
    shown = {"offset_ratio": f"{r['offset_ratio']:.2f}× ({r['data_offset_s'] * 1000:.1f} / {r['data_no_offset_s'] * 1000:.1f} ms)",
             "zoom30_s": f"{r['zoom30_s'] * 1000:.0f} ms", "zoom30_kb": f"{r['zoom30_kb']:.0f} KB",
             "pan_last_s": f"{r['pan_last_s'] * 1000:.0f} ms", "pan_all_s": f"{r['pan_all_s'] * 1000:.0f} ms",
             "cache_vs_limit": f"{r['memcache_mb']:.0f} / {r['memcache_limit_mb']:.0f} MB (the log: {r['bin_mb']:.0f} MB on disk, "
                               f"+{r['bin_open_rss_mb']:.0f} MB open, +{r['bin_transforms_rss_mb']:.0f} MB with the changes)",
             "live_wide_s": f"{r['live_wide_s'] * 1000:.0f} ms ({r['live_wide_rows']} rows)",
             "parted_resize_share": f"{r['parted_resize_share']:.2f}", "parted_reask_share": f"{r['parted_reask_share']:.2f}",
             **{k: f"{r[k] * 1000:.1f} ms" if r[k] < 1 else f"{r[k]:.2f} s" for k in r if k.startswith(("made_", "parted_")) and k.endswith("_s")}}
    lines = [f"# Benchmark — rounds of 2026-11-08 and 2026-12-18 (synthetic, {r['samples']:,} samples per signal)", "",
             f"{os.cpu_count()} CPU · Python {sys.version.split()[0]}", "",
             "| Measurement | Target | Result | |", "|---|---|---|---|"]
    for key, label, target, ok in SYNTH_ROWS:
        lines.append(f"| {label} | {target} | {shown[key]} | {'' if ok is None else ('pass' if ok(r[key]) else 'MISS')} |")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--synthetic", action="store_true", help="the round of 2026-11-08's benchmarks on generated data")
    ap.add_argument("--samples", type=int, default=5_000_000)
    ap.add_argument("--json", default=None, help="--synthetic: also write the numbers as JSON (for CI)")
    ap.add_argument("--signals", type=int, default=4)
    ap.add_argument("--out", default="benchmark.md")
    ap.add_argument("--child", default=None)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--check", type=float, default=None, metavar="SLACK",
                    help="--synthetic: exit 1 when a target is missed - times may be SLACK times the target (a CI machine), sizes not")
    a = ap.parse_args()
    if a.child == "synthetic":
        print(json.dumps(synthetic(a.samples, a.cache)))
        return
    if a.child:
        print(json.dumps(child(a.child, a.file, a.cache, a.signals)))
        return
    if a.synthetic:
        work = tempfile.mkdtemp(prefix="svbench26_")
        try:
            res = json.loads(subprocess.check_output([sys.executable, __file__, "--child", "synthetic", "--cache", work,
                                                      "--samples", str(a.samples)]).decode().strip().splitlines()[-1])
        finally:
            shutil.rmtree(work, ignore_errors=True)
        text = synthetic_report(res)
        out = a.out if a.out != "benchmark.md" else "bench26.md"
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        if a.json:
            with open(a.json, "w", encoding="utf-8") as f:
                json.dump(res, f, indent=1)
        print(text)
        if a.check is not None:
            bad = misses(res, a.check)
            for b in bad:
                print("MISS", b)
            if bad:
                sys.exit(1)
            print(f"every target met (slack {a.check:g} for times)")
        return
    if not a.file:
        ap.error("give a FILE, or --synthetic")
    work = tempfile.mkdtemp(prefix="svbench_")
    src = os.path.join(work, os.path.basename(a.file))
    shutil.copy(a.file, src)          # the live-mode test appends rows; never touch the original
    cache = os.path.join(work, "cache")
    run = lambda mode: json.loads(subprocess.check_output([sys.executable, __file__, src, "--child", mode, "--cache", cache,
                                                            "--signals", str(a.signals)], stderr=subprocess.DEVNULL).decode().strip().splitlines()[-1])
    cold = run("cold")
    warm = run("warm")
    size_mb = os.path.getsize(a.file) / 1048576
    L = warm["latency_s"]
    ms = lambda s: f"{s * 1000:.0f} ms"
    rows = [
        ("Open, first time (incl. building the cache)", "< 5 s for 730 MB", f"{cold['open_s']:.2f} s", None),
        ("Open again (from cache)", "< 1 s", f"{warm['open_s']:.2f} s", warm["open_s"] < 1),
        ("Memory after reopening / binary data size", "≤ 1.2×", f"{warm['rss_mb']:.0f} MB / {warm['data_mb']:.0f} MB", None),
        (f"Redraw after zoom, {a.signals} signals (server)", "< 300 ms", ms(L["redraw_zoom"]), L["redraw_zoom"] < .3),
        ("Redraw, full range (server)", "< 300 ms", ms(L["redraw_full"]), L["redraw_full"] < .3),
        ("Redraw, deep zoom to raw samples (server)", "< 300 ms", ms(L["redraw_deep_zoom"]), L["redraw_deep_zoom"] < .3),
        ("Data sent per redraw", "≤ 1 MB per plot", f"{warm['payload_kb_per_signal']:.0f} KB per signal", warm["payload_kb_per_signal"] * a.signals < 1024),
        ("Cursor values (server)", "< 50 ms", ms(L["cursor"]), L["cursor"] < .05),
        ("Statistics for a region (server)", "—", ms(L["stats_region"]), None),
        ("Live mode: read 1,000 appended rows", "< 1 s end to end", f"{warm['stream_append_s'] * 1000:.0f} ms ({warm['stream_rows_seen']} rows)", warm["stream_append_s"] < 1),
    ]
    # target from the requirements: 5 s for the 730 MB reference file (5 M rows x 8 columns = 40 M values);
    # scaled by the number of values, which is what parsing time depends on (not bytes)
    values = cold["samples"] * (cold["signals_in_file"] + 1)
    first_target = 5 * values / 40e6
    rows[0] = (rows[0][0], f"< {first_target:.1f} s (5 s per 40 M values)", rows[0][2], cold["open_s"] < first_target)
    data_rss = warm["rss_mb"] - warm["runtime_mb"]
    mem_ratio = data_rss / max(1, warm["data_mb"])
    rows[2] = ("Memory for the data after reopening / binary data size", "≤ 1.2×",
               f"{data_rss:.0f} MB / {warm['data_mb']:.0f} MB = {mem_ratio:.2f}× (+ {warm['runtime_mb']:.0f} MB runtime)", mem_ratio <= 1.2)
    lines = [f"# Benchmark — {os.path.basename(a.file)}", "",
             f"{size_mb:.0f} MB · {cold['samples']:,} rows · {cold['signals_in_file']} signals · {os.cpu_count()} CPU · Python {sys.version.split()[0]}", "",
             "| Measurement | Target | Result | |", "|---|---|---|---|"]
    for name, target, result, ok in rows:
        lines.append(f"| {name} | {target} | {result} | {'' if ok is None else ('pass' if ok else 'MISS')} |")
    lines += ["", "Server times exclude browser rendering (measured separately in the browser tests).",
              "Opening speed scales with CPU cores: Arrow parses each 64 MB part in parallel.", ""]
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
