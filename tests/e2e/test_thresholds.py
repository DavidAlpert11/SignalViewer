"""1.50: the thresholds of the automatic checks are the user's - every one in Settings ▸ Events found by themselves
(negative ones too), and a recording's thresholds file is shown in the Checks panel, kept, taken into Settings and
removed from there; the checks and the report judge by them.

    python -m pytest tests/e2e/test_thresholds.py -q
"""
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from test_features import S, env, open_files, pg  # noqa: E402,F401

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEC = "aside.log-panel .chk-thr"


def _sec(pg, **want):
    cond = " && ".join(f"e.dataset.{k} === '{v}'" for k, v in want.items())
    pg.wait_for_function(f"(() => {{ const e = document.querySelector('{SEC}'); return e && {cond}; }})()", timeout=20000)
    return pg.locator(SEC)


def test_settings_thresholds_and_a_recording_file_from_the_checks_panel(pg):
    rec = os.path.join(pg.env["data"], "mission_run.csv")
    thr = os.path.join(pg.env["data"], "mission_run.thresholds.json")
    shutil.copy(os.path.join(ROOT, "examples", "gnc_end_to_end", "mission_run.csv"), rec)
    if os.path.exists(thr):
        os.remove(thr)
    open_files(pg, "mission_run.csv")
    rid = S(pg, "s.runs.find(r => r.name.includes('mission_run')).id")
    pg.locator(".rail button[aria-label='Checks']").click()
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1']", timeout=30000)
    sec = _sec(pg, thrFile="", thrChanged="0")
    assert "all at their defaults" in sec.inner_text()
    chain = lambda: pg.evaluate(f"fetch('/api/chain', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
                                f"body: JSON.stringify({{runId: '{rid}', lang: 'en'}})}}).then(r => r.json())")
    gps = lambda r: next(e for e in r["stages"]["sensors"]["elements"] if e["element"] == "gps")["status"]
    assert gps(chain()) == "limit"
    # every threshold is in Settings, in its part - a sensor's gap, a negative declination, the model's switch
    sec.locator("[data-testid=thr-settings]").click()
    dlg = pg.locator(".settings-body")
    settings_section(pg, "auto")
    dlg.wait_for()
    for g in ("pairs", "nav", "sixdof", "sensors", "path", "act", "health", "any"):
        assert dlg.locator(f"[data-auto-group={g}]").count() == 1, g
    assert dlg.locator("[class*='set-auto-'] input[type=number]").count() == 68          # GN5: + mixLeak; GN7: + 5; IN6: + the model against reality; GN1: + wpAltErr, orbitErr; GN2: + 7
    dlg.locator(".set-auto-sensorGap input").fill("10")
    dlg.locator(".set-auto-magDecl input").fill("-4.5")
    dlg.locator(".set-auto-modelSigns input").uncheck()
    assert S(pg, "[s.autoEvents.sensorGap, s.autoEvents.magDecl, s.autoEvents.modelSigns]") == [10, -4.5, False]
    assert dlg.locator(".set-auto-note").get_attribute("data-changed") == "3"
    pg.keyboard.press("Escape")
    sec = _sec(pg, thrFile="", thrChanged="3")
    assert "3 changed from the defaults" in sec.inner_text()
    # the saved Settings judge - the server's own check (what a report's [[chain]] runs) with nothing sent by the page
    r = chain()
    assert gps(r) != "limit" and "the app's Settings" in r["thresholdsWords"][0] and "10 s (default 1 s)" in r["thresholdsWords"][0]
    # kept with the recording: the file is written beside it and said in the panel
    sec.locator("[data-testid=thr-keep]").click()
    sec = _sec(pg, thrFile="mission_run.thresholds.json", thrDiff="0")
    assert os.path.isfile(thr) and "The same as your Settings" in sec.inner_text()
    # the Settings back to their defaults: the file still judges this recording, and the panel says where they differ
    settings_section(pg, "auto")
    pg.locator(".set-auto-reset").click()
    pg.keyboard.press("Escape")
    sec = _sec(pg, thrFile="mission_run.thresholds.json", thrDiff="3")
    assert "10 s (Settings: 1 s)" in sec.locator("[data-thr=sensorGap]").inner_text()
    assert "off (Settings: on)" in sec.locator("[data-thr=modelSigns]").inner_text()
    r = chain()
    assert gps(r) != "limit" and "mission_run.thresholds.json" in r["thresholdsWords"][0]
    # the file's thresholds into Settings (to change them there), then the file removed
    sec.locator("[data-testid=thr-take]").click()
    pg.wait_for_function("window.__sv.state().autoEvents.sensorGap === 10 && window.__sv.state().autoEvents.modelSigns === false")
    _sec(pg, thrDiff="0")
    pg.locator(f"{SEC} [data-testid=thr-remove]").click()
    _sec(pg, thrFile="", thrChanged="3")
    assert not os.path.exists(thr)


def test_a_kind_of_vehicle_sets_its_thresholds_and_goes_with_the_recording(pg):
    """REV B3: Settings ▸ Events found by themselves ▸ Kind of vehicle sets the groups at once; kept with the recording,
    the file names the kind and the panel and the server's words say it."""
    import json
    rec = os.path.join(pg.env["data"], "mission_run.csv")
    thr = os.path.join(pg.env["data"], "mission_run.thresholds.json")
    shutil.copy(os.path.join(ROOT, "examples", "gnc_end_to_end", "mission_run.csv"), rec)
    if os.path.exists(thr):
        os.remove(thr)
    open_files(pg, "mission_run.csv")
    rid = S(pg, "s.runs.find(r => r.name.includes('mission_run')).id")
    pg.locator(".rail button[aria-label='Checks']").click()
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1']", timeout=30000)
    sec = _sec(pg, thrFile="")
    sec.locator("[data-testid=thr-settings]").click()
    dlg = pg.locator(".settings-body")
    settings_section(pg, "auto")
    dlg.locator(".set-auto-vehicle select").select_option("multirotor")
    assert S(pg, "[s.autoEvents.vehicle, s.autoEvents.rollMax, s.autoEvents.rateMax, s.autoEvents.modelSigns]") == \
        ["multirotor", 45, 360, False]
    assert dlg.locator(".set-auto-rollMax input").input_value() == "45"
    pg.keyboard.press("Escape")
    sec = _sec(pg, thrFile="")
    sec.locator("[data-testid=thr-keep]").click()
    sec = _sec(pg, thrFile="mission_run.thresholds.json")
    with open(thr, encoding="utf-8") as f:
        assert json.load(f).get("vehicle") == "multirotor"
    pg.wait_for_selector(f"{SEC} .chk-thr-vehicle[data-vehicle=multirotor]")
    r = pg.evaluate(f"fetch('/api/chain', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
                    f"body: JSON.stringify({{runId: '{rid}', lang: 'en'}})}}).then(r => r.json())")
    assert any("Judged as a multirotor" in w for w in r["thresholdsWords"])
    # Settings back to generic, then the file's thresholds taken: the kind comes with them
    settings_section(pg, "auto")
    pg.locator(".set-auto-reset").click()
    pg.keyboard.press("Escape")
    assert S(pg, "s.autoEvents.vehicle") == "generic"
    pg.locator(f"{SEC} [data-testid=thr-take]").click()
    pg.wait_for_function("window.__sv.state().autoEvents.vehicle === 'multirotor'")
    pg.locator(f"{SEC} [data-testid=thr-remove]").click()
    _sec(pg, thrFile="")
