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
from test_features import S, env, goto_folder, menu_item, open_files, pg, save_as  # noqa: E402,F401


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
    # on the name: a short chip's middle is its ▾ (FX2: its room always kept), which opens the menu
    chips.nth(idx[0]).locator(".nm").click()
    for i in idx[1:]:
        chips.nth(i).locator(".nm").click(modifiers=["Control"])
    pg.wait_for_function(f"new Set(window.__sv.state().multi.map(m => m.sig)).size === {len(idx)}" if len(idx) > 1 else "!!window.__sv.state().selected")


def _chip_menu(pg, i=0):
    pg.locator(".plot").first.locator(".chip").nth(i).click(button="right")
    pg.locator(".menu.ctx").first.wait_for()


def _sub(pg, top, item):
    """An ƒ action: under the change's own submenu (a signal row's menu), or - DS2, the chip's menu - a group headed by
    the change inside *Change or create ▸*."""
    m = pg.locator(".menu.ctx:not(.sub)").first
    m.wait_for()
    opener = m.locator("button[aria-haspopup=menu]", has_text=top)
    if opener.count():
        opener.first.hover()
    else:
        m.locator("button[data-cmd='line-change'][aria-haspopup=menu]").first.hover()
        pg.locator(".menu.ctx.sub .menu-head", has_text=top).first.wait_for()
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
        if not pg.locator(".menu.ctx button", has_text=label).count():    # (DS2: past the dozen rows, in More with these ▸)
            pg.locator(".menu.ctx:not(.sub) button[data-cmd='sel-ops']").hover()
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


# ---------------------------------------------------------------- ANC: vectors, attitudes, delay, frequency response
def _anc_file(d):
    """Two triples, an attitude as Euler angles (ATT, deg) and the same attitude as a quaternion (XKQ.Q1..Q4, scalar
    first as ArduPilot logs it), and In / Out where Out is In 0.18 s later (an examples file has no quaternion)."""
    t = np.arange(0, 20, 0.01)
    rng = np.random.default_rng(3)
    roll, pitch, yaw = 20 * np.sin(0.5 * t), 10 * np.sin(0.3 * t + 1), 60 * np.sin(0.1 * t)
    r, p, y = (np.radians(v) / 2 for v in (roll, pitch, yaw))
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(y), np.sin(y)
    q = (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)
    u = np.convolve(rng.normal(size=len(t) + 50), np.ones(8) / 8, mode="same")
    cols = {"Time": t, "AccX": np.sin(t), "AccY": np.cos(t), "AccZ": 0.5 + 0 * t, "GyrX": 0.2 + 0 * t, "GyrY": np.sin(2 * t), "GyrZ": np.cos(t),
            "ATT.Roll": roll, "ATT.Pitch": pitch, "ATT.Yaw": yaw, "XKQ.Q1": q[0], "XKQ.Q2": q[1], "XKQ.Q3": q[2], "XKQ.Q4": q[3],
            "In": u[50:], "Out": u[32:-18]}
    with open(os.path.join(d, "anc.csv"), "wb") as f:
        f.write((",".join(cols) + "\n" + "".join(",".join(f"{c[i]:.6f}" for c in cols.values()) + "\n" for i in range(len(t)))).encode())


def _anc(pg, names):
    _anc_file(pg.env["data"])
    open_files(pg, "anc.csv")
    ids = [_id(pg, "anc.csv", n) for n in names]
    _plot(pg, ids)
    _select_chips(pg, list(range(len(ids))))
    _chip_menu(pg, 0)
    return ids


def _active_plots(pg):
    return S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.map(p => ({ title: p.title, mode: p.mode, frf: p.frf || null, ids: p.signals.map(x => x.sig) }))")


def _max_abs(pg, sid, t0=None, t1=None):
    st = pg.evaluate("""async ([id, t0, t1]) => (await (await fetch('/api/stats', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ signals: [id], t0, t1 }) })).json()).stats[id]""", [sid, t0, t1])
    return max(abs(st["min"]), abs(st["max"]))


def test_anc_cross_of_two_triples_survives_the_session_and_one_undo(pg):
    _anc(pg, ["AccX", "AccY", "AccZ", "GyrX", "GyrY", "GyrZ"])
    menu_item(pg, "Cross product Acc × Gyr")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 3")
    made = _made(pg)
    assert all(m["op"] == "vector" for m in made) and len({m["name"].split(".")[0] for m in made}) == 1, made
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 9")
    # x of Acc × Gyr = AccY GyrZ - AccZ GyrY = cos^2 t - 0.5 sin 2t: |x| <= ~1.21
    assert 1.0 < _max_abs(pg, made[0]["id"]) < 1.3
    nine = "() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 9"
    _ctrl_z(pg)                                                          # one Undo takes the group of three off the plot
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 6")
    pg.keyboard.press("Control+y")
    pg.wait_for_function(nine)
    # saved and opened again: the three are made again from the file and are on the plot
    pg.keyboard.press("Control+s"); save_as(pg, "anc_cross")
    pg.wait_for_selector(".toast:has-text('Saved')")
    pg.evaluate("() => window.__sv.setState({ runs: [] })")
    pg.keyboard.press("Control+Shift+O")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="anc_cross.svsession").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).filter(s => s.op === 'vector').length === 3", timeout=20000)
    pg.wait_for_function(nine)


def test_anc_delay_and_correlation_finds_the_shift_and_moves_b(pg):
    a, b = _anc(pg, ["In", "Out"])
    menu_item(pg, "Delay and correlation")
    toast = pg.locator(".toast", has_text="follows").first
    toast.wait_for(timeout=15000)
    text = toast.inner_text()
    s = float(text.split(" by ")[1].split(" s")[0])
    assert abs(s - 0.18) <= 0.011, text                                    # within one sample (0.01 s)
    toast.locator("button", has_text="Shift Out by it").click()
    pg.wait_for_function("id => Math.abs((window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform?.dt ?? 0) + 0.18) < 0.011", arg=b)


def test_anc_frequency_response_tab(pg):
    a, b = _anc(pg, ["In", "Out"])
    menu_item(pg, "Frequency response In → Out")
    pg.wait_for_function("() => window.__sv.state().ws.tabs.length === 2")
    plots = _active_plots(pg)
    assert [p["frf"]["part"] for p in plots] == ["gain", "phase", "coh"] and all(p["mode"] == "fft" and p["ids"] == [b] and p["frf"]["a"] == a for p in plots), plots
    pg.wait_for_function("document.querySelectorAll('.frf-canvas[data-frf=ok]').length === 3", timeout=20000)
    assert pg.locator(".frf-canvas canvas").count() >= 3


def test_anc_quaternion_to_euler_and_compare_with_the_files_euler(pg):
    q = ["XKQ.Q1", "XKQ.Q2", "XKQ.Q3", "XKQ.Q4"]
    ids = _anc(pg, q)
    pg.locator(".menu.ctx button", has_text="Euler angles (3-2-1)").first.click()
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 3", timeout=15000)
    made = _made(pg)
    assert [m["name"].split(".")[-1] for m in made] == ["roll", "pitch", "yaw"], made
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 7")
    # the quaternion's roll is the file's roll (20 deg amplitude)
    assert 19 < _max_abs(pg, made[0]["id"]) < 21
    # WA: read by a label - the signal list's group, Ctrl+K by the label and by the name (the name stays, for formulas)
    pg.get_by_text("XKQ_Q → Euler 3-2-1", exact=True).first.wait_for()
    for typed in ("Euler 3-2-1 roll", made[0]["name"]):
        pg.keyboard.press("Control+k"); pg.fill(".palette-input", typed)
        pg.locator(f".pal-item[data-cmd='{made[0]['id']}'] .pal-label", has_text="→ Euler 3-2-1 · roll").wait_for()
        pg.keyboard.press("Escape")
    # the quaternion and the file's Euler angles: compared through the quaternion error - near zero
    pg.evaluate("ids => window.__sv.setState({ listSel: ids, listSelUsed: false })", ids + [_id(pg, "anc.csv", n) for n in ("ATT.Roll", "ATT.Pitch", "ATT.Yaw")])
    pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Compare attitudes").first.click()
    pg.wait_for_function("() => window.__sv.state().ws.tabs.length === 2 && window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots.length === 5", timeout=20000)
    plots = _active_plots(pg)
    angle = plots[3]["ids"][0]
    assert _max_abs(pg, angle) < 0.05, angle                              # degrees: the same attitude
    assert all(_max_abs(pg, x) < 0.05 for x in plots[4]["ids"])           # the plain Euler differences too
