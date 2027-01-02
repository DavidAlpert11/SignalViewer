"""Why did this signal jump here (svcore/jumps.py, svcore/jump_here.py): every case of docs/dev/reviews/2_0/why_here_adi.md part 2 with the answer
written there, each shown to go wrong without its rule; the statistic with its repairs; what a made signal is made of; the route and the command.
The worlds are those of ACCURACY.md row 16 (tools/accuracy_why.py), a few of each."""
import json
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import accuracy_why as W  # noqa: E402

from svcore import jump_begins  # noqa: E402
from svcore import jump_here as H  # noqa: E402
from svcore import jumps as J  # noqa: E402
from svcore.investigate import Source  # noqa: E402

SEEDS = range(6)


def ask(w, **over):
    files = {n: w.files.get(n, "A") for n in w.sig}
    src = Source(signal=lambda i: w.sig[i.split("/", 1)[1]], signals=lambda r: {n: None for n in w.sig if files[n] == r}, discrete=lambda i: i.split("/", 1)[1] in w.states, **over)
    return H.why_here(src, H.Asked("A/S", w.a, w.b, runs=sorted(set(files.values())))), "A/S"


def judged(name, seeds=SEEDS, **over):
    """(what is false, how many of the answers are the senior's) of a case"""
    false, right = [], 0
    for i in seeds:
        w = W.cases()[name](np.random.default_rng([sum(map(ord, name)), i]))
        bad, _got, want, _how = W.judge(w, *ask(w, **over))
        false += bad
        right += want is not False
    return false, right


@pytest.mark.parametrize("name", list(W.PART2))
def test_each_case_of_the_senior_has_its_answer(name):
    false, right = judged(name)
    assert not false and right == len(SEEDS)


def _by_the_best_guess(p, s, dt_p, dt_s, slow=None):
    return ("before" if p.t < s.t else "after" if p.t > s.t else "with"), ""


# the rule of each case, taken away: the case goes wrong (else it would prove nothing)
WITHOUT = {
    "P at 5 Hz, 0.05 s before": (H, "order", _by_the_best_guess), "S at 5 Hz, P 0.05 s after it": (H, "order", _by_the_best_guess),
    "a gap in all": (H, "order", _by_the_best_guess),
    "a drift of 10 s that ends in the jump": (J, "drift_before", lambda *_a: None), "a drift 1.1 s before the jump": (J, "drift_before", lambda *_a: None),
    "it came back": (H, "came_back", lambda *_a: None), "up and back in 2 samples": (J, "_back_at_once", lambda y, peak, win, rough: np.zeros(len(peak), int)),
    "P on and off all the time": (H, "BUSY", 2.0), "over north": (J, "turn_of", lambda *_a: None), "P over north": (J, "turn_of", lambda *_a: None),
    "P is S smoothed": (H, "made_from", lambda *_a: ""), "no jump": (J, "K", 3.0),
}


@pytest.mark.parametrize("name", list(WITHOUT))
def test_without_its_rule_the_case_goes_wrong(name, monkeypatch):
    monkeypatch.setattr(*WITHOUT[name])
    false, right = judged(name, range(20))
    assert false or right < 20


def test_a_noisy_slow_rise_is_never_placed_by_the_best_guess(monkeypatch):
    """Rises of 1 s, the noisy one truly 0.03 s after: told by the likeliest start it is before in every few."""
    def told():
        out = []
        for k in range(30):
            sig = {"S": (T, 10 * np.clip(T - 30, 0, 1) + noise(k, .05)), "P": (T, 10 * np.clip(T - 30.03, 0, 1) + noise(100 + k, 1.5))}
            out += list(W.groups(H.why_here(src_of(sig), H.Asked("r/S", 29.8, 31.5, runs=["r"]))).values())
        return out
    assert "before" not in told()
    monkeypatch.setattr(H, "order", _by_the_best_guess)
    assert told().count("before") >= 3


def test_two_files_have_two_clocks():
    false, right = judged("two files, clocks 0.5 s apart", clock_of=lambda _sid: "one")
    assert false or not right


T = np.arange(0, 60, 0.01)


def noise(k, sd=0.1):
    return np.random.default_rng(k).normal(0, sd, len(T))


def src_of(sig, **over):
    return Source(signal=lambda i: sig[i.split("/", 1)[1]], signals=lambda r: {n: None for n in sig}, **over)


def test_it_is_about_the_signal_asked_whatever_is_louder_beside_it():
    sig = {"small": (T, 1.0 * (T >= 30) + noise(1, .05)), "P": (T, 1.0 * (T >= 29.7) + noise(2, .05)), "loud": (T, 1000.0 * (T >= 29.9) + noise(3))}
    r = H.why_here(src_of(sig), H.Asked("r/small", 29.8, 30.8, runs=["r"]))
    assert r["about"]["name"] == "small" and r["jump"]["t"] == pytest.approx(30, abs=0.011) and [x["name"] for x in r["before"]] == ["P", "loud"]
    # one jump: no word of strength, and how often some one of them would do so by chance is said
    assert all(x["count"]["said"] == "one" for x in r["before"]) and 0 < r["others"]["byChance"] < .1


def test_a_state_needs_one_sample():
    mode = 1.0 * (np.arange(len(T)) == 2970)
    sig = {"S": (T, 5.0 * (T >= 30) + noise(7)), "mode": (T, mode)}
    r = H.why_here(src_of(sig, discrete=lambda i: i.endswith("mode")), H.Asked("r/S", 29.8, 30.8, runs=["r"]))
    assert [x["name"] for x in r["before"]] == ["mode"] and r["before"][0]["change"]["samples"] == 1
    # written only when it changes: its time is the moment written, not anywhere since the last one
    f = J.find([0., 10., 29.7, 45.], [0., 1., 2., 3.], state=True)
    assert f.on_change and (f.fit(1).lo, f.fit(1).hi) == (29.7, 29.7)


# ------------------------------------------------------------------ against chance
def moved_at(times, up=None):
    times = np.sort(np.asarray(times, float))
    f = J.Jumps(np.array([0.0, 600.0]), np.zeros(2), .01)
    n = len(times)
    f.at, f.up, f.first, f.last, f.win, f.up_for, f.rough = times, np.ones(n, int) if up is None else up, np.zeros(n, int), np.zeros(n, int), np.ones(n, int), np.zeros(n, int), np.ones(n)
    f.noise = 1.0                       # (sampled, with a noise: the made-up insides are enough for counting)
    return f


def at(t):
    return J.Jump(t, t, t, "step", 1, 0, 1, 0, "sample")


def counted(cand, s, candidates=30, found=None):
    f, ss = moved_at(cand), [at(x) for x in np.sort(s)]
    busy = H.busier(found, ss, 1.0, (0, 600)) if found else {}
    return H.count(f, 0, ss, 1.0, (0, 600), candidates, H.steady(np.array([x.t for x in ss])), False, next(iter(busy.values()), 1.0))


def test_the_chance_of_k_or_more_of_n():
    from math import comb
    for k, n, p in ((3, 3, .05), (6, 7, .3), (1, 2, .5), (0, 4, .1)):
        assert H.tail(k, n, p) == pytest.approx(sum(comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(k, n + 1)), rel=1e-12)
    assert H.tail(3, 3, 0) == 0 and H.tail(3, 3, 1) == 1 and H.tail(1600, 3000, .5) == pytest.approx(1.4e-4, rel=.1)      # (more ways than a float holds)


def test_the_table_of_what_may_be_said():
    s = [100.0, 210.0, 350.0, 400.0, 480.0, 530.0, 590.0]
    one, two, three = (counted([x - .3 for x in s[:n]], s[:n]) for n in (1, 2, 3))
    assert one["said"] == "one" and not one["more"]
    assert two["said"] == "both" and not two["more"] and not two["every"]            # two can hardly ever be told from chance
    assert three["said"] == "every" and three["more"] and three["without"] == 0
    six = counted([x - .3 for x in s[:6]] + [20.0], s)
    assert (six["k"], six["n"], six["said"], six["every"], six["without"]) == (6, 7, "more", False, 1)
    # a busy one before all three says nothing
    busy = counted([x - .3 for x in s[:3]] + list(np.random.default_rng(0).uniform(0, 600, 150)), s[:3])
    assert busy["k"] == 3 and not busy["more"] and busy["said"] == "count"


def test_steady_cycles_are_not_counted(monkeypatch):
    p = np.arange(5, 600, 12.0)
    r = counted(p - .4, p)
    assert r["k"] == r["n"] and r["steady"] and r["said"] == "steady" and not r["more"]
    monkeypatch.setattr(H, "steady", lambda _t: False)
    assert counted(p - .4, p)["more"]


def test_what_only_moves_in_the_same_manoeuvres_is_not_more_than_chance(monkeypatch):
    def false_ones():
        out = 0
        for k in range(150):
            rng = np.random.default_rng(k)
            m = np.sort(rng.uniform(20, 580, rng.integers(4, 9)))
            s = m + rng.uniform(0, 10, len(m))
            c = {i: moved_at((m[:, None] + rng.uniform(0, 10, (len(m), 8))).ravel()) for i in range(10)}
            ss = [at(x) for x in np.sort(s)]
            busy = H.busier(c, ss, 1.0, (0, 600))
            out += any(H.count(f, 0, ss, 1.0, (0, 600), 10, False, False, busy[i])["more"] for i, f in c.items())
        return out
    assert false_ones() <= 1
    monkeypatch.setattr(H, "busier", lambda c, *_a: {i: 1.0 for i in c})
    monkeypatch.setattr(H, "cover_near", lambda *_a: 0.0)
    assert false_ones() > 60


# ------------------------------------------------------------------ through the app: what it is made of, the route, the command
@pytest.fixture
def app():
    from fastapi.testclient import TestClient

    from app.main import app as a
    from app.store import store
    yield TestClient(a), store
    for n in list(store.derived):
        store.remove_derived(n)
    for r in list(store.order):
        store.remove(r)


def push(store, name, sig):
    from svcore.models import Run, Signal
    run = Run(file_path=name, csv_display_name=name, time=T)
    for n, y in sig.items():
        run.signals[n] = Signal(name=n, data=y, time=T)
    run.compute_metadata()
    return store.add_pushed(name, run)[0].id


def test_a_made_signal_says_how_much_of_the_jump_each_input_makes(app):
    client, store = app
    rid = push(store, "made", {"A": 3.0 * (T >= 30) + noise(11, .02), "B": 1.0 * (T >= 30) + noise(12, .02), "C": 50.0 * (T >= 29.9) + noise(13, .02), "Q": 2.0 * (T >= 29.6) + noise(14, .02)})
    d = store.add_derived("expr", [f"{rid}/A", f"{rid}/B", f"{rid}/C"], {"text": "{A} * 2 - {B} + {C} * 0", "expr": "v0*2 - v1 + v2*0"}, name="mix")
    r = client.post("/api/jumphere", json={"signal": f"derived/{d.name}", "a": 29.8, "b": 30.8, "sigs": [], "runs": [rid]}).json()
    assert r["jump"]["size"] == pytest.approx(5, abs=.05)
    share = {x["name"]: x["share"] for x in r["made"]["inputs"]}
    # C jumped first and by the most, and adds nothing: it is what is worked out that says it
    assert share["A"] == pytest.approx(1.2, abs=.02) and share["B"] == pytest.approx(-.2, abs=.02) and share["C"] == pytest.approx(0, abs=1e-6)
    assert r["made"]["rest"] == pytest.approx(0, abs=.02) and "Q" in [x["name"] for x in r["before"]]


def test_two_multiplied_leave_a_rest_and_what_is_made_of_it_is_no_candidate(app):
    client, store = app
    rid = push(store, "made", {"A": 1.0 + (T >= 30), "B": 1.0 + (T >= 30), "S": 4.0 * (T >= 30) + noise(15)})
    d = store.add_derived("expr", [f"{rid}/A", f"{rid}/B"], {"text": "{A} * {B}", "expr": "v0*v1"}, name="product")
    r = client.post("/api/jumphere", json={"signal": f"derived/{d.name}", "a": 29.8, "b": 30.8, "runs": [rid]}).json()
    assert [x["share"] for x in r["made"]["inputs"]] == pytest.approx([2 / 3, 2 / 3], abs=1e-6) and r["made"]["rest"] == pytest.approx(-1 / 3, abs=1e-6)
    m = store.add_derived("expr", [f"{rid}/S"], {"text": "{S} * 2", "expr": "v0*2"}, name="twice")
    r = client.post("/api/jumphere", json={"signal": f"{rid}/S", "a": 29.8, "b": 30.8, "sigs": [f"derived/{m.name}"], "runs": [rid]}).json()
    assert [(x["name"], x["how"]) for x in r["madeFrom"]] == [("twice", "recipe")] and "twice" not in W.groups(r)


def test_the_route_refuses_in_words(app):
    client, store = app
    rid = push(store, "made", {"A": noise(1)})
    assert client.post("/api/jumphere", json={"signal": f"{rid}/A", "a": 3, "b": 2, "runs": [rid]}).status_code == 400
    assert client.post("/api/jumphere", json={"signal": f"{rid}/gone", "a": 1, "b": 2, "runs": [rid]}).status_code == 404
    r = client.post("/api/jumphere", json={"signal": f"{rid}/A", "a": 1, "b": 2, "runs": [rid]}).json()
    assert r["jump"] is None and r["none"] == "none" and not W.groups(r)


HEAVY = os.path.join(ROOT, "examples", "investigate", "heavy_payload.csv")


def test_the_command_tells_the_story_of_the_example(capsys):
    from signalviewer.cli import main
    assert main(["changed", HEAVY, "--from", "38", "--to", "39.3", "--about", "roll", "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    inv = doc["investigation"]
    assert inv["kind"] == "jumped" and [x["name"] for x in inv["before"]][:3] == ["Wind", "Vibe_Z", "Motor3"]
    assert all(x["count"]["said"] == "every" for x in inv["before"]) and inv["others"]["n"] == 3
    import jsonschema
    with open(os.path.join(ROOT, "docs", "results.schema.json"), encoding="utf-8") as fh:
        jsonschema.validate(doc, json.load(fh))
    assert main(["changed", HEAVY, "--from", "38", "--to", "39.3", "--about", "Roll"]) == 0
    said = capsys.readouterr().out
    assert "3 of 3, more often than chance; never without one" in said and "Before is not because" in said
    assert not any(w in said.lower() for w in (" led ", "caused", "leads"))
    # no jump of it: exit 3, and nothing under it
    assert main(["changed", HEAVY, "--from", "20", "--to", "21", "--about", "Roll"]) == 3
    assert "There is no jump in Roll here." in capsys.readouterr().out
    assert main(["changed", HEAVY, "--from", "38", "--to", "39", "--about", "Roll", "--compare", HEAVY]) == 1


def test_a_signal_that_jumps_thousands_of_times_is_not_said_to_jump_once():
    t = np.arange(0, 3000, 0.01)
    y = 10.0 * ((t // 1.0) % 2) + np.random.default_rng(2).normal(0, .1, len(t))
    r = H.why_here(Source(signal=lambda _i: (t, y), signals=lambda _r: {"S": None}), H.Asked("r/S", 100.5, 101.5, runs=["r"]))
    assert r["others"]["n"] == 1500 and r["others"]["steady"]


# ------------------------------------------------------------------ the kinds the rules were not built on (tools/accuracy_why_more.py)
def unseen(name, seeds):
    false = []
    for i in seeds:
        w = W.more.WORLDS[name](np.random.default_rng([sum(map(ord, name)), i]))
        false += W.more.judge(w, ask(w)[0])
    return false


@pytest.mark.parametrize("name", list(W.more.WORLDS))
def test_each_kind_of_the_second_reading(name):
    assert unseen(name, range(3)) == []


def test_a_rise_is_placed_by_its_beginning_and_not_by_the_line_through_all_of_it(monkeypatch):
    """A command and its answer that leave an exact 0 in the same sample stand together; by the line through the whole rise that cannot be told of most."""
    name = "exactly still, then a lag, its command in the same sample"

    def together():
        ws = [W.more.WORLDS[name](np.random.default_rng([sum(map(ord, name)), i])) for i in range(20)]
        return sum(W.groups(ask(w)[0]).get("Cmd") == "with" for w in ws)
    assert together() == 20
    for rule in ("_still", "_begins"):
        monkeypatch.setattr(J, rule, lambda *_a: None)
    assert together() < 15


@pytest.mark.parametrize("name,rule", [
    ("a smoothed copy, rounded to one decimal", (H, "made_from", lambda *_a: "")),
    ("rounded to whole numbers", (J, "digit_of", lambda _y: 0.0))])
def test_without_its_rule_that_kind_goes_wrong(name, rule, monkeypatch):
    monkeypatch.setattr(*rule)
    if rule[0] is J:                                                       # (the last digit is asked for in the beginnings too)
        monkeypatch.setattr(jump_begins, *rule[1:])
    assert unseen(name, range(12))


def test_the_way_back_is_told_beside_the_rise():
    gust = (T >= 29.7) & (T < 30.2)
    sig = {"S": (T, 5.0 * (T >= 30) + noise(1)), "gust": (T, 9.0 * gust + noise(2))}
    x = H.why_here(src_of(sig), H.Asked("r/S", 29.8, 30.8, runs=["r"]))["before"][0]
    assert x["name"] == "gust" and [round(a["rel"], 1) for a in x["also"]] == [.2]


def test_a_gap_over_the_end_of_the_stretch_says_gap():
    keep = (T < 30.4) | (T > 31.5)
    sig = {"S": (T[keep], (5.0 * (T >= 31) + noise(3))[keep])}
    r = H.why_here(src_of(sig), H.Asked("r/S", 29.8, 30.8, runs=["r"]))
    assert r["jump"]["why"] == "gap" and r["jump"]["lo"] == pytest.approx(30.4, abs=.02) and r["jump"]["hi"] == pytest.approx(31.5, abs=.02)


def test_a_slow_climb_that_begins_is_said_and_is_no_jump():
    sig = {"S": (T, np.clip(T - 30, 0, 99) * .8 + noise(4, .3)), "P": (T, 5.0 * (T >= 29.9) + noise(5))}
    r = H.why_here(src_of(sig), H.Asked("r/S", 29.5, 31, runs=["r"]))
    assert r["jump"] is None and r["none"] in ("slow", "none") and not W.groups(r)


# ------------------------------------------------------------------ event logs: one entry for each change (a mode, an error code), and nothing between
def asked_of(sig, name, a, b, states):
    return H.why_here(src_of(sig, discrete=lambda i: i.split("/", 1)[1] in states), H.Asked(f"r/{name}", a, b, runs=["r"]))


def test_an_entry_in_the_very_sample_of_the_jump_is_with_it_whichever_is_asked_about():
    t = np.arange(0, 60, .04)
    k = 750
    for late in (0, 1e-4):                                                # (or written a little after the sample it belongs to)
        sig = {"S": (t, 10.0 * (np.arange(len(t)) >= k) + np.random.default_rng(1).normal(0, .1, len(t))),
               "Mode": (np.array([1.0, t[200], t[k] + late]), np.array([0.0, 1.0, 2.0])), "Why": (np.array([1.0, t[k] + late]), np.array([0.0, 4.0]))}
        for name, others in (("S", ("Mode", "Why")), ("Mode", ("S", "Why")), ("Why", ("S", "Mode"))):
            stands = W.groups(asked_of(sig, name, t[k] - 1, t[k] + 1, ("Mode", "Why")))
            assert stands == {n: "with" for n in others}, (late, name)


def test_an_entry_one_sample_from_a_step_is_with_it_and_from_two_on_it_has_its_order():
    """(the step is seen at sample 750, and may have been any time since 749: one whole sample lies between that and an entry at 748)"""
    t = np.arange(0, 60, .04)
    sig = {"S": (t, 10.0 * (np.arange(len(t)) >= 750)), "E": (np.array([1.0, 9.0, t[749]]), np.arange(3.0)), "L": (np.array([1.0, 9.0, t[751]]), np.arange(3.0)),
           "E2": (np.array([1.0, 9.0, t[748]]), np.arange(3.0))}
    stands = W.groups(asked_of(sig, "S", 29, 31, ("E", "L", "E2")))
    assert stands == {"E": "with", "L": "after", "E2": "before"}


def test_an_event_log_is_asked_about_from_its_second_entry_by_the_time_it_stood_and_not_by_its_samples():
    def first_change(stood):
        sig = {"S": (T, 5.0 * (T >= 29.8) + noise(1)), "Mode": (np.array([30 - stood, 30.0]), np.array([0.0, 3.0]))}
        return asked_of(sig, "Mode", 29.5, 31, ("Mode",))
    r = first_change(20)
    assert r["jump"]["kind"] == "state" and W.groups(r) == {"S": "before"} and r["looked"]["seconds"] == pytest.approx(1.5) and not r["looked"]["cut"]
    # eight samples of what was recorded beside it: 0.08 s
    assert first_change(.07)["none"] == "few" and first_change(.09)["jump"]
    # a sampled one is measured by its samples, as it was
    assert asked_of({"S": (T, 5.0 * (T >= T[5]))}, "S", 0, 1, ())["none"] == "few"


def test_an_entry_with_no_jump_near_is_counted_as_one():
    """(the time between two entries is no sample time: with it, every entry of the next half minute counted as beside the jump)"""
    jumps = np.array([100.0, 200.0, 300.0])
    sig = {"S": (np.arange(0, 400, .05),) * 2, "Mode": (np.r_[0, np.sort(np.r_[jumps - .3, 120, 230])], np.arange(6.0))}
    sig["S"] = (sig["S"][0], 10.0 * np.searchsorted(jumps, sig["S"][0], "right"))
    c = asked_of(sig, "S", 99.5, 101, ("Mode",))["before"][0]["count"]
    assert (c["k"], c["n"], c["without"]) == (3, 3, 2)


def test_what_else_it_did_says_how_much_and_where_it_stands():
    gust = (T >= 29.5) & (T < 30)
    also = asked_of({"S": (T, 5.0 * (T >= 30) + noise(1)), "gust": (T, 9.0 * gust + noise(2))}, "S", 29.8, 30.8, ())
    x = next(x for g in H.GROUPS for x in also[g] if x["name"] == "gust")
    assert x["group"] == "with" and [(a["group"], round(a["size"])) for a in x["also"]] == [("before", 9)]


def test_in_a_busy_stretch_nothing_is_more_than_chance_but_where_the_jump_is_the_last_of_all_it_may_be(monkeypatch):
    def more(after):
        s = np.array([100.0, 210.0, 350.0, 480.0])
        c = {i: moved_at(s + (.3 if i == after else -.05 * (i + 1)) * np.ones(4)) for i in range(6)}
        ss = [at(x) for x in s]
        return [H.count(f, 0, ss, 1.0, (0, 600), 6, False, False, 1.0, H.most_before(c, ss, 1.0)[i])["more"] for i, f in c.items()]
    assert all(more(after=None)) and not any(more(after=5))
    monkeypatch.setattr(H, "most_before", lambda c, *_a: {i: 0.0 for i in c})
    assert any(more(after=5))


def test_without_its_rule_a_burst_is_taken_for_a_sign(monkeypatch):
    monkeypatch.setattr(H, "most_before", lambda c, *_a: {i: 0.0 for i in c})
    assert any("a word of strength" in x for x in unseen("bursts of on and off: manoeuvres of 1 s, to 5 changes, 10 others", range(60)))
    # what follows a jump tells a manoeuvre too, beside that rule
    name = "shared manoeuvres of 2 s, to 2 changes, 10 others"
    assert not unseen(name, range(12))
    monkeypatch.setattr(H, "_within", lambda t, lo, _hi: np.zeros(len(lo), bool))
    assert unseen(name, range(12))


def test_with_few_beside_it_most_of_them_is_soon_reached_and_the_jump_has_to_be_the_last_often_enough():
    s = np.array([60.0, 130.0, 210.0, 350.0, 480.0])

    def more(n, *others):
        c = {i: moved_at(x) for i, x in enumerate([s[:n] - .3, *others])}
        ss = [at(x) for x in s[:n]]
        return H.count(c[0], 0, ss, 1.0, (0, 600), len(c), False, False, 1.0, H.most_before(c, ss, 1.0)[0])["more"]
    assert more(3) and more(3, [5.0, 300.0])                              # nothing else moves, or not there
    assert not more(3, s[:3] - .2) and more(5, s - .2)                    # another that leads to it too: last of three, three times, is chance enough
    assert not more(5, s + .2, s - .2)


def test_a_dip_of_a_filter_before_its_rise_is_no_change_before_the_jump():
    """(a zero-phase filter: it dips, rises evenly about the jump and overshoots; the dip alone is no copy of anything)"""
    from scipy.signal import savgol_filter
    y = 10.0 * (T >= 30)
    r = H.why_here(src_of({"S": (T, y), "M": (T, np.round(savgol_filter(y, 41, 2), 1))}), H.Asked("r/S", 29.8, 30.8, runs=["r"]))
    assert not r["before"] and not r["with"] and not r["after"]


def test_the_command_says_first_what_the_app_says_first(capsys):
    """One sentence, the app's own words (i18n/investigate.ts), and the full list under it all the same."""
    from signalviewer.cli import main
    from signalviewer.investigation import FIRST
    with open(os.path.join(ROOT, "frontend", "src", "i18n", "investigate.ts"), encoding="utf-8") as fh:
        app = fh.read()
    for said, words in FIRST.items():
        key = "whNothing" if said == "nothing" else f"whFirst_{said}"
        assert f'{key}: "{words}"' in app, key
    assert main(["changed", HEAVY, "--from", "38.8", "--to", "40", "--about", "Roll"]) == 0
    said = capsys.readouterr().out
    assert said.splitlines()[2] == "Most likely worth a look: Wind moved before it, more often than chance."
    assert all(n in said for n in ("Wind", "Vibe_Z", "Motor3", "Battery_V", "Motor1"))


def _moved(group="before", k=1, n=1, every=False, close=0, said="one", **o):
    return {"name": "P", "group": group, "why": "", "change": H.as_change(J.Jump(29.7, 29.69, 29.7, "step", 5.0, 0.0, 5.0, 0.0, "sample")), "rel": -.3, "relLo": -.31, "relHi": -.29, "itself": False, "earlier": False,
            "together": ["Z"], "also": [{"t": 29.0, "rel": -1.0, "size": 2.0, "group": "before"}], "scatter": 10.0, "written": False, "line": 1, "lead": True, "tier": 3,
            "count": {"k": k, "n": n, "without": 0, "close": close, "every": every, "more": every, "steady": False, "said": said}, **o}


def _said(said, *xs, n=1):
    from signalviewer.investigation import about_lines
    return about_lines({"name": "r", "from": 29, "to": 31, "about": {"name": "S"}, "jump": {**H.as_change(J.Jump(30.0, 29.99, 30.0, "step", 5.0, 0.0, 5.0, 0.0, "sample")), "drift": None, "cameBack": None}, "none": None,
                        "looked": {"from": 29, "to": 31, "seconds": 1, "begins": 0, "cut": False}, **{g: [x for x in xs if x["group"] == g] for g in H.GROUPS}, "busy": [], "madeFrom": [], "moving": [], "still": 0, "noData": [], "made": None,
                        "others": {"n": n, "against": 0, "byChance": .2, "jumps": []}, "short": {"said": said, "name": "P", "s": .3, "k": xs[0]["count"]["k"] if xs else 1, "n": n, "same": 0, "extra": 1, "none": 0}})


def test_one_jump_is_never_said_to_come_after_something_moved():
    """(docs/dev/reviews/2_0/spread_trial3.md: one jump tells no order; what the recording shows is where a signal was first seen)"""
    import re

    from signalviewer.investigation import FIRST
    order = re.compile(r"moved (\S+ s )?before", re.I)
    for said in FIRST:
        if not re.search("^more|Few|Many|Same|Steady", said):
            for g in H.GROUPS:
                lines = _said(said, _moved(g, why="near" if g == "cannotTell" else ""))
                assert not order.search("\n".join(lines)), lines
    assert "First seen before it (1):" in _said("before", _moved()) and "First seen after it (1):" in _said("chance", _moved("after"))
    # every one of three, by more than chance: that is said; not when one of them was only seen first, nor of a group in which one is not such
    often = _moved(k=3, n=3, every=True, said="every")
    assert "Moved before it (1):" in _said("more", often, n=3)
    assert "First seen before it (1):" in _said("moreSeen", _moved(k=3, n=3, every=True, close=1, said="every"), n=3)
    assert "First seen before it (2):" in _said("more", often, _moved(k=2, n=3, said="count"), n=3)
    # before this one, and before four of five: more often than chance, and yet not before each
    assert "Most likely worth a look: P was first seen before it, here and at 4 of 5 jumps like this in all, more often than chance." in _said("more", _moved(k=4, n=5, said="more"), n=5)
