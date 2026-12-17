"""MR5 (owner, 2026-12-16): several state rows at once in both strips. He added two phase signals (the flight's phase and
the control's) and got one row. Now the + picker takes several ticks, a selection dragged from the signal list and
Ctrl+K add all of it - a row for each, ONE Undo - a numeric phase (a few whole numbers) is a row like a text state and
is offered with them (texts first), and a signal that cannot be a row says why.

    python -m pytest tests/e2e/test_strip_rows.py -q
"""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, sig  # noqa: E402,F401

ROWS = "(window.__sv.state().ws.overviewRows || [])"
LANES = "(() => { const s = window.__sv.state(); return s.ws.tabs.find((t) => t.id === s.ws.activeTab).sharedStates || []; })()"


@pytest.fixture(autouse=True)
def _phases(pg):
    """Mode (text, the file's phase signal - the strip's row by itself), Sensor (text), CtrlPhase (0 / 1 / 2) and Alt."""
    path = os.path.join(pg.env["data"], "phases.csv")
    if not os.path.exists(path):
        lines = ["Time,Mode,Sensor,CtrlPhase,Alt"]
        for i in range(601):
            t = i / 10
            mode = "TAKEOFF" if t < 15 else "CRUISE" if t < 45 else "LAND"
            sensor = "OK" if t < 30 or t > 36 else "FAULT"
            ctrl = 0 if t < 10 else 1 if t < 50 else 2
            lines.append(f"{t:.1f},{mode},{sensor},{ctrl},{(t * 1.7) % 23 + 0.013 * i:.4f}")
        with open(path, "wb") as f:
            f.write(("\n".join(lines) + "\n").encode())
    path_b = os.path.join(pg.env["data"], "phases_b.csv")                      # WA: a second recording, same names
    if not os.path.exists(path_b):
        with open(path, "rb") as f:
            data = f.read()
        with open(path_b, "wb") as f:
            f.write(data.replace(b"CRUISE", b"LOITER"))
    yield


def _blur(pg):
    """the shortcuts reach the app (not a field that kept the focus)"""
    pg.evaluate("document.activeElement && document.activeElement.blur && document.activeElement.blur()")


def _two_plots(pg):
    """two time plots in one column: the tab's lanes are drawn once, in the band above them (one plot draws them itself)"""
    pg.evaluate("""() => window.__sv.state().commit((ws) => { const t = ws.tabs.find((x) => x.id === ws.activeTab);
      t.plots = [{ id: 'sp1', title: '', signals: [] }, { id: 'sp2', title: '', signals: [] }]; t.rows = 2; t.cols = 1; t.linkX = true; return ws; })""")
    pg.wait_for_function("document.querySelectorAll('[data-plot]').length === 2")


def _pick(pg, names):
    dlg = pg.locator(".strip-pick")
    dlg.wait_for()
    for n in names:
        dlg.locator(".msp-item", has_text=n).locator("input").check()
    dlg.locator(".strip-pick-go").click()
    dlg.wait_for(state="detached")


def test_overview_strip_two_phases_at_once_one_undo(pg):
    open_files(pg, "phases.csv")
    strip = pg.locator(".ov-strip")
    strip.locator(".ov-row[data-row='s:Mode'] .ov-phase").first.wait_for(timeout=20000)
    pg.click(".ov-add")
    dlg = pg.locator(".strip-pick")
    dlg.wait_for()
    # the states only - texts first, then the numeric phase; the row shown already and Alt are not offered
    assert [x.strip() for x in dlg.locator(".msp-item .nm").all_inner_texts()] == ["Sensor", "CtrlPhase"]
    _pick(pg, ["Sensor", "CtrlPhase"])
    pg.wait_for_function(f"{ROWS}.map((r) => r.name).join() === 'Mode,Sensor,CtrlPhase'")
    strip.locator(".ov-row[data-row='s:Sensor'] .ov-phase", has_text="FAULT").wait_for(timeout=20000)
    strip.locator(".ov-row[data-row='s:CtrlPhase'] .ov-phase").nth(2).wait_for(timeout=20000)     # 0, 1, 2
    _blur(pg)
    pg.keyboard.press("Control+z")                                     # one Undo takes both away
    pg.wait_for_function(f"{ROWS}.length === 0")
    pg.wait_for_selector(".ov-row[data-row='s:CtrlPhase']", state="detached")
    # a selection dragged from the signal list: a row for each state, the reason for the one that cannot be a row
    sig(pg, "Sensor").click(modifiers=["Control"])
    sig(pg, "CtrlPhase").click(modifiers=["Control"])
    sig(pg, "Alt").click(modifiers=["Control"])
    pg.wait_for_function("window.__sv.state().listSel.length === 3")
    sig(pg, "CtrlPhase").drag_to(strip)
    pg.wait_for_function(f"{ROWS}.map((r) => r.name).join() === 'Mode,Sensor,CtrlPhase'")
    toast = pg.locator(".toast", has_text="Not a row")
    toast.wait_for(timeout=5000)
    assert "Alt" in toast.inner_text() and "a few whole numbers" in toast.inner_text()
    _blur(pg)
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{ROWS}.length === 0")


def test_tab_strip_two_phases_at_once_one_undo(pg):
    open_files(pg, "phases.csv")
    pg.locator(".ov-strip .ov-row .ov-phase").first.wait_for(timeout=20000)
    _two_plots(pg)
    # Ctrl+K with signals selected in the list: those go on the tab's strip, one lane each
    sig(pg, "Sensor").click(modifiers=["Control"])
    sig(pg, "CtrlPhase").click(modifiers=["Control"])
    pg.wait_for_function("window.__sv.state().listSel.length === 2")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Add states to the tab"); pg.keyboard.press("Enter")
    pg.wait_for_function(f"{LANES}.map((id) => id.split('/').pop()).join() === 'Sensor,CtrlPhase'")
    band = pg.locator(".tab-band")
    band.locator(".band-row").nth(1).wait_for(timeout=20000)
    assert band.locator(".band-row").count() == 2
    _blur(pg)
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{LANES}.length === 0")
    # with nothing selected, Ctrl+K opens the picker: the text and the numeric phase ticked together
    pg.keyboard.press("Escape")
    pg.evaluate("window.__sv.setState({ listSel: [] })")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Add states to the tab"); pg.keyboard.press("Enter")
    dlg = pg.locator(".strip-pick")
    dlg.wait_for()
    names = [x.strip() for x in dlg.locator(".msp-item .nm").all_inner_texts()]
    assert names[:2] == ["Mode", "Sensor"] and names[2] == "CtrlPhase" and "Alt" not in names
    _pick(pg, ["Sensor", "CtrlPhase"])
    pg.wait_for_function(f"{LANES}.length === 2")
    # the band's own + offers what is left
    band.locator(".band-add").click()
    dlg.wait_for()
    assert [x.strip() for x in dlg.locator(".msp-item .nm").all_inner_texts()] == ["Mode"]
    dlg.locator("button", has_text="Cancel").click()
    _blur(pg)
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{LANES}.length === 0")


def test_the_tab_strip_is_found_from_the_stage_bar(pg):
    """MRp: with no lane on the tab's strip it is not on screen (no empty strip) - the stage bar's ⋯ menu opens its picker."""
    open_files(pg, "phases.csv")
    pg.locator(".ov-strip .ov-row .ov-phase").first.wait_for(timeout=20000)
    _two_plots(pg)
    assert pg.locator(".tab-band").count() == 0
    pg.click(".stage-more")
    pg.locator(".menu.ctx button", has_text="Add states to the tab").click()
    _pick(pg, ["Sensor"])
    pg.wait_for_function(f"{LANES}.map((id) => id.split('/').pop()).join() === 'Sensor'")
    pg.locator(".tab-band .band-row").first.wait_for(timeout=20000)


def test_overview_strip_folded_away_keeps_its_phase_row_on_an_add(pg):
    """MRp: the strip folded away (×), Ctrl+K adds a row - the file's phase row it showed by itself stays, and it unfolds."""
    open_files(pg, "phases.csv")
    pg.locator(".ov-strip .ov-row[data-row='s:Mode'] .ov-phase").first.wait_for(timeout=20000)
    pg.click(".ov-hide")
    pg.wait_for_selector(".ov-show")
    sig(pg, "CtrlPhase").click(modifiers=["Control"])
    pg.wait_for_function("window.__sv.state().listSel.length === 1")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Add states to the run at a glance"); pg.keyboard.press("Enter")
    pg.wait_for_function(f"{ROWS}.map((r) => r.name).join() === 'Mode,CtrlPhase'")
    pg.locator(".ov-strip .ov-row[data-row='s:CtrlPhase'] .ov-phase").first.wait_for(timeout=20000)
    pg.locator(".ov-strip .ov-row[data-row='s:Mode'] .ov-phase").first.wait_for(timeout=20000)


def test_show_b_instead_of_a_on_one_plot_the_lanes_follow(pg):
    """WA (1.58.0): *Show B instead of A* on ONE plot - its lane inside is B's (the recording of its lines), the tab's
    band keeps A's and says whose (the tag) now that the tab shows two recordings; one Undo brings it all back."""
    from test_features import menu_item
    open_files(pg, "phases.csv", "phases_b.csv")
    a, b = S(pg, "['phases.csv', 'phases_b.csv'].map(n => s.runs.find(r => r.name === n).id)")
    pg.evaluate("window.__sv.setState({ ovHidden: true })")           # the overview strip folded: the band alone
    _two_plots(pg)
    pg.evaluate(f"""() => window.__sv.state().commit((ws) => {{ const t = ws.tabs.find((x) => x.id === ws.activeTab);
      t.plots.forEach((p) => {{ p.signals = [{{ sig: '{a}/Alt', color: '#1f77b4', width: 1, scale: 1, offset: 0 }}]; }});
      t.sharedStates = ['{a}/Mode']; return ws; }})""")
    label = pg.locator(f".band-row[data-lane='{a}/Mode'] .band-label")
    label.wait_for(timeout=15000)
    assert label.inner_text().strip() == "Mode"
    with pg.expect_request(lambda r: r.url.endswith("/api/states") and f"{b}/Mode" in (r.post_data or ""), timeout=20000):
        pg.locator("[data-plot='sp2']").click(button="right", position={"x": 200, "y": 60})
        menu_item(pg, "Show"); menu_item(pg, "instead of")
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); const t = s.ws.tabs.find((x) => x.id === s.ws.activeTab); "
                         f"return t.plots[1].signals[0].sig === '{b}/Alt' && t.plots[0].signals[0].sig === '{a}/Alt'; }})()")
    pg.wait_for_function(f"document.querySelector(\".band-row[data-lane='{a}/Mode'] .band-label\")?.textContent.trim() === 'Mode · A'")
    assert S(pg, LANES) == [f"{a}/Mode"]                                 # the tab's lane itself is unchanged
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"document.querySelector(\".band-row[data-lane='{a}/Mode'] .band-label\")?.textContent.trim() === 'Mode'")
