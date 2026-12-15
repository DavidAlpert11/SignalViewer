"""The TM reviewers' non-blocking notes (docs/dev/reviews/tm/signoff.md) - each fixed with a known answer"""
import numpy as np

from svcore import autocheck, verdicts


def test_a_symmetric_limit_is_one_limit():
    """"|pitch| at most 45": the limit 45 and the measured value's size - not "-45" when the nearer side is below"""
    passed = {"judged": "pass", "closest": -15.9, "near": "lo", "margin": 29.1}
    assert verdicts._req_numbers(passed, "range", -45, 45) == (15.9, 45, 29.1)
    failed = {"judged": "fail", "worst": -3.0}                  # 3 below -45
    assert verdicts._req_numbers(failed, "range", -45, 45) == (48.0, 45, -3.0)
    # a range that is not symmetric keeps its sides
    assert verdicts._req_numbers({"judged": "pass", "closest": 2.0, "near": "lo", "margin": 1.0}, "range", 1, 9) == (2.0, 1, 1.0)


def test_results_numbers_to_six_significant_digits():
    """results.json: a float32 sample's 17.087825775146484 is written 17.0878"""
    assert verdicts._sig(17.087825775146484) == 17.0878 and verdicts._sig(0.000123456789) == 0.000123457
    assert verdicts._sig(0.0) == 0.0 and verdicts._sig(None) is None and verdicts._sig(2865.0) == 2865.0


def test_the_tracking_words_carry_the_unit():
    t = np.linspace(0, 20, 401)
    cmd = np.where(t > 5, 10.0, 0.0)
    for name, u in (("Roll [deg]", " deg"), ("RPM", " rpm"), ("ENG.RPM_cmd", " rpm"), ("speed", "")):
        f = autocheck.pair(("cmd", t, cmd), (name, t, cmd + 0.5), autocheck.DEFAULTS)[0]
        assert f["code"] == "tracking" and f["vals"]["u"] == u, (name, f["vals"])
