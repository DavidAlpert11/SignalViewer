"""TR9 (owner, 2026-12-06): working assumptions - a role in the Columns step; Results ▸ Across studies every
combination of them (the example *a sweep: three working assumptions*: payload, wind and air temperature), each one
alone wrong, a combination left out or the values paired by index, all in a background job."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, open_example  # noqa: E402,F401

V = "[data-testid=across]"


def _open(pg):
    open_example(pg, "sweepAssumptions")
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.idle() && window.__svSweeps.doc()?.view.center === 'across'")
    pg.wait_for_selector(f"{V}[data-multi='1'] .sw-across-sens tbody tr >> nth=1", timeout=60000)


def test_three_assumptions_their_combinations_and_each_alone_wrong(pg):
    _open(pg)
    v = pg.locator(V)
    assert v.locator(".sw-across-assume b").all_inner_texts() == ["payload_kg", "wind_mps", "air_temp_c"]
    # 27 combinations listed, one left out by the study (a 3 kg delivery in 12 m/s on a 40 °C day is not flown)
    combos = v.locator(".sw-across-combo-list label[data-combo]")
    assert combos.count() == 27
    assert not v.locator(".sw-across-combo-list label[data-combo='3 / 12 / 40'] input").is_checked()
    assert "26 of 27" in v.locator(".sw-across-combos summary").inner_text()
    # the set chosen for the planned mission: the payload alone wrong fails both times, a cold day once
    planned = v.locator(".sw-across-sens tr[data-anchor='2 / 6 / 20']")
    assert planned.locator("td[data-column='payload_kg']").get_attribute("data-fails") == "2"
    assert planned.locator("td[data-column='air_temp_c']").get_attribute("data-fails") == "1"
    assert v.locator(".sw-across-matrix:not(.sw-across-sens) thead th").count() == 27     # the row's name + 26 combinations
    # TR10: the goal at every combination - the band of the sets that hold at each, the two chosen sets on it
    level = v.locator("[data-part=level] figure[data-level='26']")
    assert level.locator("rect.sw-across-band").count() == 25           # 1 / 12 / 0: no set holds there
    assert level.locator("g[data-anchor] path.sw-across-line").count() == 2
    # owner, 2026-12-07: each chosen set its own colour (the legend's swatches differ), the 26 values slanted - none on
    # top of another
    keys = v.locator("figure[data-violins] .sw-across-legend .sw-across-key.box").evaluate_all(
        "ks => [...new Set(ks.slice(0, 2).map(k => getComputedStyle(k).backgroundColor))]")
    assert len(keys) == 2
    assert v.locator("figure[data-violins] svg text[transform*='rotate(-40)']").count() >= 26
    # a combination back in: the answer has it
    v.locator(".sw-across-combo-list label[data-combo='3 / 12 / 40'] input").check()
    pg.wait_for_function("!window.__svSweeps.doc().question.across.drop")
    pg.wait_for_function("document.querySelectorAll('[data-testid=across] .sw-across-matrix:not(.sw-across-sens) thead th').length === 28", timeout=60000)


def test_paired_by_index(pg):
    _open(pg)
    v = pg.locator(V)
    v.locator("select[aria-label='Combinations']").select_option("index")
    pg.wait_for_function("window.__svSweeps.doc().question.across.pairing === 'index'")
    pg.wait_for_function("document.querySelectorAll('[data-testid=across] .sw-across-combo-list label[data-combo]').length === 3")
    assert v.locator(".sw-across-combo-list label[data-combo]").evaluate_all("ls => ls.map(l => l.dataset.combo)") == \
        ["2 / 6 / 20", "1 / 0 / 0", "3 / 12 / 40"]                    # the example's likelihood order: the planned first
    pg.wait_for_function("document.querySelectorAll('[data-testid=across] .sw-across-matrix:not(.sw-across-sens) thead th').length === 4", timeout=60000)


def test_the_columns_step_role(pg):
    _open(pg)
    pg.locator(".sw-step-btn[data-step='roles']").click()
    radio = pg.locator("input[aria-label='air_temp_c: assume']")
    assert radio.is_checked()
    pg.locator("input[aria-label='air_temp_c: hold']").check()             # a scenario only: no longer an assumption
    pg.wait_for_function("JSON.stringify(window.__svSweeps.doc().question.assume) === '[\"payload_kg\",\"wind_mps\"]'")
    assert pg.evaluate("window.__svSweeps.doc().columns.find(c => c.name === 'air_temp_c').role") == "hold"
    pg.locator("input[aria-label='air_temp_c: assume']").check()
    pg.wait_for_function("window.__svSweeps.doc().question.assume.length === 3")
    pg.locator("input[aria-label='wind_mps: param']").check()               # another role: out of the assumptions
    pg.wait_for_function("JSON.stringify(window.__svSweeps.doc().question.assume) === '[\"payload_kg\",\"air_temp_c\"]'")
    pg.locator(".sw-step-btn[data-step='results']").click()
    pg.wait_for_selector(f"{V} .sw-across-assume b >> nth=1")
    assert pg.locator(f"{V} .sw-across-assume b").all_inner_texts() == ["payload_kg", "air_temp_c"]


def test_from_the_most_likely_to_the_least(pg):
    """Owner, 2026-12-06: "order the assumptions from the likely to the less likely" - each assumption's values, the
    most likely first; the combinations and the charts follow."""
    _open(pg)
    v = pg.locator(V)
    row = v.locator(".sw-across-order-row[data-order='payload_kg']")
    assert row.locator(".sw-across-order-v").evaluate_all("vs => vs.map(x => x.dataset.v)") == ["2", "1", "3"]
    first = "document.querySelector('[data-testid=across] .sw-across-combo-list label[data-combo]').dataset.combo"
    assert pg.evaluate(first) == "2 / 6 / 20"                               # every assumption at its most likely
    # 3 kg more likely than 1 kg: the order of the study and of the combinations changes, the answer follows
    row.locator(".sw-across-order-v[data-v='3'] button").first.click()
    pg.wait_for_function("JSON.stringify(window.__svSweeps.doc().question.across.order.payload_kg) === '[2,3,1]'")
    order = v.locator(".sw-across-combo-list label[data-combo]").evaluate_all("ls => ls.map(l => l.dataset.combo)")
    assert order[:3] == ["2 / 6 / 20", "2 / 6 / 0", "2 / 0 / 20"] and order.index("3 / 6 / 20") < order.index("1 / 6 / 20")
    pg.wait_for_function("""(() => { const th = [...document.querySelectorAll('[data-testid=across] .sw-across-matrix:not(.sw-across-sens) thead th')].map(t => t.textContent.trim());
      const at = (v) => th.findIndex(t => t.endsWith('= ' + v));
      return at('3 / 6 / 20') > 0 && at('3 / 6 / 20') < at('1 / 6 / 20'); })()""", timeout=60000)
    # back to the table's order
    v.locator(".sw-across-order button.btn.outline").click()
    pg.wait_for_function("!window.__svSweeps.doc().question.across.order")
