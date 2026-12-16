"""Named conditions: the stretches where an expression holds, in each open file."""
import numpy as np
import pytest

from app.store import LoadError, Store
from svcore.conditions import names_in, resolve, stretches


def test_stretches_plain_merge_and_min():
    t = np.arange(10.0)
    on = np.array([0, 1, 1, 0, 1, 0, 0, 1, 1, 1], bool)
    assert stretches(t, on) == [(1, 3), (4, 5), (7, 9)]
    assert stretches(t, on, merge_gap=1) == [(1, 5), (7, 9)]
    assert stretches(t, on, min_dur=2) == [(1, 3), (7, 9)]


def test_hysteresis_in_above_out_below():
    t = np.arange(8.0)
    y = np.array([1900, 1960, 1930, 1940, 1890, 1910, 1955, 1960])
    assert stretches(t, y > 1950, y < 1900) == [(1, 4), (6, 7)]          # 1930 stays in


def test_names_and_text_states():
    assert names_in('abs({Vz}) > 5 and Mode == "AUTO"') == ["Vz", "Mode"]
    expr, names = resolve('{Mode} == "auto" or not Speed > 3', lambda n: {"0": "MANUAL", "4": "AUTO"} if n == "Mode" else None)
    assert names == ["Mode", "Speed"] and "== 4" in expr and "not v1 > 3" in expr



def test_numbers_written_with_an_exponent_are_numbers_not_names():
    """Speed > 1e3 used to ask for a signal "e3" (missing in every file); 2.5E-3 for "E"."""
    assert names_in("Speed > 1e3") == ["Speed"]
    assert names_in("Speed > 2.5E-3 or Alt < 1_000") == ["Speed", "Alt"]
    expr, names = resolve("{Speed} > 1.5e3 and Mode == \"AUTO\"", lambda n: {"3": "AUTO"} if n == "Mode" else None)
    assert names == ["Speed", "Mode"] and expr == "v0 > 1.5e3 and v1 == 3"
    from svcore.conditions import evaluate_condition
    t = np.arange(0, 10, 0.1)
    r = evaluate_condition("Speed > 1e3", lambda n: (t, t * 300) if n == "Speed" else None, lambda n: None,
                           lambda a, tb, yb: np.interp(a, tb, yb))
    assert r["count"] == 1 and abs(r["intervals"][0][0] - 3.4) < 0.11

def _csv(tmp_path, name, rows):
    p = tmp_path / name
    p.write_text("Time,Speed,Mode\n" + "".join(f"{i * 0.5},{s},{m}\n" for i, (s, m) in enumerate(rows)))
    return str(p)


def test_store_evaluates_in_each_file_and_says_what_is_missing(tmp_path):
    st = Store()
    a = st.open_file(_csv(tmp_path, "a.csv", [(1, 0), (5, 0), (6, 1), (2, 1), (7, 1)])).id
    p = tmp_path / "b.csv"
    p.write_text("Time,Other\n0,1\n1,2\n")
    b = st.open_file(str(p)).id
    r = st.evaluate_condition("{Speed} > 4 and Mode == 1", run_ids=None)
    assert r[a]["count"] == 2 and r[a]["intervals"][0] == [1.0, 1.5]
    assert r[b]["missing"] == ["Speed", "Mode"]
    assert r[a]["ranges"]["Speed"] == [1.0, 7.0]
    st.set_time_offset(a, 10)                                            # as shown: with the offset
    assert st.evaluate_condition("Speed > 6", run_ids=[a])[a]["intervals"] == [[12.0, 12.0]]
    assert "error" in st.evaluate_condition("Speed >", run_ids=[a])[a]
    with pytest.raises(LoadError):
        st.evaluate_condition("  ")


def test_a_state_text_in_a_file_without_that_signal_is_missing_not_a_wrong_state():
    """EX (the serial-link example): a template's `{STATUS.mode} == "AUTO"` is evaluated on every open file - one
    without the signal says it is missing (as for any other name), not that the signal has no state AUTO."""
    from svcore.conditions import evaluate_condition
    t = np.arange(5.0)
    have = {"Mode": (t, np.array([1.0, 1, 2, 2, 2]))}
    lab = lambda n: {"1": "MANUAL", "2": "AUTO"} if n == "Mode" else None      # noqa: E731
    align = lambda tt, ts, ys: np.interp(tt, ts, ys)                            # noqa: E731
    assert evaluate_condition('{Mode} == "AUTO"', {}.get, lab, align) == {"missing": ["Mode"]}
    assert evaluate_condition('{Mode} == "AUTO"', have.get, lab, align)["intervals"][0][0] == pytest.approx(2.0)
    with pytest.raises(Exception, match='no state "HOVER"'):
        evaluate_condition('{Mode} == "HOVER"', have.get, lab, align)


def test_find_on_a_line_rises_falls_changes_missing():
    """ANA F7: the conditions *Find ▸* writes - its rises / falls (noise below the band is no swing), each change,
    the missing values (NaN and a gap in the samples)."""
    from svcore.conditions import evaluate_condition
    t = np.arange(0, 40, 0.01)
    rng = np.random.default_rng(3)
    tri = np.interp(t, [0, 10, 20, 30, 40], [0, 10, 0, 10, 0]) + rng.normal(0, 0.05, len(t))      # two rises, two falls
    mode = np.floor(t / 7.0)                                                                    # changes at 7, 14, 21...
    y = np.sin(t)
    y[1000:1100] = np.nan                                                                       # 10 .. 11 s: no value
    tg = np.r_[t[:2000], t[2500:]]                                                              # 20 .. 25 s: no samples

    def read(n):
        return {"Tri": (t, tri), "Mode": (t, mode), "Y": (t, y), "G": (tg, np.sin(tg))}.get(n)

    def ev(text):
        return evaluate_condition(text, read, lambda n: None, lambda a, tb, yb: np.interp(a, tb, yb))
    up, down = ev("rises(Tri)"), ev("falls(Tri)")
    assert up["count"] == 2 and down["count"] == 2
    assert up["intervals"][0][0] == pytest.approx(0, abs=0.3) and up["intervals"][0][1] == pytest.approx(10, abs=0.3)
    assert down["intervals"][0][0] == pytest.approx(10, abs=0.3) and down["intervals"][0][1] == pytest.approx(20, abs=0.3)
    assert ev("rises(Tri, 20)")["count"] == 0                                                  # a band larger than any swing
    ch = ev("changes(Mode)")
    assert ch["count"] == 5 and [a for a, _ in ch["intervals"]] == pytest.approx([7, 14, 21, 28, 35], abs=0.011)
    miss = ev("missing(Y)")
    assert miss["count"] == 1 and miss["intervals"][0] == pytest.approx([10, 11], abs=0.011)
    gap = ev("missing(G)")
    assert gap["count"] == 1 and gap["intervals"][0] == pytest.approx([19.99, 25], abs=0.011)
