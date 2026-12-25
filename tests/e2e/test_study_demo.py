"""W18 (2026-11-13): the smart-sweep demo - Help ▸ Examples opens it; Next round twice: the convergence chart
has two points and the run counter is right (768 start runs + 20 candidates x 12 runs)."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, open_example  # noqa: E402,F401


def test_next_round_twice(pg):
    open_example(pg, "smartSweepDemo")                  # EX: Help ▸ Examples ▸ a smart sweep on your PC
    pg.wait_for_selector(".dm-strip")
    if pg.locator(".dm-reset").is_enabled():                     # a demo left by an earlier run: start again
        pg.locator(".dm-reset").click()
        pg.locator(".dialog-foot .btn.primary").click()
        pg.wait_for_function("document.querySelector('.dm-strip').dataset.round === '0'")
    for k, runs in ((1, 768), (2, 1008)):
        pg.locator(".dm-next").click()
        pg.wait_for_function(f"document.querySelector('.dm-chart').dataset.points === '{k}' && "
                             "document.querySelector('[data-shot=demo]').dataset.settled === '1'", timeout=120000)
        assert pg.locator(".dm-strip").get_attribute("data-done") == str(runs)
    assert pg.locator(".dm-chart .dm-pt").count() == 2
    assert "full-grid optimum" in pg.locator(".dm-sentence").inner_text()
    assert pg.locator(".cp-space .cp-best").count() == 1


@pytest.mark.parametrize("lang", ["en", "he"])
def test_run_until_converged_writes_the_answer(pg, lang):
    """M34 FR6: at convergence the loop's page writes the best set in words - Kp = ..., Ki = ..., Kd = ... and its value."""
    import re
    open_example(pg, "smartSweepDemo")                  # EX: Help ▸ Examples ▸ a smart sweep on your PC
    pg.wait_for_selector(".dm-strip")
    if lang == "he":                                    # (after the menu: open_example reads its English labels)
        pg.evaluate("window.__sv.setState({ lang: 'he' })")
        pg.wait_for_function("document.documentElement.dir === 'rtl'")
    if pg.locator(".dm-reset").is_enabled():
        pg.locator(".dm-reset").click()
        pg.locator(".dialog-foot .btn.primary").click()
        pg.wait_for_function("document.querySelector('.dm-strip').dataset.round === '0'")
    pg.locator(".dm-run").click()
    pg.wait_for_selector(".lp-answer", timeout=300000)
    text = pg.locator(".lp-answer").inner_text()
    for gain in ("Kp", "Ki", "Kd"):
        assert re.search(rf"\b{gain}\w* = -?[0-9.]+", text, re.I), text
    assert re.search(r"[0-9]", text.split("·")[-1]), text                  # and its value
    if lang == "en":
        # EX: the example's last step (it took in *one gain set, three drones*) - the line offers the three drones'
        # study once the sweep has converged; its button opens it on the shared answer
        nxt = pg.locator(".demo-guide[data-demo='smartSweepDemo'][data-step='3'] .demo-next")
        nxt.wait_for(timeout=30000)
        assert nxt.inner_text() == "Open the three drones' study"
        nxt.click()
        pg.wait_for_selector("[data-shot='study'][data-settled='1']", timeout=60000)
        pg.wait_for_function("document.querySelector('.cp-count')?.innerText.startsWith('14 of 150 combinations meet the limits in every table')", timeout=60000)
        pg.wait_for_selector(".demo-guide[data-demo='smartSweepDemo'][data-step='done']")
        assert "14 of 150 gain values meet the limits for every drone" in pg.locator(".demo-guide .demo-text").inner_text()
