"""SWP-2: before the best is chosen - *Is it steady?* and *Check elsewhere* on the Run screen, each a round of its own, their answers
in words (English and Hebrew)."""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_workspace import _flow  # noqa: E402

PROG = """import json, sys
p = json.load(open(sys.argv[1]))
a, b = float(p["a"]), float(p["b"])
open(p["out"], "w").write("a,b,load,cost,run_id\\n%s,%s,%s,%s,%s\\n" % (a, b, a / 10 + 4 * abs(b - 1), 100 - a, p["run_id"]))
"""
CAME = "k => { const p = window.__svStudy.state().loopProgress; return p && !p.running && p.points.length === k }"


@pytest.mark.parametrize("lang", ["en", "he"])
def test_is_it_steady_and_check_elsewhere(pg, lang):
    folder = os.path.join(pg.env["out"], f"best_checks_{lang}")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "prog.py"), "w") as f:
        f.write(PROG)
    study = {"version": 1, "name": "checks", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"load": "output", "cost": "output"},
                                                         "constraints": ["load < 10"], "objective": {"expr": "cost", "sense": "min"}}],
             "shared": [{"name": "a"}, {"name": "b"}], "search": {"params": {"a": {"text": "0:4:120"}, "b": {"text": "0:0.5:2"}}},
             "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "spread", "n": 40}}, "next": {"batch": 6},
             "launcher": {"submit": [sys.executable, "{{study_dir}}/prog.py", "{{params_file}}"], "submit_mode": "run", "local_workers": 3,
                          "params_name": "{{table}}/{{run_id}}.json", "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "b": {{b}}, "out": "{{results_file}}"}',
                          "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "never"}}}
    path = os.path.join(folder, "checks.svstudy.json")
    with open(path, "w") as f:
        json.dump(study, f)
    if lang == "he":
        set_language(pg, "he")
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    _flow(pg, "next")
    assert pg.locator(".rn-offer").count() == 0                              # nothing ran: there is no best to check
    pg.locator(".su-send-btn").click()
    pg.wait_for_function(CAME, arg=1, timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
    _flow(pg, "next")
    pg.locator(".rn-check-steady").click()
    pg.wait_for_function(CAME, arg=2, timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
    _flow(pg, "next")
    pg.wait_for_selector(".rn-checks[data-steady='0'], .rn-checks[data-steady='1']", timeout=30000)
    with open(path, encoding="utf-8") as f:
        rnd = json.load(f)["history"][1]
    assert rnd["strategy"] == "steady" and rnd["steady"]["values"]["a"] >= 88
    if pg.locator(".rn-checks").get_attribute("data-steady") == "0":          # the best lies at load < 10: a little more of a leaves it
        said = pg.locator(".rn-steady").inner_text()
        assert "load < 10" in said.replace("\u2066", "").replace("\u2069", "") and pg.locator(".rn-steady li[data-col=a]").count() >= 1, said
        assert ("Not steady" if lang == "en" else "לא יציב") in said
    pg.locator(".rn-check-elsewhere").click()
    pg.wait_for_function(CAME, arg=3, timeout=120000)
    with open(path, encoding="utf-8") as f:
        rnd = json.load(f)["history"][2]
    assert rnd["check"] is True and len(rnd["proposals"]) == 6
