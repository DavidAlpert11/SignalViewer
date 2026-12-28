"""The story of Compare: runs are compared - which signals differ, where, by how much against a tolerance, in which parameters; and
signals of one file whose names differ in one part.

    python -m pytest tests/e2e/test_story_compare.py -q                 (how a story is built: stories.py)
"""
import json
import os
import shutil

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from stories import env, pg, story  # noqa: E402,F401
from test_features import ROOT, S, goto_folder, menu_item, open_files  # noqa: E402

T = np.arange(0, 40, .01)
CARS = ("run_012.csv", "run_013.csv", "run_014.csv")


def write(folder, name, cols):
    p = os.path.join(folder, name)
    np.savetxt(p, np.column_stack([T, *cols.values()]), delimiter=",", header="Time," + ",".join(cols), comments="", fmt="%.6f")
    with open(p) as f:
        text = f.read().replace("nan", "")
    with open(p, "w") as f:
        f.write(text)
    return name


def write_pair(folder):
    n = lambda s: .05 * np.random.default_rng(s).standard_normal(len(T))                          # noqa: E731
    quiet = np.where(T < 20, np.sin(T), 20 * np.sin(T))
    walk = lambda t: np.interp(t, np.arange(-2, 44), np.random.default_rng(5).normal(size=46).cumsum())       # noqa: E731
    has = (T < 10) | (T >= 18)
    a = {"flap [deg]": quiet + n(1), "gap": np.sin(T) + n(2), "late": walk(T), "tiny": np.sin(T), "good": np.cos(T) + n(3)}
    b = {"flap [deg]": quiet + n(4) + 2 * ((T > 8) & (T < 11)), "gap": np.where(has, np.sin(T) + n(5), np.nan), "late": walk(T - .5),
         "tiny": np.sin(T) + 1e-5 * (T > 7), "good": np.cos(T) + n(6)}
    return write(folder, "ref.csv", a), write(folder, "run.csv", b)


def compare(pg, *names):                                                       # noqa: F811
    open_files(pg, *names, clear=False)
    pg.evaluate("window.__sv.setState({ panel: 'compare' })")
    pg.wait_for_selector(".sim-row", timeout=30000)


def open_car_runs(pg):                                                         # noqa: F811
    """The three car runs (examples/run_01*.csv), opened by hand."""
    pg.keyboard.press("Control+o")
    goto_folder(pg, os.path.join(ROOT, "examples"))
    for i, n in enumerate(CARS):
        row = pg.locator(".dialog .dialog-body .fs-row", has_text=n).first
        row.wait_for()
        row.click(modifiers=["Control"] if i else [])
    pg.click(".dialog-foot .btn.primary")


def pick(pg, path):                                                            # noqa: F811
    """Answer the app's file dialog with `path` (the dialog itself is tested elsewhere)."""
    pg.wait_for_function("!!window.__sv.state().picker")
    pg.evaluate("p => { const k = window.__sv.state().picker; window.__sv.setState({ picker: null }); k.resolve(p); }", path)


def test_runs_are_compared(story, tmp_path):                                   # noqa: F811
    pg = story.pg                                                              # noqa: F811
    row = lambda n: pg.locator(".sim-row", has_text=n).first                   # noqa: E731

    # ------------------------------------------------------------ two runs and a tolerance of 10 % of the range
    def pair():
        compare(pg, *write_pair(pg.env["data"]))
        pg.evaluate("window.__sv.setState({ compareTol: { default: { pct_range: 10 }, signals: {} } })")
    story.opens("a pair", pair, ready="document.querySelector('.sim-row .sim-pass')")

    def press(name):
        row(name).click()
        pg.wait_for_function("n => document.querySelector('.cmp-block .card-title')?.textContent.startsWith(n) && document.querySelector('.cmp-band .diff-line')", arg=name, timeout=20000)
        return plain(pg.locator(".cmp-said").first.inner_text())

    plot = "document.querySelector(`[data-plot=\"${window.__sv.state().compareDiff.plotId}\"] .u-over`).getBoundingClientRect()"
    lined = f"""() => {{ const o = {plot}, z = document.querySelector('.cmp-band .diff-zero').getBoundingClientRect();
        return Math.abs(z.left - o.left) < 3 && Math.abs(z.right - o.right) < 3 && z.top > o.bottom; }}"""

    @story.check("the difference stands under the lines on their time axis")
    def _():
        said = press("flap")
        assert "× its noise" in said and "from 8" in said and "no," in said
        pg.wait_for_selector(".cmp-band .diff-line-out")
        assert pg.locator(".cmp-band .diff-band").count() == 1 and pg.locator(".cmp-panel .diff-chart").count() == 0       # one picture of it
        pg.wait_for_function(lined)
        # the band is a tenth of the range THERE: narrow in the quiet half, wide in the loud one
        h = pg.evaluate("""() => { const p = document.querySelector('.cmp-band .diff-band-edge'), b = p.getBBox(), n = p.getTotalLength(), z = +document.querySelector('.cmp-band .diff-zero').getAttribute('y1');
            const at = f => { let q; for (let i = 0; i <= 400; i++) { q = p.getPointAtLength(n * i / 400); if (q.x >= b.x + b.width * f) return z - q.y; } }; return [at(.2), at(.8)]; }""")
        assert h[1] > 5 * h[0] > 0, h
        story.shot("compare_difference")

    @story.check("the difference follows the plot's zoom, its red stretch moves the cursor")
    def _():
        press("flap")
        pg.evaluate("const s = window.__sv.state(), t = s.ws.tabs.find(x => x.id === s.ws.activeTab); window.__sv.setState({ ranges: { ...s.ranges, [t.linkX ? t.id : t.plots[0].id]: [7, 12] } })")
        pg.wait_for_function("document.querySelector('.cmp-band .diff-tick:last-of-type').textContent.startsWith('12')")
        pg.wait_for_function(lined)
        pg.locator(".cmp-band .diff-outs button").first.click()
        pg.wait_for_function("window.__sv.state().cursor.on && document.querySelector('.cmp-band .diff-cursor')")

    @story.check("the band is not on another tab, and its own button closes it until the next press")
    def _():
        press("flap")
        pg.evaluate("const w = window.__sv.state().ws; window.__sv.setState({ ws: { ...w, activeTab: w.tabs[0].id } })")
        pg.wait_for_function("!document.querySelector('.cmp-band')")
        press("good")
        x, box = pg.locator(".cmp-band-close").bounding_box(), pg.locator(".cmp-band").bounding_box()
        assert x["y"] < box["y"] + 6 and x["x"] > box["x"] + box["width"] - 50                        # on its title line, at the end
        pg.click(".cmp-band-close")
        pg.wait_for_function("!document.querySelector('.cmp-band')")
        press("flap")

    @story.check("three answers: inside, outside, cannot be told")
    def _():
        assert row("flap").locator(".sim-fail").count() == 1 and row("good").locator(".sim-pass").count() == 1
        assert row("gap").locator(".sim-unsure").count() == 1 and row("gap").locator(".sim-pass").count() == 0 and "20% missing" in plain(row("gap").inner_text())
        card = pg.locator(".judge-verdict").inner_text()
        assert "2 of 4 signals outside" in card and "1 cannot be told" in card                          # flap and the late one
        assert "cannot tell: 20% of the time has no data" in press("gap")

    @story.check("two answers side by side: inside the tolerance, and different all the same")
    def _():
        said = press("tiny")
        assert "beyond its digits" in said and "from 7" in said and "yes" in said
        said = press("late")
        assert "0.5 s later" in said and "otherwise the same" in said
        pg.evaluate("window.__sv.setState({ lang: 'he' })")
        pg.wait_for_function("document.querySelector('.cmp-said').textContent.includes('מאוחר יותר')")
        story.shot("compare_he")

    rows = "document.querySelector('.sim-row')"
    # ------------------------------------------------------------ good runs, no tolerance yet
    story.opens("three good runs", lambda: compare(pg, *[write(pg.env["data"], f"good{k}.csv", {"kept": np.sin(T), "speed": 5 * np.sin(T) * (1 + .02 * k)}) for k in range(3)]), ready=rows)

    @story.check("a tolerance proposed is set only when accepted")
    def _():
        pg.evaluate("window.__sv.setState({ compareTol: { default: {}, signals: { kept: { abs: 7 } } } })")
        pg.locator(".sim-settings-toggle").click()
        pg.click(".tol-propose")
        pg.wait_for_selector(".tol-proposed")
        said = plain(pg.locator(".tol-proposed").inner_text())
        assert "any two of these 3 files" in said and "±0.2" in said and "1 have a tolerance of their own" in said
        assert pg.evaluate("window.__sv.state().compareTol.signals.speed") is None
        pg.click(".tol-proposed .btn.primary")
        pg.wait_for_function("window.__sv.state().compareTol.signals.speed?.abs === 0.2")
        assert pg.evaluate("window.__sv.state().compareTol.signals.kept.abs") == 7
        pg.wait_for_function("document.querySelectorAll('.sim-row .sim-pass').length === 2")

    # ------------------------------------------------------------ the car's three runs, the panel opened by its button
    def cars():
        open_car_runs(pg)
        pg.wait_for_function("document.querySelectorAll('.run-head').length === 3")
        pg.click("[aria-label='Compare runs']")
        pg.wait_for_selector(".sim-row", timeout=30000)
    story.opens("three car runs", cars, ready=rows)
    every = pg.locator(".cmp-panel > .tol-fields .afield", has_text="Tolerance (±)").locator("input")

    def tolerance(v):
        pg.locator(".sim-settings-toggle").click()
        every.fill(v)
        pg.wait_for_selector(".sim-row .sim-pass", timeout=30000)

    @story.check("where a signal fails: the difference, its band, the stretches outside")
    def _():
        tolerance("2")
        assert pg.locator(".sim-row .sim-fail").count() >= 1                     # ✓ and ✗ in the list
        row("Speed").click()
        chart = pg.locator(".diff-chart")
        chart.wait_for(timeout=20000)
        # review C8: the differences in the signal's unit, correlation written out, the match % defined where it is shown
        head = pg.locator("table.cmp2 thead").inner_text()
        assert "[km/h]" in head and head.count("[km/h]") == 2 and "CORR." in head.upper()
        assert "in times the noise" in pg.locator(".sim-row .sim-pct").first.get_attribute("title")
        assert "share of the signal's range" in pg.locator(".sim-row").first.get_attribute("title")
        assert chart.locator(".diff-band").count() == 1 and chart.locator(".diff-line").count() == 2
        assert chart.locator(".diff-out").count() >= 1 and "outside" in chart.locator("figcaption").inner_text()
        chart.locator(".diff-outs button").first.click()                         # to the first stretch outside
        pg.wait_for_function("window.__sv.state().cursor.on && window.__sv.state().cursor.dual")
        # without a tolerance: the difference alone, no band, nothing outside
        every.fill("")
        pg.wait_for_function("!document.querySelector('.sim-row .sim-pass')", timeout=30000)
        row("Speed").click()
        pg.wait_for_function("document.querySelector('.diff-chart') && !document.querySelector('.diff-band')", timeout=20000)

    @story.check("a press on a row never takes over the user's plot, and Undo takes Compare's own away")
    def _():
        assert "Shift+click" in pg.inner_text(".sim-click-hint")
        tab = "window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab)"
        tabs = "window.__sv.state().ws.tabs.map(t => t.id + '|' + t.rows + 'x' + t.cols + '|' + t.plots.map(p => p.id + ':' + p.signals.map(s => s.sig).join(',')).join(';'))"
        before = pg.evaluate(tabs)
        names = [x.split("\n")[0] for x in pg.locator(".sim-row .sim-name").all_inner_texts()][:2]
        for name in names:
            row(name).click()
            pg.wait_for_function(f"{tab}.plots[{tab}.active].title === {name!r}")
            assert pg.evaluate("window.__sv.state().ws.tabs.length") == len(before) + 1    # one tab of its own, the second press too
        assert pg.evaluate(f"{tab}.name") == "Similarity" and pg.evaluate(f"{tab}.plots.length") == 1
        assert pg.evaluate(tabs)[:len(before)] == before                         # the user's tabs, plots and layout untouched
        assert pg.evaluate("window.__sv.state().comparePlot") == pg.evaluate(f"{tab}.plots[0].id")
        # after a restart the id is gone (UI state): the tab is found by its mark, not made twice
        pg.evaluate("window.__sv.setState({ comparePlot: null })")
        row(names[0]).click()
        pg.wait_for_function(f"{tab}.plots[{tab}.active].title === {names[0]!r}")
        assert pg.evaluate("window.__sv.state().ws.tabs.length") == len(before) + 1
        assert pg.evaluate(f"{tab}.kind") == "similarity"
        pg.evaluate("window.__sv.setState({ lang: 'he' })")                         # its name follows the language
        pg.wait_for_function("[...document.querySelectorAll('.tabs [role=tab]')].some(x => x.textContent.includes('דמיון'))")
        pg.evaluate("window.__sv.setState({ lang: 'en' })")
        for _i in range(3):
            pg.keyboard.press("Control+z")
        pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {len(before)}")

    @story.check("the parameters that differ from the baseline")
    def _():
        cards = pg.locator(".cmp-params [data-param-diff]")
        pg.wait_for_function("document.querySelectorAll('.cmp-params [data-param-diff]').length === 2", timeout=20000)
        for i in range(2):                                                       # each other file against run_012: the number in its name differs
            c = cards.nth(i)
            assert int(c.get_attribute("data-differ")) >= 1
            assert "differ from run_012.csv" in c.inner_text()
            assert c.locator("table.data tbody tr").count() == int(c.get_attribute("data-differ"))
        # the mean of the runs as the baseline: no file to compare against, the section goes
        pg.locator(".cmp-panel select").first.select_option("mean")
        pg.wait_for_selector(".cmp-params", state="detached", timeout=5000)

    @story.check("a signal has a tolerance of its own, or none; saved for the command line, and opened again")
    def _():
        has = lambda n, js: pg.wait_for_function(f"() => {{ const r = [...document.querySelectorAll('.sim-row')].find(x => x.textContent.includes('{n}')); return r && {js}; }}", timeout=30000)     # noqa: E731
        tolerance("2")
        row("Speed").click()
        own = pg.locator(".tol-signal")
        own.wait_for(timeout=20000)
        field = own.locator(".afield", has_text="Tolerance (±)").locator("input")
        assert field.input_value() == "" and field.get_attribute("placeholder") == "2"     # every signal's, greyed
        field.fill("1000")                                                                  # Speed's own: it passes
        has("Speed", "r.querySelector('.sim-own') && r.querySelector('.sim-pass')")
        # the detail follows (asked again 350 ms after typing stops - wait for that end state, not the list's)
        pg.wait_for_function("document.querySelector('.cmp2 .pf') && !document.querySelector('.cmp2 .pf.bad')", timeout=30000)
        st = pg.evaluate("window.__sv.state().compareTol")
        assert st["default"] == {"abs": 2} and list(st["signals"].values()) == [{"abs": 1000}]
        row("RPM").click()                                                                  # another, left out of pass / fail
        pg.locator(".tol-signal .acheck input").check()
        has("RPM", "r.querySelector('.sim-skip') && !r.querySelector('.sim-pass, .sim-fail')")
        path = str(tmp_path / "car_tol.json")
        pg.locator(".cmp-panel button", has_text="Save tolerances…").click()
        pick(pg, path)
        pg.wait_for_function("document.querySelector('.toast') && document.querySelector('.toast').textContent.includes('signalviewer-cli')")
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        assert saved["default"] == {"abs": 2.0} and sorted(v.get("skip", False) for v in saved["signals"].values()) == [False, True]
        pg.locator(".cmp-panel button", has_text="Clear the tolerances").click()
        pg.wait_for_function("!document.querySelector('.sim-row .sim-pass')", timeout=30000)
        pg.locator(".cmp-panel button", has_text="Open tolerances…").click()
        pick(pg, path)
        pg.wait_for_selector(".sim-row .sim-own", timeout=30000)
        assert pg.evaluate("window.__sv.state().compareTol.default.abs") == 2

    # ------------------------------------------------------------ similar signals of one file (L9)
    def example(name):
        shutil.copy(os.path.join(ROOT, "examples", name), pg.env["data"])
        open_files(pg, name)
    derived = lambda: pg.evaluate("(window.__sv.state().runs.find((r) => r.format === 'derived')?.signals ?? []).map((s) => ({ id: s.id, op: s.op, params: s.params, sources: s.sources }))")     # noqa: E731
    dlg = pg.locator(".simdlg")
    story.opens("one file, three estimates of one thing", lambda: example("three_objects.csv"))

    @story.check("a group's menu makes a tab: values left, the difference from the truth right, angles wrapped")
    def _():
        pg.locator(".grp-head", has=pg.locator(".nm", has_text="att")).nth(1).click(button="right")      # nav.att
        menu_item(pg, "Compare with similar…")
        dlg.wait_for()
        assert dlg.locator(".sim-leaf").all_inner_texts() == ["*.att.roll", "*.att.pitch", "*.att.yaw"]
        assert dlg.locator(".sim-ref option:checked").inner_text() == "phys"
        assert "truth / navigation / receiver" in dlg.locator(".sim-how").first.inner_text()
        n0 = len(S(pg, "s.ws.tabs"))
        dlg.locator(".sim-make").click()
        dlg.locator(".cmpobj-stats").wait_for()
        tab = S(pg, "s.ws.tabs.find((t) => t.id === s.ws.activeTab)")           # UR10: it may take the empty start tab's place
        n1 = len(S(pg, "s.ws.tabs"))
        assert n1 in (n0, n0 + 1)
        assert tab["cols"] == 2 and [p["title"] for p in tab["plots"]] == ["*.att.roll", "*.att.roll: − phys", "*.att.pitch", "*.att.pitch: − phys", "*.att.yaw", "*.att.yaw: − phys"]
        assert [len(p["signals"]) for p in tab["plots"]] == [2, 1, 2, 1, 2, 1]
        subs = [d for d in derived() if d["op"] == "sub"]
        yaw = [d for d in subs if d["sources"][0].endswith("nav.att.yaw")][0]
        assert yaw["params"].get("wrap") in ("2pi", 360) and all("wrap" in d["params"] for d in subs)
        n = len(derived())                                                       # again: the same signals are used
        dlg.locator(".sim-make").click()
        pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {n1 + 1}")
        assert len(derived()) == n

    story.opens("two lanes of one estimator", lambda: example("ardupilot_lanes.csv"))

    @story.check("a heading that crosses north differs by half a degree, never by 360; Ctrl+K opens the dialog too")
    def _():
        rid = S(pg, "s.runs.find((r) => r.format !== 'derived').id")
        pg.evaluate(f"window.__sv.setState({{ similarDialog: {{ runId: {rid!r}, ids: [{rid + '/XKF1[1].Yaw [deg]'!r}] }} }})")
        dlg.wait_for()
        assert dlg.locator(".sim-leaf").all_inner_texts() == ["XKF1[*].Yaw"] and "instances" in dlg.inner_text()
        dlg.locator(".sim-ref").select_option("XKF1[0]")
        dlg.locator(".cmpobj-show button", has_text="Errors vs the reference").click()
        dlg.locator(".sim-make").click()
        dlg.locator(".cmpobj-stats").wait_for()
        cells = dlg.locator(".cmpobj-stats tbody tr").first.inner_text().split("\t")
        assert abs(float(cells[2]) - 0.5) < 0.01 and float(cells[4]) < 0.51              # RMS 0.5, max |error| 0.5
        sub = [d for d in derived() if d["op"] == "sub"][0]
        assert sub["params"]["wrap"] == 360
        for t in (150.0, 157.0, 157.1, 160.0):                                          # 155 s into the circle it crosses 0 / 360
            v = pg.evaluate("""([sid, t]) => fetch('/api/cursor', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ signals: [sid], t }) }).then(r => r.json()).then(r => r.values[sid])""", [sub["id"], t])
            assert abs(v - 0.5) < 0.01, t
        dlg.locator("button", has_text="Close").click()
        pg.keyboard.press("Control+k"); pg.keyboard.type("similar signals"); pg.keyboard.press("Enter")
        dlg.wait_for()
        assert "XKF1[*].Roll" in pg.locator(".simdlg .sim-list").inner_text()
