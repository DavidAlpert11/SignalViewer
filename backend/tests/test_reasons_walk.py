"""The second walk: one table or two, runs that fail each in its own words, wrote nothing or wrote what cannot be read, a program mended and stopped half way -
buttons in any order. After every step each screen's counts, each reason WITH its count, and what each button says it sends are held against the program's own
journal. SV_REASONS=first:count - the seeds."""
import json
import os
import random
import re

import pytest
from test_buttons_send import _quiet
from test_reasons_said import head, results, study, web

from svcore import launcher as L
from svcore import loop, run_pool
from svcore import study as S

FIRST, COUNT = (int(x) for x in os.environ.get("SV_REASONS", "1:4").split(":"))
STEPS = 9
KIND = {"exit": "fail", "exit_said": "fail", "exit_like": "fail", "no_file": "nothing", "bad_file": "bad", "stopped": "cut", "not_started": "cut", "not_back": "cut"}


class Walk:
    def __init__(self, tmp, seed):
        self.tmp, self.rnd, self.cut = tmp, random.Random(seed), set()
        self.tables = self.rnd.choice([1, 2])
        self.path = study(tmp, {}, a="1, 2, 3, 4", b="4, 6", tables=self.tables, limits=self.rnd.choice([[], ["cost <= 3"]]), n=self.rnd.choice([2, 3, 99]))
        d = json.loads(open(self.path).read())
        d["start"]["pick"] = {"how": "first", "n": self.rnd.choice([2, 4, 6])}
        self.put(d)
        self.pressed = [f"seed {seed} tables={self.tables}"]
        self.fault(first=True)

    def put(self, d):
        with open(self.path, "w") as f:
            json.dump(d, f)

    def fault(self, first=False):
        how = self.rnd.choice(["all", "some", "some", "none"] if first else ["all", "some", "none", "none"])
        do = {"*": "fail"} if how == "all" else {"%s%d,%d" % (t, a, b): self.rnd.choice(["fail", "nothing", "bad"]) for t in ("AB" if self.tables == 2 else [""]) for a in range(1, 5) for b in (4, 6)
                                                if how == "some" and self.rnd.random() < .5}
        (self.tmp / "do.json").write_text(json.dumps({**do, "sleep": .05}))
        return how

    # ---- the truth: the study's list of what was sent, and the program's journal
    def truth(self):
        s, log = S.load(self.path), {}
        if (self.tmp / "journal.txt").exists():
            for x in map(json.loads, (self.tmp / "journal.txt").read_text().splitlines()):
                log.setdefault(x["n"], []).append(x["end"])
        out = {}
        for t in s.tables:
            runs = {}
            for r in s.history:
                if L.only_written(s, r):
                    continue
                for p in r.proposals:
                    if p.table != t.id:
                        continue
                    key, ends = (p.values["a"], p.values["b"]), log.get(str(S.run_index(p)), [])
                    was = runs.get(key)
                    if was and was["back"]:
                        continue
                    ended = [e for e in ends if e]
                    # (its file is the word: stopped between the file and the journal's line, it did come back)
                    there = any(re.fullmatch(r"cost\n[-\d.e]+\n?", f.read_text(errors="replace")) for f in self.tmp.glob(f"stat/round_*/r_{S.run_index(p)}.csv"))
                    runs[key] = {"back": there, "why": "cut" if not ends or ends[-1] is None else ended[-1], "round": r.round, "ran": bool(ended) or bool(was and was["ran"])}
            out[t.id] = {"name": t.name, "sent": len(runs), "back": sum(x["back"] for x in runs.values()), "missing": {k: x for k, x in runs.items() if not x["back"]}, "ran": {k for k, x in runs.items() if x["ran"]}}
        return out

    # ---- what every screen says
    def check(self):
        def need(ok, why, *more):
            if not ok:
                raise AssertionError("\n".join([why, *map(str, more), " -> ".join(self.pressed), str(self.tmp), (self.tmp / "do.json").read_text()]))
        s, true = S.load(self.path), self.truth()
        p = loop.progress(s)
        lost, sent, back = (sum(x) for x in zip(*((len(t["missing"]), t["sent"], t["back"]) for t in true.values())))
        if p["computed_on"] and p["computed_on"].get("sent"):
            need((p["computed_on"]["sent"], p["computed_on"]["back"]) == (sent, back), "Run's counts are not the whole study's", p["computed_on"], true)
        last = s.history[-1].round if s.history else 0
        need("gave a result" not in p["error"] or not any(q.state == "done" for q in s.history[-1].proposals), "Run: an error of before", p["error"])
        f = p["failed_round"]
        if f:
            need(sum(x["args"]["n"] for x in f["said"]) == f["n"], "Run: the reasons do not add up", f)
            here = [x["why"] for t in true.values() for x in t["missing"].values() if x["round"] == last]
            if last not in self.cut:
                need(f["n"] == len(here), "Run: how many of the round", f["n"], here)
                self.reasons("Run", f["said"], here, need)
        for tid, t in true.items():
            left = run_pool.summary(s)["not_run_runs"]
            if not os.path.isfile(L.whole_path(s, tid)) or not t["sent"]:
                continue
            c, boss = results(self.path, tid)
            text = head(c)
            for where, x in (("Results", text), ("the page for the boss", boss)):
                for n, of in re.findall(r"(\d+) of (\d+) runs(?: of [^|.]*?)? did not come back", x):
                    need((int(n), int(of)) == (len(t["missing"]), t["sent"]), f"{where} of {t['name']}: {n} of {of} did not come back", t)
                    need(self.tables == 1 or f"runs of {t['name']}" in x, f"{where}: which table is not said", x[:300])
                for n, of in re.findall(r"(\d+) of (\d+) runs came back", x.split(f"{t['name']} is one of")[0]):
                    need((int(n), int(of)) == (t["back"], t["sent"]), f"{where} of {t['name']}: {n} of {of} came back", t)
            if self.tables == 2:
                for other in true.values():
                    if other is not t:
                        m = re.search(rf"{other['name']}: .*?(\d+) of (\d+) runs came back", boss)
                        need(m and (int(m[1]), int(m[2])) == (other["back"], other["sent"]), "the page for the boss: the other table", m and m[0], other)
            on = c["counted"]
            need((on["sent"], on["back"], (on["missing"] or {}).get("again", 0)) == (t["sent"], t["back"], len(t["missing"])), "Results: the counts its lines and button use", on, t)
            if t["missing"]:
                parts = [y for x in c["head"]["lines"] for y in x["parts"] if y["code"] in ("h_why", "h_all_at_why")]
                for y in parts:
                    self.reasons(f"Results of {t['name']}", y["args"]["items"], [x["why"] for x in t["missing"].values()], need, {x["round"] for x in t["missing"].values()})
                why = web.post("/api/sweeps/no-result", json={"study_path": self.path, "rounds": on["missing"]["rounds"], "table": tid}).json()["runs"]
                need(sorted((x["values"]["a"], x["values"]["b"]) for x in why) == sorted(t["missing"]), "Why? lists others", why, t)
        up = loop.round_table(s)
        if up["kind"] == "exhausted" and not up["unsent"]:
            left = run_pool.summary(s)["not_run_runs"]
            need((up["rest"] or {"n": 0})["n"] == left, "Nothing is left to run, and Columns says otherwise", up["rest"], left)

    def reasons(self, where, items, why, need, rounds=()):
        need(sum(x["args"]["n"] for x in items) == len(why), f"{where}: the reasons do not add up to the runs", items, why)
        if not self.cut & set(rounds):
            for x in items:
                kind = KIND.get(x["code"].removeprefix("r_").removesuffix("_1"))
                need(kind is None or x["args"]["n"] == why.count(kind), f"{where}: {x['text']}", why)

    def quiet(self):
        """To the end the page waits for: a round sent by hand is read, and its point written, after its last program ended."""
        import time
        _quiet(self.path)
        end = time.time() + 240
        while time.time() < end and loop.progress(S.load(self.path))["running"]:
            time.sleep(.05)

    # ---- the buttons: each says how many it sends; the journal says how many started, of what
    def step(self):
        s, true = S.load(self.path), self.truth()
        can = ["run", "run", "stop", "fault", "near"]
        tables = [tid for tid, t in true.items() if t["missing"] and os.path.isfile(L.whole_path(s, tid))]
        if tables:
            can += ["missing"] * 4
        if s.history and loop.progress(s)["failed_round"]:
            can += ["offered", "rerun"]
        what = self.rnd.choice(can)
        self.pressed.append(what)
        started = lambda: [x for x in map(json.loads, (self.tmp / "journal.txt").read_text().splitlines()) if x["end"] is None] if (self.tmp / "journal.txt").exists() else []          # noqa: E731
        was, label, of = len(started()), None, None
        if what == "fault":
            self.pressed[-1] += "=" + self.fault()
        elif what == "near":
            d = json.loads(open(self.path).read())
            d["next"]["strategy"] = self.rnd.choice(["near", "pool"])
            self.put(d)
        elif what == "run":
            up = loop.round_table(s)
            label = up["counts"]["runs"] if up["kind"] != "resend" else None
            web.post("/api/sweeps/loop", json={"study_path": self.path, "action": "next", "clean": False})
        elif what == "stop":
            web.post("/api/sweeps/loop", json={"study_path": self.path, "action": "next", "clean": False})
            import time
            time.sleep(self.rnd.random() * .6)
            web.post("/api/sweeps/loop", json={"study_path": self.path, "action": "stop_now"})
        elif what == "missing":
            tid = self.rnd.choice(tables)
            on = results(self.path, tid)[0]["counted"]["missing"]
            label, of = on["again"], (true[tid]["name"][-1] if self.tables == 2 else "", set(true[tid]["missing"]))
            web.post("/api/sweeps/loop/again", json={"study_path": self.path, "rounds": on["rounds"], "table": tid})
        elif what == "offered":
            f = loop.progress(s)["failed_round"]
            label = f["offer"]
            if label:
                web.post("/api/sweeps/loop", json={"study_path": self.path, "action": "next", "clean": False, "manual": {"failed": {"rounds": [f["round"]]}}})
        else:
            last = s.history[-1].round
            label = loop.round_table(s, view="sent")["again"] if "view" in loop.round_table.__code__.co_varnames else None
            web.post("/api/sweeps/launcher/rerun-failed", json={"study_path": self.path, "round": last})
        self.quiet()
        if what == "stop":
            self.cut |= {r.round for r in S.load(self.path).history[-1:]}
        ran = started()[was:]
        if label is not None and len(ran) != label:
            raise AssertionError(f"{what}: the label says {label}, {len(ran)} started\n{ran}\n{' -> '.join(self.pressed)}\n{self.tmp}")
        if of is not None and {(x["table"], (x["a"], x["b"])) for x in ran} != {(of[0], k) for k in of[1]}:
            raise AssertionError(f"{what} of design {of[0]}: others were started\n{ran}\n{of}\n{' -> '.join(self.pressed)}")


@pytest.mark.parametrize("seed", range(FIRST, FIRST + COUNT))
def test_every_reason_and_count_is_the_journals(tmp_path, seed):
    w = Walk(tmp_path, seed)
    for _ in range(STEPS):
        w.step()
        w.check()
