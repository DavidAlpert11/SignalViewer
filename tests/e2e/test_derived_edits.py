"""IV1 (owner, 2026-12-17): operations on derived signals. A quaternion turned into Euler angles is changed in place -
scaled, filtered, offset - each a step on top of its recipe (never a copy: its id, name and place in the plot stay), one
Undo per step, the legend's ƒ lists the steps; it is the source of further operations (a quick A − B, a New signal); with
two recordings in the plot its lines take its recording's colour."""
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, frames, env, goto_folder, menu_item, open_files, pg, save_as  # noqa: E402,F401
from test_fx_quick_ops import _anc_file, _chip_menu, _id, _made, _plot, _select_chips, _sub, _undo_toast  # noqa: E402


def _tf(pg, sid):
    return pg.evaluate("id => window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id)?.transform || null", sid)


def _steps(pg, sid):
    tf = _tf(pg, sid)
    return 0 if not tf else len(tf.get("steps") or [tf])


def _at(pg, sid, t=5.0):
    return pg.evaluate("""async ([id, t]) => (await (await fetch('/api/cursor', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ signals: [id], t }) })).json()).values[id]""", [sid, t])


def _plot0(pg):
    return S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots[0].signals.map(x => ({ sig: x.sig, color: x.color }))")


def _in_place(pg, sid, op, fields, n):
    """Create signals on this one signal, *Change this signal*: the step is added; waits until it has n steps."""
    pg.evaluate("id => window.__sv.setState({ analysisSeed: [id], panel: 'analysis' })", sid)
    panel = pg.locator(".analysis")
    panel.locator("label.afield:not(.kind-field)", has_text="Operation").locator("select").select_option(op)
    panel.locator(".seg button", has_text="Change this signal").click()
    for label, v in fields.items():
        panel.locator(f"input[aria-label='{label}']").fill(str(v))
    panel.get_by_role("button", name="Apply the change").click()
    pg.wait_for_function("([id, n]) => { const t = window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id)?.transform;"
                         " return !!t && (t.steps || [t]).length === n; }", arg=[sid, n], timeout=15000)
    pg.evaluate("() => window.__sv.setState({ panel: null })")


def test_steps_on_euler_angles_made_from_a_quaternion(pg):
    _anc_file(pg.env["data"])
    shutil.copy(os.path.join(pg.env["data"], "anc.csv"), os.path.join(pg.env["data"], "anc_b.csv"))
    open_files(pg, "anc.csv", "anc_b.csv")
    q = [_id(pg, "anc.csv", n) for n in ("XKQ.Q1", "XKQ.Q2", "XKQ.Q3", "XKQ.Q4")]
    _plot(pg, q)
    _select_chips(pg, [0, 1, 2, 3])
    _chip_menu(pg, 0)
    pg.locator(".menu.ctx button", has_text="Euler angles (3-2-1)").first.click()
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 3", timeout=15000)
    made = _made(pg)
    roll, pitch = made[0]["id"], made[1]["id"]
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 7")
    before = _plot0(pg)
    raw = _at(pg, roll)

    # scaled, filtered, offset - in place, each a step on top of the recipe
    _in_place(pg, roll, "affine", {"k": 2}, 1)
    assert abs(_at(pg, roll) - 2 * raw) < 1e-6
    _in_place(pg, roll, "lowpass", {"Cut-off (Hz)": 5}, 2)
    _in_place(pg, roll, "affine", {"k": 1, "c": 3}, 3)
    tf = _tf(pg, roll)
    assert [s.get("scale", 1) for s in tf["steps"]][0] == 2 and tf["steps"][2].get("offset") == 3, tf
    # never a copy: the same signals, the same place in the plot
    assert [m["id"] for m in _made(pg)] == [m["id"] for m in made]
    assert [x["sig"] for x in _plot0(pg)] == [x["sig"] for x in before]
    # the legend's ƒ lists the three steps
    i = [x["sig"] for x in before].index(roll)
    mark = pg.locator(".plot").first.locator(".chip").nth(i).locator(".chip-fx")
    mark.wait_for(timeout=3000)
    title = mark.get_attribute("title")
    assert "1. y = 2·x" in title and "2. " in title and "3. " in title, title
    # one Undo per step
    _undo_toast(pg)
    pg.wait_for_function("id => (window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform?.steps || []).length === 2", arg=roll)
    # Remove the last step on the chip (MR9's action, on a made signal now)
    _chip_menu(pg, i)
    _sub(pg, "ƒ Changed", "Remove the last step")
    pg.wait_for_function("id => JSON.stringify(window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id).transform) === '{\"scale\":2}'", arg=roll)
    edited = _at(pg, roll)
    assert abs(edited - 2 * raw) < 1e-6

    # a source of a further operation: the quick roll − pitch of the two chips, and a New signal
    j = [x["sig"] for x in before].index(pitch)
    pg.keyboard.press("Escape")
    _select_chips(pg, [i, j])
    _chip_menu(pg, i)
    pg.locator(".menu.ctx button[data-cmd='sel-sub']").first.click()
    pg.wait_for_function("() => window.__sv.state().runs.find(r => r.format === 'derived').signals.length === 4")
    diff = [m for m in _made(pg) if m["op"] == "sub"][0]
    assert diff["sources"] == [roll, pitch], diff
    assert abs(_at(pg, diff["id"]) - (edited - _at(pg, pitch))) < 1e-6
    pg.evaluate("id => window.__sv.setState({ analysisSeed: [id], panel: 'analysis' })", roll)
    panel = pg.locator(".analysis")
    panel.locator("label.afield:not(.kind-field)", has_text="Operation").locator("select").select_option("negate")
    panel.locator(".seg button", has_text="New signal").click()
    panel.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("() => window.__sv.state().runs.find(r => r.format === 'derived').signals.length === 5")
    neg = [m for m in _made(pg) if m["op"] == "negate"][0]
    assert neg["sources"] == [roll] and abs(_at(pg, neg["id"]) + edited) < 1e-6

    # two recordings in the plot, different signals: each keeps its own colour (NC2-G) ...
    own = {x["sig"]: x["color"] for x in _plot0(pg)}
    b = [_id(pg, "anc_b.csv", n) for n in ("ATT.Roll", "ATT.Pitch")]
    pg.evaluate("ids => window.__sv.setState({ panel: 'data', listSel: ids, listSelUsed: false })", b)
    # (DRV-1: the five made signals stand under the first file, so the second one's rows are further down)
    pg.locator(".side .tree").hover()
    row = pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first
    for _ in range(20):
        frames(pg)
        if row.count() and row.bounding_box()["y"] + 30 < pg.evaluate("document.querySelector('.side .tree').getBoundingClientRect().bottom"):
            break
        pg.mouse.wheel(0, 120)
    row.click(button="right")
    menu_item(pg, "Plot the 2 selected")
    pg.wait_for_function("ids => ids.every(id => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.some(x => x.sig === id))", arg=b)
    colour = {r["id"]: r["color"] for r in S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => ({ id: r.id, color: r.color }))")}
    ra, rb = q[0].split("/")[0], b[0].split("/")[0]
    lines = {x["sig"]: x["color"].upper() for x in _plot0(pg)}
    assert all(lines[k] == v.upper() for k, v in own.items()) and len(set(lines.values())) == 10, (lines, own)      # (the palette has ten)
    # ... and coloured by recording when asked for: the made lines take the recording's they are made of
    pg.locator(".plot .plot-more").first.click()
    menu_item(pg, "Colour by recording")
    pg.wait_for_function("([id, c]) => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.find(x => x.sig === id).color.toUpperCase() === c", arg=[roll, colour[ra].upper()])
    lines = {x["sig"]: x["color"] for x in _plot0(pg)}
    assert lines[roll].upper() == colour[ra].upper() and lines[pitch].upper() == colour[ra].upper(), (lines, colour)
    assert lines[b[0]].upper() == colour[rb].upper(), (lines, colour)


def _make(pg, op, src, name):
    return pg.evaluate("""async ([op, src, name]) => { const r = await (await fetch('/api/derived', { method: 'POST',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ op, sources: [src], params: {}, name }) })).json();
        const runs = await (await fetch('/api/runs')).json(); window.__sv.setState({ runs }); return r.id; }""", [op, src, name])


def test_the_steps_of_a_made_signal_survive_a_session(pg):
    """Saved in the session's transforms under the derived id (an optional entry); opened again, the steps are there -
    also a step naming another made signal, and also when the server still holds an old step of that name that names a
    signal not made again yet (the same work opened again)."""
    _anc_file(pg.env["data"])
    open_files(pg, "anc.csv")
    roll = _id(pg, "anc.csv", "ATT.Roll")
    did = _make(pg, "abs", roll, "absRoll")
    neg = _make(pg, "negate", did, "negAbs")                       # made from it, BEFORE the one its step will name
    other = _make(pg, "abs", _id(pg, "anc.csv", "ATT.Pitch"), "absPitch")
    _in_place(pg, did, "affine", {"k": 2}, 1)
    _in_place(pg, did, "affine", {"k": 1, "c": 1}, 2)
    pg.evaluate("""async (id) => { await fetch('/api/transforms', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ specs: { [id]: { expr: 'x + {absPitch}', scale: 2, offset: 1,
          steps: [{ scale: 2 }, { offset: 1 }, { expr: 'x + {absPitch}' }] } } }) });
        window.__sv.setState({ runs: await (await fetch('/api/runs')).json() }); }""", did)
    v, vn = _at(pg, did), _at(pg, neg)
    assert abs(v - (2 * (abs(_at(pg, roll)) + _at(pg, other)) + 1)) < 1e-6 and abs(vn + v) < 1e-9
    pg.keyboard.press("Control+s"); save_as(pg, "derived_steps")
    pg.wait_for_selector(".toast:has-text('Saved')")
    # absPitch deleted on the server: absRoll's step there names a signal that is gone until the session makes it again
    pg.evaluate("async () => { await fetch('/api/derived/absPitch', { method: 'DELETE' }); window.__sv.setState({ runs: [] }); }")
    pg.keyboard.press("Control+Shift+O")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="derived_steps.svsession").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("id => (window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id)?.transform?.steps || []).length === 3",
                         arg=did, timeout=20000)
    assert S(pg, "(s.runs.find(r => r.format === 'derived')?.signals || []).filter(x => x.valid).length") == 3
    assert abs(_at(pg, did) - v) < 1e-9 and abs(_at(pg, neg) - vn) < 1e-9
    assert pg.locator(".toast", has_text="could not be recreated").count() == 0


def test_deleting_a_made_signal_a_step_names_takes_that_signal_too_and_one_undo_brings_all_back(pg):
    """IV1 review: absRoll's step names absPitch; deleting absPitch asks, deletes absRoll with it (it could not be read
    any more), and one Undo brings both back with absRoll's step."""
    _anc_file(pg.env["data"])
    open_files(pg, "anc.csv")
    did = _make(pg, "abs", _id(pg, "anc.csv", "ATT.Roll"), "absRoll")
    _make(pg, "abs", _id(pg, "anc.csv", "ATT.Pitch"), "absPitch")
    pg.evaluate("""async (id) => { await fetch('/api/transforms', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ specs: { [id]: { expr: 'x + {absPitch}' } } }) });
        window.__sv.setState({ panel: 'data', runs: await (await fetch('/api/runs')).json() }); }""", did)
    v = _at(pg, did)
    pg.locator(".sig", has_text="absPitch").first.click(button="right")
    menu_item(pg, "Delete this signal")
    pg.locator(".dialog .confirm-text", has_text="absRoll").wait_for()
    pg.locator(".dialog .dialog-foot .btn.primary").click()
    pg.wait_for_function("() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === 0")
    _undo_toast(pg)
    pg.wait_for_function("id => window.__sv.state().runs.find(r => r.format === 'derived')?.signals.find(s => s.id === id)?.transform?.expr === 'x + {absPitch}'",
                         arg=did)
    assert S(pg, "window.__sv.state().runs.find(r => r.format === 'derived').signals.filter(x => x.valid).length") == 2
    assert abs(_at(pg, did) - v) < 1e-9
