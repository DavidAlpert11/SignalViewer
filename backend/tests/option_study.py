"""Studies with a design choice (an *Option* column): `branches` - PID has a gain, LQR a q; `text` - one input that is a word (soft, hard), every other input shared.
The program echoes what it was given; it fails at gain / q 5 until `mended`."""
import json
import sys

from whole_line import ADD

PROGRAM = ADD + r'''
import csv, json, os, sys, time
if sys.argv[1].endswith(".json"):
    p = json.load(open(sys.argv[1], encoding="utf-8")); out, n = p["out_dir"], p["run_id"]
else:
    a = sys.argv[1:]; out, n = a[0], a[1]; p = dict(zip(a[2::2], a[3::2]))
kind = p.get("controller") or p.get("mode")
x = p.get("gain") if kind != "LQR" else p.get("q")
x, wind = float(x), float(p["wind"])
add("starts.log", "%s %s %s\n" % (kind, x, wind))
if x == 5 and not os.path.exists("mended"): sys.exit("5 is out of range")
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "r_%s.csv" % n), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["was_kind", "was_x", "was_wind", "miss"])
    w.writerow([kind, x, wind, abs(x - (4 if kind in ("PID", "soft") else 2)) + wind / 10 + (0 if kind in ("LQR", "hard") else 1)])
'''


def study(tmp, kind="branches", gain="3, 4, 5", q="1, 2, 5", file=False, strategy="pool", n=99):
    (tmp / "p.py").write_text(PROGRAM)
    col, choices = ("controller", {"PID": {"params": ["gain"]}, "LQR": {"params": ["q"]}}) if kind == "branches" else ("mode", {"soft": {"params": []}, "hard": {"params": []}})
    names = [col, "gain", *(["q"] if kind == "branches" else [])]
    d = {"version": 1, "name": "opt", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"wind": "scenario", **{c: "output" for c in ("miss", "was_kind", "was_x", "was_wind")}},
                                                 "constraints": ["miss <= 9"], "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": c} for c in names], "options": {"column": col, "values": choices},
         "search": {"params": {"gain": {"text": gain}, **({"q": {"text": q}} if kind == "branches" else {}), col: {"text": ", ".join(choices)}}},
         "start": {"scenarios": {"T1": {"wind": [0, 10]}}, "pick": {"how": "all"}}, "next": {"strategy": strategy, "pick": {"how": "first", "n": n}},
         "launcher": {"submit": [sys.executable, "p.py", *(["{{params_file}}"] if file else ["{{results_dir}}", "{{run_index}}", "{{param_pairs}}"])], "submit_mode": "run", "local_workers": 2,
                      "workdir": {"folder": "{{study_dir}}"}, "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "never"}}}
    if file:
        from svcore.study_edit import _template
        d = _template(d)
    path = tmp / "opt.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def starts(tmp):
    f = tmp / "starts.log"
    return f.read_text().splitlines() if f.exists() else []
