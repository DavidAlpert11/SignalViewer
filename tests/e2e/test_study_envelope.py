"""EV8: the whole flow of a study run from the app, as the owner described it (2026-12-12) - from nothing to three
rounds and back: the columns pasted from the program's header line, the envelope typed MATLAB-style with Kp / Ki
linked, the goal, round 1 (the first 20 sets, 3 in parallel, the results folder emptied when asked), the program's
statistics files merged and the round checked, round 2 genetic, a stop after 3 rounds; then the study opened again
(one table with a round column, the Rounds list, the runs coloured by round) and its table opened alone. A needle:
one run's extreme output is drawn in the parallel plot (CLAUDE.md: no point is ever left out of a picture)."""
import json
import os
import shutil
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import limit, optimize, part  # noqa: E402
from test_features import env, goto_folder, pg, save_as  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _checked, _tools  # noqa: E402
from test_sweeps_workspace import _each_run, _command, _next_round, _field, _flow, _folds, _idle, _run_tab, _to_sweeps  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HEADER = "Kp,Ki,Kd,wind,overshoot,settling_time,motor_sat,energy,phase_margin,run_id"
ENVELOPE = {"Kp": "1:0.01:5", "Ki": "1:0.01:5", "Kd": "1:1:11, 18", "wind": "0, 5, 10"}
NEEDLE = 5000.0                  # one run's phase margin; every other is below 100
# the program: the example's PID run, with one set (round 1's) giving an extreme output - the needle
PROGRAM = r'''
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pid_run
p = json.load(open(sys.argv[1], encoding="utf-8"))
kp, ki, kd, wind = (float(p[k]) for k in ("Kp", "Ki", "Kd", "wind"))
row = {"Kp": kp, "Ki": ki, "Kd": kd, "wind": wind, **pid_run.simulate(kp, ki, kd, wind), "run_id": p["run_id"]}
if kp == 1 and kd == 18 and wind == 10:
    row["phase_margin"] = NEEDLE
print(pid_run.write_row(p["out_dir"], row))
'''.replace("NEEDLE", repr(NEEDLE))


# the ink beside the top of an axis: the line that reaches it there (the axis is the last one - the columns are in the user's
# order - so its lines come from the left; below the top's tick label, and every other run's phase margin is at the bottom
# of the axis the needle stretches)
INK_LEFT = """(name) => {
  const cv = document.querySelector('.pp canvas'), ax = [...document.querySelectorAll('.pp-axis-name')].find((b) => b.textContent.trim() === name);
  const r = cv.getBoundingClientRect(), a = ax.getBoundingClientRect(), dpr = cv.width / r.width;
  const xa = a.left + a.width / 2 - r.left, ya = a.bottom - r.top;
  // (the last stretch of the line under the axis' own top number: it is dashed, so a longer one than a dash and a gap)
  const x0 = Math.round((xa - 40) * dpr), x1 = Math.round((xa - 3) * dpr), y0 = Math.round((ya + 26) * dpr), y1 = Math.round((ya + 90) * dpr);
  const d = cv.getContext('2d').getImageData(x0, y0, x1 - x0, y1 - y0).data;
  let ink = 0;
  for (let i = 3; i < d.length; i += 4) if (d[i] > 40) ink++;
  return ink;
}"""


def _wait_round(pg, n):
    pg.wait_for_function(f"document.querySelector('.lp')?.dataset.points === '{n}' && document.querySelector('.lp').dataset.state !== 'running'",
                         timeout=240000)


def test_the_whole_flow_from_nothing_to_three_rounds(pg):
    folder = os.path.join(pg.env["out"], "envelope_flow")
    os.makedirs(folder, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "examples", "run_envelope", "pid_run.py"), folder)
    with open(os.path.join(folder, "my_program.py"), "w") as f:
        f.write(PROGRAM)

    # welcome ▸ Start from nothing ▸ Columns: the program's header line pasted, each column's role guessed
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector("[data-part=setup]")
    pg.locator(".ec-more").click(); pg.locator(".menu.ctx [data-cmd=sw-all-tools]").click(); pg.locator(".menu.ctx button", has_text="Paste a header line").click()
    dlg = pg.locator(".dialog.small", has_text="header line")
    dlg.locator("input").fill(HEADER)
    dlg.locator(".btn.primary").click()
    pg.wait_for_selector(".pl-cols tr[data-col='phase_margin'][data-role=output]")
    for name, role in (("Kp", "param"), ("Kd", "param"), ("wind", "hold"), ("energy", "output")):
        assert pg.locator(f".pl-cols tr[data-col='{name}']").get_attribute("data-role") == role, name
    # the envelope as text, Kp and Ki linked (value k of each): 401 x 12 sets x 3 winds
    for name, text in ENVELOPE.items():
        _field(pg, f".pl-cols tr[data-col='{name}'] .pl-text", text)
        pg.wait_for_function(f"document.querySelector(\".pl-cols tr[data-col='{name}'] .pl-text\").value === {json.dumps(text)}")
    for name in ENVELOPE:                                                      # D5: a guessed kind is asked about, and no round goes before
        kind = "hold" if name == "wind" else "param"
        pg.locator(f".pl-cols tr[data-col='{name}'] [data-kind={kind}]").click()
        pg.wait_for_selector(f".pl-cols tr[data-col='{name}'] [data-ask=kind]", state="detached")
    part(pg, "links")
    pg.locator(".pl-link-add").click()
    dlg = pg.locator(".dialog.small", has_text="move together")
    for n in ("Kp", "Ki"):
        dlg.locator("label.acheck", has_text=n).first.locator("input").check()
    dlg.locator(".btn.primary").click()
    pg.wait_for_selector(".pl-links .pl-link")
    pg.wait_for_function("document.querySelector('.pl-in-envelope')?.innerText === '14,436'", timeout=30000)

    # Goal: the two limits and the least energy
    _flow(pg, "columns")
    limit(pg, "overshoot", "<=", 5)
    limit(pg, "phase_margin", ">=", 45)
    optimize(pg, "energy", "min")
    pg.wait_for_function("window.__svStudy.state().study.tables[0].objective.expr === 'energy' && "
                         "window.__svStudy.state().study.tables[0].constraints.length === 2")

    # Next runs: the program, 3 in parallel, the first 20 sets; saved beside the program
    _flow(pg, "next")
    _folds(pg)
    pg.locator(".sw-run .su-where [data-where='pc']").click()
    _folds(pg)
    pg.locator(".su-parallel [data-par=many]").click()
    _field(pg, ".su-workers", "3")
    _command(pg, f"{sys.executable} {{{{study_dir}}}}/my_program.py {{{{params_file}}}}")
    L = "window.__svStudy.state().study.launcher"
    pg.wait_for_function(f"{L}.local_workers === 3 && {L}.submit.length === 3")
    tk = pg.locator(".sw-run .tk")
    tk.locator(".tk-how").select_option("first")
    pg.wait_for_selector(".rc-math[data-runs='60']")
    pg.wait_for_function("document.querySelector('.rc-space-runs')?.innerText.includes('14,436')")
    pg.wait_for_selector(".rc-run[data-runs='60']")                                # RN-2: the table holds the 60 runs, in pages
    assert pg.locator(".rt-table tbody tr").count() == 20                          # a row per set, its winds together
    _each_run(pg)
    assert pg.locator(".rt-table tbody tr").count() == 60
    # E1: files nobody marked are where the results would go (stat/pid) - they are left, the next free name is taken, and it is said
    stale = os.path.join(folder, "stat", "pid", "round_1")
    os.makedirs(stale, exist_ok=True)
    with open(os.path.join(stale, "statistics_99.csv"), "w") as f:
        f.write(HEADER + "\n9,9,9,0,0,0,0,0,0,old\n")
    _bar_menu(pg, "Study", "Save the study")
    save_as(pg, "pid.svstudy.json", folder)
    pg.wait_for_function("(window.__svStudy.state().path || '').endsWith('pid.svstudy.json')")
    path = pg.evaluate("window.__svStudy.state().path")
    assert pg.evaluate(f"{L}.results.clean") == "ask"                              # a new study asks before emptying
    said = pg.locator(".fo-moved").first
    said.wait_for()
    assert "already holds files this study did not write" in said.inner_text() and os.path.join("stat", "pid-2") in said.inner_text()
    pg.locator(".su-send-btn").click()
    _wait_round(pg, 1)
    assert pg.locator(".dialog.small").count() == 0                                # nothing to empty: no question

    # the program's statistics files merged into the round's table; the round's check and its runs, live
    files = os.listdir(os.path.join(folder, "stat", "pid-2", "round_1"))
    assert os.listdir(stale) == ["statistics_99.csv"] and len([f for f in files if f.startswith("statistics_")]) == 60
    rep = json.load(open(os.path.join(folder, "next", "round_1", "round_report.json")))
    assert rep["sent"] == rep["back"] == 60 and rep["failed"] == [] and rep["unmatched"] == 0
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)   # the first results shown at once, in Results (SR11: a goal)
    _flow(pg, "next")
    _next_round(pg, "sent")
    pg.wait_for_function("document.querySelectorAll('.nr-runs tr[data-live=done]').length === 60")
    assert "sent 60 · back 60" in pg.locator(".nr-runs .nr-report").inner_text()

    # round 2 by the genetic algorithm, and a stop after 3 rounds in all
    _next_round(pg, "next")
    pg.locator(".lp-genetic-on").check()                                       # genetic is Advanced's
    pg.wait_for_function("window.__svStudy.state().study.next.strategy === 'genetic'")
    pg.locator(".lp-run-mode").select_option("converge")
    pg.locator(".lp-stop-when").evaluate("d => { d.open = true }")
    _field(pg, ".lp-stop-rounds", "2")
    pg.wait_for_function("window.__svStudy.state().study.next.stop?.max_rounds === 2")
    pg.locator(".lp-run").click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.state === 'max_rounds'", timeout=300000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)            # every round ends in Results
    _flow(pg, "next")
    pg.wait_for_selector(".lp[data-state=max_rounds]")
    assert pg.locator(".lp").get_attribute("data-points") == "3"
    with open(path, encoding="utf-8") as f:
        hist = json.load(f)["history"]
    assert [h.get("strategy") for h in hist] == ["pool", "genetic", "genetic"]
    for h in hist[1:]:                                                            # every child a value of the envelope,
        for p in h["proposals"]:                                                  # Kp and Ki still together
            assert p["values"]["Kp"] == p["values"]["Ki"] and p["values"]["Kd"] in [*range(1, 12), 18]

    # the study opened again: one table with a round column, the Rounds list, the runs coloured by round
    _bar_menu(pg, "Clear", "Close the study")
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function(f"window.__svStudy.state().path === {json.dumps(path)}")
    pg.wait_for_selector(".sw-pills .sw-tbl-pill", timeout=60000)                # it opens with its table: then to Run
    _idle(pg)
    _flow(pg, "next")
    _run_tab(pg, "rounds")
    pg.wait_for_function("document.querySelectorAll('.nr-tabs .lp-rounds tr[data-round]').length === 3")
    _flow(pg, "data")
    pg.wait_for_selector(".ck-line", timeout=60000)
    _checked(pg)                                                                 # the rounds: in the *Looked for* line, opened
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length === 3", timeout=60000)
    _tools(pg)                                                                   # the plot's tools: More
    _idle(pg)
    doc = pg.evaluate("window.__svSweeps.doc()")
    assert doc["path"].replace("\\", "/").endswith("next/collected_T1.csv")
    assert "round" in [c["name"] for c in doc["columns"]]
    # the needle: the one run with a phase margin of 5000 is drawn at the top of its axis (every run drawn)
    pg.locator(".sw-show select").select_option("all")
    pg.locator(".sw-line-per [data-tab=runs]").click()
    _idle(pg)
    pg.locator(".sw-plotbar .sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop .linklike", has_text="All columns").click()
    pg.keyboard.press("Escape")
    pg.locator(".sw-plotbar .btn", has_text="Fit to width").click()
    pg.wait_for_selector(".pp canvas", timeout=60000)
    pg.wait_for_function("document.querySelector('.pp canvas').dataset.drawing === '0'", timeout=60000)
    assert pg.locator(".sw-plotbar .sw-count").inner_text().startswith("180 of 180")    # every run of the 3 rounds
    assert pg.evaluate(INK_LEFT, "phase_margin") > 10, "the needle is not drawn"
    pg.locator(".sw-colour-key").click()
    pg.locator(".menu.ctx button", has_text="The round").click()
    pg.wait_for_selector(".sw-colour-key:has-text('round')")                          # the round came with the runs

    # its table opened alone, as any table of results
    _bar_menu(pg, "Open", "Open a table")
    goto_folder(pg, os.path.join(folder, "next"))
    pg.locator(".dialog .fs-row", has_text="collected_T1.csv").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("(window.__svSweeps.doc()?.path || '').replace(/\\\\/g, '/').endsWith('next/collected_T1.csv')")
    _idle(pg)
    rows = pg.evaluate("window.__svSweeps.doc().rows ?? null")
    assert rows is None or rows >= 180
