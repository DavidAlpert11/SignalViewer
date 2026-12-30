"""MS-1 (owner, 2026-12-22): the goal or the columns changed in the middle of a study, and a table with empty columns -
what the page says and does. The study: two rounds run by the loop itself (backend/tests/test_mid_study.py's stand-in
program), then opened in the app."""
import json
import os
import pathlib
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import part, set_kind  # noqa: E402
from test_features import env, pg, goto_folder, set_language  # noqa: E402,F401
from test_sweeps_flow import _tools  # noqa: E402
from test_sweeps_workspace import _field, _flow, _run_tab  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for p in (os.path.join(ROOT, "backend"), os.path.join(ROOT, "backend", "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

STUDY = "window.__svStudy.state()"


def _two_rounds(pg, name):
    import test_mid_study as M
    folder = pathlib.Path(pg.env["out"]) / name
    folder.mkdir(parents=True, exist_ok=True)
    path = M.make(folder)
    M.rounds(path, 2)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function(f"{STUDY}.study && ({STUDY}.study.history || []).length === 2 && ({STUDY}.loopProgress?.points || []).length === 2")
    return path


def _shot(pg, name):
    if os.environ.get("SV_SHOTS"):
        pg.wait_for_timeout(700)
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], f"mid_{name}.png"))


def _what_varies(pg):
    _flow(pg, "columns")
    pg.wait_for_selector(".pl-cols tr[data-col='Kp']")


def _run_round(pg, k):
    _flow(pg, "next")
    pg.locator(".lp-next").click()
    pg.wait_for_function(f"(() => {{ const p = {STUDY}.loopProgress; return p && !p.running && p.points.length === {k} }})()", timeout=90000)
    assert pg.evaluate(f"{STUDY}.loopProgress.error") == ""


def test_a_column_renamed_after_rounds_keeps_them(pg):
    """C7: Kp -> P in What varies - the earlier rounds' sets follow (no "P = null", nothing "not run" again), the
    program still gets its {{Kp}}, and the next round goes on."""
    _two_rounds(pg, "ms_rename")
    left = pg.evaluate(f"{STUDY}.loopProgress.tried.length")
    best = pg.evaluate(f"{STUDY}.loopProgress.best")
    _what_varies(pg)
    _field(pg, ".pl-cols tr[data-col='Kp'] .sw-col-name input", "P")
    pg.wait_for_function(f"({STUDY}.study.tables[0].rename || {{}}).Kp === 'P'")
    st = pg.evaluate(f"{STUDY}.study")
    assert [x["name"] for x in st["shared"]] == ["P", "Ki", "Kd"] and "{{Kp}}" in st["launcher"]["params_template"]
    # said at once, before the study is saved: the same sets under the new name, the same best, the same goal
    pg.wait_for_function(f"Object.keys({STUDY}.loopProgress.best?.values || {{}}).includes('P')")
    p = pg.evaluate(f"{STUDY}.loopProgress")
    assert p["goal_changed"] is False and p["best"]["score"] == pytest.approx(best["score"])
    assert len(p["tried"]) == left and all(x["values"]["P"] is not None for x in p["tried"])
    _flow(pg, "next")
    assert pg.locator(".ms-notes").count() == 0                       # nothing to say: nothing was lost
    _run_round(pg, 3)
    p = pg.evaluate(f"{STUDY}.loopProgress")
    assert all(x["values"]["P"] is not None for x in p["tried"]) and len(p["tried"]) > left
    assert p["best"] and set(p["best"]["values"]) == {"P", "Ki", "Kd"}
    assert [x["new_goal"] for x in p["points"]] == [False, False, False]


def test_the_goal_changed_between_rounds_is_said(pg):
    """B: min energy -> max phase_margin in the study file's goal - the note on Next runs, no stale best in the round
    box, the chart draws the new goal's rounds only; the next round goes on."""
    path = _two_rounds(pg, "ms_goal")
    _flow(pg, "next")
    assert pg.locator(".ms-notes").count() == 0 and pg.locator(".rc-next .lp-best").count() == 1
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    d["tables"][0]["objective"] = {"expr": "phase_margin", "sense": "max"}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function(f"{STUDY}.loopProgress?.goal_changed === true")
    _flow(pg, "next")
    note = pg.locator(".ms-notes .ms-goal")
    note.wait_for()
    text = note.inner_text()
    assert "The goal changed: everything was ranked again" in text
    assert "min energy" in note.get_attribute("title")
    assert pg.locator(".rc-next .lp-best").count() == 0 and pg.locator(".rc-next .lp-answer").count() == 0     # not the old goal's best
    _run_round(pg, 3)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)  # every round ends in Results: back to the rounds
    _flow(pg, "next")
    pg.wait_for_selector(".rc-next .lp-best")
    assert pg.locator(".ms-notes .ms-goal").count() == 0               # a round was judged by it: said no more (it stood there for rounds); Rounds has where it changed
    assert pg.locator(".rc-next .lp-best").count() == 1
    # Rounds: "another goal" on round 3, and the chart's line is round 3 alone
    _run_tab(pg, "rounds")
    pg.wait_for_selector(".lp-rounds tr[data-round='3']")
    assert "another goal" in pg.locator(".lp-rounds tr[data-round='3']").inner_text()
    chart = pg.locator(".dm-chart").first
    assert chart.get_attribute("data-points") == "1" and chart.get_attribute("data-earlier") == "2"
    assert pg.locator(".dm-chart .dm-goal-cut").count() == 1


def test_an_input_added_after_rounds_asks_its_value(pg):
    """C8: Kf added in What varies - Next runs says the earlier runs have no value for it and that the command does
    not send it; the value typed ("Earlier runs were made with Kf = 0") makes them sets of the study again."""
    _two_rounds(pg, "ms_add")
    _what_varies(pg)
    from test_sweeps_workspace import _plan_col
    _plan_col(pg, "Kf", "0, 1, 2")
    pg.wait_for_function(f"({STUDY}.loopProgress?.changes?.added || []).some(a => a.column === 'Kf')")
    _flow(pg, "next")
    added = pg.locator(".ms-notes .ms-added[data-col='Kf']")
    added.wait_for()
    assert "Kf was added after round 2" in added.inner_text()
    assert "Kf: not sent to your program" in pg.locator(".ms-notes .ms-unsent").inner_text()
    assert pg.evaluate(f"{STUDY}.loopProgress.best") is None           # no "Kf = null" best
    _field(pg, ".ms-notes .ms-added[data-col='Kf'] .ms-fill", "0")
    pg.wait_for_function(f"({STUDY}.study.tables[0].fill || {{}}).Kf === 0 && {STUDY}.loopProgress.changes.added[0].fill === 0")
    assert "count as made with Kf = 0" in pg.locator(".ms-notes .ms-added[data-col='Kf']").inner_text()
    tried = pg.evaluate(f"{STUDY}.loopProgress.tried")
    assert tried and all(x["values"]["Kf"] == 0 for x in tried)


def test_what_is_typed_is_not_lost_when_the_study_changes_under_it(pg):
    """An answer of the server that gave the column a value while its values were typed built the field anew: what was typed was gone (seen on slow machines)."""
    _two_rounds(pg, "ms_typed")
    _what_varies(pg)
    from test_sweeps_workspace import _plan_col
    _plan_col(pg, "Kf", "0, 1")
    f = pg.locator(".pl-cols tr[data-col='Kf'] .pl-text")
    f.fill("0, 1, 2")
    study = "(t) => { const w = window.__svSweeps, s = w.state(), x = structuredClone(s.common.study); x.search.params.Kf.text = t; w.setState({ common: { ...s.common, study: x } }); }"
    pg.evaluate(study, "5, 6")
    pg.wait_for_timeout(300)
    assert f.input_value() == "0, 1, 2"
    f.press("Enter")
    pg.wait_for_function(f"{STUDY}.study.search.params.Kf.text === '0, 1, 2'")
    pg.evaluate(study, "7, 8")                                          # nothing typed: the field follows the study
    pg.wait_for_function("document.querySelector(\".pl-cols tr[data-col='Kf'] .pl-text\").value === '7, 8'")


def test_the_page_stays_while_the_studys_table_opens_by_itself(pg):
    """A study with rounds opens its table by itself a moment later. The Columns step was left for Data and come back to: the page was built anew, what was being
    typed was gone and the caret with it."""
    _two_rounds(pg, "ms_opens")
    _what_varies(pg)
    pg.locator(".pl-new").click()
    pg.evaluate("window.__field = document.querySelector('.pl-new')")
    pg.keyboard.type("K")
    pg.wait_for_function("window.__svSweeps.state().studies.length === 1 && !!window.__svSweeps.state().studies[0].answer", timeout=60000)
    pg.keyboard.type("f")
    assert pg.evaluate("window.__field.isConnected && document.activeElement === window.__field && window.__field.value") == "Kf"


def test_one_editor_after_the_rounds_with_the_table_open(pg):
    """SF-3: with the study's table open the Columns step is the study's own editor, as before round 1 (it was another
    screen, with no + Column, no File and another order): what the program wrote, an input added - its value then asked
    in its row -, an input out, all in the one definition; no second way to it in Data."""
    _two_rounds(pg, "ms_role")
    pg.wait_for_function("window.__svSweeps.idle() && !!window.__svSweeps.doc()")          # it opens by itself (J25)
    _flow(pg, "data")
    pg.wait_for_selector(".sw-flow[data-flow=data] .sw-pickbar")         # the study's table, open in Data
    _flow(pg, "columns")
    pg.wait_for_selector("[data-part=setup] .pl-cols tr[data-col='Kd'][data-role=param]")
    for sel in (".pl-new", ".pg-now[data-goal='1']", ".sw-best-line"):
        assert pg.locator(sel).count() >= 1, sel
    # one truth: the study's own "overshoot < 4" in its column's cell and in the goal on top
    pg.wait_for_function("document.querySelector('.pl-cols tr[data-col=overshoot] .gw-also')?.firstChild?.textContent === 'below 4'")
    assert "below 4" in pg.locator(".pg-now").inner_text() and pg.locator(".toast", has_text="start clean").count() == 0
    assert part(pg, "tools").locator(".ec-results-only").count() == 1                      # the next rounds cannot use it
    part(pg, "goal").locator(".sw-optimize-now").wait_for()
    _shot(pg, "en_after_rounds")
    # an input added: what it was in the rounds that ran without it, asked in its row; one Undo each
    _field(pg, ".pl-new", "Kf")
    _field(pg, ".pl-cols tr[data-col='Kf'] .pl-text", "0 to 2 step 1")
    pg.wait_for_function("document.querySelector(\".pl-cols tr[data-col='Kf'] .pl-read-as\")?.dataset.readAs === '0:1:2'")     # the words stay in the field (RES-1)
    ask = pg.locator(".pl-cols tr[data-col='Kf'] .pl-added")
    ask.wait_for()
    assert "Rounds 1-2 ran without" in ask.inner_text()
    pg.locator(".pl-cols tr[data-col='Kf'] [data-kind=param]").click()
    _shot(pg, "en_added")
    set_language(pg, "he")
    _shot(pg, "he_added")
    set_language(pg, "en")
    _field(pg, ".pl-cols tr[data-col='Kf'] .ec-fill", "0")
    pg.wait_for_function(f"({STUDY}.study.tables[0].fill || {{}}).Kf === 0")
    pg.wait_for_selector(".pl-cols tr[data-col='Kf'] .pl-added[data-fill='0']")
    # an input out: what it does to the table of all rounds, said
    set_kind(pg, "Kd", "ignore")
    pg.wait_for_selector(".pl-changes [data-code=table_removed][data-column=Kd]")
    assert [x["name"] for x in pg.evaluate(f"{STUDY}.study.shared")] == ["Kp", "Ki", "Kf"]
    pg.wait_for_function("window.__svSweeps.doc().columns.find((c) => c.name === 'Kd').role === 'ignore'")
    _flow(pg, "data")
    assert pg.locator(".sw-nav [data-nav=setup]").count() == 0


def test_empty_columns_are_said_and_hidden_in_one_click(pg):
    """D12: a table with empty columns - one notice with *Hide them*, *empty* in Columns, and back with *Show them*."""
    folder = pathlib.Path(pg.env["out"]) / "ms_empty"
    folder.mkdir(parents=True, exist_ok=True)
    rows = ["Kp,Ki,wind,overshoot,notes,,"]
    for kp in (1, 2, 3):
        for ki in (1, 2, 3):
            for w in (0, 5):
                rows.append(f"{kp},{ki},{w},{abs(kp * ki - 3) + 0.2 * w + 0.01 * kp:.4f},,,")
    (folder / "with_empty.csv").write_bytes(("\n".join(rows) + "\n").encode())
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.locator(".sw-welcome .sw-open-any").click()
    goto_folder(pg, str(folder))
    pg.locator(".dialog .dialog-body .fs-row", has_text="with_empty.csv").first.click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-study-wrap")
    toast = pg.locator(".toast", has_text="3 empty columns were left out of the roles (notes, column 6, column 7)")
    toast.wait_for()
    _flow(pg, "data")
    said = pg.locator(".sw-empty-said")                                # on the page too, after the notice is gone
    assert "3 empty columns (notes, column 6, column 7)" in said.inner_text()
    toast.locator("button", has_text="Hide them").click()
    said.wait_for(state="detached")
    _tools(pg)
    pg.locator(".sw-line-per [data-tab=runs]").click()                 # every run, every column of the table
    box = pg.locator(".sw-empty-cols")
    box.wait_for()
    assert box.get_attribute("data-hidden") == "1" and "3 empty columns are hidden" in box.inner_text()
    heads = pg.locator(".sw-raw .sw-table thead th").all_inner_texts()
    assert not any("notes" in h or "column 6" in h for h in heads) and any("overshoot" in h for h in heads)
    box.locator(".sw-empty-toggle").click()                            # Show them
    pg.wait_for_function("document.querySelector('.sw-empty-cols')?.dataset.hidden === '0'")
    assert any("notes" in h for h in pg.locator(".sw-raw .sw-table thead th").all_inner_texts())
    _flow(pg, "columns")
    row = pg.locator("tr[data-col='notes']").first
    row.wait_for()
    assert "empty - no value in any run" in row.inner_text() and "the same in every run" not in row.inner_text()
    for n in ("notes", "column 6", "column 7"):                        # left out of the roles: Not used
        assert pg.locator(f"tr[data-col='{n}']").first.get_attribute("data-role") == "ignore"


def test_a_scenario_added_after_rounds_goes_on(pg):
    """MS-2 (the owner, 2026-12-30): stop, add a scenario column in Columns, go on - its earlier value is asked for, the round runs."""
    import test_mid_study as M
    from columns_ui import give, new_column
    _two_rounds(pg, "ms_scenario")
    _flow(pg, "columns")
    new_column(pg, "wind")
    give(pg, "wind", "0, 5", "hold")
    pg.wait_for_function(f"JSON.stringify({STUDY}.study.start.scenarios.T1?.wind) === '[0,5]'")
    pg.evaluate("t => window.__svStudy.edit((s) => ({ ...s, launcher: { ...s.launcher, params_template: t } }))", M.template(["Kp", "Ki", "Kd", "wind"]))
    _flow(pg, "next")
    pg.wait_for_selector(".ms-added[data-col=wind] .ms-fill")
    _shot(pg, "scenario")
    _run_round(pg, 3)
    last = pg.evaluate(f"{STUDY}.study.history[2].proposals.map((p) => p.values.wind)")
    assert set(last) == {0, 5} and pg.evaluate(f"!!{STUDY}.loopProgress.best")
    _flow(pg, "results")
    pg.wait_for_function("(window.__svSweeps.doc()?.columns ?? []).some((c) => c.name === 'wind')")
