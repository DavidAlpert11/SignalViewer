"""An Undo while Results is on screen: the question is the older one at once, its answer comes a moment later - and no screen of
Results may break in between (found by a checker, 2026-12-24: two goals, the trade-off, Ctrl+Z twice - the whole app went white)."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _fresh, _idle, _panel  # noqa: E402

TWO = "[{ column: 'energy_wh', direction: 'min', weight: 1 }, { column: 'roll_error_deg', direction: 'min', weight: 1 }]"


def _results(pg):
    pg.locator(".sw-step-btn[data-step=results]").click()
    _idle(pg)
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=wait])")


def test_undo_never_breaks_results(pg):
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    _fresh(pg)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'energy_wh', direction: 'min' } })")
    _idle(pg)
    pg.wait_for_timeout(1500)                                                    # a step of its own: one Undo takes the second goal back, not both
    pg.evaluate(f"window.__svSweeps.ask({{ objectives: {TWO} }})")
    _results(pg)
    assert "roll_error_deg" in pg.locator("[data-testid=sw-picture] svg").first.text_content()
    screens = [None, "trade-off", "Charts and maps", "Decide", "Journal"]
    for item in screens:
        _results(pg)
        if item:
            _panel(pg, item)
            _idle(pg)
        for keys in (["Control+z"] * 3, ["Control+y"] * 3):
            for k in keys:                                                      # fast, and then slowly: before and after each answer
                pg.keyboard.press(k)
            pg.wait_for_selector(".fr-answer")
            _idle(pg)
            for k in reversed(keys):
                pg.keyboard.press("Control+y" if k.endswith("z") else "Control+z")
                pg.wait_for_timeout(120)
                assert pg.locator(".topbar").count() == 1 and pg.locator(".fr-answer").count() == 1, (item, errors)
                _idle(pg)
            for k in keys:
                pg.keyboard.press(k)
            _idle(pg)
        if pg.locator(".fr-back").count():
            pg.locator(".fr-back").first.click()
    assert not errors, errors
