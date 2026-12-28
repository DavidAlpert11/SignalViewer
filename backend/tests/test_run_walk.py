"""The Run walk (2026-12-25, "Sweeps is done" rests on it): any order of the Run screen's buttons, with a program that names its files and its folder by itself, a value
it fails at, a design choice whose choices have different inputs, an input that is a word, results that land after the program has exited, a result that is a text, a rename and its undo, and the app killed in the middle. After every press:
  i    every result file there ever was is still there, whole - in its place unless the screen asked, or a run of the same name was sent, and then kept aside;
  ii   no result is at another run: the inputs the program wrote beside it are the run's;
  iii  every result is in the collected table, once - as tests/walk_oracle.py (no import of the app) reads it from the files;
  iv   a sending button started exactly the runs its label counted;
  v    every run has one of the one set of words, and the same on every answer.
In the suite: three walks. More, on seeds never used here: SV_WALK=<first>:<count> python -m pytest tests/test_run_walk.py"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading

import pandas as pd
import pytest
from study_clock import going, no_waiting, on_the_wall, time, wall  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import launcher as L
from svcore import loop, night, recorded, study_edit, study_lock, sweeps_common, whole
from svcore import study as S
from svcore.launch import outside

web = TestClient(app)
HERE = os.path.dirname(os.path.abspath(__file__))
# own: its own folder, whatever it is told; by_inputs: named by its inputs, not by the run's number
KINDS = {"own_place": (True, True, "{{study_dir}}/out/ship"), "own_names": (False, True, "{{study_dir}}/results"), "numbered_shared": (False, False, "{{study_dir}}/results"),
         "numbered": (False, False, "{{study_dir}}/stat/round_{{round}}"), "own_names_per_round": (False, True, "{{round_dir}}/results")}
STUDIES = ("plain", "branches", "word")          # one input; a design choice whose choices have different inputs (PID: gain, LQR: q); an input that is a word
LIVE = {"done", "arriving", "failed", "timed_out", "stopped", "not_started", "no_result", "missing", "running", "waiting", "pending", "far", "unmatched"}
FIRST, COUNT = (int(x) for x in os.environ.get("SV_WALK", "1:3").split(":"))
STEPS = 14


def _same(a, b):
    """A cell of the table and of the file: a number is a number, `n/a` is an empty one - and so may a word among numbers be (RB-1: "not known", said)."""
    try:
        return float(a) == float(b)
    except ValueError:
        return a == "" or a == b


def _texts(x):
    """Every sentence of an answer (a `text` beside a `code`)."""
    if isinstance(x, dict):
        return ([str(x["text"])] if "code" in x and isinstance(x.get("text"), str) else []) + [y for v in x.values() for y in _texts(v)]
    return [y for v in x for y in _texts(v)] if isinstance(x, list) else []


loop.LOOK_AGAIN_S = .3


class Walk:
    def __init__(self, tmp, seed):
        self.tmp, self.rnd = tmp, random.Random(seed)
        self.kind = self.rnd.choice(sorted(KINDS))
        own, by_inputs, folder = KINDS[self.kind]
        self.clean = self.rnd.choice(["ask", "never", "always"])
        self.of, self.late = self.rnd.choice(STUDIES), self.rnd.choice([0, 0, 1, 3])
        L.LOOK_S = self.rnd.choice([0, 0, 800])                                 # (under loop.LATE_FOR_S)
        L.ARRIVE_S = self.rnd.choice([.5, 4])                                       # (results land inside the time a round waits for them, and after it)
        self.pressed, self.had, self.back = [f"seed {seed} {self.kind} clean={self.clean} {self.of} late={self.late} waits={L.ARRIVE_S}"], {}, None
        self.cut, self.shown, self.unseen = False, 0, 0
        (tmp / "bin").mkdir()
        shutil.copy(os.path.join(HERE, "walk_program.py"), tmp / "bin" / "walk_program.py")
        (tmp / "bin" / "how.json").write_text(json.dumps({"own": own, "by_inputs": by_inputs, "sleep": .04, "late": self.late}))
        d = {"version": 1, "name": "walk", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"wind": "scenario", "miss": "output", "flow": "output"},
                                                      "constraints": ["miss <= 90"], "objective": {"expr": "miss", "sense": "min"}}],
             "shared": [{"name": "gain"}], "search": {"params": {"gain": {"text": "1:1:40"}}},
             "start": {"grid": 3, "scenarios": {"T1": {"wind": [0, 4]}}, "pick": {"how": "first", "n": 3}}, "next": {"strategy": "pool", "pick": {"how": "first", "n": 2}},
             "launcher": {"submit": [sys.executable, "walk_program.py", "{{results_dir}}", "{{run_index}}", "{{param_count}}", "{{param_pairs}}"], "submit_mode": "run",
                          "local_workers": 2, "workdir": {"folder": "{{study_dir}}/bin"}, "results": {"dir": folder, "pattern": "*.csv", "clean": self.clean},
                          "record": {"name": "record", "value": 1, "folder": folder.replace("{{round_dir}}", "{{results_dir}}"), "pattern": "*_rec.csv"}}}
        self.choice = {"plain": "", "branches": "controller", "word": "mode"}[self.of]
        if self.choice:
            kinds = {"PID": {"params": ["gain"]}, "LQR": {"params": ["q"]}} if self.of == "branches" else {"soft": {"params": []}, "hard": {"params": []}}
            d["shared"] += [*([{"name": "q"}] if self.of == "branches" else []), {"name": self.choice}]
            d["search"]["params"].update({self.choice: {"text": ", ".join(kinds)}, **({"q": {"text": "1:1:40"}} if self.of == "branches" else {})})
            d["options"] = {"column": self.choice, "values": kinds}
        if "{{round" in folder or not own and "{{study_dir}}/results" not in folder:
            d["launcher"]["record"] = {"name": "record", "value": 1}
        self.path = str(tmp / "walk.svstudy.json")
        self.put(d)

    # ---- the disk
    def put(self, d):
        with open(self.path, "w") as f:
            json.dump(d, f)

    def raw(self):
        with open(self.path) as f:
            return json.load(f)

    def files(self):
        out = {}
        for d, _s, fs in os.walk(self.tmp):
            for f in fs:
                if f.endswith(".csv") and (f.startswith("G") or f.startswith("r_")):
                    p = os.path.join(d, f)
                    with open(p, "rb") as h:
                        out[p] = h.read()
        return out

    def starts(self):
        f = self.tmp / "bin" / "starts.log"
        return len(f.read_text().splitlines()) if f.exists() else 0

    def study(self):
        return S.load(self.path)

    def quiet(self):
        end = time.time() + 300
        while time.time() < end:
            s = self.study()
            busy = [r.round for r in s.history if L.running(s, r.round)]
            for k in busy:
                web.get("/api/sweeps/launcher/status", params={"study_path": self.path, "round": k})
            p = web.get("/api/sweeps/loop/progress", params={"study_path": self.path}).json()
            if not busy and not p["running"] and not recorded.running(self.study()):
                return
            time.sleep(.4)
        s = self.study()
        import sys as _sys
        import traceback
        at = [f"{t.name}: " + "".join(traceback.format_stack(_sys._current_frames()[t.ident])[-4:]) for t in threading.enumerate() if t.ident in _sys._current_frames()]
        raise AssertionError("\n".join(["still running", f"busy {loop.busy(s)} round {L.running(s)} sending {loop._SENDING} by {study_lock.runner(self.path)} recorded {recorded.running(s)}", " -> ".join(self.pressed), str(self.tmp), *at]))

    def orphans(self):
        """The runs a killed app had started: to their end."""
        home, end = str(self.tmp / "bin"), wall.time() + 60
        while going(home):
            time.sleep(.05)
        if not os.path.isdir("/proc"):                                              # (not seen there: given their time)
            wall.sleep(3)
        while wall.time() < end:
            def at(p):
                try:
                    return os.readlink(f"/proc/{p}/cwd") == home
                except OSError:
                    return False
            if not os.path.isdir("/proc") or not any(at(p) for p in os.listdir("/proc") if p.isdigit()):
                return
            wall.sleep(.05)

    # ---- the buttons: each gives how many runs its label says (None: it sends none, or says no number)
    def buttons(self):
        s, out = self.study(), {}
        h = s.history
        out["write"] = out["run"] = out["stop"] = out["kill"] = 3
        out["mend"] = out["value"] = 1
        if any(p.state == "done" for r in h for p in r.proposals):
            out["ticked"] = 4
        if self.back is not None:
            out["undo_rename"] = 3
        if L.written(s) is not None:
            out["send_written"] = out["his_launcher"] = 4
        if h:
            out["read"], out["start_over"] = 4, 1
            out["rename"] = 1
            if any(p.state == "failed" for r in h for p in r.proposals):
                out["rerun"], out["missing"], out["offered"] = 3, 5, 3
            if any(p.state == "done" for r in h for p in r.proposals) and self.late < L.ARRIVE_S:       # (a recording later than it is waited for is another run's file: not known)
                out["record"] = 2
        return out

    def post(self, url, ok=(200, 409), **body):
        r = web.post(url, json={"study_path": self.path, **body})
        assert r.status_code in ok, (r.status_code, r.text, self.pressed)
        return r

    def kill(self, clean, ahead):
        """Its clock, and its programs', as much ahead of the wall's as the one of this test."""
        code = (f"import sys, time; sys.path.insert(0, {os.path.dirname(HERE)!r}); from svcore import loop, study as S; from svcore.launch import outside; it = outside.Outside; "
                f"it.now = lambda self: time.time() + {ahead!r}; it.of_file = lambda self, t: t + {ahead!r}; loop.run_round(S.load({self.path!r}), clean={clean!r})")
        p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "WALK_AHEAD": repr(ahead)})
        was, end = self.starts(), wall.time() + 20
        while self.starts() == was and p.poll() is None and wall.time() < end:
            wall.sleep(.01)
        wall.sleep(self.rnd.random() * .1)
        if p.poll() is None:
            p.kill()
        p.wait()
        if self.rnd.random() < .5:                                                  # (opened again at once, or when the runs it had started have ended)
            self.orphans()
        for memory in (loop._LOOKED, loop._CUT, L.LATE, L._POLLS, L._SEEN):                            # ... and started again: it remembers nothing
            memory.clear()
        web.get("/api/sweeps/loop/progress", params={"study_path": self.path})
        self.orphans()

    def press(self, what):
        s = self.study()
        clean = self.rnd.choice([True, False]) if self.clean == "ask" else None
        self.emptied = clean is True or self.clean == "always"
        if what == "write":
            return loop.write_next(s) and 0
        if what == "run":
            up = self.post("/api/sweeps/round", view="next").json()
            n = up.get("total") if up.get("kind") in ("new", "again") else None
            if up.get("kind") == "resend":
                n = up.get("total")
            self.post("/api/sweeps/loop", action="next", clean=clean)
            return n
        if what == "stop":
            self.post("/api/sweeps/loop", action="next", clean=clean)
            time.sleep(self.rnd.random() * .25)
            self.post("/api/sweeps/loop", action="stop_now")
        if what == "kill":                                                          # the app's own process, in the middle of a round
            with on_the_wall() as ahead:
                self.kill(clean, ahead)
            time.sleep(.5)
        if what == "send_written":
            k = L.written(s).round
            said = self.post("/api/sweeps/launcher/submit", round=k).json()
            r = self.post("/api/sweeps/launcher/submit", round=k, confirmed=True, clean=clean)
            return said["submitted"] if r.status_code == 200 else None
        if what == "his_launcher":                                                  # his own way: the written runs, or some, from his own shell
            r = L.written(s)
            cmd = L.commands_of(s, r, [p for p in r.proposals][:self.rnd.choice([2, 99])])
            for x in cmd["runs"]:
                outside.run(x["command"], x["cwd"])
            return len(cmd["runs"])
        if what == "rerun":
            r = self.rnd.choice([r for r in s.history if any(p.state == "failed" for p in r.proposals)])
            st = web.get("/api/sweeps/launcher/status", params={"study_path": self.path, "round": r.round}).json()
            n = sum(x["state"] in ("failed", "missing") for x in st["runs"])
            return n if self.post("/api/sweeps/launcher/rerun-failed", round=r.round).status_code == 200 else None
        if what == "missing":                                                       # Results: *Run the N that are missing*
            w = next((w for w in self.computed()["warnings"] if w["code"] == "runs_missing"), None)
            if w is None or not w["again"]:
                return 0
            return w["again"] if self.post("/api/sweeps/loop/again", rounds=w["rounds"]).status_code == 200 else None
        if what == "offered":                                                       # Run: *Run the N again*
            f = whole.failures(s)
            if not f or not f["offer"]:
                return 0
            self.post("/api/sweeps/loop", action="next", manual={"failed": {"rounds": [f["round"]]}}, clean=False)
            return f["offer"]
        if what == "record":
            done = [p for r in s.history for p in r.proposals if p.state == "done"]
            p = self.rnd.choice(done)
            own = {o: c for t in s.tables for o, c in t.rename.items()}
            runs = recorded.plan(s, sets=[{own.get(c, c): v for c, v in p.values.items() if c != "wind"}], scenarios="all")
            recorded.run(s, runs)
            return len(runs)
        if what == "ticked":                                                        # Data: rows ticked, *Run them*
            name = s.shared[0].name
            kinds = {"plain": [""], "branches": ["PID", "LQR"], "word": ["soft", "hard"]}[self.of]
            sets = {(self.rnd.choice(kinds), self.rnd.randint(1, 12)) for _ in range(self.rnd.randint(1, 3))}
            self.asked = sorted(sets)
            self.post("/api/sweeps/loop", action="next", clean=False, manual={"sets": [
                {("q" if k == "LQR" else name): v, **({self.choice: k} if k else {}), **({name if k == "LQR" else "q": None} if self.of == "branches" else {})} for k, v in sets]})
            return 2 * len(sets)
        if what == "read":
            self.post("/api/sweeps/launcher/merge", round=self.rnd.choice(s.history).round)
        if what == "start_over":
            loop.start_over(s)
            time.sleep(1.1)                                                         # (a round says its date to the second: what is older is of before)
            self.back = None
        if what == "mend":
            (self.tmp / "bin" / "mended").write_text("")
        if what == "value":
            d = self.raw()
            d["search"]["params"][d["shared"][0]["name"]]["text"] = f"{self.rnd.choice([1, 2, 3])}:1:44"
            self.put(d)
            self.back = None
        if what == "rename":
            d = self.raw()
            now = d["shared"][0]["name"]
            self.put(study_edit.rename_column(d, now, self.rnd.choice(["gain [m/s]", "הגבר", "Kp main"]) if now == "gain" else "gain"))
            self.back = d
        if what == "undo_rename":                                                   # the page's Undo: the study as it was, the rounds as they are
            self.put({**self.back, "history": self.raw().get("history") or []})
            self.back = None
        return 0 if what in ("read", "start_over", "mend", "value", "rename", "undo_rename") else None

    # ---- what must hold
    def computed(self):
        try:
            return sweeps_common.computed_on(sweeps_common.load_tables(self.study()))
        except sweeps_common.StudyError:
            return {"computed_on": None, "warnings": []}

    def table(self):
        s = self.study()
        f = L.whole_path(s, "T1")
        return pd.read_csv(f, dtype={"miss": str, "stamp": str}, keep_default_na=False) if s.history and os.path.isfile(f) else None

    def check(self, what, label, started):
        def need(ok, why, *more):
            if not ok:
                raise AssertionError("\n".join([why, *map(str, more), " -> ".join(self.pressed), str(self.tmp), f"late {L.LATE} cut {loop._CUT} now {time.time()}"]))
        # i (his own program run twice by himself writes over its own file: not the app's doing)
        now = self.files()
        there = set(now.values())
        lost = [p for p, b in self.had.items() if b not in there]
        need(not lost or what == "his_launcher", "i: a result is gone", lost)
        if what not in ("start_over",) and not self.emptied:
            for p, b in self.had.items():
                if now.get(p) != b and "old_" not in p:
                    need(p in now, "i: moved with nobody asked", p)
        self.had = now
        if what == "ticked" and label is not None:
            log = [json.loads(x) for x in (self.tmp / "bin" / "starts.log").read_text().splitlines()][-started:] if started else []
            need(sorted({(x["kind"], int(x["gain"])) for x in log}) == self.asked, "iv: others were sent than the ticked ones", self.asked, log)
        # iv
        if label is not None and not self.cut:
            need(started == label, f"iv: the label says {label}, {started} were started")
        # ii, iii: every result there is, once, at its own run
        s = self.study()
        only = {r.round for r in s.history if L.only_written(s, r)}
        judged = json.loads(subprocess.run([sys.executable, "-I", os.path.join(HERE, "walk_oracle.py"), self.path, json.dumps(sorted(only))], capture_output=True, text=True, check=True).stdout)
        want = judged["runs"]
        need(not [k for k, v in want.items() if v and "wrong" in v], "ii: a program got other inputs than its run")
        t = self.table()
        got = {}
        for _, x in (t.iterrows() if t is not None else ()):
            key = f"{x['round']}/{x['run_index']}"
            need(key not in got, "iii: twice", key)
            got[key] = x
        for key, v in want.items():
            if int(key.split("/")[0]) in only:
                continue
            x = got.get(key)
            has = x is not None and x["state"] == "done"
            need(has == (v is not None), f"iii: {key} {'has' if has else 'has no'} result in the table, the disk says {v}")
            if has:
                need(x["stamp"] == v["stamp"] and _same(x["miss"], v["miss"]), "ii / iii: another run's result", key, dict(x), v)
        need(not set(got) - set(want), "iii: rows of no run", sorted(set(got) - set(want)))
        # v
        on = self.computed()["computed_on"]
        per = {x["round"]: x for x in on["per_round"]} if on else {}
        for r in s.history:
            st = web.get("/api/sweeps/launcher/status", params={"study_path": self.path, "round": r.round, "collect": False}).json()
            need({x["live"] for x in st["runs"]} <= LIVE, "v", {x["live"] for x in st["runs"]})
            if r.round in only:
                continue
            back = {str(p.run_index if hasattr(p, "run_index") else S.run_index(p)) for p in r.proposals if p.state == "done"}
            disk = {k.split("/")[1] for k, v in want.items() if v and k.startswith(f"{r.round}/")}
            seen = {str(x["run_index"]) for x in st["runs"] if x["state"] == "done"}
            need(back == disk == seen, "v: the study, the disk, the round's list", r.round, sorted(back), sorted(disk), sorted(seen))
            if per:
                need(per[r.round]["back"] == len(disk) and per[r.round]["sent"] == len(r.proposals), "v: the count of the answer", per[r.round], len(disk))

        self.counts(judged["counts"], need)

    def counts(self, want, need):
        """vi: every count a screen shows - Run, Columns, Results, the page for the boss, the command line - is the journal's."""
        from svcore import counted, run_pool
        s = self.study()
        if want["sent"]:
            got = self.computed()
            on, warn = got["computed_on"], {w["code"]: w for w in got["warnings"]}
            if on:
                lost = on["failed"] + on["not_run"] + on["unmatched"] + on["waiting"]
                need((on["sent"], on["back"], on["have"], lost) == (want["sent"], want["back"], want["back"], want["missing"]), "vi: the counts of the answer", on, want)
                miss = warn.get("runs_missing")
                need((miss["sent"] - miss["back"] if miss else 0) + on["waiting"] == want["missing"], "vi: did not come back", miss, want)
            p = web.get("/api/sweeps/loop/progress", params={"study_path": self.path}).json()
            if p["computed_on"]:
                need((p["computed_on"]["sent"], p["computed_on"]["back"]) == (want["sent"], want["back"]), "vi: Run's counts", p["computed_on"], want)
            pool = run_pool.summary(s)
            self.unseen = self.not_seen(want.pop("no_result"))
            need(want["not_run"] <= pool["not_run_runs"] <= want["not_run"] + self.unseen, "vi: Columns: not run yet", pool["not_run_runs"], self.unseen, want)
            # (the pages are made at every few steps only: they take most of the time)
            for where, text in self.sentences(counted.said(got), self.rnd.random() < .35 or not self.shown).items():
                self.read_counts(where, text, want, need)

    def not_seen(self, runs):
        """How many of these the app did not see end: no exit code, or that of a stop."""
        s, n = self.study(), 0
        for k, number in runs:
            r = next(x for x in s.history if x.round == int(k))
            run = next(p.run_id for p in r.proposals if str(S.run_index(p)) == number)
            rdir = L.round_dir(s, r)
            code = {**{i: x["code"] for i, x in night.read(rdir)["runs"].items()}, **(L._read_record(rdir).get("exit_codes") or {})}.get(run)
            n += code in (None, L.STOPPED)
        return n

    def sentences(self, cli, pages):
        out = {"the command line": " ".join(cli)}
        f = L.whole_path(self.study(), "T1")
        if not pages or not os.path.isfile(f):
            return out
        t = web.post("/api/sweep/open", json={"path": f}).json()
        q = {"roles": {x["name"]: x["role"] for x in t["columns"]}, "study": {"path": self.path, "table": "T1"}, "goal": {"column": "miss", "direction": "min"},
             "conditions": [{"column": "miss", "op": "<=", "value": 90}]}
        for c in (x.name for x in self.study().shared):
            own = {v: k for k, v in self.study().tables[0].rename.items()}.get(c, c)
            if own in q["roles"]:
                q["roles"][own] = "param"
        q["roles"].update({"wind": "hold", "miss": "output", "flow": "output", "stamp": "ignore"})
        for url, where in (("conclusion", "Results"), ("boss", "the page for the boss")):
            r = web.post(f"/api/sweep/{url}", json={"id": t["id"], "question": q, "how": True} if url == "boss" else {"id": t["id"], "question": q})
            if r.status_code == 200:
                out[where] = " ".join(_texts(r.json())) if url == "conclusion" else re.sub(r"<[^>]+>", " ", re.sub(r"<style.*?</style>", " ", r.json()["html"], flags=re.S))
                self.shown += 1
        web.post("/api/sweep/drop", json={"path": t["id"]})
        return out

    def read_counts(self, where, text, want, need):
        for n, of, what in re.findall(r"(\d+) of (?:the )?(\d+) runs?(?: of [^.]*?)? (came back|did not come back|have)", text):
            if what == "did not come back":
                need(int(n) <= want["missing"] and int(of) == want["sent"], f"vi: {where} says {n} of {of} did not come back", want)
            else:
                need((int(n), int(of)) == (want["back"], want["sent"]), f"vi: {where} says {n} of {of} came back", want)
        for n in re.findall(r"[Aa]ll (\d+) runs came back", text):
            need(int(n) == want["back"] == want["sent"], f"vi: {where} says all {n} came back", want)
        for n in re.findall(r"(\d+) combinations were tried", text) + re.findall(r"(\d+) combinations tried:", text):
            need(want["tried"] - self.unseen <= int(n) <= want["tried"], f"vi: {where} says {n} combinations tried", want)
        for n, of in re.findall(r"(\d+) of (\d+) combinations tried", text):
            need(want["tried"] - self.unseen <= int(n) <= want["tried"] or int(of) * 2 != want["typed"], f"vi: {where} says {n} of {of} combinations tried", want)

    def go(self):
        for _ in range(STEPS):
            b = self.buttons()
            what = self.rnd.choices(list(b), list(b.values()))[0]
            self.pressed.append(what)
            was, self.cut, self.emptied = self.starts(), what in ("stop", "kill"), False
            try:
                label = self.press(what)
            except (L.LauncherError, recorded.RecordError, ValueError) as e:        # refused: said, and nothing done
                self.pressed[-1] += f" ({str(e)[:80]})"
                label = None
            self.quiet()
            if self.late:                                                           # (what lands late is read by itself: the page asks again)
                self.orphans()
                for _ in range(3):
                    time.sleep(.35)
                    web.get("/api/sweeps/loop/progress", params={"study_path": self.path})
                self.quiet()
            self.check(what, label, self.starts() - was)


@pytest.mark.parametrize("seed", range(FIRST, FIRST + COUNT))
def test_any_order_of_the_buttons(tmp_path, seed):
    w = Walk(tmp_path, seed)
    w.go()
    assert w.starts() > 3 and w.shown


def test_a_run_sent_again_is_one_run_on_every_screen(tmp_path, monkeypatch):
    """The fifth signer's steps, by the same oracle: 8 runs, some fail and one writes nothing; the failed sent again, one comes back; a value added (Columns)."""
    monkeypatch.setattr(L, "ARRIVE_S", .1)
    w = Walk(tmp_path, 1)
    L.ARRIVE_S, L.LOOK_S, w.late, w.clean = .1, 0, 0, "never"
    d = w.raw()
    name = d["shared"][0]["name"]
    d["launcher"]["results"]["clean"] = "never"
    d["search"]["params"][name]["text"] = "8:1:11"
    d["start"]["pick"] = {"how": "first", "n": 4}
    w.put(d)
    (tmp_path / "bin" / "how.json").write_text(json.dumps({**json.loads((tmp_path / "bin" / "how.json").read_text()), "late": 0}))

    def did(what):
        w.pressed.append(what)
        w.emptied, was = False, w.starts()
        try:
            label = w.press(what)
        except L.LauncherError:
            label = None
        w.quiet()
        w.check(what, label, w.starts() - was)
    did("run")
    did("missing")                                                                  # ... and they fail alike again
    w.press("mend")
    did("missing")
    did("run")
    assert w.shown
