"""B4: a difference between two runs is said only against what two samples of the same signal differ by
(svcore/against_noise.py) - pairs with nothing different are never "different", planted differences are never "the same",
and one answer says which signal parted first (svcore/parted_answer.py)."""
import numpy as np
import pytest

from svcore import against_noise as an

N = 3000
T = np.arange(N) * 0.02


def _low(rng, n, tau):
    from scipy.signal import lfilter
    a = np.exp(-1.0 / tau)
    return lfilter([np.sqrt(1 - a * a)], [1, -a], rng.standard_normal(n + 200))[200:]


def _pair(kind, seed, b_extra=lambda t: 0.0 * t, gain=1.0, late=0.0):
    """Two runs of one signal: the same course, each its own noise of 1 (`b_extra` in times that noise, on B)."""
    rng = np.random.default_rng([seed, len(kind)])
    f = float(rng.uniform(0.1, 0.8))
    w = np.cumsum(rng.standard_normal(N))

    def course(t):
        if kind in ("noise", "coloured noise"):
            return 0.0 * t
        if kind == "walk":
            return np.interp(t, T, w)
        if kind == "steps":
            return 30.0 * (t >= 15) - 20.0 * (t >= 41)
        if kind == "mode":
            return np.round(2 + 2 * np.sin(0.2 * t))
        return 40.0 * np.sin(f * t)
    size = 0.0 if kind == "mode" else 1.0
    noise = (lambda: _low(rng, N, 6.0)) if kind in ("coloured", "coloured noise") else (lambda: rng.standard_normal(N))
    a = course(T) + size * noise()
    b = gain * course(T - late) + size * noise() + b_extra(T)
    return (T, a), (T, b)


KINDS = ("noise", "coloured noise", "walk", "sine", "coloured", "steps", "mode")


@pytest.mark.parametrize("kind", KINDS)
def test_two_samples_of_one_signal_are_never_different(kind):
    for seed in range(8):
        v = an.verdict(*_pair(kind, seed), "x")
        assert v["verdict"] != "different", (seed, v)
        if kind != "coloured":                                   # (a slow noise on a large course may be a slow difference)
            assert v["verdict"] == "same", (seed, v)


@pytest.mark.parametrize("kind", ("noise", "walk", "sine", "steps"))
def test_a_planted_difference_is_found_and_said_in_its_noise(kind):
    for seed in range(4):
        v = an.verdict(*_pair(kind, seed, lambda t: 12.0 * (t >= 20)), "x")
        assert v["verdict"] == "different" and v["of"] == "noise" and 6 < v["times"] < 12, (seed, v)      # 12 of one run: 8.5 of A - B
        assert abs(v["t"] - 20) <= max(v["tUncertainty"], 0.1), (seed, v)
        v = an.verdict(*_pair(kind, seed, lambda t: 12.0 * ((t >= 20) & (t < 23))), "x")                  # it came back
        assert v["verdict"] == "different" and abs(v["t"] - 20) < 1.0, (seed, v)


def test_a_gain_a_delay_and_a_ring_in_one_run_are_no_slow_noise():
    for seed in range(4):
        for kind in ("sine", "coloured"):
            assert an.verdict(*_pair(kind, seed, gain=1.4), "x")["verdict"] == "different", (kind, seed)
            assert an.verdict(*_pair(kind, seed, late=1.5), "x")["verdict"] == "different", (kind, seed)
        assert an.verdict(*_pair("noise", seed, lambda t: 10 * np.sin(5 * t)), "x")["verdict"] == "different", seed


def test_it_says_when_it_cannot_tell():
    rng = np.random.default_rng(1)
    few = np.arange(20.0)
    v = an.verdict((few, rng.standard_normal(20)), (few, 9 + rng.standard_normal(20)), "x")
    assert (v["verdict"], v["why"]) == ("unknown", "short")
    v = an.verdict((T, 20 * np.sin(T) + rng.standard_normal(N)), (T, 20 * np.sin(2.7 * T) + rng.standard_normal(N)), "x")
    assert v["verdict"] in ("different", "unknown")               # two courses of their own: never "the same"
    assert an.verdict((T, T * 0 + 3.0), (T, T * 0 + 4.0), "x")["why"] == "constant"
    a, b = _pair("mode", 1)
    assert an.verdict(a, b, "x") == {"verdict": "same", "why": "digits"}


def test_a_step_of_one_level_for_one_sample_is_its_noise_a_longer_one_is_not():
    a, b = _pair("mode", 1)
    y = b[1].copy()
    y[700] += 1
    assert an.verdict(a, (T, y), "x")["why"] == "step"
    y[700:760] += 1
    assert an.verdict(a, (T, y), "x")["verdict"] == "different"


def test_with_several_runs_the_runs_own_spread_is_known():
    """Six runs that each sit at their own level: a run no further than they are from each other is "usual"; one far
    beyond them all stays different. With four, nothing is known of the spread."""
    rng = np.random.default_rng(3)
    levels = [0.0, 30.0, -25.0, 12.0, -18.0, 22.0]
    runs = {str(i): (T, lv + rng.standard_normal(N)) for i, lv in enumerate(levels)}

    def said(series):
        out = {r: an.verdict(series["0"], s, "x") for r, s in series.items() if r != "0"}
        an.against_others(out, series, "0")
        return out
    assert {v["verdict"] for v in said(runs).values()} == {"usual"}
    got = said({**runs, "6": (T, 900 + rng.standard_normal(N))})
    assert got["6"]["verdict"] == "different" and got["6"]["repeats"]["times"] > got["6"]["repeats"]["limit"]
    assert {v["verdict"] for v in said({k: runs[k] for k in "0123"}).values()} == {"different"}


def test_the_worst_speaks_for_the_row():
    s, u, d = {"verdict": "same"}, {"verdict": "unknown"}, {"verdict": "different", "times": 3.0, "of": "noise"}
    assert an.worst([s, u]) is u and an.worst([s, u, d]) is d and an.worst([]) is None
    assert an.counts([s, d, d]) == {"different": 2, "usual": 0, "same": 1, "unknown": 0}


# ------------------------------------------------------------------ which parted first
def _open(tmp_path, name, cols):
    p = tmp_path / name
    np.savetxt(p, np.column_stack([T, *cols.values()]), delimiter=",", header="time," + ",".join(cols), comments="", fmt="%.6g")
    return str(p)


def _asked(tmp_path, a, b):
    from app.reportparts_investigate import answer_sentence
    from signalviewer.investigation import open_files
    from svcore.investigate_runs import PartedRequest, where_parted
    st, (ra, rb) = open_files([_open(tmp_path, "a.csv", a), _open(tmp_path, "b.csv", b)])
    res = where_parted(st._source(), PartedRequest(runsA=[ra._id], runsB=[rb._id]))
    return res["answer"], answer_sentence(res, "en"), answer_sentence(res, "he")


def _run(seed, first=0.0, second=0.0, t2=40.0):
    rng = np.random.default_rng(seed)
    n = lambda: rng.standard_normal(N)                                                   # noqa: E731
    return {"gyro": 30 * np.sin(0.4 * T) + first * (T >= 30) + n(), "pitch": 20 * np.sin(0.4 * T) + second * (T >= t2) + n(),
            "volt": 100 + n()}


def test_one_answer_the_earliest_and_what_followed(tmp_path):
    a, en, he = _asked(tmp_path, _run(1), _run(2, 20, 20))
    assert a["signals"] == ["gyro"] and a["then"][0]["signals"] == ["pitch"] and a["then"][0]["after"] == pytest.approx(10, abs=0.5)
    assert en.startswith("gyro came first: it left its own noise ") and "Followed by pitch (" in en and "caus" not in en
    assert 10 < a["times"] < 20 and "times it" in en and "gyro" in he and "ראשון" in he


def test_two_that_left_together_are_not_ordered(tmp_path):
    a, en, _ = _asked(tmp_path, _run(1), _run(2, 20, 25, 30.0))
    assert sorted(a["signals"]) == ["gyro", "pitch"] and not a["then"]
    assert "came first, together" in en and "too close in time" in en and "Farthest out: pitch" in en


def test_nothing_parted_is_said_with_what_could_not_be_judged(tmp_path):
    a, en, he = _asked(tmp_path, _run(1), _run(2))
    assert a["kind"] == "none" and en == "No signal left its own noise." and he


def test_the_screen_the_report_and_the_command_say_the_same_sentence(tmp_path):
    from app import reportparts as rp
    from app.reportparts_base import Part
    from app.routes.divergence import DivergenceRequest, divergence_of
    from app.store import store
    from signalviewer.investigation import parted_lines
    pa, pb = _open(tmp_path, "a.csv", _run(1)), _open(tmp_path, "b.csv", _run(2, 20, 20))
    ids = [store.open_file(p).id for p in (pa, pb)]
    try:
        res = divergence_of(DivergenceRequest(runsA=[ids[0]], runsB=[ids[1]]))
        said = res["answer"]["text"]["en"]
        lines = parted_lines({**res, "a": {"name": "a"}, "b": {"name": "b"}})
        assert said in lines
        for part in ("parted", "differences"):
            p = Part(store, [], {}, "en")
            rp.RUN[part](p, ids, "", {})
            assert said in "\n".join(p.md), part
    finally:
        for i in ids:
            store.remove(i)
