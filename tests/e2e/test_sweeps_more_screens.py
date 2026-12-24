"""The screens behind Results' *More* say what Results says (a checker's walk, 2026-12-24): one best by one function with two goals, no
one best where each combination ran at one wind, today's words, names and never raw ones, and no picture's words without the picture."""
import json
import os
import shutil

import pandas as pd
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _close_studies, _fresh, _idle, _open_table, _panel, _step, _to_sweeps  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RINA = os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests", "data", "rina")


def _plain(x):
    return "".join(c for c in x if c not in "\u2066\u2067\u2068\u2069")


def _settled(pg):
    _idle(pg)
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=wait])", timeout=30000)


def _results(pg):
    pg.locator(".sw-step-btn[data-flow=results]").click()
    _settled(pg)
    if pg.locator(".fr-back").count():
        pg.locator(".fr-back").first.click()
        _settled(pg)


def _design(pg, tmp_path, objectives=("fuel",)):
    shutil.copy(os.path.join(RINA, "design_A.csv"), tmp_path / "design_A.csv")
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "design_A.csv")
    _step(pg, "roles")
    for c, r in (("Kp", "param"), ("Ki", "param"), ("wind", "hold")):
        pg.locator(f"select[aria-label='Role of {c}']").select_option(r)
    objs = ", ".join(f"{{ column: '{o}', direction: 'min', weight: 1 }}" for o in objectives)
    pg.evaluate("window.__svSweeps.ask({ split: 'wind', goal: { column: 'fuel', direction: 'min' } })")
    _idle(pg)
    if len(objectives) > 1:
        pg.evaluate(f"window.__svSweeps.ask({{ objectives: [{objs}] }})")
    _idle(pg)


def test_two_goals_have_one_best_at_each_wind(pg, tmp_path):
    _design(pg, tmp_path, ("fuel", "settle_time"))
    _results(pg)
    card = pg.locator("[data-testid=sw-missed]")
    assert "The best at each wind, fuel + settle_time together" in _plain(card.inner_text())
    said = {x.get_attribute("data-at"): _plain(x.locator(".num").inner_text()).replace("★", "").strip() for x in card.locator("[data-at]").all()}
    assert len(said) == 3 and all(v.startswith("fuel ") and "settle_time " in v for v in said.values()), said
    _panel(pg, "wind by itself")
    pg.locator(".sw-split-bar .linklike").click()
    pg.wait_for_selector(".sw-split-table tbody tr:nth-child(4)")
    rows = [[_plain(c) for c in r.locator("td").all_inner_texts()] for r in pg.locator(".sw-split-table tbody tr").all()]
    assert rows[0][0] == "All together" and rows[0][2:] == ["–", "no one best for all"], rows[0]
    assert {r[0]: r[2] for r in rows[1:]} == said
    # pressed: the headline's star is the same one
    pg.locator(".sw-split-bar .sw-pill", has_text="5").first.click()
    pg.wait_for_selector(".sw-split-bar .sw-pill.on:has-text('5')")
    _settled(pg)
    head = _plain(pg.locator(".fr-answer").inner_text()).split("\n")[0]
    row = next(r for r in rows if r[0] == "5")
    assert all(v in head for v in [x.split(" = ")[1] for x in row[3].split(", ")]), (head, row)


def test_the_goals_compared_name_no_one_best_over_the_winds(pg, tmp_path):
    _design(pg, tmp_path)
    pg.evaluate("""() => { const d = window.__svSweeps.doc().question; const g = d.goals[0];
        window.__svSweeps.ask({ goals: [{ ...g, name: 'smooth' }, { ...g, name: 'quick', optimize: [{ column: 'settle_time', direction: 'min', weight: 1 }] }] }); }""")
    _results(pg)
    _panel(pg, "The goals, compared")
    pg.wait_for_function("document.querySelectorAll('.sw-variants tbody tr')[1]?.innerText.includes('wind 5')")
    first = _plain(pg.locator(".sw-variants tbody tr").first.inner_text())
    card = _plain(pg.locator("[data-testid=sw-missed]").inner_text())
    df = pd.read_csv(tmp_path / "design_A.csv")
    for w, v in df.groupby("wind").fuel.min().items():
        assert f"wind {w}: {v:g}" in first and f"{v:g}" in card, (first, card)
    assert "no one best for all" in first and "Kp = " in first


def test_a_chart_says_what_it_draws(pg):
    _fresh(pg)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'energy_wh', direction: 'min' } })")
    pg.evaluate("window.__svSweeps.ask({ goals: [{ ...window.__svSweeps.doc().question.goals[0], conditions: [{ column: 'roll_error_deg', op: '<=', value: 5 }] }] })")
    _results(pg)
    _panel(pg, "Charts and maps")
    pane = pg.locator(".sw-pane").first
    kind, column = pane.locator("select").first, pane.locator("select").nth(2)
    kind.select_option("history")
    column.select_option("kp_roll")
    pane.locator("svg.sw-chart", has_text="the combinations in their order").wait_for()
    assert "the line" not in pane.locator("svg.sw-chart").text_content() and pane.locator(".sw-history-best").count() == 0
    column.select_option("#goal")
    pane.locator("svg.sw-chart", has_text="the line: the lowest so far").wait_for()
    assert pane.locator(".sw-history-best").count() == 1
    assert not [x for x in column.locator("option").all_inner_texts() if x.startswith("#")]
    kind.select_option("broken")
    pane.locator(".sw-broken-row").first.wait_for()
    k, of = [int(x) for x in pane.locator(".sw-broken-n").first.inner_text().replace(" fail", "").split(" of ")]
    share = pane.locator(".sw-broken-row").first.evaluate("(e) => e.querySelector('i').getBoundingClientRect().width / e.querySelector('.sw-broken-bar').getBoundingClientRect().width")
    assert share == pytest.approx(k / of, abs=.02)
    kind.select_option("compare")
    pane.locator("th", has_text="Combination ").first.wait_for()


def test_the_open_combination_leaves_the_buttons_and_closes_by_escape(pg):
    _fresh(pg)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'energy_wh', direction: 'min' } })")
    _results(pg)
    _panel(pg, "Every run of ★")
    side = pg.locator(".sw-detail")
    side.locator(".sw-runs tbody tr").first.wait_for()
    acts, top = pg.locator(".fr-acts").bounding_box(), side.bounding_box()
    assert acts["y"] + acts["height"] <= top["y"] + 1, (acts, top)
    assert "{run_id}" not in side.inner_text() and "re-run list" not in side.inner_text()
    side.locator("button", has_text="Tick it").click()
    assert "waits in the list of all the combinations" in side.locator(".sw-ticked-where").inner_text()
    pg.keyboard.press("Escape")
    side.wait_for(state="detached")
    pg.locator("[data-act=all]").first.click()
    pg.wait_for_selector(".sw-ticked:has-text('1 ticked')")


def test_the_systems_together_have_one_star_and_one_table_its_own_results(pg, tmp_path):
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", os.path.join(ROOT, "examples", "drones", "drones.svstudy.json"))
    pg.wait_for_function("window.__svStudy.state().result?.rows.length > 0")
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.wait_for_selector(".cp-rank tbody tr[data-rank='1']")
    stars = [x for x in pg.locator(".cp-rank tbody td:first-child").all_inner_texts() if "★" in x]
    assert stars == ["1★"] and "≈" in pg.locator(".cp-rank tbody tr[data-rank='2'] td").first.inner_text()
    text = pg.locator(".cp-panel").inner_text()
    assert "Constraints" not in text and "Limits - one per line" in text and "Pareto" not in text and "envelope" not in text
    # a study of one table, asked for on this screen: its own Results, and its rounds in the journal
    from test_sweeps_results import _study
    folder = tmp_path / "wing"
    _study(folder)
    pg.evaluate("p => window.__svRequestStudy(p)", str(folder / "wing.svstudy.json"))
    pg.wait_for_function("window.__svStudy.state().study?.name === 'wing'")
    _idle(pg)
    pg.evaluate("window.__svSweeps.show('together')")
    pg.locator(".sw-step-btn[data-flow=results]").click()
    _settled(pg)
    assert "second table" not in pg.locator(".sw-flow").inner_text()
    n = len(json.loads((folder / "wing.svstudy.json").read_text())["history"][0]["proposals"])
    _panel(pg, "Journal")
    pg.wait_for_selector(f".sw-journal-rounds li:has-text('round 1: {n} runs sent')")
    assert "Nothing to tell" not in pg.locator("[data-testid=sw-journal]").inner_text()


def test_no_raw_name_in_the_tools_and_an_empty_chart_says_why(pg, tmp_path):
    """The app's own column of several tables is "table" in every list; the report's words are told by their text; contours of runs too far apart."""
    _to_sweeps(pg)
    _close_studies(pg)
    from test_sweeps_data_columns import _add_table
    for k in "AB":
        (tmp_path / f"d_{k}.csv").write_text("a,b,y\n" + "".join(f"{a},{b},{a + b + (k == 'B')}\n" for a, b in ((1, 1.44), (2, 1.43), (2, 1.436), (2, 1.438), (2, 1.44), (2, 1.444))))
    _open_table(pg, tmp_path, "d_A.csv")
    for c, r in (("a", "param"), ("b", "param"), ("y", "output")):
        _step(pg, "roles")
        pg.locator(f"select[aria-label='Role of {c}']").select_option(r)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'y', direction: 'min' } })")
    _results(pg)
    _panel(pg, "Charts and maps")
    pane = pg.locator(".sw-pane").first
    pane.locator("select").first.select_option("contour")
    pane.locator(".empty-note[data-empty]").wait_for()
    assert pane.locator("canvas").count() == 0
    _step(pg, "raw")
    _add_table(pg, tmp_path, "d_B.csv", 2)
    _idle(pg)
    _step(pg, "roles")
    from columns_ui import part
    part(pg, "tools")
    tools = pg.locator(".sw-table-tools")
    tools.wait_for()
    assert "_source" not in " ".join(tools.locator("option").all_text_contents()) and "Table" in tools.locator("option").all_text_contents()
    assert not [x for x in pg.locator("tr[data-col=_source] [title]").evaluate_all("(xs) => xs.map((x) => x.title)") if "_source" in x]


def test_the_reports_words_are_shown_as_words(pg):
    from test_sweeps_across import _open
    _open(pg)
    pg.locator("[data-testid=across] .sw-across-words summary").click()
    names = pg.locator(".sw-across-word > span")
    names.first.wait_for()
    keys = pg.locator(".sw-across-word").evaluate_all("(xs) => xs.map((x) => x.dataset.key)")
    assert not [x for x, k in zip(names.all_inner_texts(), keys) if x == k and x != x.lower()]
