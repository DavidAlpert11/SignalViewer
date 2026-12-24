"""TR9 (owner, 2026-12-06): working assumptions - a role in the Columns step; Results ▸ Across studies every
combination of them (the example *a sweep: three working assumptions*: payload, wind and air temperature), each one
alone wrong, a combination left out or the values paired by index, all in a background job."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, open_example  # noqa: E402,F401

V = "[data-testid=across]"
# TR23: the tab shows the decision view (the saved page's own) - read through its frame
D = "document.querySelector('iframe.sw-decision')?.contentDocument"


def _cases(pg):
    """The decision's cases in its order (the All options table's columns)."""
    return pg.evaluate(f"[...({D}?.querySelectorAll('#score tr:first-child th') || [])].slice(1, -1).map(t => t.firstChild.textContent.trim())")


def _wait_cases(pg, n):
    pg.wait_for_function(f"({D}?.querySelectorAll('#tuneBtns button.tb') || []).length === {n}", timeout=60000)


def _open(pg):
    open_example(pg, "sweepAssumptions")
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.idle() && window.__svSweeps.doc()?.view.center === 'across'")
    pg.wait_for_selector(f"{V}[data-multi='1'] iframe.sw-decision", timeout=60000)
    pg.wait_for_function(f"{D}?.querySelector('#props .prop')", timeout=60000)


def _setup(pg):
    """R48-B2: the setup (assumptions, order, combinations) is one folded line - unfold it."""
    pg.locator(f"{V} .sw-across-setup > summary").click()
    pg.wait_for_selector(f"{V} .sw-across-setup[open]")


def test_three_assumptions_their_combinations_and_each_alone_wrong(pg):
    _open(pg)
    v = pg.locator(V)
    # R48-B2: folded to one line, the decision first; the order's chips say rank and value apart
    assert pg.evaluate(f"!document.querySelector('{V} .sw-across-setup').open")
    assert v.locator(".sw-across-setup-line").inner_text() == \
        "3 assumptions: payload_kg / wind_mps / air_temp_c · 26 of 27 combinations · most likely 2 / 6 / 20"
    _setup(pg)
    assert v.locator(".sw-across-setup .sw-across-assume b").all_inner_texts() == ["payload_kg", "wind_mps", "air_temp_c"]
    assert v.locator(".sw-across-order-row[data-order='payload_kg'] .sw-across-order-v").first.inner_text().split() == ["‹", "#1", "2", "›"]
    assert v.locator(".sw-across-assume b").all_inner_texts() == ["payload_kg", "wind_mps", "air_temp_c"]
    # 27 combinations listed, one left out by the study (a 3 kg delivery in 12 m/s on a 40 °C day is not flown)
    combos = v.locator(".sw-across-combo-list label[data-combo]")
    assert combos.count() == 27
    assert not v.locator(".sw-across-combo-list label[data-combo='3 / 12 / 40'] input").is_checked()
    assert "26 of 27" in v.locator(".sw-across-combos summary").inner_text()
    # the decision: every combination a case (26), the planned one first, three offers - no setting holds in all
    _wait_cases(pg, 26)
    assert _cases(pg)[0] == "If 2 / 6 / 20" and len(_cases(pg)) == 26
    kinds = pg.evaluate(f"[...{D}.querySelectorAll('#props .prop')].map(p => p.dataset.kind)")
    assert kinds == ["greedy", "compromise"]                   # the compromise: good in the most cases
    # R48-B3: the recommended best result breaks a limit elsewhere - amber (not green); the other red. K2: no ★ on it - the study's own
    # conclusion is that no combination meets the limits in every case
    assert pg.evaluate(f"[...{D}.querySelectorAll('#props .prop.t-warn.rec, #props .prop.t-bad[data-kind=compromise]')].length") == 2
    assert pg.evaluate(f"{D}.querySelectorAll('.recb').length") == 0
    assert pg.evaluate(f"{D}.querySelector('#mVerdict .rec').className") == "rec warn"
    # R48-B4: the offer that does not exist is one line, not an empty card
    assert pg.evaluate(f"{D}.querySelector('#props .pnone[data-kind=safe]').textContent").startswith("Safest: no combination meets the limits in every case")
    assert pg.evaluate(f"{D}.querySelector('#tradeTitle').textContent") == "What it would take"
    # R48-B5: said once - the decision links to What it would take, whose Apply is the only one
    assert pg.evaluate(f"{D}.querySelectorAll('button[data-act=apply]').length") == 1
    assert pg.evaluate(f"{D}.querySelector('#mDecide a[data-to=trade]').textContent") == "What it would take"
    # a combination back in: the answer has it
    v.locator(".sw-across-combo-list label[data-combo='3 / 12 / 40'] input").check()
    pg.wait_for_function("!window.__svSweeps.doc().question.across.drop")
    _wait_cases(pg, 27)


def test_paired_by_index(pg):
    _open(pg)
    _setup(pg)
    v = pg.locator(V)
    v.locator("select[aria-label='Combinations']").select_option("index")
    pg.wait_for_function("window.__svSweeps.doc().question.across.pairing === 'index'")
    pg.wait_for_function("document.querySelectorAll('[data-testid=across] .sw-across-combo-list label[data-combo]').length === 3")
    assert v.locator(".sw-across-combo-list label[data-combo]").evaluate_all("ls => ls.map(l => l.dataset.combo)") == \
        ["2 / 6 / 20", "1 / 0 / 0", "3 / 12 / 40"]                    # the example's likelihood order: the planned first
    _wait_cases(pg, 3)


def test_the_columns_step_role(pg):
    _open(pg)
    pg.locator(".sw-step-btn[data-step='roles']").click()
    radio = pg.locator("select[aria-label='Role of air_temp_c'][data-role='assume']")
    assert radio.count() == 1
    pg.locator("select[aria-label='Role of air_temp_c']").select_option("hold")             # a scenario only: no longer an assumption
    pg.wait_for_function("JSON.stringify(window.__svSweeps.doc().question.assume) === '[\"payload_kg\",\"wind_mps\"]'")
    assert pg.evaluate("window.__svSweeps.doc().columns.find(c => c.name === 'air_temp_c').role") == "hold"
    pg.locator("select[aria-label='Role of air_temp_c']").select_option("assume")
    pg.wait_for_function("window.__svSweeps.doc().question.assume.length === 3")
    pg.locator("select[aria-label='Role of wind_mps']").select_option("param")               # another role: out of the assumptions
    pg.wait_for_function("JSON.stringify(window.__svSweeps.doc().question.assume) === '[\"payload_kg\",\"air_temp_c\"]'")
    pg.locator(".sw-step-btn[data-step='results']").click()
    pg.wait_for_selector(f"{V} .sw-across-assume b >> nth=1", state="attached")
    assert pg.locator(f"{V} .sw-across-assume b").all_text_contents() == ["payload_kg", "air_temp_c"]


def test_from_the_most_likely_to_the_least(pg):
    """Owner, 2026-12-06: "order the assumptions from the likely to the less likely" - each assumption's values, the
    most likely first; the combinations and the charts follow."""
    _open(pg)
    _setup(pg)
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
    pg.wait_for_function(f"""(() => {{ const th = [...({D}?.querySelectorAll('#score tr:first-child th') || [])].map(t => t.firstChild.textContent.trim());
      const at = (v) => th.indexOf('If ' + v);
      return at('3 / 6 / 20') > 0 && at('3 / 6 / 20') < at('1 / 6 / 20'); }})()""", timeout=60000)
    # back to the table's order
    v.locator(".sw-across-order button.btn.outline").click()
    pg.wait_for_function("!window.__svSweeps.doc().question.across.order")
