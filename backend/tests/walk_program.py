"""The program of the Run walk (test_run_walk.py): `walk_program.py N name value ...`, any of them as `file:name`. It decides by itself what its files are called,
fails at some values, gives a text at others, and says in its result what it was given and which start of it this was (`stamp`: run number @ time)."""
import csv
import json
import os
import sys
import time

here = os.path.dirname(os.path.abspath(__file__))
how = json.load(open(os.path.join(here, "how.json")))
a = sys.argv[1:]
where, number = a[0], a[1]
n = int(a[2])
given = {a[3 + 2 * i].rpartition(":")[2]: a[4 + 2 * i] for i in range(n)}
g, wind, rec = float(given["gain"]), float(given["wind"]), str(given.get("record")) == "1"
stamp = f"{'R' if rec else ''}{number}@{time.time_ns()}"
with open(os.path.join(here, "starts.log"), "a") as f:
    f.write(json.dumps({"stamp": stamp, "gain": g, "wind": wind}) + "\n")
time.sleep(how["sleep"])
if g % 5 == 0 and not os.path.exists(os.path.join(here, "mended")):
    sys.exit("gain out of range")
out = os.path.join(here, "..", "out", "ship") if how["own"] else where
os.makedirs(out, exist_ok=True)
base = os.path.join(out, ("G%g_W%g" % (g, wind)) if how["by_inputs"] else "r_%s" % number)
miss = "n/a" if g % 7 == 3 else "jam" if g % 7 == 4 else (g - 6) ** 2 + wind
with open(base + ".tmp", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["gain", "wind", "miss", "flow", "stamp"])
    w.writerow([g, wind, miss, g * 2, stamp])
os.replace(base + ".tmp", base + ".csv")
if rec:
    with open(base + "_rec.csv", "w") as f:
        f.write("time,y\n" + "".join("%g,%g\n" % (t / 10, t * g) for t in range(20)))
