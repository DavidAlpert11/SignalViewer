"""MR9 / MR10 (owner, 2026-12-16): the legend is where the line is.
MR9 - a changed line's chip shows ƒ (hover: the steps); its right-click *ƒ Changed: … ▸* Edit the change… / Remove the
last step / Back to the original (each one Undo, for every selected chip); a made signal: *Edit how it is made…*
(Create signals filled in) and *Delete this signal* (asking about what was made from it); the same actions in the file
list and the Inspector.
MR10 - two or more selected signals: the quick operations first in the right-click (A − B of two chips of two
recordings, the mean of three, a difference from a baseline, the pairs across recordings) - one Undo each."""
import json
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg  # noqa: E402,F401


def _files(d):
    for name, dt, k in (("fx_a.csv", 0.1, 1.0), ("fx_b.csv", 0.1, 1.5), ("fx_c.csv", 0.05, 2.0)):   # c: other sample times
        t = np.arange(0, 10, dt)
        with open(os.path.join(d, name), "wb") as f:
            f.write(("Time,Roll,Pitch\n" + "".join(f"{x:.3f},{k * np.sin(x):.4f},{k * np.cos(x):.4f}\n" for x in t)).encode())


def _open(pg, *names):
    _files(pg.env["data"])
    open_files(pg, *names)


def _id(pg, run, name):
    return f"{pg.evaluate('n => window.__sv.state().runs.find(r => r.name === n).id', run)}/{name}"


def _tag(pg, run):
    return pg.evaluate("n => window.__sv.state().runs.find(r => r.name === n).tag", run)


def _sig(pg, sid):
    return pg.evaluate("id => window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id) || null", sid)


def _made(pg):
    return pg.evaluate("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || [])"
                       ".map(s => ({ id: s.id, name: s.name, op: s.op, sources: s.sources }))")


def _lines(pg):
    return S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots[0].signals.length")


def _plot(pg, ids):
    """The signals into the active plot as a user does: selected in the file list, right-click, Plot the N selected."""
    pg.evaluate("ids => window.__sv.setState({ listSel: ids, listSelUsed: false })", ids)
    pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first.click(button="right")
    menu_item(pg, f"Plot the {len(ids)} selected")
    pg.wait_for_function(f"window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === {len(ids)}")
    pg.evaluate("() => window.__sv.setState({ listSel: [] })")


def _change(pg, specs):
    """Changes with steps, as Create signals' in-place edits leave them (the server keeps them; the list is re-read)."""
    pg.evaluate("""async (specs) => {
        await fetch('/api/transforms', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ specs }) });
        const runs = await (await fetch('/api/runs')).json();
        window.__sv.setState({ runs, dataVersion: window.__sv.state().dataVersion + 1 });
    }""", specs)


def _select_chips(pg, idx):
    chips = pg.locator(".plot").first.locator(".chip")
    chips.nth(idx[0]).click()
    for i in idx[1:]:
        chips.nth(i).click(modifiers=["Control"])
    pg.wait_for_function(f"new Set(window.__sv.state().multi.map(m => m.sig)).size === {len(idx)}" if len(idx) > 1 else "!!window.__sv.state().selected")


def _chip_menu(pg, i=0):
    pg.locator(".plot").first.locator(".chip").nth(i).click(button="right")
    pg.locator(".menu.ctx").first.wait_for()


def _sub(pg, top, item):
    pg.locator(".menu.ctx button", has_text=top).first.hover()
    pg.locator(".menu.ctx.sub button", has_text=item).first.click()


def _undo_toast(pg):
    pg.locator(".toast button", has_text="Undo").last.click()


def _ctrl_z(pg):
    pg.locator(".plot").first.click()
    pg.keyboard.press("Control+z")


TWO_STEPS = {"scale": 2.0, "offset": 1.0, "steps": [{"scale": 2.0}, {"offset": 1.0}]}


def test_fx_items_on_one_chip(pg):
    _open(pg, "fx_a.csv")
    roll = _id(pg, "fx_a.csv", "Roll")
    _plot(pg, [roll, _id(pg, "fx_a.csv", "Pitch")])
    _change(pg, {roll: TWO_STEPS})
    mark = pg.locator(".plot").first.locator(".chip").first.locator(".chip-fx")
    mark.wait_for()
    title = mark.get_attribute("title")
    assert "1. y = 2·x" in title and "2. y = x + 1" in title, title
    # Remove the last step: back one step; its Undo brings it back
    _chip_menu(pg)
    _sub(pg, "ƒ Changed: ×2, +1", "Remove the last step")
    pg.wait_for_function("id => JSON.stringify(window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform) === '{\"scale\":2}'", arg=roll)
    _undo_toast(pg)
    pg.wait_for_function("id => (window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform?.steps || []).length === 2", arg=roll)
    # Back to the original: every step; one Undo
    _chip_menu(pg)
    _sub(pg, "ƒ Changed", "Back to the original")
    pg.wait_for_function("id => !window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform", arg=roll)
    assert pg.locator(".plot").first.locator(".chip-fx").count() == 0
    _undo_toast(pg)
    pg.wait_for_function("id => !!window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform", arg=roll)
    # Edit the change…: the Change dialog on this signal
    _chip_menu(pg)
    _sub(pg, "ƒ Changed", "Edit the change")
    pg.locator(".tf-dialog").wait_for()
    assert S(pg, "s.transformTargets") == [roll]
    pg.keyboard.press("Escape")
    # the same actions in the Inspector (the selected line) and in the file list
    _select_chips(pg, [0])
    pg.locator(".fx-section .fx-act-last").click()
    pg.wait_for_function("id => JSON.stringify(window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform) === '{\"scale\":2}'", arg=roll)
    pg.locator(".sig .tf-badge").first.click(button="right")
    _sub(pg, "ƒ Changed", "Back to the original")
    pg.wait_for_function("id => !window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform", arg=roll)


def test_fx_items_on_several_chips(pg):
    _open(pg, "fx_a.csv")
    roll, pitch = _id(pg, "fx_a.csv", "Roll"), _id(pg, "fx_a.csv", "Pitch")
    _plot(pg, [roll, pitch])
    _change(pg, {roll: TWO_STEPS, pitch: {"scale": 3.0, "offset": -2.0, "steps": [{"scale": 3.0}, {"offset": -2.0}]}})
    pg.locator(".plot").first.locator(".chip-fx").nth(1).wait_for()
    _select_chips(pg, [0, 1])
    both = "ids => ids.map(id => window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform)"
    _chip_menu(pg, 1)
    _sub(pg, "ƒ Changed (2 signals)", "Remove the last step")
    pg.wait_for_function(f"ids => JSON.stringify(({both})(ids)) === '[{{\"scale\":2}},{{\"scale\":3}}]'", arg=[roll, pitch])
    _undo_toast(pg)                                                      # one Undo for both
    pg.wait_for_function(f"ids => ({both})(ids).every(t => t && (t.steps || []).length === 2)", arg=[roll, pitch])
    _chip_menu(pg, 0)
    _sub(pg, "ƒ Changed (2 signals)", "Back to the original")
    pg.wait_for_function(f"ids => ({both})(ids).every(t => !t)", arg=[roll, pitch])
    _undo_toast(pg)
    pg.wait_for_function(f"ids => ({both})(ids).every(t => !!t)", arg=[roll, pitch])
    _chip_menu(pg, 0)
    _sub(pg, "ƒ Changed (2 signals)", "Edit the change")
    pg.locator(".tf-dialog").wait_for()
    assert sorted(S(pg, "s.transformTargets")) == sorted([roll, pitch])
    pg.keyboard.press("Escape")


def test_a_minus_b_from_two_chips_of_two_recordings_and_how_it_is_made(pg):
    _open(pg, "fx_a.csv", "fx_b.csv")
    a, b = _id(pg, "fx_a.csv", "Roll"), _id(pg, "fx_b.csv", "Roll")
    ta, tb = _tag(pg, "fx_a.csv"), _tag(pg, "fx_b.csv")
    _plot(pg, [a, b])
    _select_chips(pg, [0, 1])
    _chip_menu(pg, 0)
    for label in (f"Roll·{ta} − Roll·{tb}", f"Roll·{tb} − Roll·{ta}", f"Roll·{ta} + Roll·{tb}", f"Roll·{ta} × Roll·{tb}",
                  f"Roll·{ta} ÷ Roll·{tb}", f"|Roll·{ta} − Roll·{tb}|"):
        assert pg.locator(".menu.ctx button", has_text=label).count() >= 1, label
    menu_item(pg, f"Roll·{ta} − Roll·{tb}")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 1")
    made = _made(pg)[0]
    assert made["op"] == "sub" and made["sources"] == [a, b] and made["name"].startswith(f"Roll·{ta} − Roll·{tb}"), made
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 3")
    _ctrl_z(pg)                                                          # one Undo takes it off the plot
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 2")
    pg.keyboard.press("Control+y")
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 3")
    # Edit how it is made…: Create signals filled in; saved under the same name (the plot keeps it); one Undo
    _chip_menu(pg, 2)
    menu_item(pg, "Edit how it is made")
    pg.locator(".mrf-editing").wait_for()
    pg.locator(".analysis select:has(option[value='add'])").select_option("add")
    pg.locator(".mrf-save").click()
    pg.wait_for_function("id => window.__sv.state().runs.find(r => r.format === 'derived').signals.find(s => s.id === id)?.op === 'add'", arg=made["id"])
    assert _lines(pg) == 3
    _undo_toast(pg)
    pg.wait_for_function("id => window.__sv.state().runs.find(r => r.format === 'derived').signals.find(s => s.id === id)?.op === 'sub'", arg=made["id"])
    # Delete this signal: a signal made from it is asked about, then both go (one Undo brings both back)
    pg.evaluate("""async (src) => {
        await fetch('/api/derived', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ op: 'abs', sources: [src], params: {}, name: 'absdiff_made' }) });
        window.__sv.setState({ runs: await (await fetch('/api/runs')).json() });
    }""", made["id"])
    pg.wait_for_function("() => window.__sv.state().runs.find(r => r.format === 'derived').signals.length === 2")
    _chip_menu(pg, 2)
    menu_item(pg, "Delete this signal")
    pg.locator(".dialog .confirm-text", has_text="Also deleted").wait_for()
    pg.locator(".dialog .dialog-foot .btn.primary").click()
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 0")
    assert _lines(pg) == 2
    _undo_toast(pg)
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 2")


def test_delete_several_made_chips(pg):
    _open(pg, "fx_a.csv", "fx_b.csv")
    a, b = _id(pg, "fx_a.csv", "Roll"), _id(pg, "fx_b.csv", "Roll")
    ta, tb = _tag(pg, "fx_a.csv"), _tag(pg, "fx_b.csv")
    _plot(pg, [a, b])
    _select_chips(pg, [0, 1])
    _chip_menu(pg, 0)
    menu_item(pg, f"Roll·{ta} + Roll·{tb}")
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 3")
    _select_chips(pg, [0, 1])
    _chip_menu(pg, 0)
    menu_item(pg, f"Roll·{ta} × Roll·{tb}")
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 4")
    _select_chips(pg, [2, 3])
    _chip_menu(pg, 3)
    menu_item(pg, "Delete these 2 signals")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 0")
    assert _lines(pg) == 2


def test_mean_of_three_and_its_grid(pg):
    _open(pg, "fx_a.csv", "fx_b.csv", "fx_c.csv")
    ids = [_id(pg, f, "Roll") for f in ("fx_a.csv", "fx_b.csv", "fx_c.csv")]
    _plot(pg, ids)
    _select_chips(pg, [0, 1, 2])
    _chip_menu(pg, 2)
    for label in ("Sum of the 3", "Mean of the 3", "Magnitude ‖·‖ of the 3", "RMS across the 3", "Difference of each from"):
        assert pg.locator(".menu.ctx button", has_text=label).count() >= 1, label
    menu_item(pg, "Mean of the 3")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 1")
    made = _made(pg)[0]
    assert made["op"] == "mean" and made["sources"] == ids, made
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 4")
    # c has other sample times: the result's tooltip says which grid it is on
    title = pg.locator(".plot").first.locator(".chip").nth(3).get_attribute("title")
    assert "On the time samples of Roll" in title and "read between their samples" in title, title
    _ctrl_z(pg)
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 3")


def test_difference_of_each_from_a_baseline(pg):
    _open(pg, "fx_a.csv", "fx_b.csv", "fx_c.csv")
    ids = [_id(pg, f, "Roll") for f in ("fx_a.csv", "fx_b.csv", "fx_c.csv")]
    tb = _tag(pg, "fx_b.csv")
    _plot(pg, ids)
    _select_chips(pg, [0, 1, 2])
    _chip_menu(pg, 0)
    _sub(pg, "Difference of each from", f"Roll·{tb}")                  # the baseline: the second one
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 2")
    made = _made(pg)
    assert all(m["op"] == "sub" and m["sources"][1] == ids[1] for m in made), made
    assert sorted(m["sources"][0] for m in made) == sorted([ids[0], ids[2]])
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 5")
    _ctrl_z(pg)                                                          # one Undo for both
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 3")


def test_the_same_signals_of_two_recordings_from_the_file_list(pg):
    _open(pg, "fx_a.csv", "fx_b.csv")
    a = [_id(pg, "fx_a.csv", n) for n in ("Roll", "Pitch")]
    b = [_id(pg, "fx_b.csv", n) for n in ("Roll", "Pitch")]
    ta = _tag(pg, "fx_a.csv")
    pg.evaluate("ids => window.__sv.setState({ listSel: ids, listSelUsed: false })", b + a)
    pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first.click(button="right")
    menu_item(pg, f"Difference from {ta} (2 signals)")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 2")
    made = _made(pg)
    assert sorted(json.dumps(m["sources"]) for m in made) == sorted(json.dumps([x, y]) for x, y in zip(b, a)), made
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 2")
    _ctrl_z(pg)
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 0")
