"""DRV-1 (owner, 2026-12-27): a made signal stands in the tree of the file it was made from - "will it still be possible to
delete etc.?": the same menu, Del, rename, drag and selection; made from several files it stays under Derived."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg  # noqa: E402,F401

TREE = """() => { const out = {}; let at = null; const rows = [...document.querySelectorAll('.side .vrow')].sort((a, b) => a.offsetTop - b.offsetTop);
  for (const r of rows) { const h = r.querySelector('.run-name'); if (h) { at = h.textContent; out[at] = []; continue; }
    const s = r.querySelector('.sig'); if (s && at) out[at].push((s.querySelector('.made-fx') ? 'ƒ ' : '') + [...s.querySelectorAll('.file-tag')].map(b => `[${b.textContent}]`).join('') + s.querySelector('.nm').textContent.replace(/[\\u2066-\\u2069]/g, '')); }
  return out; }"""


def ids(pg):
    return {r["name"]: r["id"] for r in S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => ({ name: r.name, id: r.id }))")}


def make(pg, op, sources, name=None, params=None):
    """A made signal as an operation leaves it (the menus' way there: test_fx_quick_ops)."""
    pg.evaluate("""async (b) => { const r = await (await fetch('/api/derived', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: b })).json();
      window.__sv.setState({ runs: r.runs }); }""", json.dumps({"op": op, "sources": sources, "params": params or {}, **({"name": name} if name else {})}))


def made(pg):
    return S(pg, "(s.runs.find(r => r.format === 'derived')?.signals ?? []).map(x => x.name)")


def tree_is(pg, want):
    """The list's end state: these rows under these files."""
    try:
        pg.wait_for_function("([f, w]) => { const t = eval(f)(); return Object.entries(w).every(([k, v]) => JSON.stringify(t[k]) === JSON.stringify(v ?? undefined)); }", arg=[TREE, want], timeout=8000)
    except Exception:
        raise AssertionError((pg.evaluate(TREE), want))


OWN = ["Speed", "RPM", "Gear"]


def test_a_made_signal_stands_under_its_file(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    r = ids(pg)
    a, b = r["run_a.csv"], r["run_b.csv"]
    make(pg, "derivative", [f"{a}/Speed"])
    make(pg, "derivative", [f"{b}/Speed"])
    tree_is(pg, {"run_a.csv": ["ƒ derivative(Speed)", *OWN], "run_b.csv": ["ƒ derivative(Speed)", *OWN], "Derived": None})
    assert [x.inner_text() for x in pg.locator(".run-head .run-meta").all()] == ["4", "4"]
    make(pg, "sub", [f"{a}/Speed", f"{b}/Speed"])                      # of two files: under Derived, a badge for each
    tree_is(pg, {"Derived": ["ƒ [A][B]Speed A − Speed B"], "run_a.csv": ["ƒ derivative(Speed)", *OWN]})
    # a search keeps each in its file, and *Only in* takes a file's own and made ones
    pg.locator(".filter input").fill("Speed")
    tree_is(pg, {"run_a.csv": ["ƒ derivative(Speed)", "Speed"], "run_b.csv": ["ƒ derivative(Speed)", "Speed"]})
    pg.locator(".pick-bar .mini-select").select_option(a)
    assert len(S(pg, "s.listSel")) == 2 and any(x.startswith("derived/") for x in S(pg, "s.listSel"))
    pg.locator(".filter input").press("Escape")
    # the file closed: what was made of it goes with it, what also needs it says so by staying under Derived; Undo: all back
    pg.locator(".run-head", has_text="run_b").first.click(button="right")
    menu_item(pg, "Close this file")
    pg.wait_for_function("window.__sv.state().runs.filter(r => r.format !== 'derived').length === 1")
    pg.wait_for_function("window.__sv.state().runs.find(r => r.format === 'derived').signals.length === 2")
    pg.locator(".toast button", has_text="Undo").first.click()
    pg.wait_for_function("window.__sv.state().runs.find(r => r.format === 'derived').signals.length === 3", timeout=20000)
    tree_is(pg, {"run_b.csv": ["ƒ derivative(Speed)", *OWN]})


def test_the_same_menu_rename_drag_selection_and_del(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    a = ids(pg)["run_a.csv"]
    make(pg, "derivative", [f"{a}/Speed"])
    row = pg.locator(".side .sig:has(.made-fx)")
    row.first.wait_for()
    # drag onto the plot
    row.first.drag_to(pg.locator(".plot").first)
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.some(x => x.sig.startsWith('derived/'))")
    # rename: the plot follows
    row.first.click(button="right")
    cmds = pg.locator(".menu.ctx:not(.sub) button[data-cmd]").evaluate_all("e => e.map(x => x.dataset.cmd)")
    assert {"sel-change", "fx-made", "fx-also", "fx-delete", "sel-create", "sel-group", "sel-rename"} <= set(cmds), cmds
    menu_item(pg, "Rename")
    pg.locator(".dialog input").fill("accel")
    pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals[0].sig === 'derived/accel'")
    tree_is(pg, {"run_a.csv": ["ƒ accel", *OWN]})
    # another operation on it: the new one stands there too
    row.first.click(button="right")
    pg.locator(".menu.ctx button[data-cmd='sel-create']").hover()
    pg.locator(".menu.ctx.sub button", has_text="Derivative").first.click()
    tree_is(pg, {"run_a.csv": ["ƒ accel", "ƒ derivative(accel)", *OWN]})
    # selection with a file's own signals: a range over both
    row.nth(1).click(modifiers=["Control"])
    pg.locator(".side .sig", has_text="RPM").first.click(modifiers=["Shift"])
    assert S(pg, "s.listSel") == ["derived/derivative(accel)", f"{a}/Speed", f"{a}/RPM"]
    pg.keyboard.press("Escape")
    pg.evaluate("window.__sv.setState({ listSel: [] })")
    # Del: what was made from it is asked about; one Undo brings both back
    row.first.focus()
    pg.keyboard.press("Delete")
    pg.locator(".dialog .btn.danger").click()
    tree_is(pg, {"run_a.csv": OWN})
    pg.keyboard.press("Control+z")
    tree_is(pg, {"run_a.csv": ["ƒ accel", "ƒ derivative(accel)", *OWN]})
    assert S(pg, "s.ws.tabs[0].plots[0].signals.length") == 2


def test_one_file_and_a_joined_recording(pg):
    open_files(pg, "run_a.csv")
    a = ids(pg)["run_a.csv"]
    make(pg, "derivative", [f"{a}/Speed"])
    tree_is(pg, {"run_a.csv": ["ƒ derivative(Speed)", *OWN]})
    pg.locator(".side .sig:has(.made-fx)").click()
    pg.locator(".plot .chip .made-fx").wait_for()
    assert pg.locator(".plot .chip .file-tag").count() == 0                     # one file: no badge, as before
    open_files(pg, "geo.csv", clear=False)
    g = ids(pg)["geo.csv"]
    make(pg, "abs", [f"{g}/Lat"])
    pg.locator(".run-head", has_text="run_a").first.click(modifiers=["Control"])
    pg.locator(".run-head", has_text="geo").first.click(modifiers=["Control"])
    pg.locator(".run-head", has_text="geo").first.click(button="right")
    pg.locator(".menu.ctx button[data-cmd='mrj-join']").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'group')", timeout=20000)
    joined = S(pg, "s.runs.find(r => r.format === 'group').name")
    # under the recording, once - not again under its file
    pg.wait_for_function("([f, n]) => { const t = eval(f)(); return (t[n] ?? []).filter(x => x.startsWith('ƒ')).length === 2; }", arg=[TREE, joined], timeout=10000)


def test_delete_offers_the_copies_in_the_other_files(pg):
    """DRV-1 (5): offered, never ticked; the made message's Undo by the same rule."""
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    pg.evaluate("() => window.__sv.setState({ linkEdits: true, linkRuns: true, toasts: [] })")

    def derivative():
        pg.locator(".side .sig:not(:has(.made-fx))", has_text="Speed").first.click(button="right")
        pg.locator(".menu.ctx button[data-cmd='sel-create']").hover()
        pg.locator(".menu.ctx.sub button", has_text="Derivative").first.click()
        pg.locator(".toast", has_text="also for 2 other files").wait_for(timeout=10000)
    derivative()
    under = {k: ["ƒ derivative(Speed)", *OWN] for k in ("run_a.csv", "run_b.csv", "run_c.csv")}
    tree_is(pg, under)
    # Undo of the message: A's alone, nothing asked; the others are said, and offered
    pg.locator(".toast", has_text="Made").locator("button", has_text="Undo").click()
    pg.locator(".toast", has_text="Not deleted in the other 2 files").wait_for(timeout=10000)
    assert pg.locator(".dialog").count() == 0
    tree_is(pg, {**under, "run_a.csv": OWN})
    pg.locator(".toast button", has_text="Delete in the other 2 files too").click()
    tree_is(pg, {k: OWN for k in under})
    pg.evaluate("() => window.__sv.setState({ toasts: [] })")
    # Del: the box is not ticked
    derivative()
    tree_is(pg, under)
    row = pg.locator(".side .sig:has(.made-fx)").first
    row.focus()
    pg.keyboard.press("Delete")
    box = pg.locator(".confirm-tick input")
    box.wait_for()
    assert not box.is_checked()
    pg.locator(".dialog .btn.danger").click()
    tree_is(pg, {**under, "run_a.csv": OWN})
    pg.keyboard.press("Control+z")
    tree_is(pg, under)
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 3")
    # ticked: the three, and one Undo brings the three back
    row.focus()
    pg.keyboard.press("Delete")
    box.check()
    assert "3" in pg.locator(".dialog .btn.danger").inner_text()
    pg.locator(".dialog .btn.danger").click()
    tree_is(pg, {k: OWN for k in under})
    pg.keyboard.press("Control+z")
    tree_is(pg, under)
