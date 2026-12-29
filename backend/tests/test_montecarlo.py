"""MC (owner, 2026-12-21): Monte Carlo in a study - the runs expanded by the seeds (the same seeds for every set), each
set's samples in one scenario judged first (the statistic, the chance constraint) and then across the scenarios as
always, the same in the study's ranking and the Results screen, the leaders' intervals and the paired comparison,
more samples for the leaders only (adaptive), the seed column guessed; a study without the block unchanged."""
import json

import numpy as np
import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import loop, montecarlo, next_sets, run_pool, scenarios, sweeps_common
from svcore import study as S
from svcore.sweep import columns, evaluate

WINDS = [0, 5]


def _study(tmp, rows=None, mc=None, start=True, constraints=None, sense="min", aggregate=None, **nxt):
    """One table: parameters a, b; scenario wind (2 values); output y; a `monte_carlo` block when given."""
    t = {"id": "T1", "paths": ["runs.csv"], "roles": {"wind": "scenario", "y": "output"},
         "objective": {"expr": "y", "sense": sense}, "constraints": constraints or []}
    if aggregate:
        t["aggregate"] = aggregate
    d = {"version": 1, "name": "mc", "tables": [t], "shared": [{"name": "a"}, {"name": "b"}],
         "search": {"params": {"a": {"text": "0:1:4", "min": 0, "max": 4, "step": 1},
                               "b": {"text": "0:1:3", "min": 0, "max": 3, "step": 1}}},
         "next": {"batch": 4, **nxt}}
    if start:
        d["start"] = {"grid": 2, "scenarios": {"T1": {"wind": WINDS}}}
    if mc is not None:
        d["monte_carlo"] = mc
    if rows is not None:
        pd.DataFrame(rows).to_csv(tmp / "runs.csv", index=False)
    p = tmp / "mc.svstudy.json"
    p.write_text(json.dumps(d))
    return str(p)


def _noise(seed):
    return float(np.random.default_rng(int(seed)).normal())


def _rows(sets, seeds, spread=1.0, f=None):
    """Each set in each wind with each seed: y = the set's mean + wind / 10 + noise(seed) x spread."""
    f = f or (lambda a, b: (a - 2) ** 2 + b)
    return [{"a": a, "b": b, "wind": w, "seed": s, "y": f(a, b) + w / 10 + spread * _noise(s)}
            for a, b in sets for w in WINDS for s in seeds]


# ------------------------------------------------------------------ the block

def test_the_block_read_leniently():
    st = montecarlo.from_block({"count": 5, "seeds": "1:3", "statistic": "p90"})
    assert st.seeds == [1, 2, 3, 4, 5] and all(type(x) is int for x in st.seeds)      # a short list goes on
    assert st.chance == 0.9 and st.mode == "per_run" and st.column == "seed" and st.adaptive is None
    assert montecarlo.from_block({"seeds": "10, 20.0, 20, 30"}).seeds == [10, 20, 30]          # count = the seeds typed
    assert montecarlo.from_block({"count": "x", "statistic": "nope", "mode": "?"}).count == montecarlo.DEFAULT_COUNT
    assert montecarlo.from_block({"count": 0}) is None and montecarlo.from_block({"enabled": False}) is None
    assert montecarlo.from_block(None) is None
    ad = montecarlo.from_block({"count": 20, "adaptive": {"top": 3}}).adaptive
    assert (ad.top, ad.up_to, ad.step) == (3, 100, 20)
    assert montecarlo.from_block({"count": 4, "statistic": "worst", "chance": 0.75}).chance == 0.75


# ------------------------------------------------------------------ proposing

def test_per_run_expands_every_set_and_scenario_by_the_same_seeds(tmp_path):
    s = S.load(_study(tmp_path, mc={"count": 3, "seeds": "7:9"}))
    assert run_pool.scenario_combos(s) == 2 * 3                     # the pool, the preview and max_runs count it
    r = loop.propose(s)                                             # round 1: 2 x 2 sets x 2 winds x 3 seeds
    assert r["runs"] == 24
    rnd = S.load(s.path).history[-1]
    per = {}
    for p in rnd.proposals:
        per.setdefault((p.values["a"], p.values["b"], p.values["wind"]), []).append(p.values["seed"])
        assert type(p.values["seed"]) is int
    assert len(per) == 8 and all(v == [7, 8, 9] for v in per.values())
    assert len({p.run_id for p in rnd.proposals}) == 24              # each sample its own run
    assert rnd.extra["monte_carlo"] == {"mode": "per_run", "seeds": 3}
    assert montecarlo.placeholders(montecarlo.settings(s), rnd.proposals[1]) == {"seed": 8, "mc_index": 2, "mc_count": 3}
    assert montecarlo.placeholders(montecarlo.settings(s), {"seed": 10}) == {"seed": 10, "mc_index": 4, "mc_count": 3}
    assert montecarlo.placeholders(montecarlo.settings(s), None) == {"mc_count": 3}


def test_inside_runs_once_and_says_the_count(tmp_path):
    s = S.load(_study(tmp_path, mc={"count": 50, "mode": "inside", "seeds": "100"}))
    assert run_pool.scenario_combos(s) == 2
    loop.propose(s)
    rnd = S.load(s.path).history[-1]
    assert len(rnd.proposals) == 8 and "seed" not in rnd.proposals[0].values
    assert montecarlo.placeholders(montecarlo.settings(s), rnd.proposals[0]) == {"seed": 100, "mc_count": 50}
    rows = pd.DataFrame({"y": [1.0, 2.0, 3.0]})
    assert montecarlo.label_samples(rows, montecarlo.settings(s))["seed"].tolist() == [1, 2, 3]
    two = pd.DataFrame({"run_id": ["r1", "r2", "r1", "r2", "r1"], "y": range(5)})
    assert montecarlo.label_samples(two, montecarlo.settings(s))["seed"].tolist() == [1, 1, 2, 2, 3]
    assert montecarlo.placeholders(montecarlo.settings(s), None) == {"seed": 100, "mc_count": 50}


def test_near_the_best_expands_too(tmp_path):
    path = _study(tmp_path, _rows([(0, 0), (2, 1), (4, 3)], [1, 2]), mc={"count": 2})
    r = next_sets.next_runs(S.load(path))
    seeds = {}
    for x in r["runs"]:
        seeds.setdefault((x["values"]["a"], x["values"]["b"]), set()).add(x["values"]["seed"])
    assert r["runs"] and all(v == {1, 2} for v in seeds.values())
    assert len({x["run_id"] for x in r["runs"]}) == len(r["runs"])


def test_a_study_without_the_block_proposes_byte_for_byte_as_before(tmp_path, monkeypatch):
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()
    pa, pb = _study(a), _study(b)
    loop.propose(S.load(pa))
    # the same study with Monte Carlo's expansion taken away (as before this round): identical files
    monkeypatch.setattr(montecarlo, "expand", lambda combos, st: combos)
    monkeypatch.setattr(montecarlo, "settings", lambda s: None)
    loop.propose(S.load(pb))
    da, db = json.load(open(pa)), json.load(open(pb))
    for d in (da, db):
        d["history"][0].pop("date")
    assert da == db and "monte_carlo" not in da["history"][0]


# ------------------------------------------------------------------ judging

def _best(path):
    return sweeps_common.rank(S.load(path))


def test_the_statistic_then_the_scenarios(tmp_path):
    """mean over the seeds in each wind, then the worst wind - the values checked by hand."""
    seeds = list(range(1, 11))
    path = _study(tmp_path, _rows([(2, 0), (1, 1)], seeds), mc={"count": 10})
    r = _best(path)
    noise = np.mean([_noise(x) for x in seeds])
    best = r["rows"][0]
    assert best["values"] == {"a": 2, "b": 0}
    assert best["score"] == pytest.approx(0 + 0.5 + noise)            # the worse wind (5) of the two means
    assert best["tables"][0]["samples"] == 10 and best["tables"][0]["covered"] == 2 == best["tables"][0]["combos"]
    assert len(best["tables"][0]["runs"]) == 20                       # every sample's row listed


@pytest.mark.parametrize("sense", ["min", "max"])
def test_p90_is_the_pessimistic_side_for_either_goal(tmp_path, sense):
    seeds = list(range(1, 21))
    path = _study(tmp_path, _rows([(2, 0)], seeds), mc={"count": 20, "statistic": "p90"}, sense=sense)
    r = _best(path)
    ys = np.array([_noise(x) for x in seeds]) + 0.5                   # wind 5: the worst for min; wind 0 for max
    want = np.quantile(ys, 0.9) if sense == "min" else np.quantile(ys - 0.5, 0.1)
    assert r["rows"][0]["score"] == pytest.approx(want)


def test_a_condition_is_a_chance_constraint(tmp_path):
    """y < 1.5 in at least half of the samples (mean) holds where the worst sample would fail; worst asks for all."""
    seeds = list(range(1, 11))
    rows = _rows([(2, 0)], seeds, spread=0.0)
    for r in rows:
        if r["seed"] <= 3:                    # three of ten samples break the limit
            r["y"] = 9.0
    for stat, holds in (("mean", True), ("median", True), ("p90", False), ("worst", False)):
        path = _study(tmp_path, rows, mc={"count": 10, "statistic": stat}, constraints=["y < 1.5"])
        row = _best(path)["rows"][0]
        assert row["feasible"] is holds, stat
        if not holds:
            assert row["tables"][0]["failed"]["constraint"] == "y < 1.5"
    path = _study(tmp_path, rows, mc={"count": 10, "statistic": "worst", "chance": 0.7}, constraints=["y < 1.5"])
    assert _best(path)["rows"][0]["feasible"]                         # 7 of 10 pass: the chance asked for


def test_worst_across_the_scenarios_is_unchanged(tmp_path):
    """One sample per scenario cell: the same answer as a study with no Monte Carlo at all."""
    rows = _rows([(2, 0), (1, 1), (4, 3)], [1])
    a = _best(_study(tmp_path, rows))
    b = _best(_study(tmp_path, rows, mc={"count": 1, "seeds": "1"}))
    assert [x["values"] for x in a["rows"]] == [x["values"] for x in b["rows"]]
    assert [x["score"] for x in a["rows"]] == pytest.approx([x["score"] for x in b["rows"]])


def test_inside_rows_without_a_seed_column_are_the_samples(tmp_path):
    """inside: several rows per run (one per sample), no seed column - judged by their order, as per_run with seeds."""
    seeds = list(range(1, 11))
    rows = _rows([(2, 0), (1, 1)], seeds)
    with_seed = _best(_study(tmp_path, rows, mc={"count": 10, "statistic": "median"}))
    for r in rows:
        r["run_id"] = f"{r['a']}-{r['b']}-{r['wind']}"
        del r["seed"]
    inside = _best(_study(tmp_path, rows, mc={"count": 10, "statistic": "median", "mode": "inside"}))
    assert [x["score"] for x in inside["rows"]] == pytest.approx([x["score"] for x in with_seed["rows"]])
    assert inside["rows"][0]["tables"][0]["samples"] == 10
    assert inside["monteCarlo"]["compare"]["n"] == 10


def test_rank_and_the_results_screen_agree(tmp_path):
    """The same table judged by the study (rank) and by Results (evaluate): the same score per set, the same sets hold."""
    seeds = list(range(1, 13))
    sets = [(a, b) for a in range(5) for b in range(3)]
    rows = _rows(sets, seeds, spread=0.8)
    for stat in ("mean", "p90", "worst"):
        path = _study(tmp_path, rows, mc={"count": 12, "statistic": stat}, constraints=["y <= 4"], aggregate="mean")
        r = _best(path)
        df = pd.DataFrame(rows)
        q = {"roles": {"a": "param", "b": "param", "wind": "hold", "seed": "mc_seed", "y": "output"},
             "goal": {"column": "y", "direction": "min", "judge": "mean"},
             "conditions": [{"column": "y", "op": "<=", "value": 4}], "monteCarlo": {"statistic": stat}}
        p = evaluate.prepare(df, q)
        ans = evaluate.answer(p, q)
        holds = ans["data"]["#holds"].astype(bool)
        goal = ans["data"]["#goal"]
        by = {(int(x), int(y)): (bool(h), g) for x, y, h, g in zip(ans["data"]["a"], ans["data"]["b"], holds, goal)}
        for row in r["rows"]:
            h, g = by[(row["values"]["a"], row["values"]["b"])]
            assert row["feasible"] is h, (stat, row["values"])
            if h:
                assert row["score"] == pytest.approx(g), (stat, row["values"])


def test_results_judges_by_the_chance_with_a_seed_role():
    """Results: a seed column (role mc_seed) makes the samples of a set in one scenario one judged cell."""
    df = pd.DataFrame(_rows([(2, 0)], list(range(1, 11)), spread=0.0))
    df.loc[df["seed"] <= 3, "y"] = 9.0
    base = {"roles": {"a": "param", "b": "param", "wind": "hold", "seed": "mc_seed", "y": "output"},
            "conditions": [{"column": "y", "op": "<", "value": 1.5}]}
    ans = evaluate.answer(evaluate.prepare(df, base), base)            # mean by default: 7 of 10 pass
    assert ans["data"]["#holds"][0] == 1 and ans["data"]["#c0.passed"][0] == 2
    q = {**base, "monteCarlo": {"statistic": "worst"}}
    assert evaluate.answer(evaluate.prepare(df, q), q)["data"]["#holds"][0] == 0
    plain = {**base, "roles": {**base["roles"], "seed": "hold"}}          # as before: each seed a scenario
    assert evaluate.answer(evaluate.prepare(df, plain), plain)["data"]["#holds"][0] == 0


# ------------------------------------------------------------------ confidence

def _samples(js, seeds=None):
    js = np.atleast_2d(np.asarray(js, float))
    seeds = seeds if seeds is not None else list(range(1, js.shape[1] + 1))
    cid = np.repeat(np.arange(js.shape[0]), js.shape[1])
    return [montecarlo.samples_of(cid, np.tile(seeds, js.shape[0]), js.ravel(), "worst")]


def test_paired_ci():
    rng = np.random.default_rng(5)
    common = rng.normal(size=30) * 3                       # the seeds' own effect, shared by both sets (CRN)
    a = _samples(common)
    same = montecarlo.paired_ci(a, _samples(common), "mean")
    assert same["verdict"] == "cannot_tell" and same["ci_low"] == pytest.approx(0) and same["n"] == 30
    gap = montecarlo.paired_ci(_samples(common - 0.2), a, "mean")       # a small gap, clear because it is paired
    assert gap["verdict"] == "better" and gap["ci_high"] < 0
    assert montecarlo.paired_ci(_samples(common - 0.2), a, "mean") == gap                       # deterministic
    noisy = montecarlo.paired_ci(_samples(common - 0.2 + rng.normal(size=30) * 3), a, "mean")
    assert noisy["verdict"] == "cannot_tell"                                                # unpaired noise hides it
    assert montecarlo.paired_ci(_samples(common[:8]), _samples(common[:8]), "mean")["verdict"] == "too_few"
    assert montecarlo.paired_ci(_samples(common[:15]), _samples(common[:15] + 1), "p90")["verdict"] == "too_few"
    # pairs only on the seeds both have
    part = montecarlo.paired_ci(_samples(common[:20]), _samples(common[5:], seeds=list(range(6, 31))), "mean")
    assert part["n"] == 15


def test_rank_says_the_interval_and_the_verdict(tmp_path):
    seeds = list(range(1, 21))
    f = lambda a, b: 0.0 if (a, b) == (2, 0) else 0.3 if (a, b) == (1, 1) else 5.0      # noqa: E731
    r = _best(_study(tmp_path, _rows([(2, 0), (1, 1), (4, 3)], seeds, f=f), mc={"count": 20}))
    mc = r["monteCarlo"]
    assert mc["statistic"] == "mean" and mc["count"] == 20
    cmp = mc["compare"]
    assert cmp["best"] == {"a": 2, "b": 0} and cmp["runner_up"] == {"a": 1, "b": 1}
    assert cmp["verdict"] == "better" and cmp["ci_low"] == pytest.approx(-0.3) == cmp["ci_high"] and cmp["n"] == 20
    assert r["rows"][0]["mc"]["n"] == 20 and r["rows"][0]["mc"]["ci_low"] <= r["rows"][0]["score"] <= r["rows"][0]["mc"]["ci_high"]
    assert "better than the runner-up with 95 % confidence" in montecarlo.verdict_text(cmp, "mean")
    plain = _best(_study(tmp_path, [x for x in _rows([(2, 0)], [1])]))
    assert "monteCarlo" not in plain and "mc" not in plain["rows"][0]


# ------------------------------------------------------------------ the seed column

def test_a_seed_column_is_guessed_as_the_monte_carlo_seed():
    df = pd.DataFrame({"kp": np.repeat([1.0, 2.0, 3.0], 20), "Seed": np.tile(np.arange(20), 3),
                       "y": np.random.default_rng(1).normal(size=60)})
    roles = {c["name"]: c["role"] for c in columns.describe(df)}
    assert roles["Seed"] == "mc_seed" and roles["kp"] == "param"
    for name in ("mc", "MC_index", "iteration"):
        assert {c["name"]: c["role"] for c in columns.describe(df.rename(columns={"Seed": name}))}[name] == "mc_seed"
    few = pd.DataFrame({"kp": np.repeat([1.0, 2.0, 3.0], 4), "seed_wind": np.tile(np.arange(4), 3),
                        "y": np.random.default_rng(1).normal(size=12)})
    assert {c["name"]: c["role"] for c in columns.describe(few)}["seed_wind"] == "hold"      # not the name alone
    assert sweeps_common.guessed_roles(df)["Seed"] == "mc_seed"
    assert columns.guess_from_names(["kp", "seed", "y"])["seed"] == "mc_seed"


# ------------------------------------------------------------------ adaptive: more samples for the leaders only

def _y(v):
    """The program: a set's own value + the wind + the seed's effect (the same for every set: common random numbers)."""
    return 0.1 * v["a"] + 3 * v["b"] + v["wind"] / 10 + _noise(v["seed"])


def _fake_round(s, measure_fn=None, clean=None, strategy=None, manual=None):
    """run_round without a launcher: propose, 'run' every pending run at once, collect, measure."""
    p = loop.propose(s, strategy, manual)
    if p["exhausted"]:
        return {**p, "code": 3}
    s = S.load(s.path)
    old = pd.read_csv(s.folder + "/runs.csv") if s.table_files(s.tables[0]) else pd.DataFrame()
    new = []
    for q in s.history[-1].proposals:
        new.append({**q.values, "y": _y(q.values)})
        q.state = "done"
    pd.concat([old, pd.DataFrame(new)], ignore_index=True).to_csv(s.folder + "/runs.csv", index=False)
    S.save(s)
    point = loop.measure(s)
    loop.append_point(s, point)
    return {**p, "code": 0, "point": point}


def _adaptive(tmp, **ad):
    return _study(tmp, mc={"count": 4, "adaptive": {"top": 2, "up_to": 100, **ad}}, strategy="pool",
                  pick={"how": "first", "n": 2})


def test_more_samples_go_to_the_leaders_only(tmp_path):
    s = S.load(_adaptive(tmp_path))
    _fake_round(s)                                                   # round 1: 2 x 2 sets, 4 seeds each
    s = S.load(s.path)
    assert loop.wants_samples(s)                                     # 4 samples: too few to tell them apart
    r = loop.propose(s, manual={"samples": True})
    rnd = S.load(s.path).history[-1]
    assert rnd.extra["strategy"] == "samples" and rnd.extra["seeds"] == [5, 6, 7, 8] and r["candidates"] == 2
    assert {(p.values["a"], p.values["b"]) for p in rnd.proposals} == {(0.0, 0.0), (4.0, 0.0)}      # the two best
    assert {p.reason for p in rnd.proposals} == {"samples"} and len(rnd.proposals) == 2 * 2 * 4
    assert all(type(p.values["seed"]) is int for p in rnd.proposals)
    # by hand: the sets and the seeds given
    r = loop.propose(S.load(s.path), manual={"samples": [{"a": 0, "b": 3}], "seeds": [42]})
    assert r["runs"] == 2 and {p.values["seed"] for p in S.load(s.path).history[-1].proposals} == {42}


def test_adaptive_until_told_apart_and_not_counted_as_converged(tmp_path, monkeypatch):
    monkeypatch.setattr(loop, "run_round", _fake_round)
    s = S.load(_adaptive(tmp_path))
    loop.run_until(s, max_rounds=4)
    s = S.load(s.path)
    strat = [r.extra.get("strategy") for r in s.history]
    # 4 samples, 8, then 12: told apart (>= 10 paired samples, a clear gap) - then the next sets are proposed
    assert strat[:3] == [None, "samples", "samples"] and strat[3] == "pool", strat
    pts = loop.points(s)
    assert [bool(p.get("samples")) for p in pts[:3]] == [False, True, True]
    assert pts[2]["mc_verdict"] == "better" and not pts[2]["mc_open"]
    # the best the same for three rounds, two of them more samples only: not converged
    assert pts[0]["values"] == pts[1]["values"] == pts[2]["values"] and not loop.converged(pts[:3])
    shown = loop.progress(s)["points"]
    assert shown[1]["samples"] and shown[2]["mc_verdict"] == "better" and "samples" not in shown[0]


def test_adaptive_stops_at_up_to(tmp_path):
    s = S.load(_adaptive(tmp_path, up_to=8))
    _fake_round(s)
    _fake_round(S.load(s.path), manual={"samples": True})           # 8 samples each: the most asked for
    s = S.load(s.path)
    assert not loop.wants_samples(s) and loop.points(s)[-1]["mc_open"] is False
    assert loop.propose(s, manual={"samples": True})["exhausted"]
    assert max(len(v) for v in loop.seeds_asked(S.load(s.path)).values()) == 8


def test_the_stop_rules_count_the_sample_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(loop, "run_round", _fake_round)
    path = _adaptive(tmp_path)
    d = json.load(open(path))
    d["next"]["stop"] = {"max_runs": 40}
    open(path, "w").write(json.dumps(d))
    loop.run_until(S.load(path))
    pts = loop.points(S.load(path))
    assert [p["runs"] for p in pts] == [32, 48] and pts[-1]["stop"] == "max_runs" and pts[-1]["samples"]


def test_inside_has_no_more_samples_round(tmp_path):
    s = S.load(_study(tmp_path, _rows([(2, 0)], [1]), mc={"count": 4, "mode": "inside"}))
    with pytest.raises(loop.L.LauncherError, match="per run"):
        loop.propose(s, manual={"samples": True})


def test_a_missing_seed_is_a_missing_run(tmp_path):
    rows = [r for r in _rows([(2, 0), (1, 1)], [1, 2, 3]) if not (r["a"] == 1 and r["wind"] == 5 and r["seed"] == 2)]
    s = S.load(_study(tmp_path, rows, mc={"count": 3}))
    miss = scenarios.missing_runs(s)
    assert miss == [("T1", {"a": 1, "b": 1, "wind": 5, "seed": 2})]
    row = sweeps_common.rank(s)["rows"]
    assert {(r["values"]["a"], r["tables"][0]["samples"]) for r in row} == {(2, 3), (1, 2)}   # judged on what ran


def test_the_block_and_the_role_fit_the_schema(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    import os
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    schema = json.load(open(os.path.join(root, "docs", "dev", "study.schema.json"), encoding="utf-8"))
    path = _study(tmp_path, mc={"count": 20, "seeds": "1:20", "mode": "inside", "statistic": "p90", "chance": 0.95,
                                "column": "mc", "adaptive": {"top": 5, "up_to": 100}})
    d = json.load(open(path))
    d["tables"][0]["roles"]["mc"] = "mc_seed"
    jsonschema.validate(d, schema)
    loop.propose(S.load(path))
    jsonschema.validate(S.to_dict(S.load(path)), schema)


def test_the_cli_sets_shows_and_says_the_verdict(tmp_path, capsys):
    from signalviewer.cli import main
    seeds = list(range(1, 21))
    f = lambda a, b: 0.0 if (a, b) == (2, 0) else 0.3 if (a, b) == (1, 1) else 5.0      # noqa: E731
    path = _study(tmp_path, _rows([(2, 0), (1, 1), (4, 3)], seeds, f=f))
    assert main(["study-set", path, "--mc", "20", "--mc-statistic", "median", "--mc-adaptive", "3,60"]) == 0
    assert "Monte Carlo: 20 samples per set" in capsys.readouterr().out
    d = json.load(open(path))["monte_carlo"]
    assert d == {"count": 20, "statistic": "median", "adaptive": {"top": 3, "up_to": 60}}
    assert main(["study-rank", path]) == 0
    out = capsys.readouterr().out
    assert "better than the runner-up with 95 % confidence" in out and "[95 %:" in out
    assert main(["study-show", path, "--json"]) == 0
    sh = json.loads(capsys.readouterr().out)
    assert sh["monte_carlo"]["statistic"] == "median" and sh["best"]["compare"]["verdict"] == "better"
    assert main(["study-next", path, "--samples", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["candidates"] == 3
    assert main(["study-set", path, "--mc", "0"]) == 0 and "monte_carlo" not in json.load(open(path))
    df = pd.DataFrame(_rows([(2, 0), (1, 1)], list(range(1, 11))))
    df.to_csv(tmp_path / "t.csv", index=False)
    capsys.readouterr()
    assert main(["sweep", str(tmp_path / "t.csv"), "--goal", "y:min", "--mc-statistic", "worst", "--json"]) in (0, 1)
    assert json.loads(capsys.readouterr().out)


def test_the_study_report_says_the_verdict(tmp_path):
    seeds = list(range(1, 21))
    f = lambda a, b: 0.0 if (a, b) == (2, 0) else 0.3      # noqa: E731
    s = S.load(_study(tmp_path, _rows([(2, 0), (1, 1)], seeds, f=f), mc={"count": 20}))
    r = sweeps_common.rank(s)
    page = sweeps_common.report_html(s, r, {})
    assert "Monte Carlo: the best is better than the runner-up with 95 % confidence" in page
    page = sweeps_common.report_html(s, r, {"mcBetter": "{n} / {lo} / {hi}"})
    assert "20 / -0.3 / -0.3" in page


# ------------------------------------------------------------------ the final review

def test_an_old_study_with_a_seed_column_ranks_as_before(tmp_path):
    """No block, no mc_seed role: the seed column is a scenario as before Monte Carlo - the worst over every wind and
    seed, every one must hold (the numbers by that rule, by hand)."""
    seeds = list(range(1, 8))
    rows = _rows([(2, 0), (1, 1), (4, 3)], seeds)
    rows[3]["y"] = 50.0                                    # one seed of (2, 0) breaks the limit
    r = _best(_study(tmp_path, rows, constraints=["y < 20"]))
    assert "monteCarlo" not in r and "samples" not in r["rows"][0]["tables"][0]
    df = pd.DataFrame(rows)
    worst = df.groupby(["a", "b"])["y"].max()
    held = worst[worst < 20]
    assert [(x["values"]["a"], x["values"]["b"]) for x in r["rows"] if x["feasible"]] == list(held.sort_values().index)
    assert [x["score"] for x in r["rows"] if x["feasible"]] == pytest.approx(list(held.sort_values()))
    assert r["rows"][0]["tables"][0]["combos"] == 2 * len(seeds)          # each seed a scenario combination
    assert not next(x for x in r["rows"] if x["values"] == {"a": 2, "b": 0})["feasible"]
    # the same table with an mc_seed role said: Monte Carlo
    path = _study(tmp_path, rows, constraints=["y < 20"])
    d = json.load(open(path))
    d["tables"][0]["roles"]["seed"] = "mc_seed"
    open(path, "w").write(json.dumps(d))
    assert "monteCarlo" in _best(path)


def test_one_seed_column_is_guessed():
    df = pd.DataFrame({"kp": np.repeat([1.0, 2.0], 6), "mc": np.tile(np.arange(1, 7), 2),
                       "seed": np.tile(np.arange(101, 107), 2), "y": np.arange(12.0)})
    roles = {c["name"]: c["role"] for c in columns.describe(df)}
    assert roles["seed"] == "mc_seed" and roles["mc"] == "ignore"
    roles = {c["name"]: c["role"] for c in columns.describe(df.rename(columns={"seed": "iteration"}))}
    assert roles["mc"] == "mc_seed" and roles["iteration"] == "ignore"
    assert columns.guess_from_names(["kp", "mc_index", "iteration", "y"]) == \
        {"kp": "param", "mc_index": "mc_seed", "iteration": "ignore", "y": "output"}


def test_with_the_block_the_sample_number_is_neither_scenario_nor_output(tmp_path):
    rows = _rows([(2, 0), (1, 1)], [1, 2, 3])
    for r in rows:
        r["mc"] = r["seed"]                                # the owner's program writes both
    s = S.load(_study(tmp_path, rows, mc={"count": 3}))
    td = sweeps_common.load_tables(s)[0]
    assert td.roles["seed"] == "mc_seed" and td.roles["mc"] == "ignore" and td.scenarios == ["wind"] and td.mc == ["seed"]
    d = json.load(open(s.path))
    d["monte_carlo"]["column"] = "mc"                      # the block names the other one: still one seed
    open(s.path, "w").write(json.dumps(d))
    td = sweeps_common.load_tables(S.load(s.path))[0]
    assert td.mc == ["mc"] and td.roles["seed"] == "ignore"


def test_a_set_with_samples_missing_does_not_rank_as_complete(tmp_path):
    """(2, 0) is the better set, but 2 of its 5 seeds never came back in wind 5: it is not ranked (its goal so far is
    said, with n), the complete set is best; Run the missing proposes exactly the missing seeds."""
    rows = [r for r in _rows([(2, 0), (1, 1)], [1, 2, 3, 4, 5])
            if not (r["a"] == 2 and r["wind"] == 5 and r["seed"] in (2, 4))]
    s = S.load(_study(tmp_path, rows, mc={"count": 5}))
    r = sweeps_common.rank(s)
    assert r["rows"][0]["values"] == {"a": 1, "b": 1} and r["rows"][0]["feasible"]
    part = next(x for x in r["rows"] if x["values"] == {"a": 2, "b": 0})
    t = part["tables"][0]
    assert not part["feasible"] and part["incomplete"] and t["samples"] == 3 and t["covered"] == 1 and t["combos"] == 2
    assert t["failed"]["constraint"] == "not run" and t["failed"]["scenario"] == {"wind": 5} and t["missing"] == [{"wind": 5}]
    assert t["so_far"] < r["rows"][0]["score"]                      # better so far - and still not ranked
    assert sorted(scenarios.missing_runs(s), key=str) == [("T1", {"a": 2, "b": 0, "wind": 5, "seed": 2}),
                                                          ("T1", {"a": 2, "b": 0, "wind": 5, "seed": 4})]
    # a table judged alone (no block, a seed role): nothing is missing, n is said
    d = json.load(open(s.path))
    del d["monte_carlo"]
    d["tables"][0]["roles"]["seed"] = "mc_seed"
    open(s.path, "w").write(json.dumps(d))
    r = sweeps_common.rank(S.load(s.path))
    part = next(x for x in r["rows"] if x["values"] == {"a": 2, "b": 0})
    assert part["feasible"] and part["tables"][0]["samples"] == 3 and r["rows"][0] is part


def test_a_late_leader_first_gets_the_seeds_the_others_ran(tmp_path):
    """(0, 0) and (4, 0) have seeds 1..8; (0, 3) joins the leaders with 1..4: it first gets 5..8, then all three the
    same new seeds 9..12 - the seeds they share keep growing."""
    s = S.load(_adaptive(tmp_path, top=3))
    _fake_round(s)
    _fake_round(S.load(s.path), manual={"samples": [{"a": 0, "b": 0}, {"a": 4, "b": 0}]})
    s = S.load(s.path)
    loop.propose(s, manual={"samples": [{"a": 0, "b": 0}, {"a": 4, "b": 0}, {"a": 0, "b": 3}]})
    rnd = S.load(s.path).history[-1]
    got = {}
    for p in rnd.proposals:
        got.setdefault((p.values["a"], p.values["b"]), set()).add(p.values["seed"])
    assert got == {(0.0, 0.0): {9, 10, 11, 12}, (4.0, 0.0): {9, 10, 11, 12}, (0.0, 3.0): set(range(5, 13))}
    assert rnd.extra["seeds"] == [9, 10, 11, 12] and rnd.extra["filled"] == 4
    asked = loop.seeds_asked(S.load(s.path))
    assert len({frozenset(v) for v in asked.values() if len(v) > 4}) == 1        # the three leaders: the same seeds


def test_up_to_below_what_the_verdict_needs_is_said():
    st = montecarlo.from_block({"count": 4, "statistic": "p90", "adaptive": {"up_to": 12}})
    w = montecarlo.describe(st)["warnings"]
    assert len(w) == 1 and "never be told apart" in w[0] and "20" in w[0]
    assert st.adaptive.up_to == 12                                        # said, not changed
    assert montecarlo.describe(montecarlo.from_block({"count": 4, "adaptive": {"up_to": 10}}))["warnings"] == []
    assert montecarlo.warnings(montecarlo.from_block({"count": 4, "mode": "inside", "adaptive": True}))
    few = montecarlo.warnings(montecarlo.from_block({"count": 4, "statistic": "p90", "adaptive": {"up_to": 8}}))      # the leaders get 8 at most: still too few
    assert any(x.startswith("8 samples: too few") for x in few)
    assert any(x.startswith("4 samples: too few") for x in montecarlo.warnings(montecarlo.from_block({"count": 4, "statistic": "p90"})))


def test_the_cli_says_the_warning(tmp_path, capsys):
    from signalviewer.cli import main
    path = _study(tmp_path, _rows([(2, 0)], [1]))
    assert main(["study-set", path, "--mc", "4", "--mc-adaptive", "2,6"]) == 0
    assert "warning: adaptive.up_to is 6" in capsys.readouterr().out
    assert main(["study-show", path]) == 0
    assert "warning: adaptive.up_to is 6" in capsys.readouterr().out


def test_run_on_pc_as_the_panel_does(tmp_path, capsys):
    """study-set --run-on pc agrees with the panel's setRun("pc"): runs at once only when --workers is given (else the
    default, cores - 1), and every farm key goes."""
    from signalviewer.cli import main
    from svcore import launcher
    path = _study(tmp_path, _rows([(2, 0)], [1]))
    d = json.load(open(path))
    d["launcher"] = {"submit": ["prog", "{{params_file}}"], "submit_returns": "queued", "poll": ["qstat"], "cancel": ["qdel"]}
    open(path, "w").write(json.dumps(d))
    assert main(["study-set", path, "--run-on", "pc"]) == 0
    lch = json.load(open(path))["launcher"]
    assert not any(k in lch for k in launcher.FARM_KEYS) and "local_workers" not in lch and lch["submit_mode"] == "run"
    assert launcher.default_workers(S.load(path)) is not None              # the default pool applies
    assert main(["study-set", path, "--run-on", "pc", "--workers", "3"]) == 0
    assert json.load(open(path))["launcher"]["local_workers"] == 3
    assert main(["study-set", path, "--run-on", "pc"]) == 0                  # kept when not given
    assert json.load(open(path))["launcher"]["local_workers"] == 3
    assert main(["study-set", path, "--run-on", "pc", "--workers", "0"]) == 0   # 0: back to the default
    assert "local_workers" not in json.load(open(path))["launcher"]
    capsys.readouterr()


def test_the_rank_header_says_what_the_leaders_got(tmp_path, capsys):
    from signalviewer.cli import main
    s = S.load(_adaptive(tmp_path, up_to=8))
    _fake_round(s)
    path = S.load(s.path).path
    assert main(["study-rank", path]) == 0
    assert "(4 samples per set, per_run" in capsys.readouterr().out
    _fake_round(S.load(path), manual={"samples": True})
    assert main(["study-rank", path]) == 0
    assert "(4 samples per set (the leaders up to 8), per_run" in capsys.readouterr().out
    assert montecarlo.samples_text({"count": 5, "most": 5}) == "5 samples per set"
