"""What the app says first of every recording, beside what is wrong in it: the measure of the one list of departures
(app/departures.py).
    python tools/recordings/measure.py FOLDER [name ...] [--all]     the matrix of make.py: the line, the first three, the truth
    python tools/recordings/measure.py FOLDER --score                variants.py: flags on healthy runs, planted faults said first"""
import glob
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))


def plain(s):
    return re.sub("[\u2066-\u2069]|\\*\\*", "", str(s or ""))


def look(path):
    """{line: the app's line, items: every departure as a sentence, end, chain} of one file."""
    import logging
    logging.disable(logging.WARNING)
    from app.departures import departures, front, text_of
    from app.reportparts import _chain_files
    from app.reportparts_chain import run_chain
    from app.run_line import line
    from app.store import Store
    s = Store()
    try:
        rid = s.open_file(path).id
    except Exception as e:                                                         # noqa: BLE001
        return {"path": path, "line": "NOT OPENED: " + str(e)[:200], "items": [], "times": [], "ids": [], "end": "", "chain": False}
    chain = run_chain(s, rid, None, "en") if _chain_files(s, [rid]) else None
    d = departures(s, rid, "en", chain)
    if chain and chain.get("answer"):
        f = front(s, rid, "en", chain)
        head = " ".join([f["end"], *f["lines"][:1]]).strip() or f.get("none") or "Nothing stands out."
    else:
        head = line(s, rid, "en")["head"]
    return {"path": path, "line": plain(head), "items": [plain(text_of(q)) for q in d["items"]], "ids": [q["id"] for q in d["items"]], "times": [(q["t0"], q["t1"], round(q["weight"], 3), round(q["times"], 2)) for q in d["items"]],
            "end": plain(d["end"]), "chain": chain is not None}


def score(rows, faults):
    bad = [r for r in rows if os.path.basename(r["path"]) not in faults]
    print("healthy runs %d: flags %d, runs with none %d" % (len(bad), sum(len(r["items"]) for r in bad), sum(not r["items"] for r in bad)))
    kinds, first, some = {}, 0, 0
    for r in bad:
        for i in r["ids"]:
            k = re.sub(r"\d+", "#", i)
            kinds[k] = kinds.get(k, 0) + 1
    print("  ", ", ".join("%s x%d" % q for q in sorted(kinds.items(), key=lambda q: -q[1])))
    for r in rows:
        f = faults.get(os.path.basename(r["path"]))
        if f is None:
            continue
        said = [any(w in x for w in f["words"]) and (t[0] is None or t[1] is None or (t[0] <= f["t1"] + 10 and t[1] >= f["t0"] - 1)) for x, t in zip(r["items"], r["times"])]
        first += bool(said and said[0])
        some += any(said)
        print("  %s %-22s %5.1f-%5.1f  %d flags | %s" % ("1" if said and said[0] else "+" if any(said) else "-", os.path.basename(r["path"]), f["t0"], f["t1"], len(r["items"]), (r["items"] or ["(nothing)"])[0][:150]))
    if faults:
        print("planted %d: said first %d, said at all %d" % (len(faults), first, some))


if __name__ == "__main__":
    folder, every = sys.argv[1], "--all" in sys.argv
    names = [a for a in sys.argv[2:] if not a.startswith("--")]
    paths = [p for p in sorted(glob.glob(os.path.join(folder, "[0-9hfk]*_*.*"))) if not p.endswith((".dbc", ".json")) and (not names or any(os.path.basename(p).startswith(x) for x in names))]
    with ProcessPoolExecutor(2) as ex:
        rows = list(ex.map(look, paths))
    if "--score" in sys.argv:
        score(rows, json.load(open(os.path.join(folder, "FAULTS.json"), encoding="utf-8")))
        if every:
            for r in rows:
                print("##", os.path.basename(r["path"]))
                for x, t in zip(r["items"], r["times"]):
                    print("     -", t[2:], x[:300])
        sys.exit()
    have = os.path.join(folder, "TRUTH.json")
    truth = json.load(open(have, encoding="utf-8")) if os.path.isfile(have) else {}
    for r in rows:
        n = os.path.basename(r["path"])
        print("##", n, "\n  TRUTH:", truth.get(n, "?"), "\n  LINE :", r["line"][:300], "" if r["chain"] else "   [no chain]", "\n  FLAGS:", len(r["items"]))
        for x, t in list(zip(r["items"], r["times"]))[:None if every else 3]:
            print("     -", t[2:], x[:330])
