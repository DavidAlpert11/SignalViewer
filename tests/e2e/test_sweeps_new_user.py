"""A new user (2026-12-29), a simulation engineer with a program that always writes `results.csv`: his line pasted with a word in it, one run tried, its
outputs' *better* chosen, and a round whose runs all wrote the same file - said, with one press that mends it."""
import json
import os
import shutil
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, pg, save_as, set_language  # noqa: E402,F401
from test_sweeps_workspace import _flow, _to_sweeps  # noqa: E402

STUDY = "window.__svStudy.state()"
PROG = '''import os, sys
a = sys.argv; out = a[a.index("-o") + 1]; k = int(a[a.index("-perdata") + 1])
kv = a[a.index("-perdata") + 2:]; v = dict(zip(kv[::2], kv[1::2])); assert len(kv) == 2 * k
os.makedirs(out, exist_ok=True)
price = {"steel": 10, "copper": 40, "aluminium": 22}[v["material"]]
open(os.path.join(out, "results.csv"), "w").write("temp,cost\\n%g,%g\\n" % (100 - 5 * float(v["flow"]), price + 3 * float(v["flow"])))
'''


def test_words_one_file_name_and_the_press_that_mends_it(pg):
    folder = os.path.join(pg.env["out"], "cool")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    with open(os.path.join(folder, "cool.py"), "w") as f:
        f.write(PROG)
    _to_sweeps(pg)
    pg.locator(".ss-line").fill(f"{sys.executable} {folder}/cool.py -o results -per 1 -perdata 2 flow 5 material steel")
    row = pg.locator(".ss-input[data-input=material]")
    row.locator(".ss-values").fill("steel, copper, aluminium")
    row.locator("[data-kind=param]").click()
    pg.wait_for_selector(".ss-input[data-input=material] .rl[data-count='3']")
    assert row.locator(".rl.error").count() == 0
    # ... or it stays as it was written: a value that runs, and no step is missing
    row.locator("[data-kind=stays]").click()
    flow = pg.locator(".ss-input[data-input=flow]")
    flow.locator(".ss-values").fill("2, 4, 6")
    flow.locator("[data-kind=param]").click()
    pg.wait_for_selector(".ss-go:enabled")
    pg.locator(".ss-go").click()
    pg.wait_for_selector(".pl-cols tr[data-col=material]")
    pg.wait_for_function("document.querySelector('.pl-in-envelope')?.textContent === '3'")
    assert pg.locator("[data-part=setup]").get_attribute("data-missing") == ""
    path = os.path.join(pg.env["out"], "cool.svstudy.json")
    if os.path.exists(path):
        os.remove(path)
    pg.locator(".sw-save").click()
    save_as(pg, "cool.svstudy.json", pg.env["out"])
    pg.wait_for_function(f"({STUDY}.path || '').endsWith('cool.svstudy.json')")
    _flow(pg, "next")
    pg.locator(".su-try").click()
    pg.wait_for_selector(".su-tried[data-exit='0'][data-rows='1']", timeout=60000)
    # told before a round is lost: the file's name is the same in every run
    assert "results.csv" in plain(pg.locator(".su-one-name").inner_text()) and pg.locator(".su-one-name .rx-own-folder").is_visible()
    # *better* stays as it was chosen, and a second one is beside it
    pg.locator(".su-tried-add").click()
    better = lambda name: pg.locator(f".su-added-good[data-added={name}] select")                    # noqa: E731
    better("cost").select_option("min")
    pg.wait_for_function(f"{STUDY}.study.tables[0].objective?.expr === 'cost'")
    assert better("cost").input_value() == "min"
    better("temp").select_option("min")
    pg.wait_for_function(f"{STUDY}.study.tables[0].objective?.terms?.length === 2")
    assert better("cost").input_value() == "min" and better("temp").input_value() == "min"
    # he runs it all the same
    pg.locator(".rc-run").click()
    pg.wait_for_selector(".rx-failed .rx-one-file", timeout=60000)
    said = plain(pg.locator(".rx-failed").inner_text())
    assert "Every run writes its result to one file name, results.csv" in said, said
    assert pg.locator(".rn-reach").count() == 0                                # nothing came back: not "no combination meets the limits"
    set_language(pg, "he")
    assert "דורסת את קודמתה" in pg.locator(".rx-failed").inner_text()
    pg.screenshot(path=os.path.join(os.environ.get("SV_PICS", "/tmp"), "one_file_he.png"))
    set_language(pg, "en")
    pg.locator(".rx-failed .rx-own-folder").click()
    pg.wait_for_function(f"{STUDY}.study.launcher.submit.includes('{{{{results_dir}}}}/run_{{{{run_index}}}}')")
    pg.wait_for_function("document.querySelector('.rx-one-file')?.textContent.includes('folder of its own')")
    pg.locator(".rc-run").click()
    pg.locator(".dialog .btn.primary", has_text="OK").click()                  # (the one file is there from before: kept)
    pg.wait_for_function(f"{STUDY}.loopProgress?.runs.done === 3 && !{STUDY}.loopProgress.running", timeout=60000)
    assert pg.locator(".rx-failed").count() == 0
    with open(path, encoding="utf-8") as f:
        assert {p["state"] for p in json.load(f)["history"][0]["proposals"]} == {"done"}
