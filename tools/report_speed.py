"""RG11 (owner, 2026-12-16: "make sure the reports do not slow the app"): how long each part of each ready report takes
on the examples - every part timed on its own, the slowest first, and the whole document (parts, plots' data, the HTML).

    python tools/report_speed.py                  # every example below, the table on stdout
    python tools/report_speed.py --only gnc_split  # one of them
    python tools/report_speed.py --md speed.md     # also as Markdown (the numbers for TASKS' Log)

Each example opens in a fresh Store; the first report pays the files' reading and the chain (shared by the parts of one
document), so it is said apart from the parts. Nothing is written into the repository.
"""
import argparse
import contextlib
import glob
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "backend"))

EX = os.path.join(ROOT, "examples")
# example -> (files, the ready report, joined: offer its groups as the app does)
CASES = {
    "gnc_split": (sorted(glob.glob(os.path.join(EX, "gnc_split", "nominal_*.csv"))), "chain", True),
    "gnc_split_3": (sorted(glob.glob(os.path.join(EX, "gnc_split", "*.csv"))), "chain", True),
    "gnc_end_to_end": ([os.path.join(EX, "gnc_end_to_end", "mission_run.csv")], "chain", False),
    "ardupilot": ([os.path.join(EX, "copter_flight.bin")], "auto", False),
    "serial_link": ([os.path.join(EX, "serial_link", "link_tx_rx.csv")], "auto", False),
    "report_demo": (sorted(glob.glob(os.path.join(EX, "report_demo", "*.csv"))), "auto", False),
}


def measure(name: str, files, rid_kind: str, join: bool) -> dict:
    from app import autoreport, reportparts
    from app.reportdoc import build_doc_html
    from app.store import Store
    st = Store()
    t0 = time.perf_counter()
    with contextlib.redirect_stdout(sys.stderr):
        rids = [st.open_file(p).id for p in files]
    if join:
        found = st.group_suggestions()["groups"]
        st.set_groups([{"id": "g%d" % k, "name": g["name"], "members": g["ids"]} for k, g in enumerate(found)])
        rids = st.collapse_groups(rids)
    t_open = time.perf_counter() - t0
    t0 = time.perf_counter()
    scan = reportparts.scan(st, rids)
    t_scan = time.perf_counter() - t0
    text = autoreport.ready_text(rid_kind, scan, "en", for_file=True)
    times = []
    orig = reportparts._one

    def timed(store, k, it, *a, **kw):
        t = time.perf_counter()
        try:
            return orig(store, k, it, *a, **kw)
        finally:
            times.append(("[[%s%s%s]]" % (it.get("part"), " " + it["arg"] if it.get("arg") else "",
                                          " | " + ", ".join(it.get("opts") or []) if it.get("opts") else ""), time.perf_counter() - t))
    reportparts._one = timed
    try:
        _text, items, _problems = autoreport.prepare(st, text, rids, "en")
        t0 = time.perf_counter()
        with tempfile.TemporaryDirectory() as tmp:
            page = build_doc_html(st, {"text": _text, "items": items, "lang": "en", "title": name})
            with open(os.path.join(tmp, "r.html"), "w", encoding="utf-8") as f:
                f.write(page)
        t_doc = time.perf_counter() - t0
    finally:
        reportparts._one = orig
    parts = sum(t for _n, t in times)
    return {"name": name, "open": t_open, "scan": t_scan, "doc": t_doc, "parts": parts, "page": t_doc - parts,
            "size": len(page), "times": sorted(times, key=lambda x: -x[1])}


def responsive(seconds: float = 0.0) -> dict:
    """the page while a report is made: the time /api/data takes to answer (as the plots ask it, every 100 ms) before
    and while the three flights' report is made in the report lane - the plots must not wait for the report"""
    import statistics
    import threading
    from fastapi.testclient import TestClient
    from app import autoreport, reportparts
    from app.main import app
    from app.reportdoc import build_doc_html
    from app.store import store
    files, kind, _join = CASES["gnc_split_3"]
    with contextlib.redirect_stdout(sys.stderr):
        rids = [store.open_file(p).id for p in files]
    found = store.group_suggestions()["groups"]
    store.set_groups([{"id": "g%d" % k, "name": g["name"], "members": g["ids"]} for k, g in enumerate(found)])
    rids = store.collapse_groups(rids)
    text, items, _p = autoreport.prepare(store, autoreport.ready_text(kind, reportparts.scan(store, rids), "en", for_file=True), rids, "en")
    sigs = [f"{rids[0]}/{n}" for n in list(store.get(rids[0]).run.signals)[:8]]
    client = TestClient(app, base_url="http://127.0.0.1")

    def asks(n: int) -> list:
        out = []
        for _ in range(n):
            t = time.perf_counter()
            client.post("/api/data", json={"signals": sigs, "points": 2000, "format": "bin"})
            out.append(time.perf_counter() - t)
            time.sleep(0.1)
        return out
    calm = asks(20)
    done = threading.Event()
    took: list = []

    def make():
        t = time.perf_counter()
        build_doc_html(store, {"text": text, "items": items, "lang": "en"})
        took.append(time.perf_counter() - t)
        done.set()
    th = threading.Thread(target=make)
    th.start()
    busy = []
    while not done.is_set():
        busy += asks(1)
    th.join()
    return {"calm": statistics.median(calm), "calmMax": max(calm), "busy": statistics.median(busy) if busy else 0.0,
            "busyMax": max(busy) if busy else 0.0, "n": len(busy), "report": took[0]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--md", help="also write the table as Markdown")
    ap.add_argument("--top", type=int, default=6, help="the slowest parts listed per example")
    ap.add_argument("--responsive", action="store_true", help="the plots' answer time while a report is made")
    a = ap.parse_args()
    if a.responsive:
        r = responsive()
        print("/api/data (8 signals): %.0f ms (at most %.0f) before; %.0f ms (at most %.0f) while the report was made "
              "(%d asks, the report %.1f s)" % (1000 * r["calm"], 1000 * r["calmMax"], 1000 * r["busy"], 1000 * r["busyMax"], r["n"], r["report"]))
        return 0
    out = []
    for name, (files, kind, join) in CASES.items():
        if a.only and name not in a.only:
            continue
        if not files or not all(os.path.exists(f) for f in files):
            print(f"skip {name}: its files are not here", file=sys.stderr)
            continue
        r = measure(name, files, kind, join)
        out.append(r)
        print(f"{name}: open {r['open']:.1f} s, scan {r['scan']:.1f} s, the document {r['doc']:.1f} s "
              f"(parts {r['parts']:.1f} s, plots and page {r['page']:.1f} s), {r['size'] / 1e6:.1f} MB")
        for n, t in r["times"][:a.top]:
            print(f"    {t:6.2f} s  {n}")
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write("| Example | Open | Scan | Document | Parts | Plots + page | Size | Slowest part |\n|---|---|---|---|---|---|---|---|\n")
            for r in out:
                slow = ("%s %.2f s" % r["times"][0]).replace("|", "\\|") if r["times"] else "—"
                f.write("| %s | %.1f s | %.1f s | %.1f s | %.1f s | %.1f s | %.1f MB | %s |\n" % (
                    r["name"], r["open"], r["scan"], r["doc"], r["parts"], r["page"], r["size"] / 1e6, slow))
    return 0


if __name__ == "__main__":
    sys.exit(main())
