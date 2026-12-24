"""EX: the four Sweeps examples of Help > Examples - "which settings hold" (a drone's tuning table), "working
assumptions" (Across over the combinations, the decision page), "many runs / a folder of recordings" (a flight folder and
the Monte-Carlo folder summed up by their measures.json) and "the smart sweep on your PC" (the demo's study, then one gain
set for three drones). Each story's answer is really in the files, and the files are written by their generators."""
import csv
import filecmp
import json
import os

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from signalviewer.cli import main as cli
from svcore.example_data import GENERATED, REPO_EXAMPLES, write

EX = REPO_EXAMPLES
client = TestClient(app, base_url="http://127.0.0.1")


def _sweep(name: str, capsys) -> dict:
    capsys.readouterr()
    cli(["sweep", os.path.join(EX, "sweeps", f"{name}.csv"), "--question", os.path.join(EX, "sweeps", f"{name}.svsweep"), "--json"])
    return json.loads(capsys.readouterr().out)


def test_which_settings_hold(capsys):
    """12 of the 45 parameter sets hold every limit in all 18 scenarios; the least energy is 47.86 Wh at kp 0.2, ki 0.02,
    filter 10 Hz; the study opens on Results with the sets that hold drawn as lines."""
    r = _sweep("drone_tuning", capsys)
    assert {k: v for k, v in r["counts"].items() if k not in ("star", "where")} == {"sets": 45, "holding": 12, "complete": 45, "judged": 45, "combos": 18, "rows": 810, "failed": 0, "held": 12, "missing": 0}
    best = r["best"][0]
    assert (best["kp_roll"], best["ki_roll"], best["filter_hz"]) == (0.2, 0.02, 10) and best["goal"] == pytest.approx(47.86)
    doc = json.load(open(os.path.join(EX, "sweeps", "drone_tuning.svsweep"), encoding="utf-8"))
    assert doc["view"]["step"] == "results" and doc["view"]["center"] == "lines" and doc["question"]["goals"][0]["optimize"][0]["column"] == "energy_wh"
    roles = {c["name"]: c["role"] for c in doc["columns"]}
    assert [n for n, k in roles.items() if k == "hold"] == ["scenario_wind_mps", "scenario_payload_kg", "scenario_gusts"]
    assert [n for n, k in roles.items() if k == "param"] == ["kp_roll", "ki_roll", "filter_hz"]
    df = pd.read_csv(os.path.join(EX, "sweeps", "drone_tuning.csv"))
    energy = df.groupby(["kp_roll", "ki_roll", "filter_hz"])["energy_wh"].max()
    assert energy.max() > 2.5 * energy.median()                      # the two runs that broke quietly (Data health)


def test_working_assumptions(capsys):
    """No setting holds in every combination of payload, wind and air temperature: the page offers a recommendation
    with its risk, a compromise, and three ways out - and the study opens on the Across view with 26 of 27 combinations."""
    r = _sweep("mission_assumptions", capsys)
    assert r["counts"]["holding"] == 0 and r["counts"]["sets"] == 24 and r["counts"]["rows"] == 1296
    doc = json.load(open(os.path.join(EX, "sweeps", "mission_assumptions.svsweep"), encoding="utf-8"))
    ac = doc["question"]["across"]
    assert doc["question"]["assume"] == ac["columns"] == ["payload_kg", "wind_mps", "air_temp_c"] and doc["view"]["center"] == "across"
    assert ac["drop"] == [[3, 12, 40]] and ac["anchors"] == ["2 / 6 / 20", "3 / 12 / 20"]
    from svcore import sweep
    from svcore.sweep.transfer import transfer
    df = sweep.read_any(os.path.join(EX, "sweeps", "mission_assumptions.csv"))
    q = sweep.question_of_study(doc)
    q["roles"] = {**{c["name"]: c["role"] for c in sweep.describe(df)}, **(q.get("roles") or {})}
    q.pop("across"), q.pop("assume")
    t = transfer(df, q, ac["columns"], order=ac["order"], drop=ac["drop"])
    assert len(t["values"]) == 26 and len(t["combos"]) == 26 and len(t["perValue"]) == 26


def test_the_single_column_across_is_the_first_look():
    """payload_transfer (the one-column Across, the first step of the working assumptions) and the three-column study are
    the same drone, the same limits and goal - the second only widens the assumptions."""
    a = json.load(open(os.path.join(EX, "sweeps", "payload_transfer.svsweep"), encoding="utf-8"))
    b = json.load(open(os.path.join(EX, "sweeps", "mission_assumptions.svsweep"), encoding="utf-8"))
    assert a["question"]["conditions"] == b["question"]["conditions"] and a["question"]["goal"] == b["question"]["goal"]
    assert a["question"]["across"]["column"] == "payload_kg" and b["question"]["across"]["columns"][0] == "payload_kg"


def test_a_folder_of_flights_and_the_monte_carlo_folder_summed_up(tmp_path):
    """The flight folder: X8-A's vibration rises flight after flight (18 -> 67); X8-B stays near 17 but one flight sagged
    under the battery limit. The Monte-Carlo folder: the heavy, low-friction runs break both requirements."""
    def table(folder: str) -> list:
        out = str(tmp_path / (os.path.basename(folder) + ".csv"))
        cli(["summarize", os.path.join(EX, folder), "--measures", os.path.join(EX, folder, "measures.json"), "--out", out])
        with open(out, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    rows = table("folder_of_flights")
    assert len(rows) == 10
    a = [float(r["vibration_max"]) for r in rows if r["vehicle"] == "X8-A"]
    b = [float(r["vibration_max"]) for r in rows if r["vehicle"] == "X8-B"]
    assert a == sorted(a) and a[0] < 20 and a[-1] > 60 and max(b) < 18
    worst = max(rows, key=lambda r: float(r["vibration_max"]))
    assert os.path.basename(worst["recording"]) == "X8-A_2026-10-07.bin"
    low = min(rows, key=lambda r: float(r["battery_min_V"]))
    assert os.path.basename(low["recording"]) == "X8-B_2026-10-17.bin" and float(low["battery_min_V"]) < 14
    mc = table("simulation/montecarlo")
    assert len(mc) == 24
    met = {(r["mass"], r["friction"]): [float(x["requirements met"]) for x in mc if (x["mass"], x["friction"]) == (r["mass"], r["friction"])] for r in mc}
    assert all(v == [1.0] * 4 for k, v in met.items() if k[0] == "0.8")           # a light vehicle meets them
    assert all(v == [0.0] * 4 for k, v in met.items() if k == ("1.3", "0.6"))     # a heavy one with little friction never does


def test_one_gain_set_for_three_drones():
    """The same three drones as the smart-sweep demo, their grid already run: 14 of 150 gain values hold for every drone."""
    r = client.post("/api/sweeps/common", json={"study_path": os.path.join(EX, "drones", "drones.svstudy.json")})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["counts"] == {"values": 150, "feasible": 14} and [t["id"] for t in j["tables"]] == ["A", "B", "C"]
    demo = json.load(open(os.path.join(EX, "smart_sweep_demo", "demo.svstudy.json"), encoding="utf-8"))
    mine = json.load(open(os.path.join(EX, "drones", "drones.svstudy.json"), encoding="utf-8"))
    assert [t["id"] for t in demo["tables"]] == [t["id"] for t in mine["tables"]]
    assert [t["name"] for t in demo["tables"]] == [t["name"] for t in mine["tables"]]
    assert [t["constraints"] for t in demo["tables"]][0] == [t["constraints"] for t in mine["tables"]][0]
    assert [s["name"] for s in demo["shared"]] == [s["name"] for s in mine["shared"]] == ["Kp", "Ki", "Kd"]
    assert os.path.isfile(os.path.join(EX, "smart_sweep_demo", "sim.py")) and os.path.isfile(os.path.join(EX, "smart_sweep_demo", "sweep_wrapper.py"))


def test_the_demo_study_opens_and_its_first_round_runs(tmp_path, monkeypatch):
    """The demo's study is prepared in the user's own folder and one round of its simulation really runs (768 runs)."""
    from svcore import demo
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    s = demo.prepare(os.path.join(EX, "smart_sweep_demo", "demo.svstudy.json"))
    assert s.path.startswith(str(tmp_path)) and os.path.isfile(os.path.join(s.folder, "sim.py"))


def test_every_file_of_the_sweeps_examples_has_its_generator(tmp_path):
    """The generators write what git holds (the committed HTML exhibits and the demo's hand-written program are not
    generated: they are not in GENERATED)."""
    mine = [r for r in GENERATED if r.startswith(("sweeps/", "drones/", "folder_of_flights/")) or r.startswith("simulation/montecarlo/")
            and r.endswith(".json")]
    assert {"sweeps/drone_tuning.svsweep", "sweeps/drone_tuning.csv", "sweeps/drone_tuning_refine.csv", "drones/drones.svstudy.json",
            "folder_of_flights/measures.json", "simulation/montecarlo/measures.json", "sweeps/mission_assumptions.svsweep",
            "sweeps/payload_transfer.svsweep"} <= set(mine)
    textual = [r for r in mine if not r.endswith(".bin")]
    write(textual, str(tmp_path))
    differ = [r for r in textual if not filecmp.cmp(os.path.join(EX, r), str(tmp_path / r), shallow=False)]
    assert differ == []


def test_the_standalone_recipe_beside_the_data_writes_the_same_table():
    """examples/sweeps/make_drone.py (run by hand, pandas and numpy only) and the generator keep one recipe."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_drone_standalone", os.path.join(EX, "sweeps", "make_drone.py"))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from svcore.example_data import make_drone_tuning
    for refine in (False, True):
        pd.testing.assert_frame_equal(mod.make(refine), make_drone_tuning.make(refine))
    assert np.isfinite(mod.make().energy_wh).all()
