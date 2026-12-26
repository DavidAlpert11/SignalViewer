"""GEN 8 (owner, 2026-12-25: "the physics model, the navigation, the control, the guidance: short, to the point, touching the right
points"): each stage of a run opens with its one answer in the largest text, the small table that proves it and at most two plots;
the others are a press away. And its budget: how many controls and words a stage's screen may have (docs/dev/reviews/wow/drive.py
`count`) - a control more on it has to take the place of another."""
import re

from test_one_count import _open, env, pg, runs  # noqa: F401

COUNT = r"""() => { const root = document.querySelector('.stage'), W = innerWidth, H = innerHeight;
 const vis = e => { if (!e.checkVisibility({opacityProperty:true, visibilityProperty:true})) return false; const r = e.getBoundingClientRect();
   return r.width > 2 && r.height > 2 && r.bottom > 0 && r.right > 0 && r.top < H && r.left < W; };
 const cs = [...root.querySelectorAll('button,a[href],input:not([type=hidden]),select,textarea,[role=button],[role=tab],summary')].filter(vis).filter(e => !e.parentElement.closest('button,a[href],[role=button],summary'));
 const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let words = 0, big = [0, ''], n;
 while (n = tw.nextNode()) { const t = n.data.trim(); if (!t || !vis(n.parentElement)) continue; words += t.split(/\s+/).filter(x => /[\p{L}\p{N}]/u.test(x)).length;
   const s = parseFloat(getComputedStyle(n.parentElement).fontSize); if (s > big[0]) big = [s, n.parentElement.className]; }
 return {controls: cs.length, words, big: big[1]}; }"""
CONTROLS, WORDS = 55, 140          # measured 44 - 46 and 56 - 113 on a healthy run (it was 55 - 62 with four to six plots)


def _go(pg, step):
    pg.evaluate("c => window.__sv.setState(s => ({ ws: { ...s.ws, activeTab: s.ws.tabs.find(t => t.check === c).id } }))", step)
    pg.locator(f".run-answer[data-step={step}]").wait_for(timeout=30000)
    pg.wait_for_timeout(800)


def test_each_stage_is_one_answer_its_table_and_two_plots(pg, runs):
    _open(pg, runs, "healthy.csv")
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'sixdof')", timeout=60000)
    pg.evaluate("window.__sv.setState({ panel: 'data' })")
    said = {}
    for step in ("navigation", "sensors", "guidance", "control", "actuators", "sixdof"):
        _go(pg, step)
        got = pg.evaluate(COUNT)
        assert got["big"] == "ra-one" and pg.locator(".grid > .plot").count() <= 2, (step, got)
        assert got["controls"] <= CONTROLS and got["words"] <= WORDS, (step, got)
        said[step] = pg.locator(".ra-one").inner_text()
    assert "waypoint" in said["guidance"].lower() and said["control"] == "Every loop followed its command (4)" and said["sixdof"].startswith("The physics model holds together")
    _go(pg, "guidance")
    assert pg.locator(".ra-card tbody tr").count() >= 4 and pg.locator(".ra-card thead").inner_text().split() == ["To", "Nearest", "At", "(s)", "Reached"]
    # nothing is deleted: the others are drawn with one press, and Undo folds them again
    whole = pg.evaluate("(() => { const s = window.__sv.state(); return s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.length; })()")
    pg.locator(".fold-more").click()
    pg.wait_for_function("n => document.querySelectorAll('.grid > .plot').length === n", arg=whole)
    pg.evaluate("window.__sv.state().undo()")
    pg.wait_for_function("document.querySelectorAll('.grid > .plot').length === 2")
    # the model's symbols stay as every engineer writes them; the legend says what each is
    _go(pg, "sixdof")
    pg.locator(".fold-more").click()
    labels = pg.evaluate("(() => { const s = window.__sv.state(); return s.ws.tabs.find(t => t.check === 'sixdof').plots.flatMap(p => p.signals.map(x => x.label || '')); })()")
    assert any("alpha - angle of attack" in x for x in labels) and any(".p - roll rate" in x for x in labels), labels


def test_a_row_that_is_off_goes_to_its_moment(pg, runs):
    _open(pg, runs, "engine.csv")
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'actuators')", timeout=60000)
    _go(pg, "actuators")
    off = pg.locator(".ra-card tr[data-off='1']")
    assert off.count() >= 1 and re.search(r"thrust|throttle", off.first.inner_text())
    off.first.locator("button").click()
    pg.wait_for_function("window.__sv.state().cursor.on && window.__sv.state().cursor.t1 > 50")
