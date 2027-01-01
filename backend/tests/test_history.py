"""OR-N4 / OR-N5 / OR-N3: the history of a rig - one row per checked recording in the app's folder; a recording is told
what changed against the last one with the same signals, the rows of its kind read as a trend (which finding began
when), and recordings marked good make a baseline."""
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import history as ah
from app.main import app
from svcore import history as hi


@pytest.fixture(autouse=True)
def own_history(tmp_path, monkeypatch):
    import app.prefs as prefs
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "app"))     # each test its own table


def _rec(path, temp=20.0, hole=False, peak=None):
    t = np.arange(0, 30, 0.05)
    motor = temp + np.sin(t)
    if peak is not None:
        motor[300] = peak
    speed = 10 + np.cos(t)
    rows = []
    for k in range(len(t)):
        s = "" if hole and 200 <= k < 260 else "%.4f" % speed[k]
        rows.append("%.2f,%.4f,%s\n" % (t[k], motor[k], s))
    with open(path, "w", newline="\n") as f:
        f.write("Time,MotorTemp,Speed\n" + "".join(rows))
    os.utime(path, (1_700_000_000 + len(os.listdir(os.path.dirname(path))) * 100,) * 2)


def test_changes_and_when_a_finding_began():
    cur = {"A": [26.0, 1.0, 24.0, 28.0], "B": [10.0, 1.0, 9.0, 11.0]}
    prev = {"A": [20.0, 1.0, 18.0, 22.0], "B": [10.05, 1.0, 9.0, 11.0]}
    ch = hi.changes(cur, prev)
    assert [c["signal"] for c in ch] == ["A"] and ch[0]["delta"] == 6.0          # B moved less than its spread
    rows = [{"name": "r1", "path": "/1", "findings": []}, {"name": "r2", "path": "/2", "findings": ["gap|B"]},
            {"name": "r3", "path": "/3", "findings": ["gap|B", "spike|A"]}]
    assert hi.began(rows) == [{"finding": "gap|B", "since": "r2", "sincePath": "/2", "runs": 2},
                              {"finding": "spike|A", "since": "r3", "sincePath": "/3", "runs": 1}]


def test_a_recording_is_told_what_changed_since_the_last_of_its_kind(tmp_path):
    c = TestClient(app)
    open_ = lambda p: c.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]["id"]
    _rec(tmp_path / "run_012.csv")
    a = open_(tmp_path / "run_012.csv")
    first = c.get(f"/api/runs/{a}/history").json()
    assert first["kept"] and first["previous"] is None and len(first["rows"]) == 1
    _rec(tmp_path / "run_013.csv", temp=26.0, hole=True)
    b = open_(tmp_path / "run_013.csv")
    h = c.get(f"/api/runs/{b}/history").json()
    assert h["previous"]["name"] == "run_012.csv"
    assert [x["signal"] for x in h["changes"]] == ["MotorTemp"] and h["changes"][0]["delta"] > 5
    assert any(k.endswith("|Speed") for k in h["newFindings"])                  # the hole in Speed is new
    assert [r["name"] for r in h["rows"]] == ["run_012.csv", "run_013.csv"]
    assert any(x["since"] == "run_013.csv" for x in h["began"])
    for r in (a, b):
        c.delete(f"/api/runs/{r}")


def test_good_runs_make_a_baseline(tmp_path):
    c = TestClient(app)
    open_ = lambda p: c.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]["id"]
    ids = []
    for k in range(3):
        _rec(tmp_path / f"good_{k}.csv", temp=20.0 + 0.1 * k)
        rid = open_(tmp_path / f"good_{k}.csv")
        assert c.post(f"/api/runs/{rid}/history/good", json={"good": True}).json()["good"]
        ids.append(rid)
    _rec(tmp_path / "new.csv", temp=20.0, peak=60.0)                            # one sample far above the good runs
    rid = open_(tmp_path / "new.csv")
    ids.append(rid)
    h = c.get(f"/api/runs/{rid}/health").json()
    base = [f for f in h["findings"] if f["code"] == "baseline"]
    assert len(base) == 1 and base[0]["signals"] == ["MotorTemp"] and base[0]["vals"]["n"] == 3
    assert hi.load(ah.table_path())                                             # kept in the app's folder
    for r in ids:
        c.delete(f"/api/runs/{r}")


def test_check_auto_keeps_a_row_and_history_prints_the_trend(tmp_path, capsys):
    from signalviewer.cli import main
    _rec(tmp_path / "a.csv")
    _rec(tmp_path / "b.csv", hole=True)
    main(["check", str(tmp_path / "a.csv"), "--auto"])
    main(["check", str(tmp_path / "b.csv"), "--auto"])
    capsys.readouterr()
    assert main(["history", str(tmp_path / "b.csv"), "--good"]) == 0
    out = capsys.readouterr().out
    assert "2 recordings of this kind" in out and "good" in out and "since b.csv" in out


def test_a_signal_read_as_a_state_since_then_is_no_longer_above_the_good_runs(tmp_path):
    """The row of an open recording was kept whatever its signals were read as: a state was "22.15, above 8.849 - 11.16" (a reading of 2027-01-01)."""
    from app.store import store
    t = np.arange(400) / 100
    p = tmp_path / "r.csv"
    p.write_text("time,speed,other\n" + "".join(f"{x},{10 + np.sin(x)},{x * 2}\n" for x in t))
    run = TestClient(app).post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]["id"]
    was = dict(store.read_as)
    try:
        assert "speed" in ah.row_of(store, run)["stats"]
        store.set_read_as({"speed": "state"})
        now = ah.row_of(store, run)
        assert "speed" not in now["stats"] and "other" in now["stats"]
    finally:
        store.set_read_as(was)
        store.remove(run)


def test_a_closed_recording_has_no_findings_and_says_so():
    from app.reportparts_health import findings
    from app.store import store
    from svcore.closed import FileClosed
    with pytest.raises(FileClosed):
        findings(store, "gone0000")
