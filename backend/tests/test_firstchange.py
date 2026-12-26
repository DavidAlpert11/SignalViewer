"""Investigation step 4: what changed first around a moment, and the lag between two signals."""
import numpy as np
import pytest

from app.store import Store
from svcore.firstchange import first_change, lag

T = np.arange(0, 20, 0.01)
RNG = np.random.default_rng(1)


def _step(at, size=5.0, noise=0.1):
    return RNG.normal(0, noise, len(T)) + size * (T >= at)


def test_first_change_order_and_direction():
    a, b = 10.0, 11.0
    early, late = _step(9.9), -_step(10.3)
    fe = first_change(T, early, a, b, (9.0, 9.75))
    fl = first_change(T, late, a, b, (9.0, 9.75))
    assert fe["status"] == fl["status"] == "changed"
    assert abs(fe["t"] - 9.9) < 0.03 and abs(fl["t"] - 10.3) < 0.03
    assert fe["up"] and not fl["up"] and fe["rel"] < 0 < fl["rel"]


def test_noise_alone_is_not_a_change_and_states_count_new_values():
    quiet = first_change(T, RNG.normal(0, 1, len(T)), 10, 11, (9, 9.75))
    assert quiet["status"] == "same"
    mode = np.where(T >= 10.5, 4.0, 2.0)
    m = first_change(T, mode, 10, 11, (9, 9.75), discrete=True)
    assert m["status"] == "changed" and abs(m["t"] - 10.5) < 0.02
    assert first_change(T[:1], mode[:1], 10, 11, (9, 9.75))["status"] == "nodata"


def test_a_change_after_a_flat_baseline_is_said_in_written_steps():
    """A perfectly flat baseline (noise 0): any change still counts, and its strength is a real number - the change
    in the signal's written steps x (k + 1), as a new state's - not 1e14 x a floor of 1e-12; a noisy baseline's
    answer is the one it always was."""
    tt = np.arange(0, 20, 0.01)
    ramp = np.round(np.where(tt >= 10.3, 2.0 + 0.5 * (tt - 10.3), 2.0) + 0.01 * np.sin(tt) * (tt > 12), 3)   # written to 0.001
    r = first_change(tt, ramp, 10, 11, (9, 9.75))
    assert r["status"] == "changed" and abs(r["t"] - 10.31) < 0.02
    big = float(np.max(np.abs(ramp[(tt >= 9.75) & (tt <= 11)] - 2.0)))
    assert r["noise"] == pytest.approx(0.001 / 5) and r["strength"] == pytest.approx(big / 0.001 * 5, rel=1e-6)
    two = np.where(tt >= 10.5, 1.0, 0.0)              # two levels: one step of 1 is k + 1 x the noise
    r2 = first_change(tt, two, 10, 11, (9, 9.75))
    assert r2["status"] == "changed" and r2["strength"] == pytest.approx(5.0)
    noisy = first_change(T, _step(10.2), 10, 11, (9, 9.75))      # not flat: unchanged by the floor
    assert noisy["status"] == "changed" and noisy["strength"] < 1e3
    assert first_change(tt, np.full(len(tt), 3.0), 10, 11, (9, 9.75))["strength"] == 0.0


def test_lag_finds_the_delay_and_says_when_it_is_weak_or_ambiguous():
    x = np.sin(2 * np.pi * 0.3 * T) + 0.5 * np.sin(2 * np.pi * 0.07 * T)
    delayed = np.interp(T - 0.25, T, x)
    r = lag(T, x, T, delayed, 2, 18)
    assert r["status"] == "ok" and abs(r["lag"] - 0.25) < 0.02 and r["r"] > 0.95 and not r["weak"]
    noise = lag(T, RNG.normal(0, 1, len(T)), T, RNG.normal(0, 1, len(T)), 2, 18)
    assert noise["weak"]
    pure = np.sin(2 * np.pi * 1.0 * T)
    assert lag(T, pure, T, np.interp(T - 0.1, T, pure), 2, 18)["ambiguous"]


def test_store_ranks_candidates(tmp_path):
    p = tmp_path / "r.csv"
    rows = "".join(f"{t:.2f},{(5 if t >= 9.9 else 0) + RNG.normal(0, .05):.4f},{(-3 if t >= 10.2 else 0) + RNG.normal(0, .05):.4f},{RNG.normal(0, 1):.4f}\n"
                   for t in T)
    p.write_text("Time,Vibe,Roll,Noise\n" + rows)
    st = Store()
    rid = st.open_file(str(p)).id
    items = st.first_changes([], [rid], 10.0, 11.0)
    changed = [x["name"] for x in items if x["status"] == "changed"]
    assert changed[:2] == ["Vibe", "Roll"] and "Noise" not in changed
    lg = st.lag_between(f"{rid}/Vibe", f"{rid}/Roll", 5, 15)
    assert lg["status"] == "ok"


def test_the_investigate_example_is_offered():
    from app.routes.fs import list_examples
    ids = {x["id"]: x["paths"] for x in list_examples()}
    # EX: its recordings, then its layout's two templates (en, he)
    assert "investigate" in ids and [p.rsplit(".", 1)[1] for p in ids["investigate"]] == ["csv"] * 3 + ["json"] * 2


def test_find_similar_picks_the_signal_that_is_unusual_inside_the_selection():
    """Not the first line of the active plot: of the tab's signals, the one furthest from its
    usual level inside the selection (states left out), with a condition that finds its stretches."""
    import os
    demo = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate")
    st = Store()
    heavy = st.open_file(os.path.join(demo, "heavy_payload.csv")).id
    light = st.open_file(os.path.join(demo, "light_payload.csv")).id
    sigs = [f"{r}/{n}" for r in (heavy, light) for n in ("Mode", "Alt", "DesRoll", "Roll", "Pitch")]
    s = st.suggest_condition(sigs, 38.46, 39.24)
    assert s["id"] == f"{heavy}/Roll" and s["up"] and s["text"].startswith("Roll > ")
    th = float(s["text"].split("> ")[1])
    t, y = st.signal(f"{heavy}/Roll")
    above = np.diff(np.r_[0, (np.asarray(y) > th).astype(int)]) == 1
    assert above.sum() == 3                                   # the three roll errors
    assert st.suggest_condition([f"{heavy}/Mode"], 38.46, 39.24) == {"id": None}


def test_a_steady_drift_is_not_a_change_but_a_change_of_its_course_is():
    """A counter that only goes on counting (used energy, a clock) is judged against its own trend;
    a slow curve keeps the level (a straight line carried on from a curve would leave it); a step
    on top of a drift still counts."""
    base = (7.0, 9.0)
    ramp = 0.3 * T + RNG.normal(0, 0.001, len(T))
    assert first_change(T, ramp, 10.0, 13.0, base)["status"] == "same"
    assert first_change(T, ramp + 2.0 * (T >= 10.2), 10.0, 13.0, base)["status"] == "changed"
    # a slow curve keeps the level: the demo's DesRoll (a sine near its top) is not in the chain
    import os
    st = Store()
    rid = st.open_file(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate", "heavy_payload.csv")).id
    changed = [x["name"] for x in st.first_changes([], [rid], 38.46, 39.24) if x["status"] == "changed"]
    assert changed == ["Wind", "Vibe_Z", "Battery_V", "Motor3", "Motor1", "Roll"]


def test_a_state_that_drops_is_a_change_down():
    mode = np.where(T >= 10.5, 1.0, 3.0)
    m = first_change(T, mode, 10, 11, (9, 9.75), discrete=True)
    assert m["status"] == "changed" and m["up"] is False
    assert first_change(T, -mode, 10, 11, (9, 9.75), discrete=True)["up"] is True


def test_the_default_baseline_fits_after_the_start_of_the_data():
    """A span early in the file (or a long one): the usual level used to be read from before the
    first sample - every signal "no data", and the panel said nothing changed."""
    from svcore.firstchange import default_baseline, fit_baseline
    assert fit_baseline(default_baseline(10, 11), 10, 0.0) == default_baseline(10, 11)   # room: unchanged
    assert fit_baseline(default_baseline(10, 40), 10, 0.0) == (0.0, 10.0)               # long span: all before it
    assert fit_baseline(default_baseline(2, 3), 2, 0.0) == (0.0, 2.0)
    assert fit_baseline(default_baseline(2.5, 3), 2.5, 0.0) == (0.0, 2.0)                # the lead gets shorter
    assert fit_baseline(default_baseline(0, 1), 0, 0.0) == (0.0, 0.0)                    # nothing before


def test_route_long_span_finds_the_change_and_an_early_one_says_there_is_no_room(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    p = tmp_path / "early.csv"
    y = RNG.normal(0, 0.1, len(T)) + 5.0 * (T >= 12)
    p.write_text("Time,Y\n" + "\n".join(f"{t:.2f},{v:.5f}" for t, v in zip(T, y)))
    c = TestClient(app)
    rid = store.open_file(str(p), {}).id
    try:
        r = c.post("/api/firstchange", json={"a": 6, "b": 16, "runs": [rid]}).json()
        assert r["base"][0] >= 0 and not r["noRoom"]
        ch = [x for x in r["items"] if x["status"] == "changed"]
        assert ch and abs(ch[0]["t"] - 12) < 0.05
        r = c.post("/api/firstchange", json={"a": 0, "b": 1, "runs": [rid]}).json()
        assert r["noRoom"] and all(x["status"] == "nodata" for x in r["items"])
    finally:
        store.remove(rid)


def test_a_slow_drift_that_goes_on_is_not_a_change_and_a_real_one_on_it_is():
    """NC-4: a tank warming up all the time led "what changed here?" as the likeliest to matter."""
    r = np.random.default_rng(0)
    t = np.arange(0, 1800, 0.5)
    drifts = changes = 0
    for _k in range(60):
        y = 38 + 3.4 * t / 1800 * r.uniform(0.5, 2) * r.choice([-1, 1]) + r.normal(0, 0.15, t.size)
        a, b = 989.5, r.uniform(1000, 1500)
        base = (a - 220, a - 20)
        drifts += first_change(t, y, a, b, base)["status"] == "changed"
        y = y + np.where(t >= a, 1.5, 0.0)                        # ten times its noise
        got = first_change(t, y, a, b, base)
        changes += got["status"] == "changed"
    assert drifts <= 2 and changes >= 57, (drifts, changes)
