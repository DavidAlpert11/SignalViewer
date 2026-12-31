"""*Why are they different?* (2.0, flagship 2): two combinations ticked in Results, one button, the runs that find which input
did it, the answer in both languages - and it is there when the study is opened again."""
import json
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, goto_folder, pg  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _close_studies, _idle, _to_sweeps  # noqa: E402

from svcore import loop  # noqa: E402
from svcore import study as S  # noqa: E402

# the miss of a throw: the launch angle carries it, the mass a little, the drag coefficient nothing
PROGRAM = r'''
import csv, os, sys, time
a = sys.argv[1:]
out, per, p = a[0], a[1], {a[i]: float(a[i + 1]) for i in range(2, len(a), 2)}
time.sleep(float(os.environ.get("SV_WHY_SLEEP", "1")))
miss = 2.5 * abs(p["angle"] - 45) + 2 * (p["mass"] - 2) + 1 + 0 * p["drag"]
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "result_%s.csv" % per), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["angle", "mass", "drag", "miss"]); w.writerow([p["angle"], p["mass"], p["drag"], miss])
'''
INPUTS = ("angle", "mass", "drag")


def _study(folder):
    folder.mkdir()
    (folder / "program.py").write_text(PROGRAM)
    st = {"version": 1, "name": "throw", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss": "output"},
                                                    "constraints": ["miss <= 50"], "objective": {"expr": "miss", "sense": "min"}}],
          "shared": [{"name": n} for n in INPUTS], "search": {"params": {n: {"text": "1:1:90"} for n in INPUTS}},
          "launcher": {"submit": [sys.executable, "program.py", "{{results_dir}}", "{{run_index}}", "{{param_pairs}}"], "submit_mode": "run",
                       "local_workers": 2, "workdir": {"folder": "{{study_dir}}"},
                       "results": {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "pattern": "*.csv", "clean": "ask"}}}
    path = folder / "throw.svstudy.json"
    path.write_text(json.dumps(st))
    loop.run_round(S.load(str(path)), manual={"sets": [{"angle": 45, "mass": 2, "drag": 3}, {"angle": 55, "mass": 3, "drag": 4}, {"angle": 45, "mass": 3, "drag": 3}]})
    return path


def _open(pg, folder):
    _to_sweeps(pg)
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text="throw.svstudy.json").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("(p) => window.__svStudy.state().study && window.__svStudy.state().path.includes(p)", arg=folder.name)
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.wait_for_selector(".rv-body")
    _idle(pg)


def _tick(pg, *places):
    """The combinations at these places of the list (best first: 45/2/3, 45/3/3, 55/3/4), these alone."""
    pg.locator("[data-act=all]").first.click()
    rows = pg.locator(".sw-sets-table tbody tr")
    rows.nth(2).wait_for()
    for i in range(3):
        rows.nth(i).locator("input[type=checkbox]").set_checked(i in places)
    pg.wait_for_selector(".sw-ticked:has-text('2 ticked')")


def test_why_two_runs_differ(pg, tmp_path):
    folder = tmp_path / "throw"
    path = _study(folder)
    _open(pg, folder)
    _tick(pg, 0, 2)
    pg.locator(".sw-why-two").click()
    panel = pg.locator("[data-testid=sw-differ]")
    pg.wait_for_selector("[data-testid=sw-differ][data-state=plan] .wd-find")
    assert panel.locator(".wd-inputs tbody tr").count() == 4                     # three inputs and the output
    assert panel.locator(".wd-find").inner_text() == "Find which one did it - 8 runs"
    assert panel.locator(".wd-more").inner_text() == "and up to about 6 more to check the answer"
    assert pg.locator(".sw-flow .btn.primary:visible").count() == 1              # one black button
    panel.locator(".wd-find").click()
    pg.wait_for_selector("[data-testid=sw-differ][data-state=running] .wd-stop")

    # another pair asked while it runs: it is told whose search is going, and never gets that answer as its own
    panel.locator(".fr-back").click()
    _tick(pg, 1, 2)
    pg.locator(".sw-why-two").click()
    pg.wait_for_selector("[data-testid=sw-differ][data-state=plan] .wd-other")
    assert plain(panel.locator(".wd-other span").inner_text()) == "A search of runs 1 and 2 is going"
    pg.wait_for_selector("[data-testid=sw-differ][data-state=plan] .wd-find", timeout=60000)
    assert not panel.locator("[data-testid=wd-head]").count() and not panel.locator(".wd-other").count()
    panel.locator(".fr-back").click()
    _tick(pg, 0, 2)
    pg.locator(".sw-why-two").click()
    pg.wait_for_selector("[data-testid=sw-differ][data-state=plan] .wd-find")   # (asked anew: the kept one is beside)
    pg.locator("[data-testid=sw-differ] .fr-back").click()
    pg.locator("[data-testid=sw-why-kept] button").first.click()
    pg.wait_for_selector("[data-testid=sw-differ][data-state=done]", timeout=60000)
    head = plain(panel.locator("[data-testid=wd-head]").inner_text())
    assert head == "angle did it: 93% of the difference"
    assert "certain" not in panel.inner_text()
    shares = {r.get_attribute("data-share"): plain(r.locator("td.num").inner_text()) for r in panel.locator(".wd-shares tr").all()}
    assert shares == {"angle": "93%", "mass": "7%", "drag": "0%", "unexplained": "0%"}
    proofs = plain(panel.locator(".wd-proofs").inner_text())
    assert "A with only angle changed" in proofs and "B with angle put back" in proofs
    assert json.loads(path.read_text())["why_different"][0]["answer"]["named"] == ["angle"]

    # opened again: the study keeps it, one press away
    pg.reload()
    pg.wait_for_selector(".app")
    _to_sweeps(pg)
    pg.wait_for_function("window.__svStudy.state().study?.name === 'throw'")
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.locator("[data-testid=sw-why-kept] button").first.click()
    pg.wait_for_selector("[data-testid=sw-differ][data-state=done]")
    assert plain(panel.locator("[data-testid=wd-head]").inner_text()) == "angle did it: 93% of the difference"

    # one input differs: it is the cause, nothing is run
    pg.locator("[data-testid=sw-differ] .fr-back").click()
    _tick(pg, 0, 1)
    pg.locator(".sw-why-two").click()
    pg.wait_for_selector("[data-testid=sw-differ] .wd-record")
    assert plain(panel.locator(".wd-head").inner_text()) in ("Only mass differs: 2 in A, 3 in B", "Only mass differs: 3 in A, 2 in B")     # (A: the first ticked)
    assert "Not checked by running." in panel.inner_text()
    assert panel.locator(".wd-find").inner_text() == "Check it by running: 2 runs"
    assert pg.locator(".sw-flow .btn.primary:visible").count() == 1
    panel.locator(".wd-find").click()
    pg.wait_for_selector("[data-testid=sw-differ][data-state=only]", timeout=60000)
    assert "Checked by running" in panel.inner_text()

    # in Hebrew: the kept answer again
    pg.locator("[data-testid=sw-differ] .fr-back").click()
    pg.locator("[data-testid=sw-why-kept] button", has_text="angle").first.click()
    pg.wait_for_selector("[data-testid=sw-differ][data-state=done]")
    pg.evaluate("() => window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    assert plain(panel.locator("[data-testid=wd-head]").inner_text()) == "angle גרם לזה: 93% מההבדל"
