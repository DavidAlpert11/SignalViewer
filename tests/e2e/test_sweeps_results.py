"""Results as the owner concludes (rules T - T3), his seven questions one after another: what did I check; did I find a few good
ones; solid or standing on one value; an assumption that turns out otherwise; a value preferred for other reasons; the
decision with its why; a run with a recording. And every combination is a point of the one picture, a lone one too."""
import json
import os
import subprocess
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from columns_ui import limit, row_of, set_kind  # noqa: E402
from test_features import env, goto_folder, pg  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _checked, _close_studies, _idle, _open_table, _optimize, _panel, _step, _to_sweeps  # noqa: E402

# like the owner's: -per <n> -o <folder>, then names and values; `record 1` makes it write a time history
PROGRAM = '''import csv, os, sys
a = sys.argv[1:]; out, per = a[1], a[3]; p = {a[i].split(":")[-1]: float(a[i + 1]) for i in range(4, len(a), 2)}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model import miss
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, f"result_{per}.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["azimuth", "gain", "payload", "wind", "miss"]); w.writerow([p["azimuth"], p["gain"], p["payload"], p["wind"], miss(**{k: p[k] for k in ("azimuth", "gain", "payload", "wind")})])
if p.get("record"):
    with open(os.path.join(out, f"flight_{per}.csv"), "w") as f:
        f.write("time,miss\\n" + "".join(f"{t / 10},{t % 7}\\n" for t in range(80)))
'''
MODEL = '''def miss(azimuth, gain, payload, wind):
    wide = 8 + .3 * abs(azimuth - 60) + 8 * abs(gain - 2) + (1.2 * (payload - 100) if payload > 100 else 0)
    lone = 10 + 2 * abs(azimuth - 140) + 40 * abs(gain - 3) + .1 * abs(payload - 100)       # good at one place only
    return round(min(wide, lone) + .4 * wind, 3)
'''


def _study(folder):
    ns = {}
    exec(MODEL, ns)
    (folder / "bin").mkdir(parents=True)
    (folder / "bin" / "model.py").write_text(MODEL)
    (folder / "bin" / "program.py").write_text(PROGRAM)
    (folder / "next" / "round_1").mkdir(parents=True)
    runs, rows = [], []
    for az in range(20, 161, 20):
        for gain in (1, 2, 3):
            for payload in (100, 120):
                for wind in (0, 5):
                    n = len(runs) + 1
                    v = {"azimuth": az, "gain": gain, "payload": payload, "wind": wind}
                    runs.append({"run_id": f"r{n}", "run_index": n, "table": "T1", "values": v, "reason": "start", "state": "done"})
                    rows.append(f"{az},{gain},{payload},{wind},{ns['miss'](az, gain, payload, wind)},r{n},1,done\n")
    (folder / "next" / "round_1" / "collected_T1.csv").write_text("azimuth,gain,payload,wind,miss,run_id,round,state\n" + "".join(rows))
    (folder / "next" / "round_1" / "submit.json").write_text(json.dumps({"ended": {"reason": "runs_ended"}}))
    (folder / "wing.svstudy.json").write_text(json.dumps({
        "version": 1, "name": "wing", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "constraints": ["miss <= 25"], "assume": ["payload"],
                                                  "roles": {"miss": "output", "wind": "scenario", "payload": "scenario"}, "objective": {"expr": "miss", "sense": "min"}}],
        "shared": [{"name": "azimuth"}, {"name": "gain"}], "search": {"params": {"azimuth": {"text": "20:20:160"}, "gain": {"text": "1, 2, 3"}}},
        "start": {"scenarios": {"T1": {"wind": [0, 5], "payload": [100, 120]}}}, "assumed": {"payload": 100}, "prefer": {"gain": 1},
        "launcher": {"mode": "run", "submit": [sys.executable, "program.py", "-o", "{{results_dir}}", "-per", "{{run_index}}", "{{param_pairs}}"], "local_workers": 1,
                     "workdir": {"folder": "{{study_dir}}/bin"}, "results": {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "pattern": "result_*.csv"}},
        "history": [{"round": 1, "date": "2026-12-01T10:00:00", "folder": "next/round_1", "proposals": runs}], "next": {"batch": 6}}))


def _settled(pg):
    _idle(pg)
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=wait])", timeout=30000)


def test_his_seven_questions(pg, tmp_path):
    folder = tmp_path / "wing"
    _study(folder)
    _to_sweeps(pg)
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text="wing.svstudy.json").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__svStudy.state().study?.name === 'wing'")
    pg.locator(".sw-step-btn[data-flow=results]").click()
    _settled(pg)
    # 1. what did I check, and look for? one closed line; opened: the values, the assumption, the rounds
    assert "Smallest miss in the worst wind, with payload 100, miss at most 25" in plain(pg.locator(".ck-line").inner_text())
    assert pg.locator(".tp-strip").count() == 0
    _checked(pg)
    text = pg.locator(".ck-values").inner_text()
    assert "azimuth" in text and "payload" in text and "all 48 tried" not in text
    pg.locator(".tp-details-btn").click()
    assert "96 of 96 runs came back" in pg.locator(".tp-sentence").inner_text()
    pg.locator(".tp-details-btn").click()
    pg.locator(".ck-line").click()
    # 2 - 3. a few good ones, solid or on a single value - and what it was judged on
    head = pg.locator("[data-testid=sw-best]").inner_text()
    assert "azimuth 60, gain 2" in head and "miss 10 · " in plain(head)
    places = pg.locator("[data-testid=sw-places]")
    assert places.locator("h2").inner_text() == "1 solid place, 1 on a single value"
    assert "4 neighbours: all meet the limit" in places.inner_text() and "all break the limit" in places.inner_text()
    svg = pg.locator("[data-testid=sw-picture] svg")
    assert svg.get_attribute("data-points") == "24" and svg.locator("[data-line]").count() == 2            # every combination, a line through each good one
    # one black button; the budget (T2.11): 12 controls and one of them black
    assert pg.locator(".fr .btn.primary").count() == 1 and pg.locator(".fr .btn.primary").inner_text().startswith("Next: round 2, ")       # RES-1 A3: the round Run shows
    assert pg.locator(".fr button:visible, .fr select:visible, .fr input:visible").count() <= 13
    # 4. an assumption that turns out otherwise: the line switches the picture, and back
    line = pg.locator(".ask[data-line='assume:payload']")
    assert "If payload is 120, not 100?" in line.inner_text() and "over the limit" in line.inner_text() and "nothing beside it" in line.inner_text()
    line.click()
    pg.wait_for_selector("[data-testid=sw-picture][data-line='assume:payload'] h2:has-text('turns out otherwise')")
    line.click()
    pg.wait_for_selector("[data-testid=sw-picture][data-line='']")
    # 5. a value preferred for other reasons, and what it costs
    assert "Keep gain at 1?" in pg.locator(".ask[data-line='prefer:gain']").inner_text() and "costs 8 more" in pg.locator(".ask[data-line='prefer:gain']").inner_text()
    # ... and any other column, by hand
    pg.locator("[data-act=what-if]").click()
    pg.locator(".ask-form select").first.select_option("azimuth")
    pg.locator(".ask-form select").nth(1).select_option(label="80")
    pg.wait_for_selector(".ask[data-line=asked].on:has-text('Keep azimuth at 80?')")
    pg.locator(".ask-form .iconbtn").click()
    # 6. the decision: the reason is the user's own; kept with the study, one Undo
    pg.locator("[data-act=choose]").click()
    assert pg.locator(".cho-why .input").input_value() == ""
    pg.fill(".cho-why .input", "solid, payload stays at 100")
    pg.locator(".cho-ok").click()
    pg.wait_for_selector("[data-testid=sw-chosen]:has-text('solid, payload stays at 100')")
    assert pg.evaluate("window.__svStudy.state().study.chosen.set") == {"azimuth": 60, "gain": 2}
    pg.locator(".fr-acts [data-act=export]").click()
    pg.locator(".menu.ctx [data-cmd=sw-boss]").click()
    page = pg.frame_locator("iframe.tp-boss-frame")
    page.locator("h1:has-text('azimuth 60, gain 2')").wait_for()
    assert "If payload is 120, ✓ breaks the limit: miss is 34" in plain(page.locator(".warn").inner_text())
    # J16: one maker - the page in the dialog is the file the command line writes
    pg.wait_for_selector(".tp-boss-page[data-busy='0']")
    shown = pg.locator(".tp-boss-frame").get_attribute("srcdoc").split("<script>")[0] + "</body></html>"
    (folder / "as_it_is.svstudy.json").write_text(json.dumps(pg.evaluate("window.__svStudy.state().study")))
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    subprocess.run([sys.executable, "-m", "signalviewer.cli", "study-report", str(folder / "as_it_is.svstudy.json"), "--out", str(tmp_path / "cli.html")], check=True, cwd=os.path.join(root, "backend"))
    assert (tmp_path / "cli.html").read_text(encoding="utf-8") == shown
    assert pg.locator(".tp-boss-frame").bounding_box()["height"] >= pg.frame_locator(".tp-boss-frame").locator("main").bounding_box()["height"] - 1
    # K6: my conclusion is one text of the study: in its file, so in the full report and on the command line's page too
    pg.locator(".tp-boss-mine textarea").fill("Fly it at 60.")
    pg.frame_locator(".tp-boss-frame").locator(".mine:has-text('Fly it at 60.')").wait_for()
    pg.locator(".tp-boss-page button[aria-label=Close]").click()
    assert pg.evaluate("window.__svStudy.state().study.my_conclusion") == "Fly it at 60."
    # 7. show what happens in it: what makes the program record is asked once, then the run is in the list
    assert pg.locator(".fr-acts [data-act=record]").count() == 0 and pg.locator(".fr-acts [data-act=copy-command]").count() == 1      # RES-1 A3: nothing is set up yet
    pg.locator(".fr-acts [data-act=more]").click()
    pg.locator(".menu.ctx button", has_text="Run it again with a recording").click()
    pg.fill(".rd-name", "record maybe")                                          # V3: it fails, and is no recording
    pg.locator(".rd-ok").click()
    pg.wait_for_selector(".rd-list tr[data-state=failed]", timeout=60000)
    assert pg.locator(".rd-list h2").inner_text() == "No recordings yet"
    pg.locator(".rd-how").click()
    pg.fill(".rd-name", "../model/config.xml:record 1")                          # V2: split by itself, as the line has it
    pg.locator(".rd-name").press("Tab")
    pg.wait_for_function("document.querySelector('.rd-in').value === '../model/config.xml'")
    assert (pg.locator(".rd-name").input_value(), pg.locator(".rd-value").input_value()) == ("record", "1")
    pg.locator(".rd-ok").click()
    pg.wait_for_selector(".rd-list")
    pg.locator("[data-act=record]").click()                                      # with the list on screen: it follows
    pg.wait_for_selector(".rd-list tr[data-state=done]", timeout=60000)
    assert pg.locator(".rd-list h2").inner_text() == "1 recording" and pg.locator(".rd-list tbody tr").count() == 1
    row = pg.locator(".rd-list tbody tr").inner_text()
    assert "as before" in row and "flight_2.csv" in row, row
    pg.locator(".rd-open").click()
    pg.wait_for_selector(".rail")
    pg.wait_for_function("document.querySelectorAll('.run-head').length >= 1")
    # T1.5: under the combination's name, and the way back is in sight
    pg.wait_for_selector("[data-testid=from-study]:has-text('azimuth 60, gain 2')")
    head = pg.locator(".run-head").first.inner_text()
    assert "azimuth 60, gain 2" in head and "wind 5" in head, head                # V11: and the scenario it is of
    pg.screenshot(path=os.path.join(os.environ.get("SV_SHOTS", str(tmp_path)), "e3_recordings.png"))
    pg.locator("[data-act=back-to-study]").click()
    pg.wait_for_selector(".sw-flow[data-flow=results]")
    assert pg.locator("[data-testid=from-study]").count() == 0
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".sw-flow[data-flow=results]")


def test_a_lone_one_is_a_point_of_the_picture(pg, tmp_path):
    """T2.9 with 4,900 combinations: density, and the single one far below all of them is drawn as a dot."""
    rows = [f"{a},{b},{50 + (a * 7 + b * 3) % 11 if (a, b) != (31, 44) else 3}\n" for a in range(70) for b in range(70)]
    (tmp_path / "many.csv").write_text("a,b,miss\n" + "".join(rows))
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "many.csv")
    _step(pg, "roles")
    _optimize(pg, "miss", "min")
    pg.locator(".sw-step-btn[data-flow=results]").click()
    _settled(pg)
    svg = pg.locator("[data-testid=sw-picture] svg")
    assert svg.get_attribute("data-dense") == "1" and svg.get_attribute("data-points") == "4900"
    ink = pg.evaluate("""() => { const s = document.querySelector('[data-testid=sw-picture] svg'), h = s.viewBox.baseVal.height;
      return [...s.querySelectorAll('path')].flatMap((p) => [...(p.getAttribute('d') || '').matchAll(/M(-?[\\d.]+) (-?[\\d.]+)a1\\.7/g)]).filter((m) => +m[2] > h * 0.8).length; }""")
    assert ink == 1
    pg.locator(".fr-acts [data-act=more]").click()
    assert pg.locator(".menu.ctx button").count() <= 12
    pg.keyboard.press("Escape")
    assert os.path.exists(tmp_path / "many.csv")


def test_the_chosen_one_is_never_the_star(pg, tmp_path):
    """Rule W, the people test: ★ is always the best and ✓ the chosen one - headline, picture, list, card, Data -, a row that was
    ticked is what *Choose this* takes, and the page for the boss tells the chosen one's own facts, on one page."""
    rows = [f"{a},{g},{w},{p},{10 + abs(a - 60) / 5 + abs(g - 2) * 4 + w / 5 + max(0, p - 100)}\n" for a in (20, 40, 60, 80, 100) for g in (1, 2, 3) for w in (0, 5) for p in (80, 100, 120)]
    (tmp_path / "w.csv").write_text("azimuth,gain,wind,payload,miss\n" + "".join(rows))
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "w.csv")
    _step(pg, "roles")
    for c, r in (("azimuth", "param"), ("gain", "param"), ("wind", "hold"), ("payload", "assume"), ("miss", "output")):
        set_kind(pg, f"{c}", r)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'miss', direction: 'min' }, assumed: { payload: 100 } })")
    limit(pg, "miss", "<=", 25)
    _step(pg, "results")
    pg.wait_for_selector("[data-testid=sw-best]:has-text('azimuth 60, gain 2')")
    pg.locator("[data-act=all]").first.click()
    row = pg.locator(".sw-sets-table tbody tr").nth(1)
    row.locator("input").check()
    pg.locator("[data-act=choose-ticked]").click()
    pg.wait_for_selector(".cho-way:has-text('ticked')")
    first = pg.locator(".cho-way").first
    assert "ticked" in first.inner_text() and first.locator("input").is_checked()
    pg.fill(".cho-why .input", "it is what we have")
    pg.locator(".cho-ok").click()
    pg.wait_for_selector("[data-testid=sw-chosen]:has-text('it is what we have')")
    assert pg.locator(".fr-answer").get_attribute("data-mark") == "check"
    assert "azimuth 60, gain 2" in pg.locator("[data-testid=sw-best-is]").inner_text()
    marks = pg.locator(".sw-sets-table tbody tr[data-chosen], .sw-sets-table tbody tr[data-best]")
    assert marks.count() == 2 and pg.locator(".sw-sets-table tr[data-best][data-chosen]").count() == 0
    pg.locator(".fr-back").first.click()
    pg.wait_for_selector(".rv-body[data-busy='0']")
    for m in ("star", "check"):
        pg.wait_for_selector(f".op [data-mark={m}]", state="attached")            # (drawn once its room is measured)
        assert pg.locator(f".op [data-mark={m}]").count() == 1
    card = pg.locator(".ask[data-line='assume:payload']")
    assert card.inner_text().index("✓") < card.inner_text().index("★")
    card.click()
    pg.wait_for_selector("[data-testid=sw-small] tr[data-who='✓']")
    assert pg.locator("[data-testid=sw-small] tbody tr").count() >= 2 and pg.locator("[data-testid=sw-small] td.bad").count() >= 1
    pg.locator("[data-act=boss]").click()                                       # a ready table: the page is its black button
    pg.wait_for_selector(".tp-boss-page[data-busy='0']")
    html = pg.locator(".tp-boss-frame").get_attribute("srcdoc")
    html = plain(html)
    assert "SHA-" not in html and "How it was done" not in html and "✓ Chosen" in html and "payload is 120" in html
    p2 = pg.context.new_page()
    p2.set_content(html)
    pdf = p2.pdf(prefer_css_page_size=True)
    p2.close()
    import io
    import pypdf
    assert len(pypdf.PdfReader(io.BytesIO(pdf)).pages) == 1
    pg.locator(".tp-boss-how input").check()
    pg.wait_for_function("document.querySelector('.tp-boss-frame')?.srcdoc.includes('How it was done')")
    pg.locator(".tp-boss-how input").uncheck()
    pg.locator(".tp-boss-page button[aria-label=Close]").click()
    _step(pg, "raw")
    pg.wait_for_selector(".pp canvas[data-star='1'][data-chosen='1']")


def test_tables_measured_in_one_scenario_each(pg, tmp_path):
    """W3, the people test (Rina): green and the counts are where it was measured, no ×; each table at each wind in one small table."""
    for n, k in (("A", 30), ("B", 12)):
        (tmp_path / f"design_{n}.csv").write_text("Kp,wind,over,fuel\n" + "".join(f"{1 + i / 10 + ord(n) / 1000:.3f},{i % 2 * 5},{i},{20 - i / 3 + (n == 'B')}\n" for i in range(k)))
    _to_sweeps(pg)
    _close_studies(pg)
    from test_features import goto_folder
    pg.locator(".sw-welcome .sw-open-any").click()
    goto_folder(pg, str(tmp_path))
    for i, n in enumerate("AB"):
        pg.locator(".dialog .fs-row", has_text=f"design_{n}.csv").click(modifiers=["Control"] if i else [])
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".prompt-choice")                                        # several at once: *together* is offered
    pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_selector(".tp-chip >> nth=1")                                    # (the first opens alone, then both together)
    pg.wait_for_function("window.__svSweeps.idle()")
    _step(pg, "roles")
    for c, r in (("Kp", "param"), ("wind", "hold"), ("over", "output"), ("fuel", "output")):
        if row_of(pg, f"{c}").get_attribute("data-role") != r:
            set_kind(pg, f"{c}", r)
        pg.wait_for_function("window.__svSweeps.idle()")
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'fuel', direction: 'min' } })")
    limit(pg, "over", "<=", 9)
    _step(pg, "results")
    pg.locator(".fr-back").first.click()                                        # (the helper opens the list)
    pg.wait_for_selector("[data-testid=sw-small] tbody tr")
    text = pg.locator("[data-testid=sw-small]").inner_text()
    assert "5 of 15 (33 %)" in text and "5 of 6 (83 %)" in text, text
    assert "design_A 30, design_B 12" in pg.locator(".fr-say").inner_text()
    pg.locator("[data-act=all]").first.click()
    cells = pg.locator(".sw-sets-table tbody td.st-2").all_inner_texts()
    assert cells.count("✓") == 20 and "✗" not in cells, cells
    pg.locator(".fr-acts [data-act=more]").click()
    assert pg.locator(".menu.ctx button", has_text="Run").count() == 0               # nothing that runs on a ready table
    pg.keyboard.press("Escape")
    # people test 3 (Rina): the list has the wind and is kept to one; what is offered can be chosen, and so can a row; the file is the screen
    pg.locator(".fr-list [data-act=at]").select_option("5")
    pg.wait_for_function("document.querySelectorAll('.sw-sets-table tbody tr').length === 21")
    pg.locator(".fr-list [data-act=at]").select_option("")
    pg.wait_for_function("document.querySelectorAll('.sw-sets-table tbody tr').length === 42")
    head = [x.strip() for x in pg.locator(".sw-sets-table thead th").all_inner_texts()]
    shown = [[x.strip() for x in r.split("\t")] for r in pg.locator(".sw-sets-table tbody tr").all_inner_texts()[:10]]
    pg.locator("[data-act=choose]").click()
    pg.wait_for_selector(".cho-way")
    assert pg.locator(".cho-way input:checked").count() == 0 and "wind 0" in pg.locator(".cho-way").first.inner_text()      # none is taken for granted
    pg.locator(".cho-way").nth(1).click()
    pg.locator(".cho-ok").click()
    pg.wait_for_selector("[data-testid=sw-chosen]")
    say = plain(pg.locator(".fr-say").inner_text())
    assert "Measured at wind = 5 only" in say, say
    pg.locator("[data-act=export]").click()
    pg.locator(".menu.ctx button", has_text="The best 10").first.hover()
    pg.locator(".menu.ctx button", has_text="CSV").last.click()
    goto_folder(pg, str(tmp_path))
    pg.locator(".dialog-foot input").fill("best10.xlsx")                              # (the ending that was typed decides)
    pg.locator(".dialog-foot .btn.primary").last.click()
    pg.wait_for_selector(".toast:has-text('best10.xlsx')")
    import openpyxl
    book = openpyxl.load_workbook(tmp_path / "best10.xlsx")
    rows = list(book["Best"].values)
    for want, got in zip(shown, rows[1:], strict=True):
        for c in ("wind", "fuel", "over"):
            assert float(want[next(i for i, x in enumerate(head) if x.startswith(c))].split()[0]) == pytest.approx(got[rows[0].index(c)], rel=1e-3), (c, want, got)
    pg.locator("[data-act=export]").click()
    pg.locator(".menu.ctx [data-cmd=sw-boss]").click()
    pg.wait_for_selector(".tp-boss-page[data-busy='0']")
    page = plain(pg.locator(".tp-boss-frame").get_attribute("srcdoc"))
    assert "Measured at wind = 5 only" in page and "at most 9" in page and "5 of 15 (33 %)" in page


def test_the_lowest_is_sensitive_and_another_is_solid(pg, tmp_path):
    """People test 3 (O1, O9, T1): both are in the headline and in *Choose*, none taken for granted; what is said under ★ is its own;
    after choosing, the picture's title, axis and marks are of one input, whichever it is drawn along."""
    rows = []
    for a in range(20, 141, 20):
        for d in range(1000, 2251, 250):
            for g in (1, 1.4, 1.8):
                for load in (80, 100, 120):
                    wide = 8 + abs(a - 65) * .28 + abs(d - 1800) / 70 + 9 * abs(g - 1.4) + (1.15 * (load - 100) if load > 100 else 0)
                    lone = 9 + .6 * abs(a - 120) + abs(d - 1250) / 12 + 45 * abs(g - 1.8) + .1 * abs(load - 100)
                    rows.append(f"{a},{d},{g},{load},{min(wide, lone):.3f}\n")
    (tmp_path / "two.csv").write_text("azimuth,distance,gain,payload,miss\n" + "".join(rows))
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "two.csv")
    _step(pg, "roles")
    for c, r in (("azimuth", "param"), ("distance", "param"), ("gain", "param"), ("payload", "assume"), ("miss", "output")):
        set_kind(pg, f"{c}", r)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'miss', direction: 'min' }, assumed: { payload: 100 } })")
    limit(pg, "miss", "<=", 26)
    _step(pg, "results")
    pg.locator(".fr-back").first.click()
    pg.wait_for_selector(".rv-body[data-busy='0']")
    text = lambda sel: plain(pg.locator(sel).first.inner_text())
    assert "sensitive. Solid" in text(".fr-answer"), text(".fr-say")
    assert pg.locator(".rv-both").count() == 2 and "if payload is 120" in text(".fr-say") and "5 neighbours" in text(".fr-say")
    pg.locator("[data-act=choose]").click()
    pg.wait_for_selector(".cho-way")
    assert pg.locator(".cho-way input:checked").count() == 0 and pg.locator(".cho-ok").is_disabled()
    ways = pg.locator(".cho-way").all_inner_texts()
    assert all("miss " in w for w in ways) and all("payload" in w and "neighbour" in w for w in ways), ways      # V1: what the assumption does to each
    pg.locator(".cho-way").nth(1).click()
    pg.locator(".cho-ok").click()
    pg.wait_for_selector("[data-testid=sw-chosen]")
    for a in ("azimuth", "gain"):
        pg.wait_for_selector(".rv-body[data-busy='0']")
        pg.locator("[data-act=along]").select_option(a)
        pg.wait_for_function("(a) => document.querySelector('.fr-figbar h2').innerText.includes(a)", arg=a)
        assert pg.locator(".op [data-mark=star]").count() == 1 and pg.locator(".op [data-mark=check]").count() == 1
        assert a in pg.locator(".op-draw svg").text_content()


def test_the_closest_the_repeats_and_the_one_that_fails_beside_it_are_said_as_they_are(pg, tmp_path):
    """Three a checker found: "The closest 5" began with the cheapest and left out the one the headline calls the closest; "the worst of its 3 runs" of a best that
    was run once; "not known if solid" with a neighbour that breaks the limit."""
    from test_sweeps_flow import _idle, _to_sweeps
    from test_sweeps_ready_tables import _close_studies, _open_table, _step

    def seen(sel):
        return plain(pg.locator(sel).first.inner_text())

    def ask(limit, goal, way):
        pg.evaluate("""([c, op, v, goal, way]) => window.__svSweeps.state().updateGoal({ conditions: [{ column: c, op, value: v, mode: 'all' }], optimize: [{ column: goal, direction: way, weight: 1 }] })""", [*limit, goal, way])
        _idle(pg)
        _step(pg, "results")
    rows = [(1, .5, 9, 2.5), (1, 1, 7, 2.7), (2, .5, 18, .9), (2, 1, 17, 1.1), (3, .5, 28, .5), (3, 1, 27, .7)]
    (tmp_path / "far.csv").write_text("Kp,Ki,over,cost\n" + "".join(",".join(map(str, r)) + "\n" for r in rows))
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "far.csv")
    ask(("over", "<=", 5), "cost", "min")
    pg.wait_for_selector("[data-testid=sw-places] tbody[data-place='1']")
    assert "Kp = 1, Ki = 1: it breaks over <= 5 (7)" in seen(".sw-flow[data-flow=results]")
    order = pg.evaluate("[...document.querySelectorAll('[data-testid=sw-places] tbody[data-place]')].map((x) => x.innerText.trim().split(/\\s+/).slice(1, 3).join(' '))")
    assert order == ["1 1", "1 0.5", "2 1", "2 0.5", "3 1"], order
    assert "over" in seen("[data-testid=sw-places] thead")                    # (what the list is ordered by)
    life = [(1, 3.1, 40.5), (2, 6.2, 80.5), (2, 7.2, 82.5), (2, 8.1, 79.5), (3, 2.2, 60.5), (4, "FAIL", 70.5)]
    (tmp_path / "life.csv").write_text("run,gain,pressure,life\n" + "".join(f"{i}," + ",".join(map(str, r)) + "\n" for i, r in enumerate(life, 1)))
    _open_table(pg, tmp_path, "life.csv")
    pg.wait_for_function("() => { const s = window.__svSweeps.state(); return s.studies[s.active].name === 'life.csv'; }")
    _idle(pg)
    ask(("pressure", "<=", 5), "life", "max")
    pg.wait_for_function("() => document.querySelector('.sw-flow[data-flow=results]').innerText.includes('up to 3')")
    said = seen(".sw-flow[data-flow=results]")
    assert "the worst of its runs there (up to 3)" in said and "2 neighbours: 1 breaks the limit, 1 without a result" in said and "not known" not in said.lower(), said[:900]
    _close_studies(pg)


def test_a_person_may_choose_one_that_fails_and_it_is_never_called_good(pg, tmp_path):
    """Nothing meets the limit: a row ticked, *Choose this* - it did nothing. And what is said of a choice that breaks the limit is not that it "is good only at"."""
    from test_sweeps_flow import _idle, _to_sweeps
    from test_sweeps_ready_tables import _close_studies, _open_table, _step
    (tmp_path / "hard.csv").write_text("x,y,cost\n" + "".join(f"{x},{y},{6 + abs(x - 2) + abs(y - 20) / 10 + x / 7:.3f}\n" for x in (1, 2, 3) for y in (10, 20, 30)))
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "hard.csv")
    pg.evaluate("window.__svSweeps.state().updateGoal({ conditions: [{ column: 'cost', op: '<=', value: 5.5, mode: 'all' }], optimize: [{ column: 'cost', direction: 'min', weight: 1 }] })")
    _idle(pg)
    _step(pg, "results")
    pg.locator("[data-testid=sw-places] [data-act=all]").click()
    pg.locator(".rv-whole input[type=checkbox], .fr-list tbody input[type=checkbox]").nth(4).check()
    pg.locator("[data-act=choose-ticked]").click()
    box = pg.locator(".cho-box")
    box.locator("textarea").fill("the only one in stock")
    box.locator(".cho-ok").click()
    pg.wait_for_function("() => document.querySelector('[data-testid=sw-chosen]')?.innerText.includes('the only one in stock')")
    _idle(pg)
    said = plain(pg.locator(".sw-flow[data-flow=results]").inner_text())
    assert "does not meet the limit" in said and "is good" not in said and "stays good" not in said and "Solid" not in said, said[:900]
    _close_studies(pg)


def test_the_pictures_tick_is_on_the_one_that_was_chosen(pg, tmp_path):
    """"We choose flow 10: 1135" and "✓ 1058" in the picture, on the closest at 12.5. Tables, limits and choices at random: the mark stands over the chosen one's own
    value of the input, and says its number - and a cell "<1" beside the star is one that was run, and is better."""
    import random

    from test_sweeps_flow import _idle, _to_sweeps
    from test_sweeps_ready_tables import _close_studies, _open_table
    _to_sweeps(pg)
    _close_studies(pg)
    for seed in range(6):
        g = random.Random(seed)
        rows = [(x, round(g.uniform(2, 9), 2)) for x in (10, 20, 30, 40)]
        pick, limit = g.choice(rows), g.choice([1, 1, 5])
        (tmp_path / f"m{seed}.csv").write_text("flow,cost\n" + "".join(f"{x},{y}\n" for x, y in rows))
        _open_table(pg, tmp_path, f"m{seed}.csv")
        pg.wait_for_function("(n) => { const s = window.__svSweeps.state(); return s.studies[s.active].name.startsWith(n); }", arg=f"m{seed}")
        pg.evaluate("""([limit, flow]) => { window.__svSweeps.state().updateGoal({ conditions: [{ column: 'cost', op: '<=', value: limit, mode: 'all' }], optimize: [{ column: 'cost', direction: 'min', weight: 1 }] });
            window.__svSweeps.ask({ chosen: { set: { flow }, why: 'w' } }); }""", [limit, pick[0]])
        _idle(pg)
        pg.locator(".sw-step-btn[data-step='results']").click()
        said_ = f"{pick[1]:g}"
        pg.wait_for_selector("[data-testid=sw-picture] svg", state="attached")
        pg.wait_for_function("(v) => [...document.querySelectorAll('[data-testid=sw-picture] svg text')].some((x) => x.textContent.replace('✓ ', '') === v)", arg=said_)
        seen = pg.evaluate("""() => { const t = [...document.querySelectorAll('[data-testid=sw-picture] svg text')], m = [...document.querySelectorAll('[data-testid=sw-picture] [data-mark=check]')];
            return { ticks: t.map((x) => [x.textContent, +x.getAttribute('x')]), marks: m.map((x) => +x.getAttribute('cx')) }; }""")
        of = [(s.replace("✓ ", ""), x) for s, x in seen["ticks"] if s.startswith("✓ ")] or [(said_, x) for x in seen["marks"]]
        at = [x for s, x in seen["ticks"] if s == str(pick[0])][-1]          # (the last: a number of the axis beside it may be the same)
        assert len(of) == 1 and of[0][0] == said_ and abs(of[0][1] - at) < 1.5, (seed, pick, rows, limit, seen)
    (tmp_path / "bound.csv").write_text("a,b,noise\n1,1,5.1\n1,2,2.0\n1,3,<1\n2,1,4.8\n2,2,4.2\n2,3,3.3\n")
    _open_table(pg, tmp_path, "bound.csv")
    pg.wait_for_function("() => { const s = window.__svSweeps.state(); return s.studies[s.active].name === 'bound.csv'; }")
    pg.evaluate("window.__svSweeps.state().updateGoal({ optimize: [{ column: 'noise', direction: 'min', weight: 1 }] })")
    _idle(pg)
    pg.locator(".sw-step-btn[data-step='results']").click()
    pg.wait_for_selector("[data-testid=sw-picture] svg", state="attached")
    pg.wait_for_function("() => document.querySelector('.sw-flow[data-flow=results]').innerText.includes('better than')")
    text = plain(pg.locator(".sw-flow[data-flow=results]").inner_text())
    assert "a combination known only as <1 is better than ★" in text and "None of the" not in text, text[:700]
    _close_studies(pg)


def test_two_files_picked_when_one_is_open_already(pg, tmp_path):
    """The other one was dropped without a word."""
    from test_sweeps_flow import _to_sweeps
    from test_sweeps_ready_tables import _close_studies, _open_table
    for n in ("one", "two"):
        (tmp_path / f"{n}.csv").write_text("a,y\n1,2\n2,3\n3,1\n")
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "one.csv")
    pg.evaluate("window.__svSweeps.ask({ chosen: { set: { a: 2 }, why: 'mine' } })")
    _bar_menu(pg, "Open", "Open a table")
    goto_folder(pg, str(tmp_path))
    pg.locator(".dialog .fs-row", has_text="one.csv").click()
    pg.locator(".dialog .fs-row", has_text="two.csv").click(modifiers=["Control"])
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("() => window.__svSweeps.state().studies.length === 2")
    got = pg.evaluate("window.__svSweeps.state().studies.map((s) => [s.name, s.tables.length, s.question.chosen?.why ?? ''])")
    assert sorted(got) == [["one.csv", 1, "mine"], ["two.csv", 1, ""]]
    pg.wait_for_function("() => window.__sv.state().toasts.some((x) => x.text.includes('tab of its own'))")
    _close_studies(pg)
