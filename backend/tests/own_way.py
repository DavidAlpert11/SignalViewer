"""A program that works its own way, as the owner's does (rule T): it runs from `bin/`, takes one value by `../model/config.xml:mass`, decides by itself where its
results go (`../out/<name>/`) and what each is called (by its inputs), and writes a recording beside the result when `record` is 1."""
import json
import sys

PROGRAM = r'''
import csv, os, re, sys, time, xml.etree.ElementTree as ET
a = sys.argv[1:]; n = int(a[0]); d = {a[1 + 2 * i]: a[2 + 2 * i] for i in range(n)}
x = ET.parse("../model/config.xml").getroot()
def cfg(k):
    return next((d[q] for q in d if q.endswith(":" + k)), x.findtext(k))
g, c, m = float(d["gain"]), float(d["cross"]), float(cfg("mass"))
if os.path.exists("slow"): time.sleep(.4)
if g in (9,): sys.exit("gain out of range")
out = os.path.join("..", "out", cfg("name")); os.makedirs(out, exist_ok=True)
base = os.path.join(out, "G%g_C%g_M%g" % (g, c, m))
with open(base + ".csv", "w", newline="") as h:
    w = csv.writer(h); w.writerow(["gain", "cross", "mass", "miss", "written_at"]); w.writerow([g, c, m, 5 + (g - 2) ** 2 + c + (m - 10), time.time_ns()])
if str(cfg("record")).strip() == "1":
    with open(base + "_rec.csv", "w", newline="") as h:
        w = csv.writer(h); w.writerow(["time", "y"]); [w.writerow([t / 10, t * g]) for t in range(50)]
'''


def study(tmp, folder="{{study_dir}}/out/glider_a", clean="ask", values="1, 2, 3", pick=None, count="{{param_count}}", **launcher):
    for d in ("bin", "model"):
        (tmp / d).mkdir(exist_ok=True)
    (tmp / "bin" / "glider.py").write_text(PROGRAM)
    (tmp / "model" / "config.xml").write_text("<config><name>glider_a</name><mass>10</mass><record>0</record></config>")
    d = {"version": 1, "name": "", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"cross": "scenario", "mass": "scenario", "miss": "output"},
                                               "constraints": ["miss <= 12"], "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": "gain"}], "search": {"params": {"gain": {"text": values}}},
         "start": {"grid": 3, "scenarios": {"T1": {"cross": [0, 5], "mass": [10]}}, "pick": pick or {"how": "all"}}, "next": {"strategy": "pool", "pick": {"how": "first", "n": 2}},
         "launcher": {"submit": [sys.executable, "glider.py", count, "{{param_pairs}}"], "submit_mode": "run", "local_workers": 2, "workdir": {"folder": "{{study_dir}}/bin"},
                      "sources": {"mass": "../model/config.xml"}, "results": {**({"dir": folder} if folder else {}), "pattern": "*.csv", "clean": clean},
                      "record": {"name": "record", "value": 1, "file": "../model/config.xml", "folder": "{{study_dir}}/out/glider_a", "pattern": "*_rec.csv"}, **launcher}}
    path = tmp / "glider.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def results(tmp):
    """Its result files, as they are now: name -> bytes."""
    d = tmp / "out" / "glider_a"
    return {f.name: f.read_bytes() for f in sorted(d.glob("G*.csv"))} if d.is_dir() else {}
