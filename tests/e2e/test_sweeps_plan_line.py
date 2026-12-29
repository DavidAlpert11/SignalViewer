"""SWP-1 (owner, 2026-12-28: "8192, then 2048, then suddenly 20, with no way back"; *until converged* behind a menu; not clear
how a round moves towards the best): the plan line says what each round takes, how it is chosen and whether one round or
all of them run; under the title what was reached of the limits; beside each run why it was chosen. In English and Hebrew."""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_workspace import _field, _flow, _more  # noqa: E402

STUDY = "window.__svStudy.state()"
CAME = "k => { const p = window.__svStudy.state().loopProgress; return p && !p.running && p.points.length === k }"
PROG = r'''
import json, os, sys
p = json.load(open(sys.argv[1]))
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
a, b = p["a"], p["b"]
open(p["out"], "w").write("a,b,miss,load,run_id\n%s,%s,%s,%s,%s\n" % (a, b, 40 - a + abs(b - 3), a + b, p["run_id"]))
'''


def _study(folder, limit):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "prog.py"), "w") as f:
        f.write(PROG)
    values = {"a": list(range(1, 31)), "b": list(range(1, 11))}
    study = {"version": 1, "name": "plan", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss": "output", "load": "output"},
                                                      "constraints": limit, "objective": {"expr": "miss", "sense": "min"}}],
             "shared": [{"name": "a"}, {"name": "b"}],
             "search": {"params": {k: {"text": ", ".join(map(str, v)), "values": v} for k, v in values.items()}},
             "start": {"grid": 3, "scenarios": {"T1": {}}, "pick": {"how": "first", "n": 4}}, "next": {"batch": 5},
             "launcher": {"submit": [sys.executable, "{{study_dir}}/prog.py", "{{params_file}}"], "submit_mode": "run", "local_workers": 4,
                          "params_name": "{{table}}/{{run_id}}.json",
                          "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "b": {{b}}, "out": "{{results_file}}"}',
                          "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "never"}}}
    path = os.path.join(folder, "plan.svstudy.json")
    with open(path, "w") as f:
        json.dump(study, f)
    return path


def _shot(pg, name):
    if os.environ.get("SV_SHOTS"):                               # the Run screen from its top, Advanced shut
        if pg.locator(".rn-adv .rm-close").count():
            pg.locator(".rn-adv .rm-close").click()
        pg.evaluate("document.querySelectorAll('*').forEach((e) => { if (e.scrollTop) e.scrollTop = 0; })")
        pg.wait_for_timeout(700)
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], name + ".png"))


def _press(pg, sel):
    pg.locator(sel).click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()


def _back(pg, k):
    """The round came back (it is shown in Results), and Run again."""
    pg.wait_for_function(CAME, arg=k, timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
    _flow(pg, "next")
    pg.wait_for_selector(".rn-plan")


def test_the_number_stays_and_until_it_converges_runs_to_its_end(pg):
    folder = os.path.join(pg.env["out"], "plan_line")
    path = _study(folder, ["miss < 5", "load < 22"])
    pg.set_viewport_size({"width": 1280, "height": 800})
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    _flow(pg, "next")
    # before round 1: the line says what it takes and that it runs this round
    plan = pg.locator(".rn-plan")
    assert plan.locator(".tk-how").input_value() == "first" and plan.locator(".tk-n").input_value() == "4"
    assert pg.locator(".lp-run-mode input:checked").get_attribute("value") == "round" and pg.locator(".lp-stop-when").count() == 0
    assert pg.locator(".rn-reach").count() == 0
    _shot(pg, "before-en")
    _press(pg, ".su-send-btn")
    _back(pg, 1)
    # nothing meets the limits: the nearest, how far from each, which keeps it out
    reach = pg.locator(".rn-reach.none")
    reach.wait_for()
    assert "None of 4 combinations meets every limit yet" in reach.inner_text() and reach.locator(".rn-reach-limits li").count() == 2
    assert "over" in reach.locator("li.blocks").inner_text() and "keeps it out most" in reach.locator("li.blocks").inner_text()
    assert "met" in reach.locator(".rn-reach-limits li:not(.blocks)").inner_text()
    pg.wait_for_selector(".rc-math:has-text('towards the limits')")
    # 7 typed is 7 in the next round, whatever the way
    _field(pg, ".rn-plan .lp-size", "7")
    pg.wait_for_selector(".rc-run[data-runs='7']")
    pg.locator(".lp-strategy").select_option("pool")
    pg.wait_for_function(f"{STUDY}.study.next.pick?.n === 7")
    assert pg.locator(".rn-plan .lp-size").input_value() == "7"
    pg.locator(".lp-strategy").select_option("left")
    pg.wait_for_function(f"{STUDY}.study.next.strategy === 'left'")
    assert pg.locator(".rn-plan .lp-size").count() == 0                             # all that are left: no size
    pg.locator(".lp-strategy").select_option("near")
    pg.wait_for_selector(".rc-run[data-runs='7']")
    assert pg.locator(".rn-plan .lp-size").input_value() == "7"
    # genetic is not in the line's list: Advanced turns it on, and the line then shows it
    ways = "[...document.querySelector('.rn-plan .lp-strategy').options].map((o) => o.value)"
    assert pg.evaluate(ways)[0] == "near" and "genetic" not in pg.evaluate(ways)
    if not pg.locator(".lp-genetic-on").count():
        _more(pg, "Advanced:")
    pg.locator(".lp-genetic-on").check()
    pg.wait_for_selector(".rn-adv .lp-gen-seed")
    assert pg.locator(".rn-plan .lp-strategy").input_value() == "genetic" and pg.locator(".rn-plan .lp-size").input_value() == "7"
    assert pg.locator(".rt-head .lp-genetic").count() == 0
    pg.locator(".lp-genetic-on").uncheck()
    pg.wait_for_function(f"!{STUDY}.study.next.strategy")
    # why each run
    pg.wait_for_selector(".rt-table td.rt-why span[data-kind]")
    assert "towards miss < 5" in pg.locator(".rt-table td.rt-why").first.inner_text() or pg.locator(".rt-table td.rt-why span").count() > 1
    _shot(pg, "after-en")
    _press(pg, ".lp-next")
    _back(pg, 2)
    assert len(json.load(open(path, encoding="utf-8"))["history"][1]["proposals"]) == 7
    pg.locator(".rn-reach-rounds summary").click()
    assert pg.locator(".rn-reach-rounds li").count() == 2
    assert "than after round 1" in pg.locator(".rn-reach-trend").inner_text()
    pg.wait_for_selector(".rc-run")
    # until it converges, from the line: the button says it, the stop is said in words and opened from there
    pg.locator(".lp-run-mode [value=converge]").check()
    pg.wait_for_function(f"{STUDY}.study.next.run === 'converge'")
    assert pg.locator(".lp-run").get_attribute("aria-label").startswith("Run until it converges") and pg.locator(".lp-next").count() == 0
    assert "when the best no longer improves" in pg.locator(".lp-stop-said").inner_text()
    pg.locator(".lp-stop-when summary").click()
    _field(pg, ".lp-stop-rounds", "2")
    pg.wait_for_function(f"{STUDY}.study.next.stop?.max_rounds === 2")
    assert pg.locator(".lp-stop-said").inner_text() == "after 2 rounds"
    pg.locator(".lp-stop-when summary").click()                                   # shut again: one line with what is before it
    _shot(pg, "converge-en")
    _press(pg, ".lp-run")
    pg.wait_for_function("window.__svStudy.state().loopProgress?.state === 'max_rounds'", timeout=180000)
    _back(pg, 4)
    saved = json.load(open(path, encoding="utf-8"))
    assert saved["next"]["run"] == "converge" and [len(r["proposals"]) for r in saved["history"]][2:] == [7, 7]
    # the last round sent says why, too
    tab = pg.locator(".nr-tabbar [data-tab=sent]")
    assert tab.inner_text() == "The runs of round 4"
    tab.click()
    pg.wait_for_selector(".nr-runs td.rt-why span[data-kind]")
    _shot(pg, "sent-en")
    # (limits in a Hebrew sentence keep their own direction)
    set_language(pg, "he")
    pg.wait_for_function("[...document.querySelectorAll('.nr-runs td.rt-why')].some((e) => e.textContent.includes('\\u2066load < 22\\u2069') || e.textContent.includes('\\u2066miss < 5\\u2069'))")
    # Hebrew, right to left: the line and what was reached; nothing wider than the screen
    set_language(pg, "he")
    pg.wait_for_selector(".rn-reach-head:has-text('אף אחד')")
    assert pg.locator(".lp-run").get_attribute("aria-label").startswith("להריץ עד התכנסות") and "לעצור" in pg.locator(".rb-ends").inner_text()
    for width in (1280, 1920):
        pg.set_viewport_size({"width": width, "height": 800 if width == 1280 else 1080})
        assert pg.evaluate("[...document.querySelectorAll('.rn-plan, .rn-reach')].every((e) => e.scrollWidth <= e.clientWidth + 1)")
        _shot(pg, f"he-{width}")
    set_language(pg, "en")
