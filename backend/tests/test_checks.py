"""T57: pass / fail from the command line - checks file, template limits, JUnit XML, exit codes:
    python -m pytest backend/tests/test_checks.py"""
import json
import os
import xml.etree.ElementTree as ET

import pandas as pd
import pytest

import app.prefs as prefs
from signalviewer.cli import main

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
RUNS = [os.path.join(EX, f"run_01{k}.csv") for k in (2, 3, 4)]


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path))
    monkeypatch.setattr(prefs, "TEMPLATE_DIR", str(tmp_path / "templates"))
    os.makedirs(tmp_path / "templates")
    return tmp_path


def run(capsys, *args):
    rc = main(list(args))
    out = capsys.readouterr()
    return rc, out.out, out.err


def by_name(d):
    return {(os.path.basename(f["file"]), r["name"]): r for f in d["files"] for r in f["results"]}


def test_example_checks_pass_and_fail_with_junit(tmp_path, capsys):
    junit = tmp_path / "results.xml"
    rc, so, _ = run(capsys, "check", *RUNS, "--checks", os.path.join(EX, "checks.json"), "--junit", str(junit), "--json")
    assert rc == 1                                                    # one check failed
    d = json.loads(so)
    assert d["count"] == {"pass": 8, "fail": 1, "error": 0, "skipped": 0, "info": 0, "waived": 0, "observation": 0,
                          "not_evaluated": 0, "verdict": "fail"}          # TM8: the report's vocabulary beside the old keys
    r = by_name(d)
    bad = r[("run_013.csv", "Speed while cruising below 76 km/h")]
    assert bad["status"] == "fail" and bad["signal"] == "Speed [km/h]" and bad["worst"] > 0
    assert 20 < bad["worstT"] < 60 and bad["timeOutside"] > 0
    root = ET.parse(junit).getroot()                                  # valid XML, CI-readable counts
    assert root.get("tests") == "9" and root.get("failures") == "1" and root.get("errors") == "0"
    assert len(root.findall("./testsuite")) == 3 and len(root.findall(".//failure")) == 1


def test_window_and_state_occurrence(tmp_path, capsys):
    c = tmp_path / "c.json"
    c.write_text(json.dumps({"checks": [
        {"name": "w", "signal": "RPM", "hi": 2500, "t0": 0, "t1": 1},                     # quiet start
        {"name": "from 5 s", "signal": "RPM", "hi": 2500, "t0": 5},                        # only t0
        {"name": "first cruise", "signal": "Speed", "hi": 1000, "during": {"state": "DriveMode", "value": 2, "occurrence": 1}},
        {"name": "10th cruise", "signal": "Speed", "hi": 1000, "during": {"state": "DriveMode", "value": "cruise", "occurrence": 10}},
    ]}))
    rc, so, _ = run(capsys, "check", RUNS[0], "--checks", str(c), "--json")
    r = by_name(json.loads(so))
    assert r[("run_012.csv", "w")]["status"] == "pass"
    assert r[("run_012.csv", "from 5 s")]["status"] == "fail" and r[("run_012.csv", "from 5 s")]["first"] >= 5
    assert r[("run_012.csv", "first cruise")]["status"] == "pass"
    assert r[("run_012.csv", "10th cruise")]["status"] == "skipped"   # no 10th stretch: not a pass
    assert rc == 1


def test_errors_exit_2_and_say_what_to_do(tmp_path, capsys):
    c = tmp_path / "c.json"
    c.write_text(json.dumps({"checks": [{"signal": "Spede", "hi": 1},
                                        {"signal": "Speed", "hi": 1, "during": {"state": "DriveMode", "value": "FLY"}}]}))
    rc, so, _ = run(capsys, "check", RUNS[0], str(tmp_path / "gone.csv"), "--checks", str(c))
    assert rc == 2
    assert "Did you mean 'Speed [km/h]'" in so and "its values: ACCEL, BRAKE, CRUISE, IDLE" in so
    assert "not found" in so.lower()
    bad = tmp_path / "bad.json"
    bad.write_text('{"checks": [{"signal": "RPM"}]}')
    rc, _, se = run(capsys, "check", RUNS[0], "--checks", str(bad))
    assert rc == 2 and "neither \"lo\" nor \"hi\"" in se
    lone = tmp_path / "lone.csv"                       # CC15: no --checks and no checks file of its own
    lone.write_bytes(b"Time,x\n0,1\n1,2\n")
    rc, so, _ = run(capsys, "check", str(lone))
    assert rc == 2 and "no checks file" in so and "--checks" in so
    rc, _, se = run(capsys, "check", RUNS[0], "--checks", str(c), "--template", "x")
    assert rc == 2 and "not both" in se
    other = tmp_path / "other"                           # C1: a folder's checks.json made for other recordings,
    other.mkdir()                                        # as the app's Checks reads it: one clear line, not one per check
    (other / "checks.json").write_text(json.dumps({"checks": [{"signal": "EngineTemp", "hi": 1}, {"signal": "RPM", "hi": 1}]}))
    (other / "uav.csv").write_bytes(b"Time,alt\n0,1\n1,2\n")
    rc, so, _ = run(capsys, "check", str(other / "uav.csv"))
    assert rc == 2 and "judges nothing in uav.csv" in so and "1 not evaluated (1 could not be made)" in so


def test_limits_saved_in_a_template(home, capsys):
    tpl = {"version": 2, "id": "lim", "name": "Drive limits", "slots": [{"id": "main", "name": "File"}],
           "tabs": [{"name": "Drive", "rows": 2, "cols": 1, "plots": [
               {"title": "Speed", "signals": [{"name": "Speed", "limits": {"hi": 76}}]},
               {"title": "RPM", "signals": [{"name": "RPM", "scale": 0.001, "limits": {"lo": 1.0, "hi": 3.0}}]}]}]}
    (home / "templates" / "lim.json").write_text(json.dumps(tpl), encoding="utf-8")
    rc, so, _ = run(capsys, "check", *RUNS, "--template", "Drive limits", "--json")
    r = by_name(json.loads(so))
    assert r[("run_012.csv", "Speed [km/h]")]["status"] == "pass"            # 75.5 km/h at most
    assert r[("run_013.csv", "Speed [km/h]")]["status"] == "fail"            # 77.8
    assert all(r[(f, "RPM")]["status"] == "pass" for f in ("run_012.csv", "run_013.csv", "run_014.csv"))  # scale applied
    assert rc == 1
    (home / "templates" / "none.json").write_text(json.dumps({**tpl, "id": "none", "name": "No limits",
        "tabs": [{"name": "T", "rows": 1, "cols": 1, "plots": [{"signals": [{"name": "RPM"}]}]}]}), encoding="utf-8")
    rc, _, se = run(capsys, "check", RUNS[0], "--template", "No limits")
    assert rc == 2 and "has no limits" in se


# --- T58: against a golden run ---------------------------------------------------------------

def test_compare_against_golden_ranks_and_tolerances(tmp_path, capsys):
    rc, so, _ = run(capsys, "compare", RUNS[0], RUNS[2], "--json")
    assert rc == 0                                                    # no tolerance: information only
    rows = json.loads(so)["files"][0]["results"]
    assert {r["status"] for r in rows} == {"info"} and len(rows) == 6
    assert rows[0]["name"] == "RPM" and rows[0]["rmsPct"] >= rows[-1]["rmsPct"]   # most different first
    tol = tmp_path / "tol.json"
    tol.write_text(json.dumps({"default": {"abs": 15}, "signals": {"rpm": {"abs": 1000}, "Throttle": {"skip": True}}}))
    junit = tmp_path / "r.xml"
    rc, so, _ = run(capsys, "compare", RUNS[0], RUNS[1], RUNS[2], "--tolerances", str(tol), "--junit", str(junit), "--json")
    d = json.loads(so)
    assert rc == 0 and d["count"]["fail"] == 0 and d["count"]["pass"] == 10    # 5 signals x 2 files
    assert all(r["name"] != "Throttle [%]" for f in d["files"] for r in f["results"])
    root = ET.parse(junit).getroot()
    assert root.get("tests") == "10" and root.get("failures") == "0"
    rc, so, _ = run(capsys, "compare", RUNS[0], RUNS[2], "--tol-abs", "15", "--signals", "RPM,Speed", "--top", "0")
    assert rc == 1 and "FAIL  RPM" in so and "PASS  Speed [km/h]" in so


def test_compare_share_allowed_outside(tmp_path, capsys):
    """T65: "outside_pct" / --allow-outside lets a few samples be outside the tolerance; the share
    is written exactly (never "0.0 %" for samples that are outside)."""
    rc, so, _ = run(capsys, "compare", RUNS[0], RUNS[2], "--tol-abs", "15", "--signals", "RPM", "--json")
    row = json.loads(so)["files"][0]["results"][0]
    share = row["outsidePct"]
    assert rc == 1 and row["status"] == "fail" and 0 < share < 100
    rc, so, _ = run(capsys, "compare", RUNS[0], RUNS[2], "--tol-abs", "15", "--signals", "RPM",
                    "--allow-outside", str(share + 0.01), "--json")
    row = json.loads(so)["files"][0]["results"][0]
    assert rc == 0 and row["status"] == "pass" and "% allowed" in row["message"]
    tol = tmp_path / "tol.json"                       # per signal in the file; the file wins for that signal
    tol.write_text(json.dumps({"default": {"abs": 15}, "signals": {"RPM": {"outside_pct": share / 2}}}))
    rc, so, _ = run(capsys, "compare", RUNS[0], RUNS[2], "--tolerances", str(tol), "--signals", "RPM")
    assert rc == 1 and "FAIL  RPM" in so and "allowed" in so
    tol.write_text(json.dumps({"default": {"abs": 15, "outside_pct": "a few"}}))
    rc, so, _ = run(capsys, "compare", RUNS[0], RUNS[2], "--tolerances", str(tol), "--signals", "RPM")
    assert rc == 2 and "outside_pct is the share of samples" in so


def test_share_is_never_rounded_to_zero_or_all():
    from app.checks import _share
    assert _share(0.0) == "0" and _share(0.0412) == "0.041" and _share(1.44) == "1.4"
    assert _share(99.97) == "over 99.9" and _share(100.0) == "100.0"


def test_compare_errors_exit_2(tmp_path, capsys):
    rc, so, _ = run(capsys, "compare", RUNS[0], str(tmp_path / "gone.csv"), "--tol-abs", "1")
    assert rc == 2 and "not found" in so.lower()
    rc, so, _ = run(capsys, "compare", RUNS[0], RUNS[1], "--signals", "Spede")
    assert rc == 2 and "Did you mean 'Speed [km/h]'" in so


def test_compare_cli_fails_a_violation_between_golden_samples(tmp_path, capsys):
    """C1: a 10 Hz golden run, a 1 kHz run with a 50 ms violation between two golden samples -
    the run's own samples are judged too, so the CLI fails (exit 1); without it, it passes (0)."""
    import numpy as np
    tg, tr = np.arange(0, 20, 0.1), np.arange(0, 20, 0.001)
    golden, ok, bad = tmp_path / "golden.csv", tmp_path / "ok.csv", tmp_path / "bad.csv"
    golden.write_text("time,X\n" + "".join(f"{t:.3f},{np.sin(0.2 * t):.9f}\n" for t in tg))
    y = np.sin(0.2 * tr)
    ok.write_text("time,X\n" + "".join(f"{t:.3f},{v:.9f}\n" for t, v in zip(tr, y)))
    y[(tr > 10.02) & (tr < 10.07)] += 2.0
    bad.write_text("time,X\n" + "".join(f"{t:.3f},{v:.9f}\n" for t, v in zip(tr, y)))
    rc, so, _ = run(capsys, "compare", str(golden), str(ok), "--tol-abs", "0.01", "--json")
    assert rc == 0, so
    rc, so, _ = run(capsys, "compare", str(golden), str(bad), "--tol-abs", "0.01", "--json")
    row = json.loads(so)["files"][0]["results"][0]
    assert rc == 1 and row["status"] == "fail" and row["maxAbsDiff"] > 1.9


def test_the_window_runs_the_checks_file_kept_with_the_recording(tmp_path):
    """RV2: the app's Checks run the checks file beside a recording - the CLI's verdict - with the file's time
    offset; a folder's checks file made for other recordings is not shown."""
    import shutil
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    c = TestClient(app, base_url="http://127.0.0.1")
    bench = os.path.join(EX, "bench", "pump_run_07.parquet")
    rid = c.post("/api/files/open", json={"paths": [bench]}).json()["opened"][0]["id"]
    try:
        d = c.get(f"/api/runs/{rid}/checks-file").json()
        assert os.path.basename(d["file"]) == "checks.json"
        st = {r["name"]: r["status"] for r in d["results"]}
        assert st == {"Motor temperature below 85 °C": "fail", "Pressure below 16 bar": "fail",
                      "Speed 2850 - 2950 rpm while steady": "pass", "Vibration below 0.5 g": "pass"}
        store.set_time_offset(rid, 10.0)
        p = next(r for r in c.get(f"/api/runs/{rid}/checks-file").json()["results"] if r["name"].startswith("Pressure"))
        assert abs(p["first"] - 422.0) < 1e-6           # 412 s + the offset, as on the plots
    finally:
        c.delete(f"/api/runs/{rid}")
    # a checks file whose signals this recording does not have: nothing shown
    shutil.copy(os.path.join(EX, "uav_flight.csv"), tmp_path / "f.csv")
    (tmp_path / "checks.json").write_text(json.dumps({"checks": [{"signal": "EngineTemp", "hi": 90}]}))
    rid = c.post("/api/files/open", json={"paths": [str(tmp_path / "f.csv")]}).json()["opened"][0]["id"]
    try:
        assert c.get(f"/api/runs/{rid}/checks-file").json() == {"file": None, "results": []}
        (tmp_path / "f.checks.json").write_text(json.dumps({"checks": [{"signal": "GPS.Alt", "hi": 1000}]}))
        d = c.get(f"/api/runs/{rid}/checks-file").json()       # <name>.checks.json comes first
        assert os.path.basename(d["file"]) == "f.checks.json" and d["results"][0]["status"] == "pass"
    finally:
        c.delete(f"/api/runs/{rid}")


def test_compare_reads_gain_and_offset(tmp_path, capsys):
    """RL-G: `cli compare` puts the run's signal on the golden run's scale with "gain" / "offset" (Compare's *Pair
    signals*) - a run in degrees against a golden run in radians matches."""
    import numpy as np
    t = np.linspace(0, 5, 501)
    g, r = tmp_path / "sim.csv", tmp_path / "meas.csv"
    pd.DataFrame({"time": t, "pitch": np.sin(t)}).to_csv(g, index=False)
    pd.DataFrame({"time": t, "pitch_deg": np.degrees(np.sin(t)) - 2.0}).to_csv(r, index=False)
    tol = tmp_path / "tol.json"
    tol.write_text(json.dumps({"default": {"abs": 0.01},
                               "signals": {"pitch": {"as": "pitch_deg", "gain": float(np.pi / 180), "offset": float(2.0 * np.pi / 180)}}}))
    rc, so, _ = run(capsys, "compare", str(g), str(r), "--tolerances", str(tol), "--json")
    row = json.loads(so)["files"][0]["results"][0]
    assert rc == 0 and row["status"] == "pass" and row["as"] == "pitch_deg" and row["gain"] == pytest.approx(np.pi / 180)
    tol.write_text(json.dumps({"default": {"abs": 0.01}, "signals": {"pitch": {"as": "pitch_deg"}}}))
    rc, so, _ = run(capsys, "compare", str(g), str(r), "--tolerances", str(tol), "--json")
    assert rc == 1


def test_tm8_waived_and_observations_on_the_reports_vocabulary(tmp_path, capsys):
    """TM8 (spec ★ A1 / A2): `check` says pass / fail / not evaluated / waived like the report; a waived check is
    listed and never fails the run; the app's own findings (--auto) are observations unless --strict declares them."""
    import numpy as np
    import pandas as pd
    t = np.arange(0, 10, 0.1)
    f = tmp_path / "rig.csv"
    pd.DataFrame({"time": t, "Temp": 60 * np.sin(t / 3) ** 2, "Load": np.where(np.arange(len(t)) == 50, np.nan, 1.0)}).to_csv(f, index=False)
    c = tmp_path / "c.json"
    c.write_text(json.dumps({"checks": [{"name": "Temp below 50", "signal": "Temp", "hi": 50, "waived": "sensor replaced, NCR-12"},
                                        {"name": "Load below 2", "signal": "Load", "hi": 2}]}))
    rc, so, _ = run(capsys, "check", str(f), "--checks", str(c))
    assert rc == 0 and "WAIVED Temp below 50  - waived: sensor replaced, NCR-12" in so
    assert "PASS: 1 passed, 0 failed, 0 not evaluated, 1 waived" in so
    rc, so, _ = run(capsys, "check", str(f), "--checks", str(c), "--auto")
    assert rc == 0 and "OBSERVATION auto: nonFinite" in so and "observations (never a failure" in so
    rc, so, _ = run(capsys, "check", str(f), "--checks", str(c), "--auto", "--strict", "--junit", str(tmp_path / "j.xml"))
    assert rc == 1 and "FAIL  auto: nonFinite" in so
    assert 'skipped="1"' in (tmp_path / "j.xml").read_text(encoding="utf-8")          # the waived check
