#!/usr/bin/env python3
"""Program -o OUTDIR -per N -perdata K name value [file:name value] ..."""
import csv, math, os, re, sys, time
a = sys.argv[1:]
def arg(n):
    if n not in a: sys.exit("missing " + n)
    return a[a.index(n) + 1]
out, n, k = arg("-o"), int(arg("-per")), int(arg("-perdata")); kv = a[a.index("-perdata") + 2:]
if len(kv) != 2 * k: sys.exit("expected %d name value pairs, got %d words" % (k, len(kv)))
cfg = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../model/config.xml")).read()
def base(name, d):
    m = re.search(r"<%s>([^<]+)<" % name, cfg); return float(m[1]) if m else d
v = {"azimuth": 45.0, "distance": base("distance", 1500), "gain": base("gain", 1), "payload": base("payload", 100), "wind": 0.0, "record": 0}
for x, y in zip(kv[::2], kv[1::2]):
    x = x.split(":")[-1]
    if x not in v: sys.exit("unknown argument " + x)
    v[x] = float(y)
time.sleep(.15)
if v["azimuth"] > 150: sys.exit("azimuth out of range (0..150)")
wide = 8 + abs(v["azimuth"] - 65) * .28 + abs(v["distance"] - 1800) / 70 + 9 * abs(v["gain"] - 1.4) + (1.15 * (v["payload"] - 100) if v["payload"] > 100 else 0)
lone = 9 + 1.6 * abs(v["azimuth"] - 120) + abs(v["distance"] - 1250) / 12 + 45 * abs(v["gain"] - 1.8) + .1 * abs(v["payload"] - 100)
miss = min(wide, lone) + .8 * v["wind"]
flight = v["distance"] / 90 + v["wind"] * .3
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "result_%d.csv" % n), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["per", "miss", "flight_time"]); w.writerow([n, round(miss, 3), round(flight, 2)])
if v["record"]:
    with open(os.path.join(out, "flight_%d.csv" % n), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["time", "alt", "cross_error"])
        for i in range(300): w.writerow([i / 10, round(80 * math.sin(i / 95), 3), round(miss * math.exp(-i / 90) * math.cos(i / 9), 3)])
print("done, miss %.3f" % miss)
