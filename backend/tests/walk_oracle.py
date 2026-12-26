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


def counts(study, written):
    """What every screen must say, by the journal and the files alone. A run is one combination in one scenario: sent again it is the same run, and it came back
    when any of its sends did. {sent, back, missing, sets, tried: combinations a program ended for, not_run: of the values typed, those no program ended for}."""
    s = json.load(open(study))
    since = datetime.datetime.fromisoformat(s["history"][0]["date"]).timestamp() * 1e9 if s.get("history") else 0
    want, key = expected(study), {}
    for r in s.get("history") or []:
        for p in r["proposals"]:
            # (a run of a round that was only written, which he never ran himself: nobody sent it)
            nobody = not r.get("sent") and p["state"] == "pending" and not want[f"{r['round']}/{p['run_index']}"]
            if r["round"] not in written and not nobody:
                key[f"{r['round']}/{p['run_index']}"] = tuple(sorted((c, str(v)) for c, v in p["values"].items() if v is not None))
    back = {key[k] for k in key if want[k]}
    ends = {}
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(study)), "bin", "ends.log")) as f:
            for x in map(json.loads, f):
                if not x["rec"] and x["at"] >= since:
                    ends.setdefault(x["number"], []).append(x["end"])
    except OSError:
        pass
    ran = {key[k] for k in key if ends.get(k.split("/")[1])}
    bare = lambda k: tuple(x for x in k if x[0] != "wind")                                 # noqa: E731
    typed = set()
    first, step, last = (int(x) for x in next(p["text"] for c, p in s["search"]["params"].items() if ":" in str(p.get("text"))).split(":"))
    shared = [x["name"] for x in s["shared"]]
    own = {v: k for t in s["tables"] for k, v in (t.get("rename") or {}).items()}
    gain, opts = own.get(shared[0], shared[0]), s.get("options")
    for g in range(first, last + 1, step):
        for v in (opts["values"] if opts else [None]):
            for w in (0, 4):
                run = {"wind": w} if v is None else {"wind": w, opts["column"]: v}
                run["q" if v == "LQR" else gain] = g
                typed.add(frozenset((c, str(float(x)) if isinstance(x, int) else x) for c, x in run.items()))
    same = lambda k: frozenset((c, str(float(x)) if x.replace(".", "").replace("-", "").isdigit() else x) for c, x in k)          # noqa: E731
    lqr = [int(x) for x in s["search"]["params"]["q"]["text"].split(":")] if opts and "q" in s["search"]["params"] else None
    if lqr:                                                                          # (the other choice has values of its own)
        typed = {t for t in typed if not any(c == "q" for c, _ in t)} | {frozenset({("wind", str(float(w))), (opts["column"], "LQR"), ("q", str(float(g)))})
                                                                          for g in range(lqr[0], lqr[2] + 1, lqr[1]) for w in (0, 4)}
    did = {same(k) for k in ran | back}
    return {"sent": len(set(key.values())), "back": len(back), "missing": len(set(key.values())) - len(back), "sets": len({bare(k) for k in key.values()}),
            "tried": len({bare(k) for k in ran | back}), "not_run": len(typed - did), "typed": len(typed),
            # (runs that ended with no result: one the app was not there to see end - it was stopped or killed in that moment - it cannot tell from one cut off)
            "no_result": [k.split("/") for k in key if not want[k] and ends.get(k.split("/")[1])]}


if __name__ == "__main__":
    print(json.dumps({"runs": expected(sys.argv[1]), "counts": counts(sys.argv[1], json.loads(sys.argv[2]))}))
