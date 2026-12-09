"""What sets some runs apart (svcore/apart.py): the split by a rule or by the largest gap, the columns that
separate the groups before the ones that lean, text columns, the smooth case (rank correlation), honest odds."""
import numpy as np
import pytest

from svcore import apart as ap


def test_the_rule_names_the_runs_and_a_run_without_a_result_is_left_out():
    assert ap.by_rule([1.0, 40.0, None, 30.0], ">", 30) == [False, True, None, False]
    assert ap.parse_rule("max Speed > 30") == ("max Speed", (">", 30.0))
    assert ap.parse_rule("final Alt [m] <= -1.5e2") == ("final Alt [m]", ("<=", -150.0))
    assert ap.parse_rule("max Speed") == ("max Speed", None)


def test_the_largest_gap_splits_the_runs_and_the_smaller_side_is_the_different_one():
    g = ap.by_gap([10.0, 10.4, 9.8, 25.0, 10.1, 24.0])
    assert g and g["odd"] == [False, False, False, True, False, True] and g["side"] == "high"
    assert 10.4 < g["threshold"] < 24.0
    low = ap.by_gap([5.0, 5.1, 0.2, 5.2, 4.9])
    assert low and low["odd"] == [False, False, True, False, False] and low["side"] == "low"


def test_a_result_that_changes_smoothly_has_no_two_groups():
    assert ap.by_gap([1.0, 2.0, 3.0, 4.0, 5.0]) is None
    assert ap.by_gap([3.0, 3.0, 3.0]) is None
    assert ap.by_gap([1.0, 9.0]) is None                       # two runs: nothing to call "the rest"


def test_a_column_that_separates_the_groups_comes_before_one_that_leans():
    odd = [False, False, False, True, False, True]
    cols = {"wind": [2.0, 3.0, 2.5, 9.0, 2.2, 8.0],            # apart
            "mass": [1.0, 1.2, 1.1, 1.3, 0.9, 1.15],           # leaning (overlap)
            "same": [7.0] * 6,                                  # one number: sets nothing apart
            "noise": [0.3, 0.9, 0.1, 0.5, 0.7, 0.4]}
    res = ap.apart(cols, odd)
    assert [r["name"] for r in res][:2] == ["wind", "mass"]
    assert res[0]["kind"] == "apart" and res[0]["side"] == "above" and res[0]["gap"] == pytest.approx(5.0)
    assert res[0]["odd"] == [8.0, 9.0] and res[0]["rest"] == [2.0, 3.0]
    assert res[1]["kind"] == "leaning" and res[1]["score"] < 1 < res[0]["score"]
    assert "same" not in [r["name"] for r in res]


def test_a_text_column_is_apart_when_the_different_runs_take_values_the_rest_never_take():
    odd = [True, False, False, True, False]
    res = ap.apart({"firmware": ["B", "A", "A", "B", "A"], "site": ["x", "x", "y", "y", "x"],
                    "id": ["r1", "r2", "r3", "r4", "r5"]}, odd)
    assert [r["name"] for r in res] == ["firmware", "id"] or [r["name"] for r in res] == ["firmware"]
    assert res[0]["odd_values"] == ["B"] and res[0]["rest_values"] == ["A"]


def test_only_the_best_number_of_a_signal_is_kept_and_the_result_is_skipped():
    odd = [False, False, True, True]
    cols = {"Temp mean": [20, 21, 40, 41], "Temp max": [25, 30, 44, 45], "Load mean": [1, 2, 8, 9], "Result": [0, 0, 1, 1]}
    res = ap.apart(cols, odd, skip=["Result"], family={"Temp mean": "Temp", "Temp max": "Temp", "Load mean": "Load"})
    assert sorted(r["name"] for r in res) == ["Load mean", "Temp mean"]


def test_the_odds_of_a_chance_separation_are_said():
    assert ap.chance(3, 3) == pytest.approx(0.1)
    assert ap.chance(1, 5) == pytest.approx(1 / 3)
    assert ap.chance(4, 8) < 0.005
    assert ap.chance(0, 5) == 1.0


def test_the_smooth_case_ranks_by_rank_correlation():
    rng = np.random.default_rng(3)
    x = np.linspace(0, 1, 12)
    res = ap.follows({"gain": list(x ** 3), "down": list(-x), "noise": list(rng.normal(size=12)), "flat": [1.0] * 12}, list(2 * x + 1))
    assert {r["name"] for r in res[:2]} == {"gain", "down"}
    assert res[0]["r"] == pytest.approx(1.0) or res[0]["r"] == pytest.approx(-1.0)
    assert "flat" not in [r["name"] for r in res]


def test_runs_far_from_the_others_are_outliers_from_five_runs():
    assert ap.outliers([1.0, 1.1, 0.9, 1.05, 9.0, 1.0]) == [4]
    assert ap.outliers([1.0, 1.1, 9.0]) == []
    assert ap.outliers([2.0] * 6) == []


def test_missing_numbers_do_not_break_a_column():
    odd = [True, True, False, False, False]
    res = ap.apart({"a": [None, 9.0, 1.0, float("nan"), 2.0], "b": [None, None, 1.0, 2.0, 3.0]}, odd)
    assert [r["name"] for r in res] == ["a"]


def test_a_sliver_of_a_gap_beside_the_others_wide_range_only_leans_and_an_id_column_is_not_an_answer():
    odd = [True, False, False, False, False, False]
    res = ap.apart({"press": [103237.0, 103233.0, 103234.0, 103235.0, 103236.0, 103233.5],     # 1 above a range of 3
                    "volt": [15.3, 16.39, 16.4, 16.38, 16.41, 16.39],
                    "date": ["d1", "d2", "d3", "d4", "d5", "d6"]}, odd)
    kinds = {r["name"]: r["kind"] for r in res}
    assert kinds["volt"] == "apart" and kinds.get("press") != "apart" and "date" not in kinds
    assert res[0]["name"] == "volt"


def test_one_shared_value_is_a_corner_of_the_parameters_and_the_values_count_together():
    """A sweep: the failures all sit at kp = 1, wind = strong - values other rows have too, but rarely both."""
    rows = [(kp, wind, m) for kp in (1, 2, 3) for wind in ("calm", "mild", "strong") for m in (10.0, 20.0)]
    odd = [kp == 1 and wind == "strong" for kp, wind, _m in rows]
    cols = {"kp": [float(r[0]) for r in rows], "wind": [r[1] for r in rows], "mass": [r[2] for r in rows]}
    res = ap.apart(cols, odd)
    by = {r["name"]: r for r in res}
    assert by["kp"]["kind"] == "shared" and by["kp"]["value"] == 1.0 and by["kp"]["share"] == pytest.approx(4 / 16)
    assert by["wind"]["kind"] == "shared" and by["wind"]["value"] == "strong"
    assert "mass" not in by or by["mass"]["kind"] == "leaning"          # both masses on both sides
    assert 1 < by["kp"]["score"] < 2                                      # between apart and leaning
    tg = ap.together(cols, odd, res)
    assert tg and set(tg["names"]) == {"kp", "wind"} and tg["rest"] == 0 and tg["n_rest"] == 16
    assert ap.together(cols, odd, [r for r in res if r["name"] == "kp"]) is None      # one column: nothing to combine
