"""The questions of the spread's trial (docs/dev/reviews/2_0/spread_trial.md): chosen by a written rule, with no look at any answer.

    python tools/spread_trial.py ask OUT.json      the questions
"""
import hashlib
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

EXT = (".csv", ".bin", ".parquet", ".h5", ".mat", ".mf4", ".blf", ".log", ".nmea")
# one row a run, no time in it
TABLES = ("ballistics/firing_table.csv", "drones/", "run_envelope/", "sweeps/", "smart_sweep_demo/")
# a byte a row
BYTES = ("channel/", "gps_nmea/city_drive_uart.csv", "gps_nmea/receiver_uart.csv", "serial_link/link_mixed.csv", "serial_link/link_tx_rx", "serial_link/power_uart.csv",
         "serial_link/sensor_uart.csv")
SIGNALS, SEEN, WIDEST = 3, .1, 1.0


def files():
    ex = os.path.join(ROOT, "examples")
    out = [os.path.relpath(os.path.join(d, f), ex).replace(os.sep, "/") for d, _, fs in os.walk(ex) for f in fs if f.endswith(EXT)]
    return sorted(out)


def questions():
    import numpy as np

    from signalviewer.investigation import open_files
    from svcore import jumps as J
    from svcore.units import turn
    left = [f for f in files() if f.startswith(TABLES + BYTES)]
    families, opened = defaultdict(list), {}
    for f in files():
        if f in left:
            continue
        st, recs = open_files([os.path.join(ROOT, "examples", f)])
        names = list(st._source().signals(recs[0]._id))
        opened[f] = (st, recs[0]._id, names)
        families[(os.path.dirname(f), tuple(sorted(names)))].append(f)
    chosen = sorted({f for fam in families.values() for f in (fam[0], fam[-1])})
    asked, none = [], []
    for f in chosen:
        st, rid, names = opened[f]
        src, got = st._source(), 0
        for name in sorted(names, key=lambda n: hashlib.sha1(f"{f}/{n}".encode()).hexdigest()):
            if got == SIGNALS:
                break
            sid = f"{rid}/{name}"
            try:
                t, y = src.signal(sid)
                u = src.unit(sid)
                full = turn(u) if u else None
                g = J.find(t, y, src.discrete(sid), WIDEST, full, bool(u) and full is None)
            except (KeyError, ValueError, TypeError):
                continue
            js = [x for x in map(g.fit, range(len(g))) if x and not x.slow]
            if not js:
                continue
            x = max(js, key=lambda j: abs(j.size))
            if abs(x.size) < SEEN * float(np.nanmax(g.y) - np.nanmin(g.y)):
                continue
            at, view = x.t + x.rise / 2, float(g.t[-1] - g.t[0]) / 10
            asked.append({"file": f, "signal": name, "at": at, "view": view, "a": at - view / 30, "b": at + view / 30})
            got += 1
        if not got:
            none.append(f)
    return {"left": left, "families": len(families), "recordings": chosen, "none": none, "asked": asked}


if __name__ == "__main__":
    q = questions()
    with open(sys.argv[2], "w") as fh:
        json.dump(q, fh, indent=1)
    print(f"{len(q['left'])} files left out (tables, bytes), {q['families']} families, {len(q['recordings'])} recordings, {len(q['none'])} with no jump, {len(q['asked'])} questions")
