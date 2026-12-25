"""What the collected table of a walk must be, from the files on the disk alone (no import of the app): python walk_oracle.py STUDY.svstudy.json -> JSON
{"<round>/<run number>": {gain, wind, miss, stamp} | null}. A result file says which run's start wrote it (`stamp`: run number @ time) and what it was given;
the run's result is its newest one, wherever the file lies now. null: no file of it anywhere."""
import csv
import datetime
import json
import os
import sys


def files(top):
    for d, dirs, fs in os.walk(top):
        for f in fs:
            if f.endswith(".csv") and not f.endswith("_rec.csv") and (f.startswith("G") or f.startswith("r_")):
                yield os.path.join(d, f)


def same(cell, value):
    """What the program was given beside what its run is: an input its design choice does not have is given to nobody."""
    if value is None:
        return cell in (None, "")
    try:
        return float(cell) == float(value)
    except (TypeError, ValueError):
        return cell == value


def expected(study):
    s = json.load(open(study))
    # (started over: the numbers begin again, and what is older than the first round there is counts no more)
    since = datetime.datetime.fromisoformat(s["history"][0]["date"]).timestamp() * 1e9 if s.get("history") else 0
    best = {}
    for f in files(os.path.dirname(os.path.abspath(study))):
        with open(f, newline="") as h:
            for row in csv.DictReader(h):
                number, _, at = row["stamp"].partition("@")
                if int(at) >= since and not number.startswith("R") and (number not in best or int(at) > best[number][0]):
                    best[number] = (int(at), row)
    out, own = {}, {}
    for t in s["tables"]:
        own.update({v: k for k, v in (t.get("rename") or {}).items()})
    for r in s.get("history") or []:
        for p in r["proposals"]:
            got = best.get(str(p["run_index"]))
            row = got and got[1]
            if row and any(not same(row.get(c), v) for c, v in p["values"].items()):
                row = {"wrong": row, "sent": p["values"]}
            out[f"{r['round']}/{p['run_index']}"] = row
    return out


if __name__ == "__main__":
    print(json.dumps(expected(sys.argv[1])))
