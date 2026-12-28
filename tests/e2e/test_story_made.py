"""The story of a made signal: made from one file or for all of them, it stands in the tree of its file with the same menu as any other;
changed in place step by step, a source of more, deleted (with its copies, when asked) and brought back, kept in a session.

    python -m pytest tests/e2e/test_story_made.py -q                    (how a story is built: stories.py)
"""
import json
import os
import shutil

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from stories import env, pg, story  # noqa: E402,F401
from test_features import S, frames, goto_folder, menu_item, open_files, save_as  # noqa: E402
from test_fx_quick_ops import _anc_file, _chip_menu, _id, _made, _plot, _select_chips, _sub, _undo_toast  # noqa: E402

TREE = """() => { const out = {}; let at = null; const rows = [...document.querySelectorAll('.side .vrow')].sort((a, b) => a.offsetTop - b.offsetTop);
  for (const r of rows) { const h = r.querySelector('.run-name'); if (h) { at = h.textContent; out[at] = []; continue; }
    const s = r.querySelector('.sig'); if (s && at) out[at].push((s.querySelector('.made-fx') ? 'ƒ ' : '') + [...s.querySelectorAll('.file-tag')].map(b => `[${b.textContent}]`).join('') + s.querySelector('.nm').textContent.replace(/[\\u2066-\\u2069]/g, '')); }
  return out; }"""
OWN = ["Speed", "RPM", "Gear"]
ABC = ("run_a.csv", "run_b.csv", "run_c.csv")
Q = ("XKQ.Q1", "XKQ.Q2", "XKQ.Q3", "XKQ.Q4")
MADE = "(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? [])"
LINES = "window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].signals"


def tree_is(pg, want):                                                         # noqa: F811
    """The list's end state: these rows under these files."""
    try:
        pg.wait_for_function("([f, w]) => { const t = eval(f)(); return Object.entries(w).every(([k, v]) => JSON.stringify(t[k]) === JSON.stringify(v ?? undefined)); }", arg=[TREE, want], timeout=8000)
    except Exception:
        raise AssertionError((pg.evaluate(TREE), want))


def test_a_signal_is_made(story):                                              # noqa: F811
    pg = story.pg                                                              # noqa: F811
    data = pg.env["data"]
    made_are = lambda js, timeout=30000: pg.wait_for_function(f"{MADE}.{js}", timeout=timeout)     # noqa: E731
    on_plot = lambda n: pg.wait_for_function(f"{LINES}.length === {n}")        # noqa: E731
    toast = lambda text: pg.locator(".toast", has_text=text).wait_for(timeout=10000)               # noqa: E731
    in_toast = lambda text: pg.locator(".toast button", has_text=text)         # noqa: E731

    def make(op, sources, name=None):
        """A made signal as an operation leaves it (the menus' way there: test_fx_quick_ops)."""
        return pg.evaluate("""async (b) => { const r = await (await fetch('/api/derived', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: b })).json();
          window.__sv.setState({ runs: await (await fetch('/api/runs')).json() }); return r.id; }""", json.dumps({"op": op, "sources": sources, "params": {}, **({"name": name} if name else {})}))

    def choose(name, text):
        """An operation out of the menu of a file's own signal (the first file's)."""
        pg.locator(".side .sig:not(:has(.made-fx))", has_text=name).first.click(button="right")
        pg.locator(".menu.ctx button[data-cmd='sel-create']").hover()
        pg.locator(".menu.ctx.sub button", has_text=text).first.click()

    def ids():
        return {r["name"]: r["id"] for r in S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => ({ name: r.name, id: r.id }))")}

    def links(ops, plots):
        pg.evaluate("([a, b]) => window.__sv.setState({ linkEdits: a, linkRuns: b, toasts: [] })", [ops, plots])

    def at(sid, t=5.0):
        return pg.evaluate("""async ([id, t]) => (await (await fetch('/api/cursor', { method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ signals: [id], t }) })).json()).values[id]""", [sid, t])

    def chips():
        """Each line of the legend as (its files' badges, its name): DRV-1, the badge says the file, the name does not."""
        return [tuple(x) for x in pg.evaluate("() => [...document.querySelector('.plot').querySelectorAll('.chip, .lrow')].map(e => [[...e.querySelectorAll('.file-tag')].map(b => b.textContent).join(''), e.querySelector('.nm').textContent.replace(/[\u2066-\u2069]/g, '')])")]

    # ------------------------------------------------------------ three files alike
    story.opens("three files", lambda: open_files(pg, *ABC))
    row = pg.locator(".side .sig:has(.made-fx)")
    under = {k: ["ƒ derivative(Speed)", *OWN] for k in ABC}

    @story.check("it stands under its file, made of two files under Derived; a search, Only in, a file closed and back")
    def _():
        r = ids()
        a, b = r["run_a.csv"], r["run_b.csv"]
        make("derivative", [f"{a}/Speed"])
        make("derivative", [f"{b}/Speed"])
        tree_is(pg, {"run_a.csv": under["run_a.csv"], "run_b.csv": under["run_b.csv"], "run_c.csv": OWN, "Derived": None})
        assert [x.inner_text() for x in pg.locator(".run-head .run-meta").all()] == ["4", "4", "3"]
        make("sub", [f"{a}/Speed", f"{b}/Speed"])                      # of two files: under Derived, a badge for each
        tree_is(pg, {"Derived": ["ƒ [A][B]Speed A − Speed B"], "run_a.csv": under["run_a.csv"]})
        pg.locator(".filter input").fill("Speed")
        tree_is(pg, {k: ["ƒ derivative(Speed)", "Speed"] for k in ("run_a.csv", "run_b.csv")})
        pg.locator(".pick-bar .mini-select").select_option(a)
        assert len(S(pg, "s.listSel")) == 2 and any(x.startswith("derived/") for x in S(pg, "s.listSel"))
        pg.locator(".filter input").press("Escape")
        # the file closed: what was made of it goes with it, what also needs it says so by staying under Derived; Undo: all back
        pg.locator(".run-head", has_text="run_b").first.click(button="right")
        menu_item(pg, "Close this file")
        pg.wait_for_function("window.__sv.state().runs.filter(r => r.format !== 'derived').length === 2")
        made_are("length === 2")
        in_toast("Undo").first.click()
        made_are("length === 3")
        tree_is(pg, {"run_b.csv": under["run_b.csv"]})

    @story.check("the same menu, drag, rename, selection and Del as any signal; one Undo brings all back")
    def _():
        a = ids()["run_a.csv"]
        make("derivative", [f"{a}/Speed"])
        row.first.wait_for()
        row.first.drag_to(pg.locator(".plot").first)
        pg.wait_for_function(f"{LINES}.some(x => x.sig.startsWith('derived/'))")
        row.first.click(button="right")
        cmds = pg.locator(".menu.ctx:not(.sub) button[data-cmd]").evaluate_all("e => e.map(x => x.dataset.cmd)")
        assert {"sel-change", "fx-made", "fx-also", "fx-delete", "sel-create", "sel-group", "sel-rename"} <= set(cmds), cmds
        menu_item(pg, "Rename")
        pg.locator(".dialog input").fill("accel")
        pg.keyboard.press("Enter")
        pg.wait_for_function(f"{LINES}[0].sig === 'derived/accel'")                    # the plot follows
        tree_is(pg, {"run_a.csv": ["ƒ accel", *OWN]})
        row.first.click(button="right")                                                # another operation on it: it stands there too
        pg.locator(".menu.ctx button[data-cmd='sel-create']").hover()
        pg.locator(".menu.ctx.sub button", has_text="Derivative").first.click()
        both = {"run_a.csv": ["ƒ accel", "ƒ derivative(accel)", *OWN]}
        tree_is(pg, both)
        row.nth(1).click(modifiers=["Control"])                                        # a range over made ones and the file's own
        pg.locator(".side .sig", has_text="RPM").first.click(modifiers=["Shift"])
        assert S(pg, "s.listSel") == ["derived/derivative(accel)", f"{a}/Speed", f"{a}/RPM"]
        pg.keyboard.press("Escape")
        pg.evaluate("window.__sv.setState({ listSel: [] })")
        row.first.focus()
        pg.keyboard.press("Delete")                                                    # what was made from it is asked about
        pg.locator(".dialog .btn.danger").click()
        tree_is(pg, {"run_a.csv": OWN})
        pg.keyboard.press("Control+z")
        tree_is(pg, both)
        on_plot(2)

    @story.check("made on one file with the links off, the message offers it for the others")
    def _():
        links(False, True)
        choose("Speed", "Derivative")
        in_toast("For the other 2 files too").click()
        toast("also for 2 other files")
        assert in_toast("For the other").count() == 0
        tree_is(pg, under)
        on_plot(3)                                                                     # Link plots: beside it
        assert [b for b, _c in chips()] == ["A", "B", "C"]

    @story.check("a change on the signal itself, for the other files: by the message, by its menu")
    def _():
        links(False, False)
        r = {k[4]: v for k, v in ids().items()}
        scaled = lambda files, n: pg.wait_for_function("([ids, n]) => window.__sv.state().runs.flatMap(r => r.signals).filter(s => ids.includes(s.id)).every(s => (s.transform?.scale ?? 1) === n)", arg=[[f"{r[k]}/Speed" for k in files], n])       # noqa: E731
        pg.evaluate("id => window.__sv.setState({ transformTargets: [id] })", f"{r['a']}/Speed")
        dlg = pg.locator(".tf-dialog")
        dlg.locator(".arow input").first.fill("2")
        dlg.locator(".dialog-foot .btn.primary").click()
        dlg.wait_for(state="detached")
        in_toast("For the other 2 files too").click()
        scaled("abc", 2)
        in_toast("Undo").last.click()                                                  # what that press did, not A's own
        scaled("bc", 1)
        scaled("a", 2)
        pg.locator(".side .sig", has_text="Speed").first.click(button="right")
        pg.locator(".menu.ctx:not(.sub) button[data-cmd='fx-edit']").hover()
        pg.locator(".menu.ctx.sub button", has_text="B · ").first.click()
        scaled("ab", 2)
        scaled("c", 1)

    @story.check("Undo of the message takes back its own file's, says so, and offers the rest")
    def _():
        links(True, True)
        choose("Speed", "Derivative")
        toast("also for 2 other files")
        tree_is(pg, under)
        pg.locator(".toast", has_text="Made").locator("button", has_text="Undo").click()
        toast("Not deleted in the other 2 files")
        assert pg.locator(".dialog").count() == 0                                      # nothing asked
        tree_is(pg, {**under, "run_a.csv": OWN})
        in_toast("Delete in the other 2 files too").click()
        tree_is(pg, {k: OWN for k in ABC})

    @story.check("Del offers the copies in the other files, not ticked; ticked, one Undo brings the three back")
    def _():
        links(True, True)
        choose("Speed", "Derivative")
        tree_is(pg, under)
        on_plot(3)
        box, go = pg.locator(".confirm-tick input"), pg.locator(".dialog .btn.danger")
        row.first.focus()
        pg.keyboard.press("Delete")
        box.wait_for()
        assert not box.is_checked()
        go.click()
        tree_is(pg, {**under, "run_a.csv": OWN})
        pg.keyboard.press("Control+z")
        tree_is(pg, under)
        on_plot(3)
        row.first.focus()
        pg.keyboard.press("Delete")
        box.check()
        assert "3" in go.inner_text()
        go.click()
        tree_is(pg, {k: OWN for k in ABC})
        pg.keyboard.press("Control+z")
        tree_is(pg, under)

    @story.check("deleted with what was made from it: Undo gives the signals and their lines back, Redo takes them again")
    def _():
        a = ids()["run_a.csv"]
        make("sub", [f"{a}/Speed", f"{a}/RPM"], "Slip")
        make("abs", ["derived/Slip"], "Slip size")
        make("abs", [f"{a}/Speed"], "Last")
        pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].signals = ['derived/Slip', 'derived/Slip size'].map((sig) => ({ sig, color: '#aa3377', width: 1.5, scale: 1, offset: 0 })); return ws; })")
        pg.locator(".sig", has_text="Slip").first.click(button="right")
        pg.locator(".menu.ctx button", has_text="Delete").first.click()
        pg.locator(".dialog .btn.danger, .dialog .btn.primary").last.click()
        made_are("every(s => !s.name.startsWith('Slip'))")
        on_plot(0)
        pg.locator(".plot .u-over, .plot").first.hover()
        for _i in range(2):
            pg.keyboard.press("Control+z")
            made_are("length === 3")
            assert [m["name"] for m in _made(pg)] == ["Slip", "Slip size", "Last"] and S(pg, f"{LINES}.map(x => x.sig)") == ["derived/Slip", "derived/Slip size"]
            assert pg.locator(".chip", has_text="Slip").count() == 2
            pg.keyboard.press("Control+y")
            made_are("length === 1")
            assert [m["name"] for m in _made(pg)] == ["Last"] and pg.locator(".chip", has_text="Slip").count() == 0

    # ------------------------------------------------------------ one file, then two joined
    def one():
        open_files(pg, "run_a.csv")
        make("derivative", [f"{ids()['run_a.csv']}/Speed"])
    story.opens("one file", one)

    @story.check("with one file no badge; joined, it stands once, under the recording")
    def _():
        tree_is(pg, {"run_a.csv": under["run_a.csv"]})
        row.click()
        pg.locator(".plot .chip .made-fx").wait_for()
        assert pg.locator(".plot .chip .file-tag").count() == 0
        open_files(pg, "geo.csv", clear=False)
        make("abs", [f"{ids()['geo.csv']}/Lat"])
        for f in ("run_a", "geo"):
            pg.locator(".run-head", has_text=f).first.click(modifiers=["Control"])
        pg.locator(".run-head", has_text="geo").first.click(button="right")
        pg.locator(".menu.ctx button[data-cmd='mrj-join']").click()
        pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'group')", timeout=20000)
        joined = S(pg, "s.runs.find(r => r.format === 'group').name")
        pg.wait_for_function("([f, n]) => { const t = eval(f)(); return (t[n] ?? []).filter(x => x.startsWith('ƒ')).length === 2; }", arg=[TREE, joined], timeout=10000)

    def angle():
        t = np.arange(0, 5, 0.01)
        np.savetxt(os.path.join(data, "angle.csv"), np.column_stack([t, 90 * np.sin(t)]), delimiter=",", header="Time,Roll [deg]", comments="")
        open_files(pg, "angle.csv")
    story.opens("an angle", angle)

    @story.check("degrees to radians and times a number are in its menu, and right")
    def _():
        choose("Roll", "Degrees → radians")
        made_are("length === 1")
        choose("Roll", "× a number")
        pg.locator(".dialog input").fill("2.5")
        pg.keyboard.press("Enter")
        made_are("length === 2")
        assert [m["name"] for m in _made(pg)] == ["rad(Roll) [rad]", "2.5×Roll [deg]"]
        peak = pg.evaluate("async () => (await (await fetch('/api/stats/window', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ signals: ['derived/rad(Roll) [rad]'], t0: 0, t1: 5 }) })).json())")
        assert abs(list(peak["stats"].values())[0]["max"] - np.pi / 2) < 1e-4, peak

    # ------------------------------------------------------------ a quaternion in three files, on a plot
    def quaternion():
        _anc_file(data)
        for x in "bc":
            shutil.copy(os.path.join(data, "anc.csv"), os.path.join(data, f"anc_{x}.csv"))
        open_files(pg, "anc.csv", "anc_b.csv", "anc_c.csv")
        _plot(pg, [_id(pg, "anc.csv", n) for n in Q])
    story.opens("a quaternion in three files", quaternion)

    def euler(n):
        _select_chips(pg, [0, 1, 2, 3])
        _chip_menu(pg, 0)
        pg.locator(".menu.ctx button", has_text="Euler angles (3-2-1)").first.click()
        made_are(f"length === {n}")

    def tags():
        return {r["name"]: (r["id"], r["tag"], r["color"]) for r in S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => ({ id: r.id, name: r.name, tag: r.tag, color: r.color }))")}

    @story.check("Euler angles with Link operations on: made for every file, told apart by badge and colour")
    def _():
        links(True, True)
        euler(9)
        made, tag = _made(pg), tags()
        all_names = sorted(m["name"] for m in made)
        assert all(any(n.endswith(f"euler321.roll (anc_{x}.csv)") for n in all_names) for x in "bc"), all_names
        toast("also for 2 other files")                                                # one message for the batch
        on_plot(13)
        got = chips()
        for f in tag:
            assert any(b == tag[f][1] and c.endswith("· roll") for b, c in got), (f, got)
        assert not any(".csv" in c for _b, c in got), got
        lines = {x["sig"]: x for x in S(pg, f"{LINES}.map(x => ({{ sig: x.sig, color: x.color, style: x.autoStyle }}))")}
        for m in made:                                                                 # colours follow the recording (IV1)
            f = "anc.csv" if "(" not in m["name"] else m["name"].split("(")[-1].rstrip(")")
            assert lines[m["id"]]["color"].upper() == tag[f][2].upper(), (m, lines[m["id"]], tag[f])
        roll = next(m["id"] for m in made if m["name"].endswith("euler321.roll"))      # one name, one line style
        assert len({lines[roll + x].get("style") for x in ("", " (anc_b.csv)", " (anc_c.csv)")}) == 1, lines

    @story.check("made on one file, then Make also for another, and for chosen files; Ctrl+K finds it")
    def _():
        links(False, True)
        euler(3)
        tag = tags()
        roll = next(m["id"] for m in _made(pg) if m["name"].endswith("euler321.roll"))
        line = pg.locator(".plot").first.locator(".chip, .lrow").nth(S(pg, f"{LINES}.map(x => x.sig)").index(roll))
        pg.keyboard.press("Escape")
        line.locator(".nm").click()                                                    # the Inspector: the whole group, beside the originals
        pg.wait_for_function("() => !!window.__sv.state().selected")
        pg.locator(".fx-section .fx-act-also").click()
        pg.locator(".menu.ctx button", has_text=f"{tag['anc_b.csv'][1]} · ").first.click()
        made_are("length === 6")
        toast("Made for 3 more files")
        on_plot(10)
        line.click(button="right")                                                     # Chosen files…: B is there already, C ticked
        pg.locator(".menu.ctx:not(.sub) button[aria-haspopup=menu]", has_text="Change or create").first.hover()
        pg.locator(".menu.ctx button", has_text="Chosen files").first.click()
        dlg = pg.locator(".pick-files")
        dlg.wait_for()
        assert dlg.locator(f".pick-file[data-id='{tag['anc_b.csv'][0]}'] input").is_disabled()
        assert dlg.locator(f".pick-file[data-id='{tag['anc_c.csv'][0]}'] input").is_checked()
        dlg.locator(".pick-files-go").click()
        made_are("length === 9")
        pg.wait_for_function("c => [...document.querySelectorAll('.plot .lrow, .plot .chip')].some(e => e.querySelector('.file-tag')?.textContent === c && /roll[\u2066-\u2069]*$/.test(e.querySelector('.nm').textContent))", arg=tag["anc_c.csv"][1])
        pg.keyboard.press("Escape")
        pg.keyboard.press("Control+k")
        pg.locator(".palette-input").fill("make also for")
        pg.locator(".dialog-body[role=listbox]", has_text="Make also for").wait_for(timeout=5000)

    # ------------------------------------------------------------ Euler angles changed step by step, two files
    TF = "window.__sv.state().runs.flatMap(r => r.signals).find(s => s.id === id)?.transform"
    operation = pg.locator(".analysis label.afield:not(.kind-field)", has_text="Operation").locator("select")

    def in_place(sid, op, fields, n):
        """Create signals on this one signal, *Change this signal*: the step is added; waits until it has n steps."""
        pg.evaluate("id => window.__sv.setState({ analysisSeed: [id], panel: 'analysis' })", sid)
        operation.select_option(op)
        pg.locator(".analysis .seg button", has_text="Change this signal").click()
        for label, v in fields.items():
            pg.locator(f".analysis input[aria-label='{label}']").fill(str(v))
        pg.locator(".analysis").get_by_role("button", name="Apply the change").click()
        pg.wait_for_function(f"([id, n]) => {{ const t = {TF}; return !!t && (t.steps || [t]).length === n; }}", arg=[sid, n], timeout=15000)
        pg.evaluate("() => window.__sv.setState({ panel: null })")

    def plot():
        return S(pg, f"{LINES}.map(x => ({{ sig: x.sig, color: x.color }}))")

    def angles():
        open_files(pg, "anc.csv", "anc_b.csv")
        _plot(pg, [_id(pg, "anc.csv", n) for n in Q])
        euler(3)
        on_plot(7)
    story.opens("Euler angles", angles)

    @story.check("scaled, filtered, offset in place: steps listed on the legend's ƒ, one Undo each; then a source of more")
    def _():
        made, before = _made(pg), plot()
        roll, pitch = made[0]["id"], made[1]["id"]
        raw = at(roll)
        in_place(roll, "affine", {"k": 2}, 1)
        assert abs(at(roll) - 2 * raw) < 1e-6
        in_place(roll, "lowpass", {"Cut-off (Hz)": 5}, 2)
        in_place(roll, "affine", {"k": 1, "c": 3}, 3)
        steps = pg.evaluate(f"id => {TF}.steps", roll)
        assert steps[0].get("scale") == 2 and steps[2].get("offset") == 3, steps
        assert [m["id"] for m in _made(pg)] == [m["id"] for m in made]                 # never a copy: the same signals, the same place
        assert [x["sig"] for x in plot()] == [x["sig"] for x in before]
        i, j = ([x["sig"] for x in before].index(x) for x in (roll, pitch))
        mark = pg.locator(".plot").first.locator(".chip").nth(i).locator(".chip-fx")
        mark.wait_for(timeout=3000)
        title = mark.get_attribute("title")
        assert "1. y = 2·x" in title and "2. " in title and "3. " in title, title
        _undo_toast(pg)
        pg.wait_for_function(f"id => ({TF}?.steps || []).length === 2", arg=roll)
        _chip_menu(pg, i)
        _sub(pg, "ƒ Changed", "Remove the last step")
        pg.wait_for_function(f"id => JSON.stringify({TF}) === '{{\"scale\":2}}'", arg=roll)
        edited = at(roll)
        assert abs(edited - 2 * raw) < 1e-6
        # a source of a further operation: the quick roll − pitch of the two chips, and a New signal
        pg.keyboard.press("Escape")
        _select_chips(pg, [i, j])
        _chip_menu(pg, i)
        pg.locator(".menu.ctx button[data-cmd='sel-sub']").first.click()
        made_are("length === 4")
        diff = [m for m in _made(pg) if m["op"] == "sub"][0]
        assert diff["sources"] == [roll, pitch], diff
        assert abs(at(diff["id"]) - (edited - at(pitch))) < 1e-6
        pg.evaluate("id => window.__sv.setState({ analysisSeed: [id], panel: 'analysis' })", roll)
        operation.select_option("negate")
        pg.locator(".analysis .seg button", has_text="New signal").click()
        pg.locator(".analysis").get_by_role("button", name="Create signal", exact=True).click()
        made_are("length === 5")
        neg = [m for m in _made(pg) if m["op"] == "negate"][0]
        assert neg["sources"] == [roll] and abs(at(neg["id"]) + edited) < 1e-6

    @story.check("beside another recording's lines each keeps its colour; by recording, a made line takes its source's")
    def _():
        a = ids()
        roll, pitch = (m["id"] for m in _made(pg)[:2])
        pg.evaluate("window.__sv.setState({ panel: null })")                           # (room for the legend's chips)
        i, j = ([x["sig"] for x in plot()].index(x) for x in (roll, pitch))
        _select_chips(pg, [i, j])
        _chip_menu(pg, i)
        pg.locator(".menu.ctx button[data-cmd='sel-sub']").first.click()
        on_plot(8)
        own = {x["sig"]: x["color"] for x in plot()}
        b = [_id(pg, "anc_b.csv", n) for n in ("ATT.Roll", "ATT.Pitch")]
        pg.evaluate("ids => window.__sv.setState({ panel: 'data', listSel: ids, listSelUsed: false })", b)
        pg.locator(".side .tree").hover()                                              # (the second file's rows are further down)
        picked = pg.locator(".sig-wrap:has(.sig-pick:checked) .sig").first
        for _i in range(20):
            frames(pg)
            if picked.count() and picked.bounding_box()["y"] + 30 < pg.evaluate("document.querySelector('.side .tree').getBoundingClientRect().bottom"):
                break
            pg.mouse.wheel(0, 120)
        picked.click(button="right")
        menu_item(pg, "Plot the 2 selected")
        on_plot(len(own) + 2)
        lines = {x["sig"]: x["color"].upper() for x in plot()}
        assert all(lines[k] == v.upper() for k, v in own.items()) and len(set(lines.values())) == 10, (lines, own)      # (the palette has ten)
        colour = {r["id"]: r["color"].upper() for r in S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => ({ id: r.id, color: r.color }))")}
        pg.locator(".plot .plot-more").first.click()
        menu_item(pg, "Colour by recording")
        pg.wait_for_function(f"([id, c]) => {LINES}.find(x => x.sig === id).color.toUpperCase() === c", arg=[roll, colour[a["anc.csv"]]])
        lines = {x["sig"]: x["color"].upper() for x in plot()}
        assert lines[roll] == lines[pitch] == colour[a["anc.csv"]] and lines[b[0]] == colour[a["anc_b.csv"]], (lines, colour)

    # ------------------------------------------------------------ steps that name another made signal
    def transform(specs):
        pg.evaluate("""async (specs) => { await fetch('/api/transforms', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ specs }) });
            window.__sv.setState({ runs: await (await fetch('/api/runs')).json() }); }""", specs)

    def named():
        open_files(pg, "anc.csv")
        make("abs", [_id(pg, "anc.csv", "ATT.Roll")], "absRoll")
        make("negate", ["derived/absRoll"], "negAbs")                                  # made from it, BEFORE the one its step will name
        make("abs", [_id(pg, "anc.csv", "ATT.Pitch")], "absPitch")
    story.opens("steps that name another", named)
    roll, pitch, neg = "derived/absRoll", "derived/absPitch", "derived/negAbs"

    @story.check("the steps survive a session, also when what a step names is gone until the session makes it again")
    def _():
        in_place(roll, "affine", {"k": 2}, 1)
        in_place(roll, "affine", {"k": 1, "c": 1}, 2)
        transform({roll: {"expr": "x + {absPitch}", "scale": 2, "offset": 1, "steps": [{"scale": 2}, {"offset": 1}, {"expr": "x + {absPitch}"}]}})
        v, vn = at(roll), at(neg)
        assert abs(v - (2 * (abs(at(_id(pg, "anc.csv", "ATT.Roll"))) + at(pitch)) + 1)) < 1e-6 and abs(vn + v) < 1e-9
        pg.keyboard.press("Control+s"); save_as(pg, "derived_steps")
        toast("Saved")
        pg.evaluate("async () => { await fetch('/api/derived/absPitch', { method: 'DELETE' }); window.__sv.setState({ runs: [] }); }")
        pg.keyboard.press("Control+Shift+O")
        goto_folder(pg, pg.env["out"])
        pg.locator(".dialog .dialog-body .fs-row", has_text="derived_steps.svsession").click(); pg.click(".dialog-foot .btn.primary")
        pg.wait_for_function(f"id => ({TF}?.steps || []).length === 3", arg=roll, timeout=20000)
        made_are("filter(x => x.valid).length === 3")
        assert abs(at(roll) - v) < 1e-9 and abs(at(neg) - vn) < 1e-9
        assert pg.locator(".toast", has_text="could not be recreated").count() == 0

    @story.check("deleting what a step names asks, takes both, and one Undo brings both back with the step")
    def _():
        transform({roll: {"expr": "x + {absPitch}"}})
        pg.evaluate("window.__sv.setState({ panel: 'data' })")
        v = at(roll)
        pg.locator(".sig", has_text="absPitch").first.click(button="right")
        menu_item(pg, "Delete this signal")
        pg.locator(".dialog .confirm-text", has_text="absRoll").wait_for()
        pg.locator(".dialog .dialog-foot .btn.primary").click()
        made_are("length === 0")
        _undo_toast(pg)
        pg.wait_for_function(f"id => {TF}?.expr === 'x + {{absPitch}}'", arg=roll)
        made_are("filter(x => x.valid).length === 3")
        assert abs(at(roll) - v) < 1e-9
