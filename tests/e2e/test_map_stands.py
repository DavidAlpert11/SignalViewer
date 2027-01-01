"""MAP M6, the trial: buildings and masts that really stand there, on the 3D map. THE LIMITS, written before the code (2027-01-01) from
docs/dev/briefs/MAP_2_0.md; not loosened after a result.

    SV_CHROMIUM=/opt/pw-browsers/chromium python -m pytest tests/e2e/test_map_stands.py -q"""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env  # noqa: E402,F401
from test_map_memory import DRAW_BUDGET_S, _close_files, _open_map, _page, _whole  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))

MAX_MB = 60                # heap and graphics memory together
MAX_THINGS = 20_000
STANDS = "window.__svStands && Object.values(window.__svStands)[0]"


def _stands(pg):
    pg.wait_for_function(f"() => {{ const s = {STANDS}; return !!s && s.ready; }}", timeout=DRAW_BUDGET_S * 1000, polling=200)
    return pg.evaluate(STANDS)


@pytest.mark.parametrize("full", [False, True], ids=["light", "full"])
def test_it_stands_within_the_budget_and_is_given_back(env, gl_browser, full):
    ctx, pg, errors = _page(env, gl_browser, full)
    _open_map(pg, "ardupilot")
    got = _stands(pg)
    assert 0 < got["things"] <= MAX_THINGS, got
    assert 0 < got["bytes"] / 2**20 <= MAX_MB, got
    assert "trees" not in got or not (got["trees"] and not full)          # no trees in the light mode
    _whole(pg)
    _close_files(pg)
    assert pg.evaluate("window.__svProbe()")["gl"] == 0
    assert pg.evaluate(f"!({STANDS})")                                     # given back with the map
    assert not errors, errors
    ctx.close()


def test_the_flight_never_waits_for_it(env, gl_browser):
    """The order, forced: the answer with the buildings is held back, and the whole map with its track stands without it."""
    ctx, pg, errors = _page(env, gl_browser, False)
    held = []
    pg.route("**/api/stands*", lambda r: held.append(r))
    with pg.expect_request("**/api/stands", timeout=DRAW_BUDGET_S * 1000):      # it is asked for
        _open_map(pg, "ardupilot")
    pg.wait_for_function("() => document.querySelector('.globe3d-host') && !document.querySelector('.globe3d-host.arriving')", timeout=DRAW_BUDGET_S * 1000)
    pg.wait_for_function("() => { const s = window.__svStands; return !s || !Object.values(s).some((x) => x.ready); }")
    assert held                                            # ... and the map did not need it
    for r in held:
        r.continue_()
    _stands(pg)
    # the landscape has houses drawn by rule: the real ones are not put among them
    pg.evaluate("window.__sv.setState({ geoBase: 'land' })")
    pg.wait_for_function(f"!({STANDS})", timeout=30000)
    assert not errors, errors
    ctx.close()
