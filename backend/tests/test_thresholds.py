"""1.50: the thresholds of the automatic checks in one place (svcore/thresholds.py) - the defaults, the user's
Settings over them, a recording's thresholds file over both; the chain, the health check and the report read them."""
import json
import os
import re
import shutil

import numpy as np
import pytest

from app import prefs, thresholds
from app.reportparts import expand_all
from app.reportparts_chain import run_chain
from app.reportparts_health import findings
from app.store import Store
from svcore import chain as ch
from svcore import thresholds as lm
from svcore.health import DEFAULTS as HEALTH, _Ctx, check_vcc

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MISSION = os.path.join(ROOT, "examples", "gnc_end_to_end", "mission_run.csv")


@pytest.fixture()
def mission(tmp_path):
    """the end-to-end example in a folder of its own (a thresholds file can be put beside it)"""
    path = str(tmp_path / "mission_run.csv")
    shutil.copy(MISSION, path)
    s = Store()
    s.open_file(path)
    yield s, next(iter(s.runs)), path
    prefs.update_ui_settings({"autoEvents": None})


def _status(r, stage, element):
    return next(e for e in r["stages"][stage]["elements"] if e["element"] == element)


def test_every_threshold_has_a_default_a_unit_and_a_row_in_settings():
    assert set(lm.UNITS) == set(lm.DEFAULTS)
    with open(os.path.join(ROOT, "frontend", "src", "autoSettings.ts"), encoding="utf-8") as f:
        ts = f.read()
    rows = dict(re.findall(r'\{ k: "(\w+)", unit: "([^"]*)"', ts))
    defaults = {k: v for k, v in re.findall(r"\b(\w+): (-?[\d.]+|true|false)[,\s}]", ts[ts.index("AUTO_DEFAULTS"):ts.index("const FIRST")])}
    for k, d in lm.DEFAULTS.items():
        if k in lm.SWITCHES:
            assert defaults[k] == ("true" if d else "false"), k
            continue
        assert rows.get(k) == lm.UNITS[k], k                 # a row in Settings, the same unit
        assert float(defaults[k]) == pytest.approx(d), k     # the page's default is the server's
    from app.report_words import WORDS
    for k in lm.DEFAULTS:                                    # a name in both languages (the report says it)
        assert WORDS["en"].get("setAuto_" + k) and WORDS["he"].get("setAuto_" + k), k


def test_a_file_comes_over_the_settings_and_says_what_changed(tmp_path):
    rec = str(tmp_path / "run.csv")
    open(rec, "w").close()
    assert lm.file_for(rec) is None
    res = lm.resolve(rec, {"rollMax": 80, "notOne": 3, "vibWarn": "x"})
    assert res["values"]["rollMax"] == 80 and res["file"] is None
    assert res["changed"] == {"rollMax": {"value": 80.0, "default": 75.0, "from": "settings"}}
    with open(str(tmp_path / "thresholds.json"), "w") as f:
        json.dump({"thresholds": {"rollMax": 85, "magDecl": 4.5, "modelSigns": False, "future": 1}, "note": "the UAV"}, f)
    res = lm.resolve(rec, {"rollMax": 80, "nzMax": 7})
    assert res["file"].endswith("thresholds.json") and res["note"] == "the UAV" and res["unknown"] == ["future"]
    assert (res["values"]["rollMax"], res["values"]["nzMax"], res["values"]["magDecl"], res["values"]["modelSigns"]) == (85, 7, 4.5, 0)
    assert res["changed"]["rollMax"]["from"] == "file" and res["changed"]["nzMax"]["from"] == "settings"
    lm.save(lm.own_file(rec), {"rollMax": 60})               # its own file comes before the folder's
    res = lm.resolve(rec, {"rollMax": 80})
    assert res["file"].endswith("run.thresholds.json") and res["values"]["rollMax"] == 60
    with open(res["file"]) as f:
        saved = json.load(f)["thresholds"]
    assert set(saved) == set(lm.DEFAULTS) and saved["modelSigns"] is True     # every threshold written
    with open(lm.own_file(rec), "w") as f:
        f.write("{")
    res = lm.resolve(rec, {"rollMax": 80})
    assert "not valid JSON" in res["error"] and res["values"]["rollMax"] == 80  # a broken file: said, the Settings judge


def test_the_chain_and_its_report_judge_by_the_settings_and_the_file(mission):
    s, rid, path = mission
    base = run_chain(s, rid, None, "en")
    assert [w for w in base["thresholdsWords"] if "suggest" not in w] == [] and base["thresholds"]["changed"] == {}
    gps = _status(base, "sensors", "gps")
    assert gps["status"] == "limit"                          # a 4.1 s gap (more than 1 s)
    # the user's Settings (as the app saves them) reach the report's part - no option sent by the page
    prefs.update_ui_settings({"autoEvents": {"sensorGap": 10, "trkFrac": 10, "inactive": True}})
    assert thresholds.user() == {"sensorGap": 10.0, "trkFrac": 10.0}
    mine = run_chain(s, rid, None, "en")
    assert _status(mine, "sensors", "gps")["status"] != "limit"
    assert "Settings" in mine["thresholdsWords"][0] and "10 s (default 1 s)" in mine["thresholdsWords"][0]
    items = [{"kind": "part", "part": "chain", "arg": "sensors", "opts": [], "runs": [rid]}]
    out, _ = expand_all(s, "⟦0⟧", items, "he")
    assert "ספי הבדיקות: ההגדרות של האפליקציה" in out and "פער בדגימות של חיישן ארוך מ" in out
    # the recording's own file comes over them, and the report names it
    lm.save(lm.own_file(path), {"sensorGap": 0.5})
    theirs = run_chain(s, rid, None, "en")
    assert _status(theirs, "sensors", "gps")["status"] == "limit"
    assert "mission_run.thresholds.json" in theirs["thresholdsWords"][0] and theirs["thresholds"]["file"]


def test_a_sensor_bias_bound_and_the_magnetic_declination():
    t = np.arange(0, 60, 0.02)
    yaw = 90 + 20 * np.sin(0.3 * t)
    p = {"truth": {"picks": {"yaw": {"id": "r/truth.yaw"}}}, "receivers": [],
         "sensors": [{"id": "r/mag.heading", "name": "mag.heading", "sensor": "mag", "quantity": "heading"}]}
    data = {"r/truth.yaw": (t, yaw), "r/mag.heading": (t, yaw - 6.0)}    # magnetic north is 6° east of true north

    def read(i):
        return data[i]
    el = ch.check_sensors(p, read)[0]
    assert el["status"] == "error" and el["numbers"]["bias"] == pytest.approx(-6.0, abs=0.05)
    el = ch.check_sensors(p, read, ch.options({"magDecl": 6.0}))[0]
    assert el["status"] == "ok" and abs(el["numbers"]["bias"]) < 0.05 and el["numbers"]["decl"] == 6.0
    assert ch.check_sensors(p, read, ch.options({"biasHeading": 8.0}))[0]["status"] == "ok"


def test_the_model_signs_can_be_left_out():
    flat = {"mass": 12.0, "aero.Cnb": -0.05}
    assert [r["status"] for r in ch.model_check(flat)] == ["ok", "error"]
    assert [r["element"] for r in ch.model_check(flat, signs=False)] == ["mass"]


def test_a_health_threshold_and_its_sentence():
    class Run:
        signals = {"POWR.Vcc": None}

        def get_signal_data(self, n):
            return np.arange(50.0), np.full(50, 4.7)
    r = check_vcc(_Ctx(Run(), {}))
    assert r["level"] == "warning" and (r["vals"]["lo"], r["vals"]["hi"]) == (HEALTH["vccLo"], HEALTH["vccHi"])
    assert check_vcc(_Ctx(Run(), {}, {"vccLo": 4.6}))["level"] == "ok"
    from app.reportparts_health import sentence
    assert sentence(r, "en") == "Board power outside 4.75–5.4 V (4.7–4.7 V)"


def test_the_health_answer_says_its_thresholds(mission):
    s, rid, path = mission
    got = findings(s, rid)
    assert got["thresholds"]["file"] is None and got["thresholdsWords"]["en"] == []
    lm.save(lm.own_file(path), {"anyOsc": 99})
    got = findings(s, rid)
    assert got["thresholds"]["changed"]["anyOsc"]["from"] == "file" and "mission_run.thresholds.json" in got["thresholdsWords"]["he"][0]


def test_the_app_keeps_and_removes_a_recording_thresholds_file(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    path = str(tmp_path / "mission_run.csv")
    shutil.copy(MISSION, path)
    rid = c.post("/api/files/open", json={"paths": [path]}).json()["opened"][0]["id"]
    try:
        got = c.get(f"/api/runs/{rid}/thresholds").json()
        assert got["file"] is None and got["canKeep"] and got["wouldWrite"].endswith("mission_run.thresholds.json")
        assert got["thresholds"]["rollMax"] == 75 and got["defaults"]["rollMax"] == 75
        got = c.put(f"/api/runs/{rid}/thresholds", json={"thresholds": {"rollMax": 85, "modelSigns": 0}}).json()
        assert got["own"] and got["fileThresholds"]["rollMax"] == 85 and got["changed"]["modelSigns"]["from"] == "file"
        assert os.path.isfile(got["file"])
        assert c.get(f"/api/runs/{rid}/health").json()["thresholds"]["file"] == got["file"]
        ch_ = c.post("/api/chain", json={"runId": rid, "lang": "en", "opts": {"rollMax": 10}}).json()
        assert ch_["thresholds"]["changed"]["rollMax"]["value"] == 85          # the file, over what the page sends
        got = c.delete(f"/api/runs/{rid}/thresholds").json()
        assert got["file"] is None and not os.path.exists(str(tmp_path / "mission_run.thresholds.json"))
        assert c.get("/api/runs/nope/thresholds").status_code == 404
    finally:
        c.delete(f"/api/runs/{rid}")


def test_the_command_line_reads_the_thresholds(tmp_path, capsys):
    from signalviewer import cli
    path = str(tmp_path / "mission_run.csv")
    shutil.copy(MISSION, path)
    thr = str(tmp_path / "uav.json")
    with open(thr, "w") as f:
        json.dump({"thresholds": {"sensorGap": 10}}, f)
    out = str(tmp_path / "r.html")
    try:
        assert cli.main(["report", "--auto", path, "--out", out, "--thresholds", thr]) == 0
        with open(out, encoding="utf-8") as f:
            html = f.read()
        assert "uav.json" in html and "10 s (default 1 s)" in html
        with open(thr, "w") as f:
            f.write("[]")
        assert cli.main(["report", "--auto", path, "--out", out, "--thresholds", thr]) == 1
        assert 'has no "thresholds"' in capsys.readouterr().err
    finally:
        thresholds.EXPLICIT = None


def test_a_vehicle_kind_sets_its_groups_of_thresholds(tmp_path, mission):
    """REV B3: generic is the defaults (an old file and old Settings judge as before); a thresholds file that names its
    vehicle fills what it does not give from that kind; Settings' kind is said in the report; the page mirrors them."""
    assert lm.VEHICLES["generic"] == {} and set(lm.preset("generic").values()) <= set(lm.DEFAULTS.values())
    assert lm.preset("generic") == {k: lm.DEFAULTS[k] for k in lm.PRESET_KEYS}
    assert all(set(v) <= set(lm.DEFAULTS) for v in lm.VEHICLES.values())
    rec = str(tmp_path / "run.csv")
    open(rec, "w").close()
    assert lm.resolve(rec)["vehicle"] == "generic" and lm.resolve(rec)["values"] == lm.DEFAULTS
    with open(lm.own_file(rec), "w") as f:
        json.dump({"vehicle": "missile", "thresholds": {"nzMax": 40}}, f)
    res = lm.resolve(rec, {"rollMax": 60, "vibWarn": 20})
    assert res["vehicle"] == "missile" and res["values"]["nzMax"] == 40                  # its own number first
    assert res["values"]["rollMax"] == 180 and res["values"]["modelSigns"] == 0          # then its kind's
    assert res["values"]["vibWarn"] == 20 and res["changed"]["rollMax"]["from"] == "file"  # a key no kind sets: Settings'
    lm.save(lm.own_file(rec), res["values"], vehicle="ground")
    with open(lm.own_file(rec)) as f:
        assert json.load(f)["vehicle"] == "ground"
    lm.save(lm.own_file(rec), res["values"])
    with open(lm.own_file(rec)) as f:
        assert "vehicle" not in json.load(f)                                             # generic: as every file before
    with open(lm.own_file(rec), "w") as f:
        json.dump({"vehicle": "boat", "thresholds": {}}, f)
    assert "one of generic, aeroplane" in lm.resolve(rec)["error"]
    # Settings' kind, said in the report's words
    s, rid, path = mission
    prefs.update_ui_settings({"autoEvents": {**lm.preset("multirotor"), "vehicle": "multirotor"}})
    assert thresholds.user_vehicle() == "multirotor"
    w = thresholds.words(thresholds.for_run(s, rid), "he")
    assert w[0] == "נשפט כרב־רוטור." and thresholds.words(thresholds.for_run(s, rid), "en")[0] == "Judged as a multirotor."
    # the page's presets are the server's
    with open(os.path.join(ROOT, "frontend", "src", "autoSettings.ts"), encoding="utf-8") as f:
        ts = f.read()
    body = ts[ts.index("export const VEHICLES"):ts.index("};", ts.index("export const VEHICLES"))]
    for kind, vals in lm.VEHICLES.items():
        m = re.search(kind + r": \{([^}]*)\}", body)
        assert m, kind
        got = {k: (1.0 if v == "true" else 0.0 if v == "false" else float(v)) for k, v in re.findall(r"(\w+): (-?[\d.]+|true|false)", m.group(1))}
        assert got == vals, kind
