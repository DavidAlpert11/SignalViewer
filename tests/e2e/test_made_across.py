"""IV3 (owner, 2026-12-17): work done on one file repeated on others. Quaternion to Euler made on file A is made for B
and C too with Link operations on (one message), or on demand with *Make also for ▸* (a file, Chosen files…); the
labels tell A, B and C apart; the lines take their recording's colour (IV1)."""
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg  # noqa: E402,F401
from test_fx_quick_ops import _anc_file, _chip_menu, _id, _made, _plot, _select_chips  # noqa: E402


def _row(pg, i):
    """A legend line: a chip, or a row of the legend beside the plot (many lines)."""
    return pg.locator(".plot").first.locator(".chip, .lrow").nth(i)

Q = ("XKQ.Q1", "XKQ.Q2", "XKQ.Q3", "XKQ.Q4")


def _three(pg):
    _anc_file(pg.env["data"])
    for x in ("b", "c"):
        shutil.copy(os.path.join(pg.env["data"], "anc.csv"), os.path.join(pg.env["data"], f"anc_{x}.csv"))
    open_files(pg, "anc.csv", "anc_b.csv", "anc_c.csv")
    return [_id(pg, "anc.csv", n) for n in Q]


def _euler(pg, n):
    _select_chips(pg, [0, 1, 2, 3])
    _chip_menu(pg, 0)
    pg.locator(".menu.ctx button", has_text="Euler angles (3-2-1)").first.click()
    pg.wait_for_function(f"() => (window.__sv.state().runs.find(r => r.format === 'derived')?.signals || []).length === {n}", timeout=30000)


def _chips(pg):
    """Each line of the legend as (its files' badges, its name): DRV-1, the badge says the file, the name does not."""
    return [tuple(x) for x in pg.evaluate("() => [...document.querySelector('.plot').querySelectorAll('.chip, .lrow')].map(e => [[...e.querySelectorAll('.file-tag')].map(b => b.textContent).join(''), e.querySelector('.nm').textContent.replace(/[\u2066-\u2069]/g, '')])")]


def _tags(pg):
    return {r["name"]: (r["id"], r["tag"], r["color"]) for r in S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => ({ id: r.id, name: r.name, tag: r.tag, color: r.color }))")}


def test_link_operations_make_euler_angles_for_every_file(pg):
    q = _three(pg)
    pg.evaluate("() => window.__sv.setState({ linkEdits: true, linkRuns: true })")
    _plot(pg, q)
    _euler(pg, 9)
    made = _made(pg)
    tags = _tags(pg)
    names = sorted(m["name"] for m in made)
    assert any(n.endswith("euler321.roll (anc_b.csv)") for n in names) and any(n.endswith("euler321.roll (anc_c.csv)") for n in names), names
    # one message for the batch
    pg.locator(".toast", has_text="also for 2 other files").wait_for(timeout=10000)
    # the copies joined the plot beside the originals; the labels tell A, B and C apart
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 13")
    chips = _chips(pg)
    for t in (tags["anc.csv"][1], tags["anc_b.csv"][1], tags["anc_c.csv"][1]):
        assert any(b == t and c.endswith("· roll") for b, c in chips), (t, chips)
    assert not any(".csv" in c for _b, c in chips), chips
    # colours follow the recording (IV1's rule, a plot of three recordings)
    lines = {x["sig"]: x["color"].upper() for x in S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots[0].signals.map(x => ({ sig: x.sig, color: x.color }))")}
    for m in made:
        f = "anc.csv" if "(" not in m["name"] else m["name"].split("(")[-1].rstrip(")")
        assert lines[m["id"]] == tags[f][2].upper(), (m, lines[m["id"]], tags[f])
    # the original and its copy share a line style (one name)
    styles = {x["sig"]: x.get("autoStyle") for x in S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots[0].signals")}
    roll = next(m["id"] for m in made if m["name"].endswith("euler321.roll"))
    assert styles[roll] == styles[roll + " (anc_b.csv)"] == styles[roll + " (anc_c.csv)"], styles


def test_make_also_for_a_file_and_chosen_files(pg):
    q = _three(pg)
    pg.evaluate("() => window.__sv.setState({ linkRuns: true })")
    _plot(pg, q)
    _euler(pg, 3)                                              # Link operations off: A's only
    tags = _tags(pg)
    roll = next(m["id"] for m in _made(pg) if m["name"].endswith("euler321.roll"))
    i = S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots[0].signals.map(x => x.sig)").index(roll)
    # the Inspector (the selected line): Make also for ▸ B - the whole group, beside the originals
    pg.keyboard.press("Escape")
    _row(pg, i).locator(".nm").click()
    pg.wait_for_function("() => !!window.__sv.state().selected")
    pg.locator(".fx-section .fx-act-also").click()
    b = tags["anc_b.csv"][1]
    pg.locator(".menu.ctx button", has_text=f"{b} · ").first.click()
    pg.wait_for_function("() => window.__sv.state().runs.find(r => r.format === 'derived').signals.length === 6", timeout=30000)
    pg.locator(".toast", has_text="Made for 3 more files").wait_for(timeout=10000)
    pg.wait_for_function("() => window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals.length === 10")
    # Chosen files…: B is there already (greyed), C ticked
    _row(pg, i).click(button="right")
    pg.locator(".menu.ctx:not(.sub) button[aria-haspopup=menu]", has_text="Change or create").first.hover()
    pg.locator(".menu.ctx button", has_text="Chosen files").first.click()
    dlg = pg.locator(".pick-files")
    dlg.wait_for()
    assert dlg.locator(f".pick-file[data-id='{tags['anc_b.csv'][0]}'] input").is_disabled()
    assert dlg.locator(f".pick-file[data-id='{tags['anc_c.csv'][0]}'] input").is_checked()
    dlg.locator(".pick-files-go").click()
    pg.wait_for_function("() => window.__sv.state().runs.find(r => r.format === 'derived').signals.length === 9", timeout=30000)
    c = tags["anc_c.csv"][1]
    pg.wait_for_function("c => [...document.querySelectorAll('.plot .lrow, .plot .chip')].some(e => e.querySelector('.file-tag')?.textContent === c && /roll[\u2066-\u2069]*$/.test(e.querySelector('.nm').textContent))", arg=c)
    # Ctrl+K finds it
    pg.keyboard.press("Escape")
    pg.keyboard.press("Control+k")
    pg.locator(".palette-input").fill("make also for")
    pg.locator(".dialog-body[role=listbox]", has_text="Make also for").wait_for(timeout=5000)


def test_the_message_offers_the_other_files(pg):
    """DRV-1 (1): made on one of several similar files with the links off - one press makes it for the rest, each in its file."""
    from test_made_in_tree import OWN, tree_is
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    pg.evaluate("() => window.__sv.setState({ linkEdits: false, linkRuns: true, toasts: [] })")
    pg.locator(".side .sig", has_text="Speed").first.click(button="right")
    pg.locator(".menu.ctx button[data-cmd='sel-create']").hover()
    pg.locator(".menu.ctx.sub button", has_text="Derivative").first.click()
    pg.locator(".toast button", has_text="For the other 2 files too").click()
    pg.locator(".toast", has_text="also for 2 other files").wait_for(timeout=10000)
    assert pg.locator(".toast button", has_text="For the other").count() == 0
    tree_is(pg, {f"run_{x}.csv": ["ƒ derivative(Speed)", *OWN] for x in "abc"})
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 3")     # Link plots: beside it
    assert [b for b, _c in _chips(pg)] == ["A", "B", "C"]


def test_a_change_on_the_signal_itself_for_the_other_files(pg):
    """DRV-1 (2): x2 on A's Speed: the message offers B and C; later, *The change also for* in the ƒ's submenu."""
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    pg.evaluate("() => window.__sv.setState({ linkEdits: false, linkRuns: false, toasts: [] })")
    r = {x["name"][4]: x["id"] for x in S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => ({ id: r.id, name: r.name }))")}
    scale = "([ids, n]) => window.__sv.state().runs.flatMap(r => r.signals).filter(s => ids.includes(s.id)).every(s => (s.transform?.scale ?? 1) === n)"

    def change(k, times):
        pg.evaluate("id => window.__sv.setState({ transformTargets: [id] })", f"{r[k]}/Speed")
        dlg = pg.locator(".tf-dialog")
        dlg.locator(".arow input").first.fill(str(times))
        dlg.locator(".dialog-foot .btn.primary").click()
        dlg.wait_for(state="detached")
    change("a", 2)
    pg.locator(".toast button", has_text="For the other 2 files too").click()
    pg.wait_for_function(scale, arg=[[f"{r[k]}/Speed" for k in "abc"], 2])
    pg.locator(".toast button", has_text="Undo").last.click()                 # what that press did, not A's own
    pg.wait_for_function(scale, arg=[[f"{r[k]}/Speed" for k in "bc"], 1])
    pg.wait_for_function(scale, arg=[[f"{r['a']}/Speed"], 2])
    pg.locator(".side .sig", has_text="Speed").first.click(button="right")
    pg.locator(".menu.ctx:not(.sub) button[data-cmd='fx-edit']").hover()
    pg.locator(".menu.ctx.sub button", has_text="B · ").first.click()
    pg.wait_for_function(scale, arg=[[f"{r[k]}/Speed" for k in "ab"], 2])
    pg.wait_for_function(scale, arg=[[f"{r['c']}/Speed"], 1])


def test_the_common_operations_of_an_angle_are_in_the_menu(pg):
    """DRV-1 (6): degrees to radians and x a number beside Derivative, as new signals."""
    import numpy as np
    t = np.arange(0, 5, 0.01)
    np.savetxt(os.path.join(pg.env["data"], "angle.csv"), np.column_stack([t, 90 * np.sin(t)]), delimiter=",", header="Time,Roll [deg]", comments="")
    open_files(pg, "angle.csv")

    def choose(text):
        pg.locator(".side .sig:not(:has(.made-fx))", has_text="Roll").first.click(button="right")
        pg.locator(".menu.ctx button[data-cmd='sel-create']").hover()
        pg.locator(".menu.ctx.sub button", has_text=text).first.click()
    choose("Degrees → radians")
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 1")
    choose("× a number")
    pg.locator(".dialog input").fill("2.5")
    pg.keyboard.press("Enter")
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 2")
    assert [m["name"] for m in _made(pg)] == ["rad(Roll) [rad]", "2.5×Roll [deg]"]
    # what is drawn is the angle in radians
    peak = pg.evaluate("async () => (await (await fetch('/api/stats/window', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ signals: ['derived/rad(Roll) [rad]'], t0: 0, t1: 5 }) })).json())")
    assert abs(list(peak["stats"].values())[0]["max"] - np.pi / 2) < 1e-4, peak
