"""A calmer *More* (the owner, 2026-12-25): what people used is in front, the rest one press further under *All tools…* - and the command
palette finds each by its name. Nothing is gone, and what cannot apply to the study in hand is in neither. SWP-1 (2026-12-28):
in *Columns and goal* and *Run* what fits is in sight - the parts as buttons under the table, the tabs above the runs."""
import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import part  # noqa: E402
from test_features import env, pg  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_flow import _fresh, _idle  # noqa: E402
from test_sweeps_rounds_say import _round  # noqa: E402
from test_sweeps_workspace import _flow  # noqa: E402


def _menu(pg, button):
    """(the lines in front, the lines of *All tools…*)"""
    pg.locator(button).first.click()
    front = [x.strip() for x in pg.locator(".menu.ctx button").all_inner_texts()]
    assert front[-1] == "All tools…"                                             # the last line
    pg.locator(".menu.ctx [data-cmd=sw-all-tools]").click()
    all_ = [x.strip() for x in pg.locator(".menu.ctx.sub button").all_inner_texts()]
    pg.keyboard.press("Escape")
    if pg.locator(".menu.ctx").count():
        pg.keyboard.press("Escape")
    pg.wait_for_selector(".menu.ctx", state="detached")
    return front[:-1], all_


def _row(pg):
    """(the parts' buttons under Columns' table, the lines of its *All tools…*)"""
    front = [x.strip() for x in pg.locator(".ec-part-btn").all_inner_texts()]
    pg.locator(".ec-tools").click()
    rest = [x.strip() for x in pg.locator(".menu.ctx button").all_inner_texts()]
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".menu.ctx", state="detached")
    return front, rest


def _palette(pg, name, there):
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", name)
    pg.keyboard.press("Enter")
    pg.wait_for_selector(there)
    _idle(pg)


def test_more_has_what_people_need_and_all_tools_the_rest(pg):
    _fresh(pg)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'energy_wh', direction: 'min' } })")
    _idle(pg)
    pg.locator(".sw-step-btn[data-step=results]").click()
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=wait])")
    front, rest = _menu(pg, ".fr-more")
    assert rest == ["Journal", "Principal components / clusters", "Self-organising map"], rest
    assert "Decide, in full" in front and "Charts and maps" in front                # there is a scenario to decide by
    assert not {"The goals, compared", "The trade-off between the goals"} & set(front)    # one goal
    _palette(pg, "Journal", "[data-testid=sw-journal]")
    _palette(pg, "Self-organising map", ".sw-pane[data-kind=som]")
    _palette(pg, "Principal components", ".sw-pane[data-kind=pca]")
    _palette(pg, "Decide, in full", ".rv-body[data-panel=across]")
    _palette(pg, "Table tools", ".ec-part[data-part=tools]")
    _palette(pg, "Monte Carlo", ".ec-part[data-part=mc]")
    _palette(pg, "Scenario values that count", ".ec-part[data-part=scenarios]")
    pg.locator(".ec-part-close").click()                                           # (a part few need has its button only while open)
    front, rest = _row(pg)
    assert rest == ["Monte Carlo", "Scenario values that count", "Table tools"] and not set(rest) & set(front)
    part(pg, "tools")
    # no scenario, no assumption, no table to decide by: *Decide* is one of the rest
    pg.evaluate("() => { const s = window.__svSweeps, h = s.doc().columns.filter((c) => c.role === 'hold').map((c) => c.name); s.ask({ removed: h }); }")
    _idle(pg)
    pg.locator(".sw-step-btn[data-step=results]").click()
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=wait])")
    front, rest = _menu(pg, ".fr-more")
    assert "Decide, in full" not in front and rest[0] == "Decide, in full", (front, rest)


def test_a_study_that_runs_a_program_has_monte_carlo_in_sight(pg):
    _open_case(pg, "next_near")
    _flow(pg, "columns")
    front, rest = _row(pg)
    assert {"Conditions on the inputs", "Linked parameters", "Design choices", "Monte Carlo", "More on the goal"} <= set(front), front
    assert "The study's name" in rest and not set(rest) & set(front), (front, rest)
    assert not [x for x in front + rest if x.startswith("Template")]                 # (both are where *Save* is)
    _palette(pg, "The study's name", ".ec-part[data-part=name]")


def test_run_has_its_tabs_in_sight_once_there_are_rounds(pg):
    _open_case(pg, "next_near")
    _flow(pg, "next")
    tabs = lambda: [x.strip() for x in pg.locator(".nr-tabbar [role=tab]").all_inner_texts()]
    assert tabs() == ["Next runs", "Map"] and pg.locator(".rm-more").count() == 0        # nothing to start over yet
    _round(pg, 1)
    _flow(pg, "next")
    pg.wait_for_selector(".nr-tabbar [data-tab=rounds]")
    assert tabs() == ["Next runs", "The runs of round 1", "Rounds so far", "Map"], tabs()
    front = [x.strip() for x in pg.locator(".rm-more").all_inner_texts()]
    assert front == ["More ▾"]
    _flow(pg, "columns")
    _palette(pg, "Map and suggested", ".nr-tabs[data-tab=map]")
