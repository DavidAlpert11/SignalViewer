"""MR8 (owner, 2026-12-16): *On which recordings? / How?* - one dialog for every automation that binds a file. Two
recordings open: a template (here *Actuator effort*, from a file's *Found in this file ▸*) and the commanded / measured
pairs ask on which recordings and how - a tab for each (*Actuator effort · A*, *· B*) or together in one tab; started
from a file's menu that file is preselected; the last answer is offered again. One recording: no question.

    python -m pytest tests/e2e/test_which_recordings.py -q
"""
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg, settled  # noqa: E402,F401


def _loop(path, gain):
    """A control loop's run: a commanded position and its response, and two actuators."""
    t = np.arange(0, 20, 0.05)
    cmd = np.where(t > 2, 10.0, 0.0)
    pos = cmd * (1 - np.exp(-np.clip(t - 2, 0, None) / (0.4 * gain)))
    with open(path, "w", newline="\n") as fh:
        fh.write("Time,Pos_cmd,Pos,motor1_pwm,throttle\n")
        for row in zip(t, cmd, pos, 1500 + 40 * (cmd - pos), 0.5 + 0.02 * (cmd - pos)):
            fh.write(",".join(f"{v:.5f}" for v in row) + "\n")


@pytest.fixture()
def two(pg):
    for name, g in (("loop_a.csv", 1.0), ("loop_b.csv", 1.6)):
        _loop(os.path.join(pg.env["data"], name), g)
    open_files(pg, "loop_a.csv", "loop_b.csv")
    settled(pg)
    return pg


def _found(pg, file, label):
    """The file's right-click ▸ *Found in this file ▸* <label>."""
    pg.locator(".run-head", has_text=file).first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Found in this file").first.hover()
    pg.locator(".menu.ctx.sub button", has_text=label).first.click()


def _tabs(pg):
    return S(pg, "s.ws.tabs.map(t => t.name)")


def _runs_in(pg, tab):
    """The run ids of each plot's lines in the tab of this name."""
    return S(pg, f"s.ws.tabs.find(t => t.name === {tab!r}).plots.map(p => [...new Set(p.signals.map(x => x.sig.split('/')[0]))])")


def test_a_template_on_two_recordings_a_tab_for_each_then_together(two):
    pg = two
    rid_a = S(pg, "s.runs.find(r => r.name === 'loop_a.csv').id")
    rid_b = S(pg, "s.runs.find(r => r.name === 'loop_b.csv').id")
    tag = {r: S(pg, f"s.runs.find(r => r.id === {r!r}).tag") for r in (rid_a, rid_b)}
    tabs0 = len(_tabs(pg))
    _found(pg, "loop_b.csv", "Actuators and control outputs")
    dlg = pg.locator(".which-rec")
    dlg.wait_for()
    # started from loop_b's menu: "this one" is loop_b
    assert dlg.locator(".which-rec-this input").is_checked()
    assert tag[rid_b] in dlg.locator(".which-rec-this").inner_text()
    assert dlg.locator(".which-rec-together input").is_disabled()           # one recording: nothing to lay out
    dlg.locator(".which-rec-all input").check()
    assert dlg.locator(".which-rec-tabs input").is_checked()                # the default: a tab for each
    dlg.locator(".which-rec-ok").click()
    pg.wait_for_selector(".which-rec", state="detached")
    want = [f"Actuator effort · {tag[rid_a]}", f"Actuator effort · {tag[rid_b]}"]
    pg.wait_for_function("w => w.every(n => window.__sv.state().ws.tabs.some(t => t.name === n))", arg=want, timeout=20000)
    assert _runs_in(pg, want[0]) == [[rid_a], [rid_a]] and _runs_in(pg, want[1]) == [[rid_b], [rid_b]]
    # one Undo takes both tabs away
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"!window.__sv.state().ws.tabs.some(t => t.name.startsWith('Actuator effort')) && window.__sv.state().ws.tabs.length <= {max(tabs0, 1)}")
    # again, from loop_a's menu: loop_a preselected, the last answer's layout kept - now together in one tab
    _found(pg, "loop_a.csv", "Actuators and control outputs")
    dlg.wait_for()
    assert dlg.locator(".which-rec-this input").is_checked() and tag[rid_a] in dlg.locator(".which-rec-this").inner_text()
    assert dlg.locator(".which-rec-tabs input").is_checked()
    dlg.locator(".which-rec-all input").check()
    dlg.locator(".which-rec-together input").check()
    dlg.locator(".which-rec-ok").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name === 'Actuator effort')", timeout=20000)
    assert _runs_in(pg, "Actuator effort") == [[rid_a, rid_b], [rid_a, rid_b]]
    # coloured by recording (contracts §2: colorLines) - the two lines of a plot apart
    cols = S(pg, "s.ws.tabs.find(t => t.name === 'Actuator effort').plots[0].signals.map(x => x.color)")
    assert len(set(cols)) == 2
    # Cancel opens nothing
    n = len(_tabs(pg))
    _found(pg, "loop_a.csv", "Actuators and control outputs")
    dlg.wait_for()
    dlg.locator(".btn.outline").click()
    pg.wait_for_selector(".which-rec", state="detached")
    assert len(_tabs(pg)) == n and S(pg, "s.templatesOpen") is False


def test_the_pairs_on_two_recordings_both_layouts(two):
    pg = two
    rid_a = S(pg, "s.runs.find(r => r.name === 'loop_a.csv').id")
    rid_b = S(pg, "s.runs.find(r => r.name === 'loop_b.csv').id")
    tag_a, tag_b = S(pg, f"s.runs.find(r => r.id === {rid_a!r}).tag"), S(pg, f"s.runs.find(r => r.id === {rid_b!r}).tag")
    _found(pg, "loop_a.csv", "command / response pair")
    dlg = pg.locator(".which-rec")
    dlg.wait_for()
    dlg.locator(f".which-rec-list label[data-rec='{rid_b}'] input").check()  # tick B too: "the ones ticked"
    assert dlg.locator(".which-rec-chosen input").is_checked()
    dlg.locator(".which-rec-tabs input").check()
    dlg.locator(".which-rec-ok").click()
    want = [f"Commanded / measured · {tag_a}", f"Commanded / measured · {tag_b}"]
    pg.wait_for_function("w => w.every(n => window.__sv.state().ws.tabs.some(t => t.name === n))", arg=want, timeout=20000)
    assert _runs_in(pg, want[0]) == [[rid_a]] and _runs_in(pg, want[1]) == [[rid_b]]
    assert S(pg, f"s.ws.tabs.find(t => t.name === {want[0]!r}).plots[0].signals.map(x => x.sig.split('/')[1]).join()") == "Pos,Pos_cmd"
    # from Ctrl+K (no file): together in one tab - each recording's value and its setpoint in the pair's plot
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "commanded / measured")
    pg.keyboard.press("Enter")
    dlg.wait_for()
    assert dlg.locator(".which-rec-all input").is_checked()                 # not from a file: the last answer (both)
    dlg.locator(".which-rec-together input").check()
    dlg.locator(".which-rec-ok").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name === 'Commanded / measured')", timeout=20000)
    sigs = S(pg, "s.ws.tabs.find(t => t.name === 'Commanded / measured').plots[0].signals.map(x => x.sig)")
    assert sigs == [f"{rid_a}/Pos", f"{rid_a}/Pos_cmd", f"{rid_b}/Pos", f"{rid_b}/Pos_cmd"]


def test_one_recording_no_question(pg):
    _loop(os.path.join(pg.env["data"], "loop_a.csv"), 1.0)
    open_files(pg, "loop_a.csv")
    settled(pg)
    _found(pg, "loop_a.csv", "command / response pair")
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name === 'Commanded / measured')", timeout=20000)
    _found(pg, "loop_a.csv", "Actuators and control outputs")
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name === 'Actuator effort')", timeout=20000)
    assert pg.locator(".which-rec").count() == 0


def test_two_files_of_one_recording_are_offered_to_join_in_the_dialog(pg):
    """Spec section 4: like *What changed?*, the dialog offers Join in one click when two open files look like one
    recording but are not joined; joined, the list shows the joined recording in place of its files."""
    _loop(os.path.join(pg.env["data"], "loop_b.csv"), 1.6)
    _loop(os.path.join(pg.env["data"], "rig9_full.csv"), 1.0)
    rows = open(os.path.join(pg.env["data"], "rig9_full.csv")).read().splitlines()
    for name, cols in (("rig9_ctl.csv", [0, 1, 2]), ("rig9_act.csv", [0, 3, 4])):
        with open(os.path.join(pg.env["data"], name), "w", newline="\n") as fh:
            fh.write("\n".join(",".join(r.split(",")[i] for i in cols) for r in rows) + "\n")
    open_files(pg, "loop_b.csv", "rig9_ctl.csv", "rig9_act.csv")
    settled(pg)
    ctl = S(pg, "s.runs.find(r => r.name === 'rig9_ctl.csv').id")
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "commanded / measured")
    pg.keyboard.press("Enter")
    dlg = pg.locator(".which-rec")
    dlg.wait_for()
    assert dlg.locator(f".which-rec-list label[data-rec='{ctl}']").count() == 1
    dlg.locator(".which-rec-join").wait_for(timeout=20000)
    assert "rig9_act" in dlg.locator(".which-rec-join").inner_text()
    dlg.locator(".which-rec-join-btn").click()
    pg.locator(".toast", has_text="look like they go together").locator("button", has_text="One recording, in parts").click()   # IV4
    pg.locator("[data-testid=join-go]").click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'group')", timeout=30000)
    gid = S(pg, "s.runs.find(r => r.format === 'group').id")
    dlg.locator(f".which-rec-list label[data-rec='{gid}']").wait_for(timeout=10000)
    assert dlg.locator(f".which-rec-list label[data-rec='{ctl}']").count() == 0
    assert dlg.locator(".which-rec-join").count() == 0
    dlg.locator(".which-rec-all input").check()
    dlg.locator(".which-rec-together input").check()
    dlg.locator(".which-rec-ok").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name === 'Commanded / measured')", timeout=20000)
    runs = S(pg, "[...new Set(s.ws.tabs.find(t => t.name === 'Commanded / measured').plots[0].signals.map(x => x.sig.split('/')[0]))]")
    assert gid in runs and ctl not in runs
