"""W9: the head of a conclusion (svcore/sweep/headline.py) - one headline for every screen. Each state from a small study or table,
with its words; then many small random ones (runs missing, a scenario that failed everywhere, one scenario each, ties, no limit),
where every sentence of the head is held against the rows themselves, counted here the plain way."""
import json
import os
import random
import re

import numpy as np
import pandas as pd
import pytest
from test_counted import study as az_study

from app.report_words import WORDS
from svcore import study as S
from svcore import sweep
from svcore.sweep import headline as heads
from svcore.sweep.conclude import worded
from svcore.sweep.evaluate import answer, prepare
from svcore.sweep.conclusion import conclusion, decide, lines_of, what_if
from svcore.sweep.from_study import conclusion_of_study

LIMIT = [{"column": "miss", "op": "<=", "value": 30}]


def table(rows, cols=("a", "b", "wind", "miss"), limits=LIMIT, goal=True, direction="min", **more):
    df = pd.DataFrame(rows, columns=list(cols))
    q = {"roles": {c: "output" if c in ("miss", "other") else "hold" if c == "wind" else "param" for c in df.columns if c not in ("round", "run_id")},
         "conditions": limits, **({"goal": {"column": "miss", "direction": direction}} if goal else {}), **more}
    p = sweep.prepare(df, q)
    return conclusion(p, sweep.answer(p, q), q)


def shown(c):
    h = c["head"]
    return h["state"], h["mark"], h["title"]["text"], [x["text"] for x in h["lines"]]


def rows(*r):
    """(round, az, wind, miss; None: failed)"""
    return [(k, az, w, m, "done" if m is not None else "failed") for k, az, w, m in r]


# ------------------------------------------------------------------ each state, by hand

def test_the_states_of_a_study(tmp_path):
    def of(name, r, winds=True, **top):
        d = tmp_path / name
        d.mkdir()
        return conclusion_of_study(az_study(d, r, winds=winds, limits=("miss <= 30",), **top))
    c = of("ok", rows((1, 40, 0, 20.), (1, 60, 0, 5.), (1, 80, 0, 12.), (1, 100, 0, 40.)), winds=False)
    assert shown(c) == ("ok", "star", "az 60", ["miss 5", "2 neighbours: all meet the limit, the worst of them gives 20"]) and c["head"]["main"] == "choose"
    assert lines_of(c)[0] == "★ az 60"
    # G1: not known is not "sensitive" - and one beside it that fails is enough, whatever the one that was not run is (a checker, 2026-12-26)
    c = of("lead", rows((1, 0, 0, 25.), (1, 20, 0, 21.), (1, 40, 0, 22.), (1, 80, 0, 5.), (1, 100, 0, 39.)), winds=False)
    assert shown(c)[:3] == ("ok", "star", "Lowest miss: 5, but sensitive. Solid: 21") and [x["mark"] for x in c["head"]["lines"]] == ["star", 2]
    assert shown(c)[3] == ["az 80 · 2 neighbours: 1 ran and breaks the limit, 1 not run yet", "az 20 · 2 neighbours: all meet the limit"]
    # G2: every run of one wind failed; and the same after going on without them
    r = rows((1, 40, 0, 15.), (1, 60, 0, 2.), (1, 80, 0, 31.), (1, 40, 5, None), (1, 60, 5, None), (1, 80, 5, None))
    for more in ({}, {"gone_on_without": [1]}):
        c = of(f"wind{len(more)}", r, **more)
        assert shown(c)[:3] == ("incomplete", None, "No combination has a result at every wind: wind 5 is missing") and c["state"] != "none_holds" and not c["places"]
        assert shown(c)[3][-1] == "Without wind 5, the lowest miss that meets the limit is 2, at az 60"
    # runs missing: the best of the rest is no star, in no sentence
    c = of("missing", rows((1, 40, 0, 15.), (1, 60, 0, 2.), (1, 80, 0, 9.), (1, 100, 0, None)), winds=False)
    assert shown(c)[:3] == ("missing", None, "1 of 4 runs did not come back") and shown(c)[3][-1] == "Best of those that came back: miss 2 at az 60"
    assert c["head"]["lines"][-1]["mark"] == "none" and "★" not in json.dumps(c, ensure_ascii=False, default=str) and c["head"]["picture_title"][0]["text"].startswith(("○", "Nothing is known"))
    # ... counted of the whole study, as "3 of 4 came back" beside it; and each row that lacks a scenario says where it was measured
    c = of("missing2", rows((1, 40, 0, 15.), (1, 60, 0, 2.), (2, 80, 0, 9.), (2, 100, 0, None)), winds=False)
    assert shown(c)[2] == "1 of 4 runs did not come back, of round 2"
    c = of("partly", rows((1, 40, 0, 15.), (1, 40, 5, 16.), (1, 60, 0, 2.), (1, 80, 5, 3.)))
    assert {k: v["text"] for k, v in c["partly"].items()} == {"1": "only wind 0", "2": "only wind 5"}
    # J24: a later round came back whole: still the study's count, whose the lost ones are, why, and no button that fails again
    r = rows((1, 40, 0, 15.), (1, 40, 5, 16.), (1, 100, 0, None), (1, 100, 5, None), (2, 60, 0, 2.), (2, 60, 5, 3.))
    c = of("late", r, launcher={"submit": ["prog", "-az", "{{az}}"], "submit_mode": "run"})
    assert shown(c)[2] == "2 of 6 runs did not come back, all of round 1" and shown(c)[3][0].startswith("Both at az 100: ") and c["head"]["main"] == "go_on"
    assert c["tried"]["said"]["text"].startswith("3 of 6 combinations tried")
    # none meets it; some are not known
    c = of("none", rows((1, 40, 0, 45.), (1, 60, 0, 32.)), winds=False)
    assert shown(c) == ("none_holds", None, "No combination meets the limit", ["The closest is az = 60: it breaks miss <= 30 (32)"]) and c["head"]["picture_title"][0]["text"] == "None gets under the limit"
    c = of("some", rows((1, 40, 0, 45.), (1, 40, 5, 45.), (1, 60, 0, 3.), (1, 60, 5, None)), gone_on_without=[1])
    assert shown(c)[2:] == ("The only combination with every run back does not meet the limit", ["1 more lacks a result, so it is not known whether it meets the limit", "The closest is az = 40: it breaks miss <= 30 (45)"])
    # a scenario value added since
    c = of("never", rows((1, 40, 0, 15.), (1, 60, 0, 2.)), start={"grid": 3, "scenarios": {"T1": {"wind": [0, 5]}}})
    assert shown(c)[:3] == ("incomplete", None, "No combination has a result at every wind: wind 5 is missing") and shown(c)[3][0] == "Nothing was run at wind 5 yet"
    assert c["head"]["main"] == "scenarios"               # (this study has no command to run it)
    # what every run of a scenario value failed by is that value, not "look outside"
    from svcore import whole
    bad = [S.Proposal(table="T1", values={"az": a, "wind": 5}) for a in (40, 60)]
    good = [S.Proposal(table="T1", values={"az": a, "wind": 0}) for a in (40, 60)]
    assert whole._at_values(S.load(str(tmp_path / "never" / "t.svstudy.json")), bad, good) == {"column": "wind", "values": [5], "n": 2}
    # the program changed between two rounds: said whatever the state is
    d = tmp_path / "prog"
    d.mkdir()
    s = az_study(d, rows((1, 40, 0, 15.), (2, 60, 0, 2.)), winds=False, limits=("miss <= 30",))
    j = json.load(open(s.path))
    for r_, sha in zip(j["history"], "ab"):
        r_["program"] = {"sha256": sha * 64}
    json.dump(j, open(s.path, "w"))
    assert [x["text"] for x in conclusion_of_study(S.load(s.path))["head"]["notes"]] == ["The program changed between round 1 and round 2: the results are of two programs"]
    # they came back with other inputs than were sent
    c = of("other", [(1, 40, 0, 15., "done"), (1, 60, 0, 2., "done"), (2, 80, 0, 1., "unmatched"), (2, 100, 0, 1., "unmatched")], winds=False)
    assert shown(c)[:3] == ("unmatched", None, "2 of 2 runs came back and did not match what was sent") and shown(c)[3][-1] == "Best of those that came back: miss 2 at az 60"
    # nothing ran
    assert heads.before(S.load(s.path))["title"]["text"] == "Nothing was run yet"


def test_the_states_of_a_table():
    grid = [(a, b, w, 10. * a + b + w) for a in range(3) for b in range(2) for w in (0, 5)]
    assert shown(table(grid))[:3] == ("ok", "star", "a 0, b 0")
    c = table(grid, limits=[])
    assert shown(c)[3][0] == "miss 5 · no limit is set" and "solid" not in c["head"]["text"].lower() and "meet" not in c["head"]["text"]
    assert shown(table(grid, goal=False))[:3] == ("no_goal", None, "6 of 6 combinations meet the limit")
    assert shown(table(grid, goal=False, limits=[]))[2] == "No goal yet: there is nothing to rank the combinations by"
    assert shown(table([(1, 1, 0, np.nan), (1, 2, 0, np.nan)]))[2] == "No run has a value of miss"
    # each measured at one wind
    one = [(a, b, (0, 5, 10)[(a + b) % 3], 10. * a + b) for a in range(4) for b in range(3)]
    c = table(one)
    assert shown(c) == ("by_scenario", None, "Lowest miss that meets the limit: 0 at wind 0, 1 at 5, 2 at 10",
                        ["Each combination was measured at one wind only: no one best for all", "10 of 12 combinations meet the limit where they were measured"])
    assert shown(table(one, limits=[]))[2] == "Lowest miss: 0 at wind 0, 1 at 5, 2 at 10"
    many = [(a, 0, a % 5, 10. * a) for a in range(8)]
    assert shown(table(many))[2] == "Lowest miss that meets the limit: 0 to 30, by wind" and "at 1 of 5 values of wind none meets the limit" in shown(table(many))[3][0]
    # W10: the app's own columns with no study found change nothing but the ticks
    c2 = table([(*r, 1 + i % 3, f"r{i}") for i, r in enumerate(one)], cols=("a", "b", "wind", "miss", "round", "run_id"))
    assert shown(c2) == shown(c)
    # several goals: the first of a ranking is never "the lowest"
    two = table([(a, b, 0, 10. * a + b, 5. - a) for a in range(3) for b in range(2)], cols=("a", "b", "wind", "miss", "other"),
                objectives=[{"column": "miss", "direction": "min", "weight": 1}, {"column": "other", "direction": "min", "weight": 1}])
    assert "owest" not in two["head"]["text"] and two["lead"] is None and two["head"]["picture_title"][0]["text"] == "miss against other"

    # the whole front asked for: the places (the list, and the numbers on the picture) are its combinations - 2 of the 3 had no number, and one that had was not on it
    front = table([(a, b, 0, 10. * a + b, 5. - a) for a in range(3) for b in range(2)], cols=("a", "b", "wind", "miss", "other"), rankBy="pareto",
                  objectives=[{"column": "miss", "direction": "min", "weight": 1}, {"column": "other", "direction": "min", "weight": 1}])
    assert sorted((x["values"]["a"], x["values"]["b"]) for x in front["places"]) == [(0, 0), (1, 0), (2, 0)] and [x["n"] for x in front["places"]] == [1, 2, 3] and front["places"][0]["star"]

def test_each_limited_output_stands_beside_the_goal(tmp_path):
    """K9: a limit was set on the time too - what it is there is said, not looked for."""
    def of(name, r, limits, outputs=("miss", "time", "load", "gap"), chosen=None):
        df = pd.DataFrame(r, columns=["a", *outputs])
        path = tmp_path / f"{name}.csv"
        df.to_csv(path, index=False)
        q = {"roles": {"a": "param", **{c: "output" for c in outputs}}, "goal": {"column": "miss", "direction": "min"},
             "conditions": [{"column": c, "op": op, "value": v} for c, op, v in limits]}
        p = sweep.prepare(df, q)
        study = None
        if chosen is not None:
            (tmp_path / f"{name}.svstudy.json").write_text(json.dumps({"version": 1, "name": name, "tables": [{"id": "T1", "paths": [path.name], "roles": q["roles"]}], "shared": [{"name": "a"}],
                                                                       "chosen": {"set": {"a": chosen}, "why": "", "goal": 1.}}))
            study = S.load(str(tmp_path / f"{name}.svstudy.json"))
        return conclusion(p, sweep.answer(p, q), q, study, study.tables[0] if study else None)["head"]["lines"]
    r = [(0, 12., 24., 5., 90.), (1, 9.47, 20.9, 7., 80.), (2, 11., 19., 6., 70.)]
    first = lambda *x, **y: of(*x, **y)[0]["text"]          # noqa: E731
    assert first("one", r, [("time", "<=", 25)]).startswith("miss 9.47 · time 20.9 of at most 25")
    # at most two, the nearest to its limit first; the goal's own limit is not one of them; at least
    assert first("two", r, [("miss", "<=", 30), ("time", "<=", 25), ("load", "<=", 100), ("gap", ">=", 70)]).startswith("miss 9.47 · gap 80 of at least 70 · time 20.9 of at most 25")
    # one that is nearly reached is said once
    text = first("near", r, [("time", "<=", 21)])
    assert "time 20.9, limit 21: only 0.1 left" in text and text.count("time") == 1
    # the chosen one, one that breaks it too - and the best beside it
    x = of("mine", r, [("time", "<=", 23)], chosen=0)
    assert x[0]["text"].startswith("miss 12 · time 24 of at most 23 · ") and "20.9" not in x[0]["text"]
    # the lowest and the solid one: each its own
    x = of("pair", [(0, 25., 10., 1., 1.), (1, 21., 11., 1., 1.), (2, 22., 12., 1., 1.), (4, 5., 13., 1., 1.), (5, 39., 14., 1., 1.)], [("miss", "<=", 30), ("time", "<=", 25)])
    assert [("time 13 of at most 25" in x[0]["text"]), ("time 11 of at most 25" in x[1]["text"])] == [True, True]


def test_equal_bests_close_numbers_and_an_empty_value():
    c = table([(1, 0, 0, 5.), (2, 0, 0, 9.), (3, 0, 0, 5.)])
    assert shown(c)[3][0] == "miss 5 · a 3 gives the same"                                      # J11
    assert "2 others give the same" in shown(table([(a, 0, 0, 5.) for a in (1, 2, 3)]))[3][0]
    # J14: digits enough to tell the two apart, in the headline and its lines
    c = table([(0, 0, 0, 20.00005), (1, 0, 0, 35.), (2, 0, 0, 21.), (3, 0, 0, 20.0001), (4, 0, 0, 22.)])
    assert shown(c)[2] == "Lowest miss: 20.00005, but on a single value. Solid: 20.0001"
    assert "miss <= 30 (30.00001)" in shown(table([(0, 0, 0, 30.00001), (1, 0, 0, 35.)]))[3][0]
    # J8: a neighbour that came back without a value: that it fails is not known
    c = table([(0, 0, 0, 5.), (0, 0, 5, 6.), (1, 0, 0, 7.), (1, 0, 5, np.nan), (2, 0, 0, 9.), (2, 0, 5, 9.)])
    assert c["places"][0]["stands"] == "unknown" and c["places"][0]["said"]["text"] == "1 neighbour: 1 without a result."
    assert not c["places"][0]["unrun"]


def test_the_chosen_one_heads_and_the_best_is_beside_it():
    grid = [(a, b, 0, 10. * a + b) for a in range(3) for b in range(3)]
    c = table(grid, chosen={"set": {"a": 1, "b": 1}, "why": "calm"})
    assert shown(c)[:3] == ("ok", "chosen", "a 1, b 1") and shown(c)[3] == ["miss 11 · 4 neighbours: all meet the limit", "★ is lower: 0, at a 0, b 0"] and c["head"]["main"] == "boss"
    assert table(grid, chosen={"set": {"a": 0, "b": 0}})["head"]["lines"][0]["text"] == "miss 0 · also the best"
    assert shown(table(grid, chosen={"set": {"a": 0, "b": 0}}, direction="max", limits=[]))[3][1] == "★ is higher: 22, at a 2, b 2"
    one = [(a, b, (0, 5)[(a + b) % 2], 10. * a + b) for a in range(4) for b in range(3)]
    c = table(one, chosen={"set": {"a": 1, "b": 1}, "why": ""})
    assert shown(c) == ("by_scenario", "chosen", "a 1, b 1", ["miss 11 · Measured at wind = 0 only", "At wind 0 another is lower: 0, at a 0, b 0"])
    # J13: not among those counted now - it stays the head by its own values, its reason with it, ★ in a line of its own
    c = table(grid, chosen={"set": {"a": 9, "b": 9}, "why": "calm", "goal": 7.})
    assert shown(c) == ("ok", "chosen", "a 9, b 9", ["It is not in the table any more · miss was 7 when it was chosen", "a 0, b 0 · miss 0"]) and c["head"]["lines"][1]["mark"] == "star"
    assert c["head"]["why"] == "calm" and c["chosen"]["state"] == "not_in_table" and table(grid)["head"]["why"] == ""
    two = [(*r, 1 + i % 2, f"r{i}") for i, r in enumerate(grid)]
    q = {"roles": {"a": "param", "b": "param", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": LIMIT, "study": {"not_counted": [2]},
         "chosen": {"set": {"a": 1, "b": 0}, "why": "calm"}}
    p = sweep.prepare(pd.DataFrame(two, columns=["a", "b", "wind", "miss", "round", "run_id"]), q)
    c = conclusion(p, sweep.answer(p, q), q)
    assert shown(c)[2:] == ("a 1, b 0", ["Its round, 2, is not counted", "a 0, b 0 · miss 0"]) and c["chosen"]["out"] == {"rounds": [2]} and c["head"]["main"] == "tick"
    with pytest.raises(ValueError, match="Its round, 2, is not counted. Tick it"):
        decide(p, sweep.answer(p, q), q, {"a": 1, "b": 0})
    src = pd.DataFrame([(a, b, 10. * a + b, "A" if a < 2 else "B") for a, b in ((0, 0), (0, 1), (1, 1), (2, 0), (2, 1))], columns=["a", "b", "miss", "_source"])
    q = {**q, "roles": {**q["roles"], "_source": "param"}, "study": None, "sources_not_counted": ["B"], "chosen": {"set": {"a": 2, "b": 0}, "table": "B", "why": "calm"}}
    p = sweep.prepare(src, q)
    c = conclusion(p, sweep.answer(p, q), q)
    assert c["chosen"]["state"] == "table_off" and shown(c)[3][0] == "Its table, B, is not counted"


# ------------------------------------------------------------------ many random ones, against their rows

class Rows:
    """The table again, by plain loops. at: {set: {wind: miss, None where the run failed}}."""

    def __init__(self, at, winds, limit, down, strict, lost, sent):
        self.at, self.winds, self.limit, self.down, self.strict, self.lost, self.sent = at, winds, limit, down, strict, lost, sent
        self.back = {s: {w: v for w, v in x.items() if v is not None} for s, x in at.items()}
        self.whole = {s for s, x in self.back.items() if len(x) == len(winds)}
        self.ok = {s: bool(x) and None not in at[s].values() and all(self.meets(v) for v in x.values()) for s, x in self.back.items()}
        self.good = {s for s in at if self.ok[s] and (not strict or s in self.whole)}
        self.open = {s for s in at if strict and s not in self.whole and all(self.meets(v) for v in self.back[s].values())}

    def meets(self, v):
        return self.limit is None or (v <= self.limit if self.down else v >= self.limit)

    def worst(self, s, winds=None):
        v = [y for w, y in self.back[s].items() if winds is None or w in winds]
        return max(v) if self.down else min(v)

    def best(self, sets, winds=None):
        v = [self.worst(s, winds) for s in sets]
        return (min(v) if self.down else max(v)) if v else None


def _parse(text):
    return tuple(_n(x.split()[1]) for x in text.split(", "))


def _n(v):
    """An input's value as a number: 2, 2.0 or, of a text input, "p2"."""
    return int(float(str(v).lstrip("p")))


ONE_EN = re.compile(r"\b(all|the|none of the) 1\b|\b1 (of \d+ \w+ )?(have|meet|were|lack)\b|(?<![\d.= ])\b1 (combinations|inputs|rows|runs|scenarios|cells|sets|others|nearest)\b|The 1 ", re.I)
ONE_HE = re.compile(r"(?<![\d.=])\b1 (צירופים|קלטים|השכנים|ריצות|שורות|התנאים|הקרובים|תאים)|(כל|מבין|ל-)1\b(?! מתוך)|(?<![\d.=\w-])1 מתוך \d+ (צירופים|השכנים|ריצות)")


def words_for_one(c):
    """No sentence of the whole conclusion, in either language, says "1 combinations" or "all 1"."""
    def walk(x):
        if isinstance(x, dict):
            if "code" in x and isinstance(x.get("args"), dict) and "text" in x:
                he = worded(x["code"], x["args"], WORDS["he"], "cc_")
                assert not ONE_EN.search(x["text"]) and not ONE_HE.search(he), (x["text"], he)
            for y in x.values():
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)
    walk(c)


def check(c, r):
    """Every sentence of the head is true of the rows; the codes seen."""
    h, near = c["head"], lambda a, b: a == pytest.approx(b, abs=1e-9)
    assert (h["mark"] == "star") <= bool(c["best"]) and (h["title_set"] is None) == (h["title"]["code"] != "h_set" or bool(c["chosen"]) and not c["chosen"]["now"])
    if h["mark"] == "star":                              # the best of those that have every scenario, and nothing is missing
        s = tuple(_n(v) for v in c["places"][0]["values"].values())
        assert s in r.good & r.whole and near(r.worst(s), r.best(r.good & r.whole)) and not r.lost
    if h["state"] == "none_holds":
        assert not r.good and (h["title"]["code"] .startswith("h_none_of") or not r.open)
    if h["state"] in heads.NOT_FINAL:
        assert "★" not in json.dumps(c, ensure_ascii=False, default=str)
    words_for_one(c)
    d = c["chosen"]                                       # a reason a person wrote never stands beside another combination
    assert bool(d) == (h["mark"] == "chosen") and h["why"] == (d["why"] if d else "")
    if d:
        s = tuple(_n(v) for v in d["set"].values())
        assert _parse(h["title"]["args"]["set"]) == s and (h["title_set"] is None) == (d["now"] is None)
        assert d["state"] == r.chosen_is or d["state"] == "no_result" and r.chosen_is == "counted" and s not in r.good | (r.whole if r.strict else set(r.at))
    names = ("a", "b")[:len(next(iter(r.at)))]
    here = {int(k): v for k, v in c["partly"].items()}          # each row that lacks a scenario says where it has a result
    for i, v in c["rows_of_test"].items():
        s, got = v, here.get(i)
        assert (got is None) == (len(r.back[s]) == len(r.winds) or len(r.winds) == 1)
        if got:
            assert got["code"] == ("h_only_none" if not r.back[s] else "h_only_k" if len(r.back[s]) > 3 else "h_only_at")
            assert got["code"] != "h_only_at" or got["args"]["at"] == "wind " + ", ".join(map(str, sorted(r.back[s])))
    if h["state"] in ("missing", "incomplete"):           # said whoever heads
        assert any(x["code"].startswith(("h_missing", "h_incomplete")) for x in [h["title"], *h["notes"], *(y for z in h["lines"] for y in z["parts"])])
    seen = []
    lines = [(None, h["title"])] + [(x["mark"], y) for x in h["lines"] for y in x["parts"]] + [(None, x) for x in h["notes"]]
    lines += [(None, y) for _, x in list(lines) for y in x["args"].get("items", [])]
    title = None
    for mark, x in lines:
        code, a = x["code"], x["args"]
        seen.append(code)
        code = re.sub(r"_(1|2|yes|no|any)$", "", code)          # (the words for one)
        if code == "h_set":
            title = _parse(a["set"])
            assert title in r.at or d and not d["now"]
        elif code == "h_val":
            assert near(a["then"], r.worst(title))
        elif code in ("sure", "sure_fails"):                  # how many are beside it, met, broke, were not run, lack a result
            b = next(p for p in [*c["places"], *([d["now"]] if d and d["now"] else [])] if tuple(_n(v) for v in p["values"].values()) == title)["beside"]
            assert a.get("all", 1) == b["all"]
            of = {x["code"].removesuffix("_1"): x["args"].get("k", 1) for x in a["items"]}
            blank, unrun = b.get("blank", 0), b["all"] - b["run"] - b.get("blank", 0)
            assert of.get("nb_blank", 0) == blank
            assert unrun == (b["all"] if {"nb_unrun_all", "nb_unrun_it"} & set(of) else of.get("nb_unrun", 0))
            if r.limit is not None:
                met = b["all"] if {"nb_all", "nb_it"} & set(of) else of.get("nb_met", 0)
                broke = b["all"] if {"nb_fail_all", "nb_fail_it"} & set(of) else of.get("nb_fail", of.get("nb_ran_fail", 0))
                assert (met, broke) == (b["hold"], b["run"] - b["hold"]), (x, b)
            else:
                assert not set(of) - {"nb_worst", "nb_unrun", "nb_unrun_all", "nb_unrun_it", "nb_blank"}
        elif code in ("alone", "nearest"):
            pass
        elif code.startswith("nb_"):
            pass                                              # (checked with its sentence)
        elif code in ("h_near_goal", "h_on"):
            left = abs(r.worst(title) - r.limit)
            assert a["limit"] == r.limit and near(a.get("left", 0), left) and left <= .05 * abs(r.limit) and title in r.good
        elif code == "h_same":
            assert sum(near(r.worst(s), r.best(r.good & r.whole)) for s in r.good & r.whole) == 2
        elif code == "h_same_k":
            assert sum(near(r.worst(s), r.best(r.good & r.whole)) for s in r.good & r.whole) == a["k"] + 1
        elif code == "chosen_fails":
            assert not all(r.meets(v) for v in r.back[title].values())
        elif code == "measured_only":
            assert len(r.back[title]) < len(r.winds)
        elif code in ("h_star_lower", "h_star_higher"):
            assert near(a["then"], r.best(r.good & r.whole)) and (a["then"] < r.worst(title)) == (code == "h_star_lower")
        elif code in ("h_star_same", "h_is_best"):
            assert near(r.worst(title), r.best(r.good & r.whole))
        elif code in ("h_star_first", "h_other_open"):
            assert near(r.worst(_parse(a["set"])), r.best(r.good & r.whole))
        elif code.startswith("h_how_"):
            assert c["places"][0]["stands"] == code[6:]
        elif code in ("h_there", "h_there_lower", "h_there_higher", "h_best_there"):
            w = int(a["at"].split()[1])
            v = r.best([s for s in r.at if w in r.back[s] and r.meets(r.back[s][w])], [w])
            assert near(a["then"], v) if "then" in a else near(r.worst(title), v)
        elif code == "h_was":
            assert a["then"] == c["chosen"]["goal"]
        elif code == "gone_round":
            assert a["among"] == [2] and r.chosen_is == "round_off"
        elif code in ("gone_table", "gone_never"):
            assert r.chosen_is in ("not_in_table", "not_run")
        elif code == "gone_result":
            assert not r.back[title]
        elif code == "gone_part":
            assert (a["k"], a["of"]) == (len(r.back[title]), len(r.winds))
        elif code == "h_no_limit":
            assert r.limit is None
        elif code == "chance":
            assert h["state"] == "luck"
        elif code.startswith("h_lead_"):
            lead = c["lead"]
            assert near(a["then"], r.best(r.good & r.whole)) and code.endswith(lead["best"]["stands"]) and lead["solid"]["stands"] == "solid"
            assert "then2" not in a or near(a["then2"], r.worst(tuple(_n(v) for v in lead["solid"]["values"].values())))
        elif code in ("h_missing", "h_missing1", "h_missing_in", "h_missing1_in"):
            assert a.get("k", 1) == r.lost and a["of"] == r.sent
        elif code in ("h_best_back", "h_best_whole"):
            assert near(a["then"], r.best(r.good & r.whole)) and near(r.worst(_parse(a["set"])), a["then"]) and a.get("k", len(r.whole)) == len(r.whole) and (mark == "none" or d)
        elif code in ("h_none_back", "h_none_of"):
            assert a["k"] == len(r.whole) and not r.good
        elif code == "h_none_whole":
            assert not r.whole
        elif code == "h_none":
            assert not r.good and not r.open
        elif code == "h_not_known":
            assert a["k"] == len(r.open)
        elif code == "closest":
            assert not r.good
        elif code == "h_incomplete_at":
            v = {int(w) for w in a["at"].replace(",", "").split()[1:]}
            assert v and not r.whole and all(w not in r.back[s] for s in r.at for w in v) and r.open
        elif code == "h_incomplete":
            assert not r.whole and all(any(w in r.back[s] for s in r.at) for w in r.winds)
        elif code == "h_most":
            assert (a["k"], a["of"]) == (max(len(x) for x in r.back.values()), len(r.winds))
        elif code == "h_never_at":
            assert all(int(w) not in x for w in a["at"].replace(",", "").split()[1:] for x in r.at.values())
        elif code.startswith("h_without"):
            off = {int(w) for w in a["at"].replace(",", "").split()[1:]}
            rest = [w for w in r.winds if w not in off]
            full = {s for s in r.at if all(w in r.back[s] for w in rest)}
            fit = {s for s in full if all(r.meets(r.back[s][w]) for w in rest)}
            assert (not fit and len(full) == a["k"] == len(r.at)) if code == "h_without_none" else near(a["then"], r.best(fit, rest)) and near(r.worst(_parse(a["set"]), rest), a["then"])
        elif code == "h_why":                            # each reason with how many it is true of: together, all that did not come back
            assert sum(x["args"]["n"] for x in a["items"]) == r.lost
        elif code in ("h_all_at", "h_all_at_why"):          # every run at these values failed, and none at another
            at = [(s, w, v is None) for s, x_ in r.at.items() for w, v in x_.items()]
            on = [(w if a["column"] == "wind" else s[names.index(a["column"])], bad) for s, w, bad in at]
            vals = [_n(v) for v in a["among"]]
            assert all(bad for v, bad in on if v in vals) and (not any(bad for v, bad in on if v not in vals)) and (a["k"] == sum(v in vals for v, _ in on) if code == "h_all_at" and "k" in a and a["k"] > 1 else a.get("k", 1) <= sum(v in vals for v, _ in on))
        elif code == "h_again":
            assert r.lost
        elif code.startswith(("h_each", "h_range")):
            v = [r.best([s for s in r.at if w in r.back[s] and r.meets(r.back[s][w])], [w]) for w in sorted(r.winds)]
            v = [y for y in v if y is not None]
            assert [y["args"]["then"] for y in a["items"]] == pytest.approx(v) if "items" in a else (a["low"], a["high"]) == pytest.approx((min(v), max(v)))
            assert ("_all" in code) == (r.limit is None) and ("_min" in code) == r.down
        elif code == "h_none_at":
            assert a["k"] == sum(not any(w in r.back[s] and r.meets(r.back[s][w]) for s in r.at) for w in r.winds) and a["of"] == len(r.winds)
        elif code in ("h_at", "h_at_first") or code.startswith("r_"):
            pass                                         # (checked with its list)
        elif code == "h_only_one":
            assert all(len(x) == 1 for x in r.back.values())
        elif code == "h_not_all":
            assert not r.whole
        elif code == "h_whole_none":
            assert a["k"] == len(r.whole) and not r.good & r.whole
        elif code in ("h_meet", "h_meet_where"):
            assert (a["k"], a["of"]) == (len(r.good), len(r.at)) and r.limit is not None
        elif code == "h_part":
            assert (a["k"], a["of"]) == (len(r.at) - len(r.whole), len(r.at))
        elif code == "h_part_set":                       # the one that lacks a scenario, and which
            left = set(r.at) - r.whole
            assert len(left) == 1 and _parse(a["set"]) == next(iter(left)), (a, left)
        elif code == "h_nothing_of":
            assert not any(r.back.values())
        else:
            raise AssertionError(f"nothing checks {code}: {x['text']}")
    for t in h["picture_title"]:
        k, a = t["code"], t["args"]
        if k == "h_pic_none_under":
            assert all(r.worst(s) >= r.limit for s in r.at if r.back[s])
        elif k == "h_pic_none_over":
            assert all(r.worst(s) <= r.limit for s in r.at if r.back[s])
        elif k == "h_pic_lost":
            j = names.index(a["column"])
            assert all(not r.back[s] for s in r.at if s[j] in [_n(v) for v in a["among"]])
    return h["state"], seen


def made(g, tmp):
    winds = g.choice([[0], [0, 5], [0, 5, 10], [0, 5, 10, 15]])
    study, down = g.random() < .5, g.random() < .75
    limit = g.choice([None, 8., 14., 1e9]) if down else g.choice([None, 14., 8., -1e9])
    keep = g.choice([1, .9, .6])
    text, alone = g.random() < .15, g.random() < .15       # an input of words; one input only
    sets = [(a, b) for a in range(4) for b in range(1 if alone else 3) if g.random() < keep] or [(0, 0)]
    lose, dead, each = g.choice([0, 0, .15, .5]), g.choice(winds) if g.random() < .25 else None, not study and g.random() < .5
    digits, flat = g.choice([0, 0, 2]), g.random() < .15
    at = {}
    for s in sets:
        w = [g.choice(winds)] if each else winds if study else [w for w in winds if g.random() > lose] or [winds[0]]
        v = {x: round((0 if flat else abs(s[0] - 1) * 3 + abs(s[1] - 1) * 4) + x / 5 + g.random() * g.choice([2, 8]), digits) for x in w}
        at[s] = {x: None if study and (x == dead or g.random() < lose) else y for x, y in v.items()}
    ran = sorted({w for x in at.values() for w in x})
    lost = sum(v is None for x in at.values() for v in x.values())
    df = pd.DataFrame([(*s, w, v) for s, x in at.items() for w, v in x.items()], columns=["a", "b", "wind", "miss"]).astype({"miss": float})
    if text:
        df["b"] = "p" + df["b"].astype(str)
    cols = ["a"] if alone else ["a", "b"]
    if alone:
        df, at = df.drop(columns="b"), {s[:1]: x for s, x in at.items()}
    # J13: one is chosen at random; then its round, or its rows, may go
    why, pick = {}, g.choice(list(at)) if g.random() < .4 else None
    of, off = {s: 1 if i == 0 or g.random() < .6 else 2 for i, s in enumerate(at)}, study and g.random() < .5
    gone = pick is not None and not study and len(at) > 1 and g.random() < .5
    if pick is not None:
        why = {"chosen": {"set": {x: f"p{v}" if text and x == "b" else v for x, v in zip(cols, pick)}, "why": "quiet at night", "goal": g.choice([None, 7.5])}}
    keys = pd.Series([tuple(_n(v) for v in x) for x in df[cols].values], index=df.index)
    if gone:
        df, at = df[keys != pick], {s: x for s, x in at.items() if s != pick}
        ran = sorted({w for x in at.values() for w in x})
    if off:
        at = {s: x for s, x in at.items() if of[s] == 1}
        lost = sum(v is None for x in at.values() for v in x.values())
    rounds = keys.map(of).reindex(df.index).to_numpy()
    r = Rows(at, ran, limit, down, study, lost, int((rounds == 1).sum()) if off else len(df))
    r.chosen_is = "counted" if pick is None or pick in at else "round_off" if off else "not_in_table" if why["chosen"]["goal"] else "not_run"
    cond = [] if limit is None else [{"column": "miss", "op": "<=" if down else ">=", "value": limit}]
    if not study:
        c = table(df.values.tolist(), cols=df.columns, limits=cond, direction="min" if down else "max", **why)
        c["rows_of_test"] = dict(enumerate(dict.fromkeys(tuple(_n(v) for v in x) for x in df[cols].values)))
        c["asked"] = df.reset_index(drop=True), {"roles": {**{x: "param" for x in cols}, "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min" if down else "max"},
                                                 "conditions": cond, **why}
        return c, r
    for k in (1, 2):
        os.makedirs(tmp / "next" / f"round_{k}", exist_ok=True)
        (tmp / "next" / f"round_{k}" / "submit.json").write_text(json.dumps({"ended": {"reason": "finished"}}))
    df.assign(run_id=[f"r{i}" for i in range(len(df))], round=rounds, state=np.where(df.miss.isna(), "failed", "done")).to_csv(tmp / "next" / "collected_T1.csv", index=False)
    d = {"version": 1, "name": "t", "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "constraints": [] if limit is None else [f"miss {'<=' if down else '>='} {limit}"],
                                                "roles": {"miss": "output", "wind": "scenario"}, "objective": {"expr": "miss", "sense": "min" if down else "max"}}],
         "shared": [{"name": x} for x in cols], "search": {"params": {x: {"text": {"a": "0:1:3", "b": "p0, p1, p2" if text else "0:1:2"}[x]} for x in cols}}, "start": {"scenarios": {"T1": {"wind": ran}}},
         "history": [{"round": k, "folder": f"next/round_{k}", "proposals": [{"run_id": f"r{i}", "table": "T1", "values": {c: getattr(x, c) for c in (*cols, "wind")}, "reason": "start",
                                                                              "state": "failed" if np.isnan(x.miss) else "done"} for i, x in enumerate(df.itertuples()) if rounds[i] == k]}
                     for k in sorted(set(rounds.tolist()))], **({"not_counted": [2]} if off else {}), **why}
    p = tmp / "t.svstudy.json"
    p.write_text(json.dumps(d))
    c = conclusion_of_study(S.load(str(p)))
    c["rows_of_test"] = dict(enumerate(s for s in dict.fromkeys(keys) if s in at))
    return c, r


def reported(tmp, r, rows=None, q=None, i=0):
    """The whole [[sweep]] of it, with no figures."""
    from app.routes.sweep import _register, open_table
    from svcore import launcher
    from svcore.sweep.from_study import question_of_table
    from test_report_sweep_part import _expand
    if r.strict:
        s = S.load(str(tmp / "t.svstudy.json"))
        q = {k: v for k, v in question_of_table(s)[1].items() if k != "counting"}
        tid = open_table(launcher.whole_path(s, "T1"))["id"]
        study = _expand({"study": {"study_path": s.path, "labels": {}}})[0]
    else:
        tid, study = _register(rows, "", "t", 0)["id"], ""
    params = [c for c, x in q["roles"].items() if x == "param"]
    q = {**q, "assume": [], **({"study": {"path": str(tmp / "t.svstudy.json"), "table": "T1"}} if r.strict else {})}
    out = _expand({"table": {"id": tid, "question": q, "title": "t", "sections": [], "summary": [], "ready": not r.strict, "labels": {"#best": "Table", "#hl": "Sweeps: {h} of {n}"},
                             "columns": ["#rank", *params, "#goal", "#holds"], "axes": params[:1], "decision": {"chosen": q["chosen"]} if q.get("chosen") else {},
                             "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}}, ["top 4"])[0]
    if not r.strict and i % 4 == 0:                       # ... and the automatic one: nothing asked, the table by itself
        auto = _expand({"table": {"id": tid, "question": {"roles": q["roles"]}, "title": "t"}})[0]
        check_auto(r, auto, params)
    return out, study, params


def check_auto(r, text, params):
    """Its best is the best by the rows (smaller, by the name `miss`), only where every scenario was run; its table is theirs."""
    down, r.down = r.down, True
    try:
        m = re.search(r"The best combination[^*]*\*\*([^*]+)\*\* - miss (?:at most )?([-\d.]+)", text)
        assert bool(m) == bool(r.whole), text[:600]
        if m:
            s = _parse(m[1].replace(" · ", ", "))
            assert s in r.whole and float(m[2]) == pytest.approx(r.best(r.whole), rel=.01, abs=.01) == pytest.approx(r.worst(s), rel=.01, abs=.01)
        assert "meet the limits" not in text and ("worst case" in text) <= (len(r.winds) > 1)
        for x in re.findall(r"(\d+) of the (\d+) combinations \([^)]*\) did not run", text):
            assert tuple(map(int, x)) == (len(r.at) - len(r.whole), len(r.at))
    finally:
        r.down = down


def check_report(c, r, out, study, params):
    """Under the head no second verdict, and every number is the rows'."""
    h = c["head"]
    for text in filter(None, (out, study)):
        body = text.split("**What to look at**")[0]
        opens = re.sub(r"\s+", " ", body.replace("★", "The best one"))
        want = h["title"]["text"] if h["mark"] not in ("star", "luck", "chosen") else "We choose " + h["title"]["args"]["set"] if h["mark"] == "chosen" else "No recommendation yet"
        assert want.rstrip(".") in opens, (want, opens[:300])
        assert body.count("We choose") == (h["mark"] == "chosen") and ("quiet at night" in body) == (h["mark"] == "chosen")
        if "No combination meets" in body or "closest" in body.lower():
            assert h["state"] == "none_holds"
        if "The best so far:" in body or re.search(r"## The best \d", body):
            assert h["state"] in ("ok", "luck")
        for k, of in re.findall(r"(\d+) of (\d+) combinations meets?(?:\\*\\*)? every limit", body.replace("*", "")):
            assert (int(k), int(of)) == (len(r.good), len(r.at))
        for k, of in re.findall(r"(\d+) of (\d+) combinations ran in all", body.replace("*", "")):
            assert (int(k), int(of)) == (len(r.whole), len(r.at))
        assert r.limit is not None or "✓" not in body and "✗" not in body
        for x in re.findall(r"(\d+) of (\d+) runs did not come back", body):
            assert tuple(map(int, x)) == (r.lost, r.sent)
        head = None
        for line in body.splitlines():
            if not line.startswith("| ") or set(line) <= set("|- "):
                head = None if not line.startswith("|") else head
                continue
            cells = [x.strip() for x in line.strip("| ").split(" | ")] if not line.startswith("|  |") else [""] + [x.strip() for x in line.strip().strip("|").split(" | ")][1:]
            if head is None:
                head = cells
                continue
            if head[0] not in ("#", "#rank") or not all(p in head for p in params):
                continue
            s = tuple(_n(cells[head.index(p)]) for p in params)
            g = next((i for i, x in enumerate(head) if x.startswith(("miss at", "miss (", "min miss", "max miss")) or x == "miss"), None)
            if g is not None and re.fullmatch(r"[-\d.]+", cells[g]):
                assert float(cells[g]) == pytest.approx(r.worst(s), rel=.02, abs=.06), (line, r.back[s])
            if "#holds" in head:
                assert {"✓": s in r.good, "✗": s not in r.good and s not in r.open, "–": s in r.open}[cells[head.index("#holds")]], (line, r.back[s])
            if "fails" in cells:
                assert s not in r.good and s not in r.open and r.back[s]


# ------------------------------------------------------------------ an assumption, crashes, empty results and a chosen one together

RAW = re.compile(r"\b(star|open|luck|h_\w+|cc_\w+|none_holds|by_scenario|never_sent|so_far|round_off|not_run|table_off)\b|(^|[.·] )(chosen|none) (gives|breaks|has no|stays|is good)")


def assumed(g, tmp):
    """A study of a, wind x payload (100 assumed; 80 and 120 run too): {(a, payload): {wind: miss | None a crash | nan an empty result}}."""
    winds, pays = g.choice([[0], [0, 5]]), g.choice([[100, 120], [80, 100, 120]])
    lose, blank = g.choice([0, .1, .3]), g.choice([0, .1, .3])
    dead = (g.choice(pays), g.choice(winds)) if g.random() < .25 else None              # one scenario at one payload crashed for all
    at = {(a, p): {w: None if (p, w) == dead or g.random() < lose else float("nan") if g.random() < blank else
                   round(abs(a - 1 - (p == 120)) * 5 + w / 5 + g.random() * 4 + (p == 120) * g.choice([0, 6]), 1) for w in winds} for a in range(4) for p in pays}
    limit = g.choice([8., 14., 1e9])
    pick = g.randrange(4) if g.random() < .7 else None
    df = pd.DataFrame([(a, p, w, v) for (a, p), x in at.items() for w, v in x.items()], columns=["a", "payload", "wind", "miss"])
    bad = df.miss.isna() & np.array([v is None for x in at.values() for v in x.values()])
    df = df.astype({"miss": float}).assign(run_id=[f"r{i}" for i in range(len(df))], round=1, state=np.where(bad, "failed", "done"))
    os.makedirs(tmp / "next" / "round_1", exist_ok=True)
    (tmp / "next" / "round_1" / "submit.json").write_text(json.dumps({"ended": {"reason": "finished"}}))
    df.to_csv(tmp / "next" / "collected_T1.csv", index=False)
    d = {"version": 1, "name": "t", "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "constraints": [f"miss <= {limit}"], "assume": ["payload"],
                                                "roles": {"miss": "output", "wind": "scenario", "payload": "scenario"}, "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "0:1:3"}}}, "start": {"scenarios": {"T1": {"wind": winds, "payload": pays}}}, "assumed": {"payload": 100},
         "history": [{"round": 1, "folder": "next/round_1", "proposals": [{"run_id": x.run_id, "table": "T1", "values": {"a": x.a, "payload": x.payload, "wind": x.wind},
                                                                           "reason": "start", "state": x.state} for x in df.itertuples()]}],
         **({"chosen": {"set": {"a": pick}, "why": "quiet at night", "goal": 1.}} if pick is not None else {})}
    p = tmp / "t.svstudy.json"
    p.write_text(json.dumps(d))
    return S.load(str(p)), at, winds, pays, limit


def test_an_assumption_with_crashes_and_empty_results(tmp_path):
    """The third signature: a neighbour that crashed "was not run", a cell that crashed "fails (time <= 24)", a mark by its raw name."""
    from app.routes.sweep import open_table
    from svcore import launcher
    from svcore.sweep.from_study import question_of_table
    from test_report_sweep_part import _expand
    seen = {"breaks": 0, "no result": 0, "lacks": 0}
    for i in range(70):
        d = tmp_path / str(i)
        d.mkdir()
        s, at, winds, pays, limit = assumed(random.Random(i), d)

        def cell(a, p):                                   # (known: every wind gave a value, or one breaks the limit)
            v = [x for x in at[a, p].values() if x is not None and x == x]
            return len(v) == len(winds), max(v, default=None), bool(v) and max(v) > limit
        c = conclusion_of_study(s)
        texts = []

        def walk(x, he=None):
            if isinstance(x, dict):
                if "code" in x and isinstance(x.get("args"), dict) and "text" in x:
                    texts.append(x["text"])
                    texts.append(worded(x["code"], x["args"], WORDS["he"], "cc_"))
                for y in x.values():
                    walk(y)
            elif isinstance(x, list):
                for y in x:
                    walk(y)
        walk(c)
        words_for_one(c)
        assert "★" not in "".join(texts) or c["head"]["state"] not in heads.NOT_FINAL, [x for x in texts if "★" in x]
        shown_ = [*c["places"], *([{**c["chosen"]["now"], "n": "chosen"}] if c["chosen"] and c["chosen"]["now"] else [])]
        for x in shown_:                                  # what is beside it, by the runs at the assumed payload
            a = int(x["values"]["a"])
            near = []                                     # (beside it a crashed run is a result missing, whatever the others gave)
            for b in (a - 1, a + 1):
                if 0 <= b < 4:
                    k, _, f = cell(b, 100)
                    near.append((k, 0, f and None not in at[b, 100].values()))
            b = x["beside"]
            if b["how"] == "steps":
                assert (b["all"], b["run"], b["hold"], b.get("blank", 0)) == (
                    len(near), sum(k or f for k, _, f in near), sum(k and not f for k, _, f in near), sum(not k and not f for k, _, f in near)), (i, x)
                if b.get("blank") and x["stands"] == "unknown":
                    seen["lacks"] += 1
                    assert "without a result" in x["short"]["text"] and "run" not in x["short"]["text"]
        for y in c["assumptions"]:                        # each value of the assumption, for each shown one
            for v in y["values"]:
                for x, got in [*zip(c["places"], v["places"]), *([(c["chosen"]["now"], v["chosen"])] if c["chosen"] and c["chosen"]["now"] and v["chosen"] else [])]:
                    known, worst, over = cell(int(x["values"]["a"]), v["value"])
                    assert known <= got["run"] <= (known or over) and (not got["run"] or got["goal"] == pytest.approx(worst) and got["holds"] is (not over)), (i, y["column"], v["value"], x["values"], got)
        # the whole report, with its part on the assumption
        q = {k: v for k, v in question_of_table(s)[1].items() if k != "counting"}
        tid = open_table(launcher.whole_path(s, "T1"))["id"]
        out = _expand({"table": {"id": tid, "question": {**q, "assume": ["payload"], "assumed": {"payload": 100}, "study": {"path": s.path, "table": "T1"}}, "title": "t", "sections": [], "summary": [],
                                 "ready": False, "labels": {"#best": "Table", "#hl": "Sweeps: {h}"}, "columns": ["#rank", "a", "#goal", "#holds"], "axes": ["a"], "decision": {}, "across": {
                                     "include": {k: False for k in ("level", "violins", "constraints", "parallel", "goal", "margins")}},
                                 "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}})[0]
        body = re.sub(r"\(data:image[^)]*\)", "", out)
        for x in [*texts, *body.splitlines()]:
            assert not RAW.search(x), (i, x)
        assert ("We choose" in body) == bool(c["chosen"]) and not (c["chosen"] and "Recommendation: " in body)
        for a, said_ in re.findall(r"- \*\*(?:Chosen for|Robust)[^*]*\*\* \(a = (\d)\): ([^\n]*)", body):
            for p, cond in re.findall(r"fails at payload = ([\d, ]+) \(", said_) and [(int(z), "") for z in re.findall(r"fails at payload = ([\d, ]+) \(", said_)[0].split(", ")] or []:
                seen["breaks"] += 1
                assert cell(int(a), p)[2], (i, a, p, said_)
            for p, where in re.findall(r"not known at payload = (\d+): no result at ([^;.]*)", said_):
                seen["no result"] += 1
                w = [int(z) for z in re.findall(r"\d+", where)]
                assert w == [k for k, v in at[int(a), int(p)].items() if v is None or v != v] and not cell(int(a), int(p))[2], (i, a, p, where)
        for line in body.splitlines():                    # the options at a glance, the loss table
            for a in re.findall(r"^\| (?:Tune for|Works for|Robust|Compromise|Balanced)[^|]*\(a (\d)\)", line):
                order = [100, *(x for x in pays if x != 100)]
                for p, x in zip(order, line.strip("| ").split(" | ")[1:]):
                    known, _, over = cell(int(a), p)
                    assert x.startswith("✓") == (known and not over) and x.startswith("✗") == over, (i, line, p, at[int(a), p])
    assert all(v > 3 for v in seen.values()), seen


def test_the_whole_report_says_nothing_the_rows_do_not(tmp_path):
    for i in range(48):
        d = tmp_path / str(i)
        d.mkdir()
        c, r = made(random.Random(1000 + i), d)
        text = reported(d, r, *c.get("asked", (None, None)), i=i)
        try:
            check_report(c, r, *text)
        except AssertionError as e:
            raise AssertionError(f"{i}: {c['head']['text']}\nat {r.at} limit {r.limit} strict {r.strict}\n{text[0]}\n{text[1]}\n{e}") from e


def test_no_sentence_contradicts_the_rows(tmp_path):
    states, codes = {}, set()
    for i in range(200):
        d = tmp_path / str(i)
        d.mkdir()
        c, r = made(random.Random(i), d)
        try:
            state, seen = check(c, r)
        except AssertionError as e:
            raise AssertionError(f"{i}: {c['head']['text']}\nat {r.at} limit {r.limit} down {r.down} strict {r.strict}\n{e}") from e
        states[state] = states.get(state, 0) + 1
        codes |= set(seen)
    assert {"ok", "missing", "incomplete", "none_holds", "by_scenario"} <= set(states) and len(codes) > 25, (states, sorted(codes))


# ------------------------------------------------------------------ W10: whose rounds

def test_a_table_is_a_studys_only_when_a_study_of_it_is_found(tmp_path):
    """collected_with_rounds.csv alone said "no best" and offered to run the missing scenarios; without its two columns the same
    rows gave each wind's best. Its rounds are ticks, not a study."""
    from test_sweep_strip import opened, post
    one = pd.DataFrame([(a, b, (0, 5, 10)[(a + b) % 3], 10. * a + b, 1 + a % 3) for a in range(4) for b in range(3)], columns=["a", "b", "wind", "miss", "round"])
    q = {"roles": {"a": "param", "b": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": LIMIT}
    got = {}
    for name, df in (("plain", one.drop(columns="round")), ("round", one), ("kept", one.assign(run_id=[f"r{i}" for i in range(len(one))]))):
        df.to_csv(tmp_path / f"{name}.csv", index=False)
        tid = opened(tmp_path / f"{name}.csv")
        got[name] = post("/api/sweep/conclusion", id=tid, question=q)["head"]["text"]
        chips = post("/api/sweep/strip", id=tid, question=q)["chips"]
        assert [c["round"] for c in chips] == ([] if name == "plain" else [1, 2, 3])
        if chips:                                        # a tick, with no study's path, takes the round out and nothing else
            ticked = {**q, "study": {"not_counted": [1]}}
            c = post("/api/sweep/conclusion", id=tid, question=ticked)
            assert c["head"]["state"] == "by_scenario" and c["head"]["lines"][-1]["text"] == "6 of 6 combinations meet the limit where they were measured"
            assert [x["counted"] for x in post("/api/sweep/strip", id=tid, question=ticked)["chips"]] == [False, True, True]
    assert got["plain"] == got["round"] == got["kept"] and "Lowest miss that meets the limit: 0 at wind 0, 1 at 5, 2 at 10" in got["plain"]
    # three repeats called rounds: every one counts, the worst of them judges
    df = pd.DataFrame({"a": [1, 1, 1, 2, 2, 2], "round": [1, 2, 3] * 2, "miss": [5., 9., 1., 6., 6., 6.]})
    p = sweep.prepare(df, {"roles": {"a": "param", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}})
    assert sweep.answer(p, {"roles": {"a": "param", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}})["data"]["#goal"].tolist() == [9, 6]


def test_only_the_round_kept_is_computed_on(tmp_path):
    from test_sweep_strip import Q, made as study_of, post, table_of
    on = post("/api/sweep/strip", id=table_of(study_of(tmp_path)), question={**Q, "rowFilter": "round == 2"})
    assert on["computed_on"]["rounds"] == [2] and on["computed_on"]["cut"] == [] and on["said"][0].startswith("Computed on round 2:")


def test_the_file_names_the_chosen_one(tmp_path):
    from test_sweep_strip import Q, made as study_of, post, table_of
    s = study_of(tmp_path, chosen={"set": {"az": 80}, "why": "quiet", "goal": 9.0})
    assert dict(post("/api/sweep/best", id=table_of(s), question=Q)["about"])["Chosen"] == "az 80: miss 9 - quiet"


def test_the_ranking_has_each_ones_neighbours(tmp_path):
    """G11: 1.62's sortable column, by the count the places are told by - in the file as on the screen."""
    from test_sweep_strip import opened, post
    pd.DataFrame([(a, b, 0, 10. * a + b) for a in range(4) for b in range(3)], columns=["a", "b", "wind", "miss"]).to_csv(tmp_path / "t.csv", index=False)
    tid = opened(tmp_path / "t.csv")
    q = {"roles": {"a": "param", "b": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "miss", "op": "<=", "value": 20}]}
    c = post("/api/sweep/conclusion", id=tid, question=q)
    n = c["beside_column"]
    assert all((n["hold"][p["set"]], n["run"][p["set"]], n["all"][p["set"]]) == tuple(p["beside"][k] for k in ("hold", "run", "all")) for p in c["places"])
    i = 2 * 3                                            # a 2, b 0 holds; beside it a 1 does, a 3 and b 1 do not
    post("/api/sweep/export-sets", id=tid, question=q, sets=[i], columns=["a", "b", "#beside"], labels={"#beside": "Neighbours"}, path=str(tmp_path / "s.csv"))
    assert pd.read_csv(tmp_path / "s.csv").values.tolist() == [[2, 0, "1 of 3"]]
    assert post("/api/sweep/conclusion", id=tid, question={**q, "conditions": []})["beside_column"] is None


def test_the_studys_card_gets_the_same_head(tmp_path):
    """The card of the best run (no table open) prints what Results does: the route gives the head of the study's own conclusion."""
    from test_counted import client
    for name, r in (("final", rows((1, 40, 0, 20.), (1, 60, 0, 5.), (1, 80, 0, 12.))), ("missing", rows((1, 40, 0, 20.), (1, 60, 0, 5.), (1, 80, 0, None)))):
        (tmp_path / name).mkdir()
        s = az_study(tmp_path / name, r, winds=False, limits=("miss <= 30",))
        got = client.post("/api/sweeps/study/head", json={"study_path": s.path}).json()["head"]
        assert got["state"] == ("ok" if name == "final" else "missing") and got["text"] == conclusion_of_study(S.load(s.path))["head"]["text"]


# ------------------------------------------------------------------ an assumption set to "not used"
BARE = lambda x: re.sub("[\u2066-\u2069]", "", x).replace("\u00a0", " ")                              # noqa: E731
SCENARIOS = {"en": r"scenario|every state|all states", "he": r"תרחיש|המצבים|מצב "}


def unused(g):
    """Tables as people bring them (gains, a wind each was measured at, miss, over), wind "not used"; a combination in one run, or in
    a few. (the table, the question)."""
    many, tables = g.random() < .3, g.choice((1, 2, 3))
    d = []
    for f in range(tables):
        for i in range(g.randint(6, 14)):
            for w in g.sample((0, 5, 10), g.randint(1, 3) if many else 1):
                d.append([f"design_{'ABC'[f]}.csv", round(1 + i * .25, 2), g.choice((.1, .2, .3)), w, g.randint(20, 300) / 7, g.randint(1, 20)])
    df = pd.DataFrame(d, columns=["_source", "Kp", "Ki", "wind", "miss", "over"])
    df = df.drop_duplicates(["_source", "Kp", "Ki", "wind"]).reset_index(drop=True)
    cond = [{"column": "over", "op": "<=", "value": g.choice((0, 8, 14, 19))}] if g.random() < .8 else []
    if tables == 1:
        df = df.drop(columns="_source")
    keys = [c for c in ("_source", "Kp", "Ki") if c in df]
    q = {"roles": {**{c: "param" for c in keys}, "wind": "ignore", "miss": "output", "over": "output"}, "goal": {"column": "miss", "direction": g.choice(("min", "max"))}, "conditions": cond}
    if tables > 1:
        q["options"] = {"column": "_source", "values": {x: {"params": []} for x in dict.fromkeys(df._source)}}
    if g.random() < .4:
        x = df.iloc[g.randrange(len(df))]
        q["chosen"] = {"set": {c: float(x[c]) for c in keys if c != "_source"}, "why": "quiet", **({"table": x["_source"]} if tables > 1 else {})}
    return df, q


def keys_of(q):
    return [c for c, r in q["roles"].items() if r == "param"]


def winds_n(df, s, q):
    """How many runs this combination has, within the limits or not."""
    m = np.ones(len(df), bool)
    for c in keys_of(q):
        m &= (df[c] == s[c].iloc[0]).to_numpy()
    return int(m.sum())


def winds_of(df, values):
    m = np.ones(len(df), bool)
    for c, v in values.items():
        m &= (df[c] == v).to_numpy()
    return sorted(int(x) for x in set(df.wind[m]))


def test_no_screen_speaks_of_a_scenario_that_is_not_used():
    """Yael: wind "not used", and the whole-screen decision said "the worst case over the scenarios" and "in every scenario (no scenario
    columns)"; the design choices called one the best with no word that the others were measured in another wind."""
    from app import sweep_decision
    from svcore.sweep.options import answer_tree
    from svcore.sweep.transfer import transfer_spec
    g = random.Random(5)
    seen = set()
    for n in range(60):
        df, q = unused(g)
        p = prepare(df, q)
        c = conclusion(p, answer(p, q), q)
        r = transfer_spec(df, q, {"whole": True})
        assert not re.search(r"(\(design_\w\)) \1", json.dumps(c["head"], default=str)), (n, c["head"]["text"])          # (its table, once)
        best, one = c["best"], not df.duplicated([x for x in q["roles"] if q["roles"][x] == "param"]).any()
        mine = (c["chosen"] or {}).get("now")
        about = mine["set"] if mine and mine["is"] != 1 else best["set"] if best else None
        data = answer(p, q)["data"]
        where = None if about is None else winds_of(df, {k: data[k][about] for k in p.params})
        if not q["conditions"]:                               # no limit: nothing meets one ("no limit is set", and beside it "The 5 nearest: 5 meet the limits")
            told = json.dumps(c, default=str)
            assert not re.search(r"\bmeets? the limit", told), (n, re.findall(r".{60}meets? the limit.{20}", told))
            seen.add("no limit")
        for lang in ("en", "he"):
            said_ = BARE(sweep_decision.part(r, lang, figures=False))
            assert not re.search(r"Three offers|other cases|every (?:solvable )?case|\b1 of 1\b|if (?:all )?its runs?|שלוש הצעות|במקרים האחרים|בכל מקרה|1 מתוך 1|אם (?:כל )?הריצ", said_), (n, lang, said_)      # (one offer: there is no other case)
            s = sweep_decision.spec(r, lang)
            words = [v for k, v in s["words"].items() if k not in (*sweep_decision.UNSEEN, "t2Hard", "hardTitle")]      # (the last two: of several cases)
            for text in (said_, *map(BARE, words), *(BARE(x) for y in s["left"] for x in y.values())):
                text = re.sub(r"the worst of them gives|הגרוע שבהם נותן", "", text)          # (the worst of the combinations one step away, which were run)
                assert not re.search(SCENARIOS[lang], text), (n, lang, text)
                assert not one or not re.search(r"\bworst\b(?! goal)|הגרוע(?! ביותר)", text), (n, lang, text)
            told = " ".join(y["now"] for y in s["left"])
            for text in (said_, BARE(told)):
                assert ("wind was not taken into account" if lang == "en" else "wind לא נלקח בחשבון") in text, (n, text)
                if where:
                    assert f"wind {', '.join(map(str, where))}." in text, (n, where, text)
            assert s["chosen"] == (mine["set"] if mine else None), n                   # (the grid has the sets in the answer's order)
            at = s["leftAt"]
            each = [winds_of(df, dict(zip(p.params, x))) for x in r["grid"]["sets"]]
            assert at is None and len({tuple(x) for x in each}) == 1 or at["columns"] == ["wind"] and [x[0] for x in at["of"]] == [", ".join(map(str, x)) for x in each], n
        if best:                                              # What if: a price between two winds is no price, and a table is asked as an input is
            x = df.iloc[g.randrange(len(df))]
            for col in [c for c in ("Kp", "_source") if c in df]:
                w = what_if(p, answer(p, q), q, col, x[col])
                of = df[(df[col] == x[col]) & ((df.over <= q["conditions"][0]["value"]) if q["conditions"] else True)]
                ok = [s for _, s in of.groupby([k for k in keys_of(q)]) if len(s) == winds_n(df, s, q)]
                assert (w["goal"] is None) == (not ok), (n, col, w["said"])
                if w["goal"] is None:
                    continue
                worst = [s.miss.max() if q["goal"]["direction"] == "min" else s.miss.min() for s in ok]
                assert w["goal"] == pytest.approx(min(worst) if q["goal"]["direction"] == "min" else max(worst)) or w["stands"] == "solid", (n, col)
                mine_, best_ = (winds_of(df, {k: data[k][i] for k in p.params}) for i in (w["set"], best["set"]))
                assert (w["apart"] is not None) == (mine_ != best_) and "_source" not in w["said"]["text"], (n, w)
                assert not w["apart"] or "costs" not in w["cost_said"]["text"] and f"measured at wind {', '.join(map(str, mine_))}, the best at wind {', '.join(map(str, best_))}" in w["cost_said"]["text"]
                seen.add("apart" if w["apart"] else "alike")
        if "options" in q:
            t = answer_tree(df, q)
            for x in t["children"]:
                b = x["best"]
                if b:
                    assert [(y["column"], y["at"]) for y in b["left"]] == [("wind", winds_of(df, {"_source": x["value"], **b["params"]}))], n
            seen.add("options")
        seen |= {"one" if one else "many", "mine" if mine else "star" if best else "none"}
    assert seen == {"no limit", "apart", "alike", "options", "one", "many", "mine", "star", "none"}, seen


def test_no_offer_over_cases_a_combination_was_not_run_in():
    """The second checker: across wind, "no setting meets the limits in every case", though none was run at more than one wind (not known,
    not "none"); a "Compromise" beside it; and Decide's #2 was another combination than Results' 2."""
    from app import sweep_decision
    from svcore.sweep.boss_picture import number
    from svcore.sweep.decision import decide
    from svcore.sweep.transfer import transfer_spec
    g = random.Random(11)
    seen = set()
    for n in range(60):
        winds, most = (0, 5, 10)[:g.randint(2, 3)], g.choice((1, 2, 3))
        d = [[a, b, w, g.randint(20, 300) / 7, g.randint(1, 20)] for a in range(4) for b in range(3) for w in g.sample(winds, min(len(winds), g.randint(1, most) if n % 4 else 3))]
        df = pd.DataFrame(d, columns=["a", "b", "wind", "miss", "over"])
        lim = g.choice((6, 12, 19))
        q = {"roles": {"a": "param", "b": "param", "wind": "hold", "miss": "output", "over": "output"}, "goal": {"column": "miss", "direction": "min"}, "conditions": [{"column": "over", "op": "<=", "value": lim}]}
        r = transfer_spec(df, q, {"columns": ["wind"]})
        x, e = decide(r), sweep_decision.spec(r, "en")
        scope = [r["grid"]["cases"][w]["value"] for w in x.D]
        ran = {s: dict(zip(y.wind, y.over <= lim)) for s, y in df.groupby(["a", "b"])}
        every = [s for s, y in ran.items() if all(w in y for w in scope)]
        maybe = [s for s, y in ran.items() if s not in every and all(y.get(w, True) for w in scope)]
        good = [s for s in every if all(ran[s][w] for w in scope)]
        assert (x.everywhere, x.open, x.safest is not None) == (len(every), len(maybe), bool(good) and bool(scope)), n
        said_ = BARE(sweep_decision.part(r, "en", figures=False))
        if len(scope) > 1:
            if not every:
                assert "Compromise" not in said_ and "loosen the limits" not in said_ and x.compromise is None and x.trade is None, said_
                seen.add("apart")
            elif not good and maybe:
                assert e["head"]["each"] or f"run in every case ({len(every)}) none meets the limits there; not run in all of them: {len(maybe)} more" in said_, said_
                seen.add("open")
            elif not good:
                assert e["head"]["each"] or "no combination meets the limits in every case" in said_, said_
                seen.add("none")
            else:
                seen.add("good")
        for y in re.findall(r"✓ ([\d.]+) \(", said_):
            assert y in {number(v) for v in df.miss}, (n, y)
        # one number, one combination: the page has Results' numbers
        c = conclusion(prepare(df, q), answer(prepare(df, q), q), q)
        whole = transfer_spec(df, q, {"whole": True})
        listed = sweep_decision.spec(whole, "en")["head"]["places"]
        assert (listed is None) == (c["state"] != "ok" or not any(y["stands"] for y in c["places"])), n
        assert listed is None or [(whole["grid"]["sets"][i], k) for i, k in listed] == [([y["values"]["a"], y["values"]["b"]], y["n"]) for y in c["places"] if not y["star"]], n
    assert seen == {"apart", "open", "none", "good"}, seen


def test_decide_and_the_whole_report_compare_only_what_was_measured_alike():
    """The third checker: *Decide* by the table's own column said "the best option: design_B (7.77)", measured with no wind, over design_C, measured
    at wind 5 - and the full report took it over. Decide by ANY column and every part of the report, over tables measured at one value of the
    assumption or at all: a best over several choices only where all were measured alike; else the best in each scenario, by the rows."""
    from app.sweep_transfer import markdown
    from svcore.sweep import QuestionError
    from svcore.sweep.boss_picture import number
    from svcore.sweep.missed import missed
    from svcore.sweep.options import answer_tree
    from svcore.sweep.transfer import transfer_spec
    from test_report_sweep_part import _expand

    from app.routes.sweep import _register
    g = random.Random(23)
    seen = set()
    for n in range(48):
        winds, one, limits, goals = (0, 5, 10)[:g.randint(2, 3)], n % 3 != 0, n % 4 < 2, 1 + (n // 4) % 2
        rows_ = []
        for k, f in enumerate(("design_A.csv", "design_B.csv", "design_C.csv")):
            its = [g.choice(winds)] if n % 5 else list(winds)                    # a table measured at one wind, or at several
            for a in range(3):
                for b in g.sample(range(4), 2):
                    for w in ([g.choice(its)] if one else winds):
                        rows_.append([f, a, b, w, 5 + w + g.randint(0, 300) / 70, g.randint(1, 20), g.randint(1, 90) / 7])
        df = pd.DataFrame(rows_, columns=["_source", "a", "b", "wind", "miss", "over", "time"])
        df.attrs["source"] = "_source"
        if df.wind.nunique() < 2:
            continue
        obj = [{"column": "miss", "direction": "min", "weight": 1}, {"column": "time", "direction": "min", "weight": 1}][:goals]
        q = {"roles": {"_source": "param", "a": "param", "b": "param", "wind": "hold", "miss": "output", "over": "output", "time": "output"},
             "goal": obj[0], "objectives": obj if goals > 1 else [], "conditions": [{"column": "over", "op": "<=", "value": 14}] if limits else []}
        ok = df.over <= 14 if limits else pd.Series(True, index=df.index)
        sets = df.assign(ok=ok).groupby(["_source", "a", "b"]).agg(ok=("ok", "all"), miss=("miss", "max"), at=("wind", lambda x: tuple(sorted(x)))).reset_index()
        for col in ("_source", "a", "b"):
            r = transfer_spec(df, q, {"columns": [col]})
            assert r["kind"] == "options", (n, col)
            text = BARE(markdown(r, "en", figures=False))
            ats = {x for x in sets["at"]}
            alike = len(ats) == 1
            assert "_source" not in text and ".csv" not in text, text
            assert limits or not re.search(r"meets? (the|every) limits?|within the limits", text), text
            shown_ = sets[sets.ok]
            p, a = prepare(df, q), None
            a = answer(p, q)
            alone = {x["at"]["wind"]: x["best"] for x in (missed(p, q, a["data"]["#holds"] == 1, "_source", always=True) or {"each": []})["each"]}       # (the headline's own best of each wind)
            assert goals == 1 or "miss, time" in text, text
            if r["apart"]:
                assert not alike and "The best option" not in text and r["bestOption"] is None and "worst case" not in text.lower(), (n, col, text)
                for o in r["options"]:                           # each cell: the best measured there, by the rows; ★ the least of its column
                    for e in o["each"]:
                        w = e["at"]["wind"]
                        mine = df[(df[col] == o["value"]) & (df.wind == w) & ok].miss
                        assert (e["goal"] is None) == mine.empty, (n, col, o["value"], w)
                        if goals == 1:
                            assert mine.empty or e["goal"] == pytest.approx(mine.min()), (n, col, o["value"], w)
                            assert e["star"] == (not mine.empty and mine.min() == pytest.approx(df[(df.wind == w) & ok].miss.min())), (n, col, o["value"], w)
                        elif e["star"]:                                          # several goals: the headline's best there, by all of them
                            assert {**e["params"], col: o["value"]} == alone[w]["params"], (n, col, w)
                        assert mine.empty or number(e["goal"])[:4] in text.replace(",", ""), text
                assert goals == 1 or [w for w in alone if alone[w]] == [w for w in alone if any(e["star"] and e["at"]["wind"] == w for x in r["options"] for e in x["each"])], (n, col)
                if col == "_source":                                             # ... and the design choices and *Each table at each wind* say the same
                    cells = {(x["table"], v["wind"]): (y["best"] or {}).get("goal") for x in conclusion(p, a, q)["by_table"]["rows"] for v, y in zip(conclusion(p, a, q)["by_table"]["values"], x["cells"])}
                    tree = answer_tree(df, q, {"column": "_source", "values": {str(v): {"params": []} for v in r["values"]}})["children"]
                    for o, k in zip(r["options"], tree):
                        assert [(e["goal"], e["star"], e["params"]) for e in o["each"]] == [(e["goal"], e["star"], e["params"]) for e in k["each"]], (n, o["value"])
                        assert all(cells[(o["value"], e["at"]["wind"])] == (None if e["goal"] is None else pytest.approx(e["goal"])) for e in o["each"]), (n, o["value"], cells)
                seen.add("apart")
            elif "The best option" in text:
                best = {v: x.miss.min() for v, x in shown_.groupby(col)}
                assert len({frozenset(x["at"]) for _, x in sets.groupby(col)}) == 1 and {len(x) for x in ats} == {len(set(df.wind))}, (n, col)
                assert goals > 1 or r["bestOption"] in [v for v, y in best.items() if y == pytest.approx(min(best.values()))], (n, col)
                assert r["bestOption"] == a["data"][col][int(np.nanargmin(a["data"]["#rank"]))] or goals == 1, (n, col)
                seen.add("best")
            else:
                assert shown_.empty, text
        # across the assumption itself: "none meets the limits in all of them" only of combinations that ran in all of them
        r = transfer_spec(df, q, {"columns": ["wind"]})
        text = BARE(markdown(r, "en", figures=False))
        whole = sets[sets["at"].map(len) == df.wind.nunique()]
        if whole.empty and goals == 1:                                                     # (several goals: each value's own best, nothing over them)
            assert "it is not known" in text and "worst case" not in text.lower(), text
            seen.add("not known")
        if n % 5 not in (0, 2):                                                               # (the whole report takes a second each)
            continue
        # the whole report: its Pareto front is one for each choice of winds, and nobody is asked for what the page may not say
        tid = _register(df, "", "t", 0)["id"]
        out = BARE(_expand({"table": {"id": tid, "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {},
                                      "columns": ["#rank", "a", "b", "#goal", "#holds"], "axes": ["a"], "decision": {}, "across": {"columns": ["_source"]},
                                      "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}}, ["top 4"])[0])
        assert "_source" not in out and "Traceback" not in out, out
        if not alike_all(sets, df):
            assert "The best option" not in out, out
            if goals > 1 and "The Pareto front" in out:
                part = out.split("The Pareto front", 1)[1].split("\n#", 1)[0]
                assert "measured at different wind" in part, part
                for w in {x for x in sets["at"] if len(x) == 1}:                         # nobody on a wind's front is beaten there
                    at = df[(df.wind == w[0]) & ok]
                    alone = at[at.apply(lambda x, w=w: sets[(sets._source == x._source) & (sets.a == x.a) & (sets.b == x.b)]["at"].iloc[0] == w, axis=1)]
                    front = [x for i, x in alone.iterrows() if not ((alone.miss <= x.miss) & (alone.time <= x.time) & ((alone.miss < x.miss) | (alone.time < x.time))).any()]
                    lines = [x for x in part.splitlines() if x.startswith("|") and f"| wind {w[0]} |" in x]
                    assert len(lines) == min(8, len(front)), (n, w, lines, front)
                seen.add("fronts")
    with pytest.raises(QuestionError):                                                     # too many values: said, never a raw error in a report
        transfer_spec(pd.DataFrame({"a": range(60), "wind": 0, "miss": range(60)}), {"roles": {"a": "param", "wind": "hold", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}}, {"columns": ["a"]})
    assert seen == {"apart", "best", "not known", "fronts"}, seen


def alike_all(sets, df):
    return {len(x) for x in sets["at"]} == {df.wind.nunique()}


def test_the_whole_report_is_made_in_every_state():
    """The fourth checker: one's own conclusion typed, nothing chosen, wind not used - and the study's part was one line, "⚠ sweep: 'bpMineBest'".
    Every state x a conclusion typed or not x chosen or not x both languages: the part is made, and names nothing by its code."""
    from test_report_sweep_part import _expand

    from app.routes.sweep import _register
    g, seen = random.Random(31), set()
    for n in range(48):
        role, limit, goals, mine, choose = ("hold", "ignore")[n % 2], (None, 14, 0)[n % 3], 1 + n // 2 % 2, "Take B." if n // 4 % 2 else "", n // 8 % 2
        many = n % 5                                                                   # tables measured at one wind each, or at all
        df = pd.DataFrame([[f, a, b, w, 5 + w + g.randint(0, 300) / 70, g.randint(1, 20), g.randint(1, 90) / 7] for k, f in enumerate(("design_A.csv", "design_B.csv"))
                           for a in range(3) for b in range(2) for w in ((0, 5) if many == 0 else [(0, 5)[(k + b) % 2]])], columns=["_source", "a", "b", "wind", "miss", "over", "time"])
        df.attrs["source"] = "_source"
        obj = [{"column": "miss", "direction": "min", "weight": 1}, {"column": "time", "direction": "min", "weight": 1}][:goals]
        q = {"roles": {"_source": "param", "a": "param", "b": "param", "wind": role, "miss": "output", "over": "output", "time": "output"}, "goal": obj[0],
             "objectives": obj if goals > 1 else [], "conditions": [] if limit is None else [{"column": "over", "op": "<=", "value": limit}]}
        r = df.iloc[g.randrange(len(df))]
        chosen = {"chosen": {"set": {"_source": r["_source"], "a": int(r.a), "b": int(r.b)}, "why": "calm"}} if choose else {}
        for lang in ("en", "he"):
            out = BARE(_expand({"table": {"id": _register(df, "", "t", 0)["id"], "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {}, "mine": mine,
                                          "columns": ["#rank", "a", "b", "#goal", "#holds"], "axes": ["a"], "decision": chosen, "across": {"columns": ["_source"]},
                                          "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}}, ["top 4"], lang)[0])
            text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", out)                                  # (a picture: what is said under it)
            assert "⚠" not in text and "_source" not in text and ".csv" not in text and not re.search(r"\b(cc|sv|bp|rv|tp)_?[A-Z]\w+", text), text
            assert (mine in out) and (limit is not None or not re.search(r"meets? (the|every) limits?|within the limits|בתוך (כל )?הגבולות", text)), (n, text)
        seen.add((role, limit, bool(mine), bool(choose)))
    assert len(seen) > 20, seen


def test_with_several_goals_every_place_shows_what_it_is_ranked_by():
    """The fourth checker: ranked by two goals, five places showed one - an unstarred 7.45 beside a star at 8.05, design_B's best 7.77 in *Details* and 6.3
    beside the picture, a diamond where the star was not, "costs nothing" by the first goal. One best in each wind, everywhere, with each goal's number."""
    from app import boss_file
    from app.sweep_transfer import markdown
    from svcore.sweep import boss_page
    from svcore.sweep.boss_picture import number
    from svcore.sweep.missed import missed
    from svcore.sweep.options import answer_tree
    from svcore.sweep.transfer import transfer_spec
    from test_report_sweep_part import _expand

    from app.routes.sweep import _register
    g, seen = random.Random(41), set()
    for n in range(24):
        role, even = ("hold", "ignore")[n % 3 == 2], n % 4 < 2
        df = pd.DataFrame([[f, a, b, (0, 5, 10)[g.randrange(3)] if n % 3 else (0, 5, 10)[k], 5 + g.randint(0, 300) / 70, g.randint(1, 20), g.randint(1, 90) / 7]
                           for k, f in enumerate(("design_A.csv", "design_B.csv", "design_C.csv")) for a in range(4) for b in range(3)], columns=["_source", "a", "b", "wind", "miss", "over", "time"])
        df.attrs["source"] = "_source"
        obj = [{"column": "miss", "direction": "min", "weight": 1}, {"column": "time", "direction": "min", "weight": 1 if even else 4}]
        q = {"roles": {"_source": "param", "a": "param", "b": "param", "wind": role, "miss": "output", "over": "output", "time": "output"}, "goal": obj[0], "objectives": obj,
             "conditions": [{"column": "over", "op": "<=", "value": 14}]}
        p = prepare(df, q)
        a = answer(p, q)
        c, d = conclusion(p, a, q), a["data"]
        first = {int(i) for i in np.flatnonzero(d["#first"])}
        assert not even or set(np.flatnonzero(d["#knee"])) == first, n                       # equal weights: "balanced" asks what the star asks
        html = BARE(boss_page.page(p, a, q, c, boss_file.words("en"), "en").html())
        out = BARE(_expand({"table": {"id": _register(df, "", "t", 0)["id"], "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {}, "columns": ["#rank"], "axes": ["a"], "decision": {},
                                      "include": {"plot": False, "map": False, "points": False, "contour": False, "table": False, "provenance": False}}}, ["top 4"])[0])
        front = [x for x in out.split("The Pareto front")[1].splitlines() if x.startswith("| ★")]
        nums = lambda i: f"miss {number(float(d['#goal'][i]))}, time {number(float(d['#obj1'][i]))}"                              # noqa: E731
        r = transfer_spec(df, q, {"columns": ["_source"]})
        tree = answer_tree(df, q, {"column": "_source", "values": {x: {"params": []} for x in sorted(set(df["_source"]))}})
        stars = {tuple(e["params"].values()) for o in r["options"] for e in o.get("each") or [] if e["star"]}
        assert "price" not in markdown(r, "en", figures=False).lower() or r["apart"], n
        if role == "hold":
            m = missed(p, q, d["#holds"] == 1, "_source")
            side = {x["at"]["wind"]: x["best"]["set"] for x in m["each"] if x["best"]}
            assert set(side.values()) == first and len(front) == len(side), (n, side, first)
            assert {(e["at"]["wind"], e["best"]["set"]) for t in m["by_table"] for e in t["each"] if e["star"]} == set(side.items()), n
            for x, t in zip(c["by_table"]["rows"], m["by_table"]):
                for v, cell in zip(c["by_table"]["values"], x["cells"]):
                    own = next((e["best"] for e in t["each"] if e["at"] == v), None)
                    assert (cell["best"] or {}).get("set") == (own or {}).get("set") and cell["star"] == (cell["best"] is not None and cell["best"]["set"] == side.get(v["wind"])), (n, v)
                    if cell["best"]:
                        assert [y["column"] for y in cell["best"]["goals"]] == ["miss", "time"] and f"best {nums(cell['best']['set'])}" in html, (n, html)
            assert stars == {tuple(p.df[["a", "b"]].iloc[p.first_row[i]]) for i in first}, n
            seen.add("each wind")
        else:
            i = c["best"]["set"]
            assert first == {i} and len(front) == 1 and f"time {number(float(d['#obj1'][i]))}" in html and f"time {number(float(d['#obj1'][i]))}" in out.split("How it was done")[0], (n, html, out)
            assert r["bestOption"] == df["_source"].iloc[p.first_row[i]] and tree["bestLeaf"] == f"_source={r['bestOption']}", n
            for x in tree["children"]:
                assert x["price"] is None or x["isBest"], (n, x)
                w = what_if(p, a, q, "_source", x["value"])
                assert (w.get("cost_said") or {}).get("code") in (None, "prefer_goals", "prefer_apart") and (w["cost_said"] is None or w["price"] is None), (n, w)
            seen.add("one best")
        # one of them chosen: its own number of each goal, on the page and in the report, and which table it is of
        k = sorted(np.flatnonzero(d["#holds"] == 1))[-1]
        own = {"set": {x: d[x][k].item() if hasattr(d[x][k], "item") else d[x][k] for x in p.params}, "why": "calm"}
        c2 = conclusion(p, a, {**q, "chosen": own})
        page = BARE(boss_page.page(p, a, {**q, "chosen": own}, c2, boss_file.words("en"), "en").html())
        assert f"time {number(float(d['#obj1'][k]))}" in page.split("Allowed")[0], page
    assert seen == {"each wind", "one best"}, seen
    # one goal, wind not used: what a table costs is told by both or by neither
    q = {**q, "objectives": [], "roles": {**q["roles"], "wind": "ignore"}}
    p = prepare(df, q)
    a = answer(p, q)
    for x in answer_tree(df, q, {"column": "_source", "values": {v: {"params": []} for v in sorted(set(df["_source"]))}})["children"]:
        w = what_if(p, a, q, "_source", x["value"])
        assert x["isBest"] or not x["best"] or (x["price"] is None) == (w["price"] is None) == bool(w["apart"]), (x["value"], x["price"], w)


def test_how_solid_it_is_is_one_answer_on_every_screen():
    """A checker's valve: the chart said "★ is good only at Gap = 40", the line over it "Not known whether it is solid"; Gap 50 breaks the limit and Gap 30 has no result. What
    is beside a combination, worked out from the rows: one that breaks the limit is enough; "not known" is only where what is missing could change the answer."""
    from app.boss_file import words
    from svcore.sweep import boss_page
    g = random.Random(3)
    seen = set()
    for n in range(80):
        A, B = [10, 20, 30, 40], [1, 2, 3]
        rows = {(a, b): (float("nan") if g.random() < .2 else float(g.randint(1, 20)), float("nan") if g.random() < .05 else round(g.uniform(1, 9), 3)) for a in A for b in B}
        df = pd.DataFrame([(a, b, *v) for (a, b), v in rows.items()], columns=["a", "b", "over", "cost"])
        lim = g.choice((8, 12, 16))
        q = {"roles": {"a": "param", "b": "param", "over": "output", "cost": "output"}, "goal": {"column": "cost", "direction": "min"}, "conditions": [{"column": "over", "op": "<=", "value": lim}]}
        p = prepare(df, q)
        ans = answer(p, q)
        c = conclusion(p, ans, q)

        def is_(k):
            over, cost = rows[k]
            return "bad" if over > lim else "?" if over != over or cost != cost else "good"
        names = {}
        for x in c["places"]:
            me = (x["values"]["a"], x["values"]["b"])
            line = {"a": [(v, me[1]) for v in A], "b": [(me[0], v) for v in B]}
            step = {i: [ks[j] for j in (ks.index(me) - 1, ks.index(me) + 1) if 0 <= j < len(ks)] for i, ks in line.items()}
            around = [is_(k) for ks in step.values() for k in ks]
            want = "solid" if set(around) == {"good"} else "single" if set(around) == {"bad"} else "edge" if "bad" in around else "unknown"
            assert x["stands"] == want, (n, me, around, x["said"]["text"])
            assert ("break" not in x["said"]["text"] and ("not run" in x["said"]["text"] or "without a result" in x["said"]["text"])) == (want == "unknown"), (n, x)
            assert x["short"]["text"] == x["said"]["text"].split(", the worst of them")[0] + ("." if ", the worst of them" in x["said"]["text"] else ""), (n, x)
            seen.add((want, "?" in around))
            names["★" if x["star"] else str(x["n"])] = (line, step, me)
        for t in (c["picture"] or {}).get("title") or []:
            line, step, me = names[str(t["args"]["n"]).replace("*", "★")]
            i = t["args"]["input"]
            beside, rest = [is_(k) for k in step[i]], [is_(k) for k in line[i] if k != me]
            assert {"pic_stays": set(beside) == {"good"}, "pic_only": set(rest) == {"bad"}, "pic_alone": set(beside) == {"bad"}}[t["code"]], (n, t["text"], beside, rest)
        if c["places"] and n % 8 == 0:                         # ... and the page for the boss says it so too
            html = BARE(re.sub(r"<[^>]+>", " ", boss_page.page(p, ans, q, c, words("en"), "en").html()))
            assert c["places"][0]["short"]["text"] in html, (n, html[:1500])
    assert seen >= {("solid", False), ("edge", True), ("edge", False), ("unknown", True)}, seen


def _how_far(rows, limits):
    """Of one combination's rows: the largest share of its limit by which one is broken - None: a result it needs is not there."""
    far = 0.0
    for c, op, lim in limits:
        v = [r[c] for r in rows]
        if any(x != x for x in v):
            return None
        off = max(v) - lim if op == "<=" else lim - min(v)
        far = max(far, off / (abs(lim) or 1.0))
    return far


def test_the_closest_is_the_first_of_the_closest_everywhere():
    """A checker's limit nothing met: the headline named the combination of overshoot 7, "The closest 5" beside it began with the cheapest, of 17. The headline, the list,
    the design choices and the report have one order (svcore/sweep/nearest.py), held here against one worked out from the rows."""
    from test_report_sweep_part import _expand

    from app.routes import sweep as routes
    from svcore.sweep.options import answer_tree
    g = random.Random(11)
    seen = 0
    for n in range(60):
        winds = g.choice(([0], [0, 5]))
        rows = [[m, a, w, float(g.randint(20, 60)), round(g.uniform(.1, 5), 2), float(g.randint(20, 60)) if g.random() > .06 else float("nan")]
                for m in ("soft", "hard") for a in (1, 2, 3) for w in winds]
        df = pd.DataFrame(rows, columns=["mode", "a", "wind", "over", "cost", "peak"])
        limits = [("over", "<=", g.choice((5, 10, 18))), *([("peak", g.choice(("<=", ">=")), 0)] if g.random() < .5 else [])]
        limits = [(c, op, 70 if op == ">=" else lim or 12) for c, op, lim in limits]
        way = g.choice(("min", "max"))
        q = {"roles": {"mode": "param", "a": "param", "wind": "hold", "over": "output", "cost": "output", "peak": "output"}, "goal": {"column": "cost", "direction": way},
             "conditions": [{"column": c, "op": op, "value": lim} for c, op, lim in limits]}
        p = prepare(df, q)
        a = answer(p, q)
        c = conclusion(p, a, q)
        far = {}
        for k, x in df.groupby(["mode", "a"]):
            d = _how_far([r for _, r in x.iterrows()], limits)
            if d is not None:
                y = x.cost.max() if way == "min" else -x.cost.min()
                far[k] = (round(d, 9), y)
        if not far or c["state"] != "none_holds" and c["head"]["state"] != "none_holds":
            continue
        want = [k for k, _ in sorted(far.items(), key=lambda x: x[1])]
        got = [(a["data"]["mode"][i], int(a["data"]["a"][i])) for i in c["closest"]["order"]]
        assert got == want and got[0] == (c["closest"]["values"]["mode"], c["closest"]["values"]["a"]), (n, got, want)
        said_ = next(x["text"] for x in lines_text(c) if "closest" in x["text"])
        assert f"mode = {want[0][0]}, a = {want[0][1]}" in said_, (n, said_)
        t = answer_tree(df, q, {"column": "mode", "values": {"soft": {"params": []}, "hard": {"params": []}}})
        for x in t["children"]:
            its = [k for k in want if k[0] == x["value"]]
            assert (x["closest"] or {"params": {"a": None}})["params"]["a"] == (its[0][1] if its else None), (n, x["value"], x["closest"])
        if n % 6 == 0:
            tid = routes._register(df, "", "t", 0.0)["id"]
            out = _expand({"table": {"id": tid, "question": q, "title": "t", "sections": [], "summary": [], "ready": True, "labels": {}, "columns": ["#rank", "mode", "a", "#goal"], "axes": ["a"], "decision": {},
                                     "include": {"plot": False, "map": False, "points": False, "contour": False, "table": True, "provenance": False}}}, ["top 3"])[0]
            first = re.search(r"^\| 1 \| ([^|]+) \| ([^|]+) \|", out, re.M)
            assert first and first[1].strip() == want[0][0] and first[2].strip() == str(want[0][1]), (n, want[0], out[:3000])
        seen += 1
    assert seen > 30


def lines_text(c):
    return [y for x in c["head"]["lines"] for y in x["parts"]]


def test_a_bound_counts_for_the_limit_also_where_it_is_the_goal(tmp_path):
    """"<0.07" meets "at most 0.1" whatever it is, also where that column is made as small as possible: the headline said that nothing meets the limit. How
    small it is nobody knows, so it has no rank - and that is said. 450 random tables, goal and limit on one column and on two, against a count of their own."""
    import random
    seen = {"same": 0, "unranked": 0, "none ranked": 0, "bound in a known worst": 0}
    for seed in range(450):
        g = random.Random(seed)
        n_h, up = g.choice([1, 1, 2, 3]), g.random() < .3
        on, goal = g.choice([("res", "res"), ("res", "cost"), ("cost", "res"), ("res", "res")])
        lim = g.choice([.1, .2])
        rows, want = [], {}
        for a in (1, 2, 3):
            for b in ((1, 2) if g.random() < .7 else (1,)):
                cells = []
                for h in range(n_h):
                    x = round(g.uniform(.01, .35), 3)
                    b_ = round(g.uniform(.02, .15), 2)
                    res = g.choice([str(x), str(x), str(x), f"<{b_}" if not up else f">{round(b_ * 2, 2)}"])
                    cost = round(g.uniform(.02, .3), 3)
                    rows.append((a, b, h, res, cost))
                    cells.append({"res": res, "cost": str(cost)})
                want[(a, b)] = cells
        if sum(r[3][0] in "<>" for r in rows) > .3 * len(rows):
            continue
        way = "max" if up else "min"

        def verdict(c):                                    # True, False, or None: nobody can say
            v = float(c.lstrip("<>"))
            if c[0] == "<":
                return True if v <= lim else None
            if c[0] == ">":
                return False if v >= lim else None
            return v <= lim
        state, value = {}, {}
        for k, cells in want.items():
            vs = [verdict(c[on]) for c in cells]
            state[k] = "fails" if False in vs else "open" if None in vs else "holds"
            exact_ = [float(c[goal]) for c in cells if c[goal][0] not in "<>"]
            worst = (min if up else max)(exact_) if exact_ else None
            for c in cells:                                # (a bound changes the worst only when it may lie beyond it)
                if c[goal][0] in "<>":
                    v = float(c[goal][1:])
                    if worst is not None and (c[goal][0] == "<" and not up and v <= worst or c[goal][0] == ">" and up and v >= worst):
                        seen["bound in a known worst"] += 1
                    else:
                        worst = None
                        break
            value[k] = worst
        (tmp_path / "t.csv").write_text("a,b,h,res,cost\n" + "".join(",".join(map(str, r)) + "\n" for r in rows))
        df = sweep.read_table(str(tmp_path / "t.csv"), use_cache=False)
        q = {"roles": {"a": "param", "b": "param", "h": "hold", "res": "output", "cost": "output"}, "conditions": [{"column": on, "op": "<=", "value": lim, "mode": "all"}],
             "goal": {"column": goal, "direction": way}, "objectives": [{"column": goal, "direction": way, "weight": 1}]}
        if not df.attrs.get("bounds"):
            continue
        p = sweep.prepare(df, q)
        an = sweep.answer(p, q)
        c = conclusion(p, an, q)
        meet = [k for k, s in state.items() if s == "holds"]
        ranked = {k: value[k] for k in meet if value[k] is not None}
        about = (seed, on, goal, way, lim, rows)
        assert an["counts"]["holding"] == len(meet), about
        assert (c["best"] or {}).get("goal") == ((max if up else min)(ranked.values()) if ranked else None), about
        head = c["head"]
        said_ = " ".join([head["title"]["text"], *(x["text"] for x in head["lines"]), *(x["text"] for x in head["notes"])])
        seen["same"] += on == goal
        if meet:
            assert not said_.startswith("No combination"), about
            left = len(meet) - len(ranked)
            if left and ranked:
                seen["unranked"] += 1
                assert f"{left} that meet" in said_ or left == 1 and "1 that meets" in said_, (said_, about)
            if not ranked:
                seen["none ranked"] += 1
                assert head["state"] == "unranked" and str(len(meet)) in head["title"]["text"], (said_, about)
    assert min(seen.values()) >= 5, seen


def _sentences(x):
    if isinstance(x, dict):
        return ([x] if "code" in x and isinstance(x.get("text"), str) else []) + [y for v in x.values() for y in _sentences(v)]
    return [y for v in x for y in _sentences(v)] if isinstance(x, list) else []


def test_a_choice_that_breaks_the_limit_is_never_called_good():
    """"The chosen one does not meet the limit now", and under it "✓ is good only at Druck = 3": every sentence about a choice, over random tables and random choices."""
    from app.boss_file import words
    from svcore.sweep import boss_page
    failed = 0
    for seed in range(60):
        g = random.Random(seed)
        rows = [{"a": a, "b": b, "y": round(g.uniform(0, 10), 2)} for a in range(g.choice([2, 3, 4])) for b in range(g.choice([1, 2, 3]))]
        df = pd.DataFrame(rows)
        pick, lim = g.choice(rows), g.choice([-1, 3, 6])
        q = {"roles": {"a": "param", "b": "param", "y": "output"}, "conditions": [{"column": "y", "op": "<=", "value": lim, "mode": "all"}], "goal": {"column": "y", "direction": g.choice(["min", "max"])},
             "chosen": {"set": {"a": pick["a"], "b": pick["b"]}, "why": "it is cheap"}}
        p = prepare(df, q)
        an = answer(p, q)
        c = conclusion(p, an, q)
        now = c["chosen"]["now"]
        assert now["holds"] == (pick["y"] <= lim)
        if now["holds"]:
            continue
        failed += 1
        said_ = [x["text"] for x in _sentences({"chosen": c["chosen"], "head": c["head"], "picture": c["picture"]})] + [boss_page.page(p, an, q, c, words("en"), "en").html()]
        for x in said_:
            assert not re.search(r"✓ (is good|stays good)|(^|\W)Solid: all|On a single value: |Sensitive: ", x) or "★" in x[:3], (seed, x[:300])
        assert now["stands"] == "fails" and c["chosen"]["state"] == "counted" and c["head"]["mark"] == "chosen", (seed, now)
    assert failed > 20


def test_the_marks_of_the_picture_are_the_sentences_own(monkeypatch):
    """"We choose flow 10: 1135", and the picture's "✓ 1058" on the closest one, at 12.5. Random tables, limits that some or none meet, any combination chosen: the
    picture's ✓ and ★ stand where the sentence says, with its number."""
    from app.boss_file import words
    from svcore.sweep import boss_page, boss_picture
    drawn = []
    real = boss_picture.draw_xy
    monkeypatch.setattr(boss_picture, "draw_xy", lambda p, *a: drawn.append(p) or real(p, *a))
    seen = {"none met": 0, "chosen is the closest": 0, "chosen is the best": 0}
    for seed in range(150):
        g = random.Random(seed)
        rows = [{"a": a, "b": b, "y": round(g.uniform(1, 10), 2)} for a in range(g.choice([2, 3, 4])) for b in range(g.choice([1, 2]))]
        pick, way = g.choice([*rows, None]), g.choice(["min", "max"])
        q = {"roles": {"a": "param", "b": "param", "y": "output"}, "goal": {"column": "y", "direction": way},
             "conditions": [{"column": "y", "op": "<=" if way == "min" else ">=", "value": g.choice([.5, 5, 9] if way == "min" else [11, 5, 2]), "mode": "all"}] if g.random() < .85 else [],
             **({"chosen": {"set": {"a": pick["a"], "b": pick["b"]}, "why": "w"}} if pick else {})}
        p = prepare(pd.DataFrame(rows), q)
        an = answer(p, q)
        c = conclusion(p, an, q)
        drawn.clear()
        boss_page.page(p, an, q, c, words("en"), "en").html()
        if not drawn:
            continue
        marks, now, best = drawn[0].marks, c["chosen"] and c["chosen"]["now"], c["best"]
        mine = [m for m in marks if m.kind == "check" or m.text.startswith("✓")]
        about = (seed, q, [(m.kind, m.x, m.y, m.text) for m in marks])
        assert len(mine) == (1 if pick else 0), about
        if pick:
            assert mine[0].y == pytest.approx(pick["y"]) and mine[0].text.removeprefix("✓ ") == f"{pick['y']:g}" and mine[0].x in (pick["a"], pick["b"]), about
            near = c["closest"]
            seen["chosen is the closest"] += bool(near and near["set"] == now["set"])
            seen["chosen is the best"] += bool(best and best["set"] == now["set"])
        for m in marks:
            if m.kind == "star":
                assert best and m.y == pytest.approx(best["goal"]), about
            if m.kind == "open":
                assert c["closest"] and m.y == pytest.approx(an["data"]["#goal"][c["closest"]["set"]]), about
        seen["none met"] += not best
    assert min(seen.values()) >= 5, seen


def test_beside_a_bound_is_run_and_may_be_better():
    """"None of the 3 one step away was run": all three were - 5.1, 4.2 and "<1", which is surely better than the star's 2."""
    def of(cells, way="min", limit=None, chosen=None):
        df = pd.DataFrame([{"a": a, "b": b, "y": x} for (a, b), x in cells.items()])
        at = [[i, x[0], float(x[1:])] for i, x in enumerate(df["y"]) if isinstance(x, str)]
        df["y"] = [np.nan if isinstance(x, str) else x for x in df["y"]]
        df.attrs["bounds"] = {"y": at}
        q = {"roles": {"a": "param", "b": "param", "y": "output"}, "goal": {"column": "y", "direction": way}, "conditions": [{"column": "y", "op": limit[0], "value": limit[1], "mode": "all"}] if limit else [],
             **({"chosen": {"set": {"a": chosen[0], "b": chosen[1]}, "why": "w"}} if chosen else {})}
        p = prepare(df, q)
        return conclusion(p, answer(p, q), q)
    base = {(1, 1): 5.1, (1, 2): 2.0, (1, 3): "<1", (2, 1): 4.8, (2, 2): 4.2, (2, 3): 3.3}
    text = lambda c: " ".join([c["head"]["title"]["text"], *(x["text"] for x in c["head"]["lines"]), *(x["text"] for x in c["head"]["notes"]), (c["chosen"] or {"said": {"text": ""}})["said"]["text"]])     # noqa: E731
    c = of(base)
    assert "was run" not in text(c).replace("were run", "") and "3 of the 3 one step away were run" in text(c) and "below 1" in text(c), text(c)
    assert "is better than ★" in text(c), text(c)                  # (whatever it is, it is under 2)
    assert "may be better than ★" in text(of({**base, (1, 3): "<4"})), text(of({**base, (1, 3): "<4"}))
    for worse in (">3", ">2"):
        assert "better than ★" not in text(of({**base, (1, 3): worse})), worse
    assert "may be better than ★" in text(of({**base, (1, 3): ">1"}))
    assert "is better than ★" in text(of({**base, (1, 1): ">9"}, "max")) and "may be better" in text(of({**base, (1, 1): "<9"}, "max"))
    assert "is better than ★" in text(of(base, limit=("<=", 6)))      # (a limit it meets changes nothing of that)
    c = of(base, chosen=(1, 2))                                      # the chosen one is the star: not "nothing is better"
    assert "Nothing found since is better" not in text(c) and "also the best" not in text(c) and "better" in text(c), text(c)


def test_the_places_are_numbered_as_the_ranking_is():
    """The list beside the picture called 82.67 the third and 86.2 the fourth; the ranking the other way round."""
    moved = 0
    for seed in range(120):
        g = random.Random(seed)
        df = pd.DataFrame([{"a": a, "b": b, "y": round(g.uniform(0, 10), 2)} for a in range(5) for b in range(4)])
        q = {"roles": {"a": "param", "b": "param", "y": "output"}, "goal": {"column": "y", "direction": "min"}, "conditions": [{"column": "y", "op": "<=", "value": 5, "mode": "all"}]}
        p = prepare(df, q)
        c = conclusion(p, answer(p, q), q)
        ranks = [x["rank"] for x in c["places"]]
        assert ranks == sorted(ranks) and [x["n"] for x in c["places"]] == list(range(1, len(ranks) + 1)), (seed, ranks)
        moved += c["lead"] is not None
    assert moved > 10
