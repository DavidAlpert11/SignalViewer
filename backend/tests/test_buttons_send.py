"""A button that says how many runs it sends sends those, each once (a third signer: *Run the 4 again* sent 10; after *Leave feed rate 5 out* the missing
scenarios of feed rate 5 were sent)."""
import json
import sys

import pytest
from study_clock import no_waiting, time  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import loop, study_edit, sweeps_common, whole
from svcore import launcher as L
from svcore import study as S
from whole_line import ADD

web = TestClient(app)
PROGRAM = ADD + '''
import csv, os, sys
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
feed, wind = float(a["feed"]), float(a["wind"])
add("starts.log", "%s %s\\n" % (feed, wind))
if feed >= 5 and not os.path.exists("mended"): sys.exit("over the pump")
os.makedirs(a["-o"], exist_ok=True)
with open(os.path.join(a["-o"], "r_%s.csv" % a["-n"]), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["feed", "wind", "spill"]); w.writerow([feed, wind, 4 + (feed - 3) ** 2 + wind])
'''


def _study(tmp, feeds="1, 3, 5", winds=(2, 6)):
    (tmp / "p.py").write_text(PROGRAM)
    d = {"version": 1, "name": "hop", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"wind": "scenario", "spill": "output"},
                                                 "constraints": ["spill <= 30"], "objective": {"expr": "spill", "sense": "min"}}],
         "shared": [{"name": "feed"}], "search": {"params": {"feed": {"text": feeds}}},
         "start": {"grid": 3, "scenarios": {"T1": {"wind": list(winds)}}, "pick": {"how": "all"}}, "next": {"strategy": "pool", "pick": {"how": "first", "n": 9}},
         "launcher": {"submit": [sys.executable, "p.py", "-o", "{{results_dir}}", "-n", "{{run_index}}", "{{param_pairs}}"], "submit_mode": "run", "local_workers": 2,
                      "workdir": {"folder": "{{study_dir}}"}, "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "never"}}}
    path = tmp / "hop.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def _edit(path, **k):
    d = json.loads(open(path).read())
    for a, v in k.items():
        d[a] = v
    with open(path, "w") as f:
        json.dump(d, f)


def _missing(path):
    return next((w for w in sweeps_common.computed_on(sweeps_common.load_tables(S.load(path)))["warnings"] if w["code"] == "runs_missing"), None)


def test_run_the_n_again_sends_n(tmp_path):
    path = _study(tmp_path)
    loop.run_round(S.load(path))                                                       # 6 runs, the 2 of feed 5 fail
    loop.run_round(S.load(path), manual={"sets": [{"feed": 4}, {"feed": 6}, {"feed": 7}]})          # 6 more: 4 fail, of other combinations
    for want, feeds in ((4, {6, 7}), (0, set())):
        f = whole.failures(S.load(path))
        assert f["offer"] == want, f
        if not want:                                                                   # failed twice for the same reason: not offered again
            break
        with pytest.raises(L.LauncherError):                                           # (none of them came back)
            loop.run_round(S.load(path), manual={"failed": {"rounds": [f["round"]]}})
        last = S.load(path).history[-1]
        assert len(last.proposals) == want and {p.values["feed"] for p in last.proposals} == feeds


def _quiet(path):
    t0 = time.time()
    while time.time() - t0 < 240:
        s = S.load(path)
        over = not L.running(s) and not loop.busy(s)     # (asked before the look: a round that ends between the two is looked at once more - its table is written then)
        for r in s.history:
            L.status(s, r.round)
        if over:
            return
        time.sleep(.1)
    raise AssertionError("still running")


@pytest.mark.parametrize("accepted", [False, True])
def test_run_the_n_that_are_missing_sends_n(tmp_path, accepted):
    """The answer's button: of every round that lacks some, each combination once - and nothing of a round gone on without."""
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    loop.run_round(S.load(path), manual={"sets": [{"feed": 4}, {"feed": 5}]})
    if accepted:
        _edit(path, gone_on_without=[1])
    w = _missing(path)
    assert w["rounds"] == [2] and w["again"] == w["sent"] - w["back"] == 2, w                       # the same two runs, failed in both rounds: round 2 says it
    if not accepted:                                                                                # ... and gone on without them, round 1 does not ask again
        _edit(path, gone_on_without=[2])
        assert _missing(path) is None
        _edit(path, gone_on_without=[])
    (tmp_path / "mended").write_text("")
    was = len((tmp_path / "starts.log").read_text().splitlines())
    n = web.post("/api/sweeps/loop/again", json={"study_path": path, "rounds": w["rounds"]}).json()["again"]
    end = time.time() + 60
    while time.time() < end:                                                          # (to its end: both came back)
        _quiet(path)
        s = S.load(path)
        back = [p for r in s.history for p in r.proposals if p.values["feed"] == 5 and p.state == "done"]
        if len(back) == 2:
            break
        time.sleep(.1)
    assert n == 2 and len(back) == 2
    assert len((tmp_path / "starts.log").read_text().splitlines()) - was == 2               # ... and the program was started twice, no more
    assert _missing(path) is None


def test_the_missing_scenarios_are_not_of_a_value_that_was_left_out(tmp_path):
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    f = whole.failures(S.load(path))
    d = study_edit.apply(json.loads(open(path).read()), f["at"]["fix"]["edits"])
    d["gone_on_without"] = [1]
    d["start"]["scenarios"]["T1"]["wind"] = [2, 6, 9]
    with open(path, "w") as h:
        json.dump(d, h)
    from svcore.sweep.evaluate import answer, prepare
    from svcore.sweep.from_study import question_of_table
    table, q = question_of_table(S.load(path))
    assert answer(prepare(table, q), q)["counts"]["missing"] == 2                       # the button is there for these two
    loop.run_round(S.load(path), manual={"missing": True})
    assert sorted((p.values["feed"], p.values["wind"]) for p in S.load(path).history[-1].proposals) == [(1, 9), (3, 9)]


def test_a_text_among_the_results_does_not_stop_the_rounds(tmp_path):
    """The walk: one run said `jam` where the others said a number, and the next round was refused: "Text compares only with == and != "."""
    path = _study(tmp_path)
    p = tmp_path / "p.py"
    p.write_text(p.read_text().replace("w.writerow([feed, wind, 4 + (feed - 3) ** 2 + wind])", "w.writerow([feed, wind, 'jam' if feed == 1 else 4 + (feed - 3) ** 2 + wind])"))
    loop.run_round(S.load(path))
    r = sweeps_common.rank(S.load(path))
    assert r["rows"][0]["values"] == {"feed": 3} and r["rows"][0]["score"] == 10
    assert loop.run_round(S.load(path), manual={"sets": [{"feed": 4}]})["runs"] == 2


def test_values_typed_after_a_round_was_stopped_are_what_is_shown_and_sent(tmp_path):
    """The walk: a round stopped before anything came back, then other values typed: "4 runs" on the button, and 8 were sent."""
    path = _study(tmp_path, "1, 2, 3")
    p = tmp_path / "p.py"
    p.write_text("import time\n" + p.read_text().replace("a = dict(", "time.sleep(0 if os.path.exists('quick') else 3)\na = dict("))
    def typed(text):
        d = json.loads(open(path).read())
        d["search"]["params"]["feed"]["text"] = text
        _edit(path, search=d["search"])
    (tmp_path / "quick").write_text("")
    loop.run_round(S.load(path))
    (tmp_path / "quick").unlink()
    typed("1, 2, 3, 4")
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "next"})
    time.sleep(1)
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "stop_now"})
    _quiet(path)
    (tmp_path / "quick").write_text("")
    typed("1, 2, 3, 2.5, 3.5")
    up = web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "next", "shown": up["proposal"]})
    _quiet(path)
    sent = {(p.values["feed"], p.values["wind"]) for p in S.load(path).history[-1].proposals}
    assert up["counts"]["runs"] == len(sent) == 4 and {f for f, _w in sent} == {2.5, 3.5}, (up["kind"], up["counts"], sent)


def test_the_new_round_shown_is_sent_after_two_that_brought_nothing_back(tmp_path):
    """The walk: "8 runs" of the values typed, and the 2 that had failed twice were sent again."""
    path = _study(tmp_path, "1, 5")
    loop.run_round(S.load(path))
    for _ in range(2):                                                                 # feed 5 again, and again: nothing comes back
        with pytest.raises(L.LauncherError):
            loop.run_round(S.load(path), manual={"failed": True})
    d = json.loads(open(path).read())
    d["search"]["params"]["feed"]["text"] = "1, 2, 3"
    _edit(path, search=d["search"])
    up = web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()
    loop.run_round(S.load(path))
    sent = [p.values["feed"] for p in S.load(path).history[-1].proposals]
    assert up["counts"]["runs"] == len(sent) == 4 and set(sent) == {2, 3}, (up["kind"], up["counts"], sent)


def test_going_on_after_a_stop_sends_what_never_ran(tmp_path):
    """The walk: a round stopped with 2 failed and 2 that did not end: "2 runs" on the button, and 4 were sent."""
    path = _study(tmp_path, "5, 6")
    p = tmp_path / "p.py"                                                              # feed 5 fails at once, feed 6 runs till it is stopped (the second time it ends)
    p.write_text(p.read_text().replace("if feed >= 5", "import time\nif feed == 6 and not os.path.exists('go'): time.sleep(600)\nif feed >= 5"))
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "next"})
    end = time.time() + 240
    while time.time() < end and (not (tmp_path / "starts.log").exists() or len((tmp_path / "starts.log").read_text().splitlines()) < 4):
        time.sleep(.02)
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "stop_now"})
    _quiet(path)
    (tmp_path / "go").write_text("")
    up = web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()
    assert (up["kind"], up["counts"]["runs"]) == ("resend", 2)
    web.post("/api/sweeps/loop", json={"study_path": path, "action": "next"})
    _quiet(path)
    assert [x.split()[0] for x in (tmp_path / "starts.log").read_text().splitlines()[4:]] == ["6.0", "6.0"]


def test_a_combination_unticked_is_not_counted(tmp_path):
    """"8 combinations" with 7 ticked."""
    path = _study(tmp_path, "1, 2, 3")
    up = web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()
    d = json.loads(open(path).read())
    d["next"]["edited_runs"] = {"round": 1, "proposal": up["proposal"], "off": [x["n"] for x in up["rows"] if x["values"]["feed"] == 2]}
    _edit(path, next=d["next"])
    up = web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()
    assert (up["counts"]["runs"], up["counts"]["sets"]) == (4, 2)


# ---- studies with a design choice whose choices have different inputs, and with an input that is a word (option_study.py): the same buttons
@pytest.mark.parametrize("kind, sets", [("branches", [{"controller": "PID", "gain": 3}, {"controller": "LQR", "q": 1}]), ("text", [{"mode": "hard", "gain": 3}, {"mode": "soft", "gain": 4}])])
def test_every_button_of_a_study_with_a_choice_sends_what_it_says(tmp_path, kind, sets):
    from option_study import starts, study
    path = study(tmp_path, kind, n=1)

    def sent(go):
        was = len(starts(tmp_path))
        go()
        _quiet(path)
        return [tuple(x.split()) for x in starts(tmp_path)[was:]]

    ran = sent(lambda: web.post("/api/sweeps/loop", json={"study_path": path, "action": "next", "manual": {"sets": sets}}))
    assert sorted({x[:2] for x in ran}) == sorted((x.get("controller") or x["mode"], str(float(x.get("gain", x.get("q"))))) for x in sets) and len(ran) == 4
    for _ in range(2):
        up = web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()
        ran = sent(lambda: web.post("/api/sweeps/loop", json={"study_path": path, "action": "next"}))
        assert up["counts"]["runs"] == len(ran) == len(set(ran)) > 0, (up["counts"], ran)
    f = whole.failures(S.load(path))
    if f and f["offer"]:
        ran = sent(lambda: web.post("/api/sweeps/loop", json={"study_path": path, "action": "next", "manual": {"failed": {"rounds": [f["round"]]}}}))
        assert len(ran) == f["offer"] and {x[1] for x in ran} == {"5.0"}
    (tmp_path / "mended").write_text("")
    w = _missing(path)
    assert w and w["again"]
    ran = sent(lambda: web.post("/api/sweeps/loop/again", json={"study_path": path, "rounds": w["rounds"]}))
    assert len(ran) == w["again"] == len(set(ran)) and {x[1] for x in ran} == {"5.0"}
    assert _missing(path) is None


def test_the_missing_are_sent_whatever_a_written_round_holds(tmp_path):
    """The walk: *Run the 16 that are missing* sent 14: two of them stood in a round that was only written, which nobody sends."""
    path = _study(tmp_path, "3, 5, 6")
    d = json.loads(open(path).read())
    _edit(path, start={**d["start"], "pick": {"how": "first", "n": 1}}, next={**d["next"], "pick": {"how": "first", "n": 2}})
    loop.run_round(S.load(path))                                                              # 3
    loop.write_next(S.load(path))                                                             # 5, 6: only written
    for feed in (6, 5):
        with pytest.raises(L.LauncherError):
            loop.run_round(S.load(path), manual={"sets": [{"feed": feed}]}, clean=False)
    w = _missing(path)
    assert w["again"] == 4 and len(w["rounds"]) == 2
    (tmp_path / "mended").write_text("")
    was = len((tmp_path / "starts.log").read_text().splitlines())
    assert web.post("/api/sweeps/loop/again", json={"study_path": path, "rounds": w["rounds"]}).status_code == 200
    _quiet(path)
    assert len((tmp_path / "starts.log").read_text().splitlines()) - was == 4 and _missing(path) is None
