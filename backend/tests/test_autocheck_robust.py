"""The automatic check on data nobody prepared for it (an outside review, 2026-12-11): a Unix time stamp as the time,
a flag that toggles, numbers too big to square, an angle named without a unit. One check that cannot judge its
signal says so as a finding - the answer is never a 500, and never a green "nothing found" over a check that broke."""
import numpy as np
import pandas as pd
import pytest

import signalviewer as sv
from app import autoreport
from app.reportparts_health import findings, sentence
from app.store import Store
from svcore import autocheck
from svcore import requirements as req
from svcore.compare import angle_period, loop_angle_period

T = np.arange(2000) * 0.01
STEP = np.where(T > 5, 10.0, 0.0)


def _csv(tmp_path, name, **cols):
    path = tmp_path / name
    pd.DataFrame({"time": cols.pop("time", T), **cols}).to_csv(path, index=False)
    return str(path)


def _scan(path):
    rec = sv.load(path)
    return autocheck.scan(rec._store.get(rec._id).run)


def test_a_big_number_in_a_message_is_written_not_a_crash():
    """A step at a Unix time (1.7e9 s): the verdict's sentence used a negative number of decimals."""
    assert req._f(1700000005.01) == "1700000005"
    assert req._f(123456789012.5) == "123456789012"                 # (0.5 rounds to even)
    assert req._f(0.00009862) == "0.00009862" and req._f(12.5) == "12.5"   # as before
    t = 1.7e9 + T
    r = req.overshoot(t, np.where(T > 5, 12.0, 0.0) - 2 * (T > 6), 10.0, 5.0)
    assert "at 1700000005" in r["message"]


def test_a_recording_on_unix_time_is_checked_and_reported(tmp_path):
    path = _csv(tmp_path, "epoch.csv", time=1.7e9 + T, x_cmd=STEP, x=np.where(T > 5, 10 * (1 - np.exp(-(T - 5) / 0.3)), 0))
    codes = {f["code"] for f in _scan(path)}
    assert {"tracking", "stepResponse"} <= codes and "notJudged" not in codes
    store = Store()
    rid = store.open_file(path).id
    out = tmp_path / "epoch.html"
    autoreport.make(store, [rid], str(out))
    assert out.stat().st_size > 10000


def test_a_flag_that_toggles_is_not_an_oscillation(tmp_path):
    """Two values (a heartbeat bit, a relay) are a state - the report lists it as one; the check called it a 50 Hz
    oscillation holding 100 % of the movement. A real oscillation is still found."""
    path = _csv(tmp_path, "flag.csv", flag=np.arange(len(T)) % 2, relay=np.where(np.sin(2 * np.pi * 3 * T) > 0, 5.0, -5.0),
                wave=np.sin(2 * np.pi * 3 * T) + 5)
    osc = [f["vals"]["sig"] for f in _scan(path) if f["code"] == "oscillation"]
    assert osc == ["wave"]


def test_numbers_too_big_to_square_are_judged(tmp_path):
    path = _csv(tmp_path, "huge.csv", x=np.sin(40 * T) * 1e300, x_cmd=STEP * 1e300)
    found = {f["code"]: f for f in _scan(path)}
    assert "notJudged" not in found
    assert found["oscillation"]["vals"]["hz"] == pytest.approx(6.37, abs=0.05)
    assert np.isfinite(found["tracking"]["vals"]["rms"]) and found["tracking"]["vals"]["pct"] == 79


def test_a_check_that_breaks_is_said_and_the_others_run(tmp_path, monkeypatch):
    path = _csv(tmp_path, "rig.csv", pos_cmd=STEP, pos=STEP, temp=np.where(np.arange(len(T)) == 700, np.nan, 20 + T))

    def broken(*a, **k):
        raise FloatingPointError("made up")
    monkeypatch.setattr(autocheck, "oscillation", broken)
    store = Store()
    rid = store.open_file(path).id
    res = findings(store, rid)
    by = {}
    for f in res["findings"]:
        by.setdefault(f["code"], []).append(f)
    assert "nonFinite" in by and "tracking" in by                    # the other checks ran
    assert len(by["notJudged"]) >= 1 and all(f["level"] == "warning" for f in by["notJudged"])
    assert res["warnings"] >= len(by["notJudged"]) + 1               # counted: the verdict is not green
    for lang in ("en", "he"):
        s = sentence(by["notJudged"][0], lang)
        assert "FloatingPointError: made up" in s and "{" not in s


def test_a_log_whose_health_check_breaks_still_gets_the_rest(tmp_path, monkeypatch):
    import svcore.health as health
    path = _csv(tmp_path, "rig.csv", temp=np.where(np.arange(len(T)) == 700, np.nan, 20 + T))
    monkeypatch.setattr(health, "health", lambda *a, **k: 1 / 0)
    store = Store()
    codes = [f["code"] for f in findings(store, store.open_file(path).id)["findings"]]
    assert "notJudged" in codes and "nonFinite" in codes


def test_an_angle_named_without_a_unit_wraps_in_a_pair_only_when_its_values_say_so():
    turn = np.linspace(0, 359.5, 400)
    small = np.linspace(-20, 20, 400)
    assert loop_angle_period("yaw", [turn, turn]) == 360.0
    assert loop_angle_period("nav.hdg_deg", [turn - 180]) == 360.0          # ±180
    assert loop_angle_period("yaw", [np.radians(turn)]) == pytest.approx(2 * np.pi)
    assert loop_angle_period("heading", [np.radians(turn) - np.pi]) == pytest.approx(2 * np.pi)
    assert loop_angle_period("yaw", [small]) is None                        # never near the wrap
    assert loop_angle_period("yaw", [turn * 3]) is None                     # 0..1080: not one turn (unwrapped, or not an angle)
    assert loop_angle_period("speed", [turn]) is None                       # not named like a direction
    assert loop_angle_period("servo_rad", [turn]) is None                   # says rad, sweeps 360: not assumed
    assert loop_angle_period("Gyr.Yaw [deg/s]", [turn]) is None             # a unit in brackets is believed
    assert loop_angle_period("ATT.Yaw [deg]", [small]) == 360.0             # as angle_period
    assert angle_period("Yaw", [turn]) is None                              # comparing files: still nothing assumed


@pytest.mark.parametrize("scale", [1.0, np.pi / 180])
def test_the_check_and_the_report_say_the_same_error_of_a_wrapping_angle(tmp_path, scale):
    """`yaw` / `yaw_cmd` 2 deg apart through 0 / 360: the check said RMS 2, the report's pairs "max 358"."""
    from svcore import reportparts as rp
    cmd, yaw = (T * 40) % 360 * scale, (T * 40 + 2) % 360 * scale
    path = _csv(tmp_path, "yaw.csv", yaw_cmd=cmd, yaw=yaw)
    trk = [f for f in _scan(path) if f["code"] == "tracking"][0]["vals"]
    assert trk["max"] == pytest.approx(2 * scale, rel=0.02) and trk["rms"] == pytest.approx(2 * scale, rel=0.02)
    r = rp.tracking((T, cmd), (T, yaw), "yaw")
    assert r["max"] == pytest.approx(2 * scale, rel=0.02) and r["rms"] == pytest.approx(2 * scale, rel=0.02)


def test_the_command_line_checks_a_recording_by_itself(tmp_path, capsys):
    """`check --auto`: the app's own findings as pass / fail for CI - no checks file to write first. A problem
    fails; a warning passes with its sentence, and fails with --strict; beside a checks file both are judged."""
    import json
    from signalviewer.cli import main
    good = _csv(tmp_path, "good.csv", pos_cmd=STEP, pos=np.where(T > 5, 10 * (1 - np.exp(-(T - 5) / 0.3)), 0))
    hole = _csv(tmp_path, "hole.csv", temp=np.where(np.arange(len(T)) == 700, np.nan, 20 + T))
    assert main(["check", "--auto", good]) == 0
    assert "auto: tracking" in capsys.readouterr().out
    assert main(["check", "--auto", hole]) == 0
    assert "worth knowing - temp: 1 sample is not a number" in capsys.readouterr().out
    assert main(["check", "--auto", "--strict", "--json", hole]) == 1
    res = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert res["count"]["fail"] == 1 and res["files"][0]["results"][0]["level"] == "warning"
    checks = tmp_path / "c.json"
    checks.write_text(json.dumps({"checks": [{"signal": "temp", "hi": 30}]}))
    assert main(["check", "--auto", "--checks", str(checks), hole]) == 1          # the limit fails; the warning is printed
    out = capsys.readouterr().out
    assert "FAIL" in out and "auto: nonFinite" in out
    plain = _csv(tmp_path, "plain.csv", load=np.cumsum(np.ones(len(T))))
    assert main(["check", "--auto", plain]) == 0 and "nothing found by the automatic check" in capsys.readouterr().out
    assert main(["check", "--auto", str(tmp_path / "missing.csv")]) == 2


def test_a_step_command_is_judged_by_its_steps_not_by_tracking():
    """Lecturer review 3.2: a command of held steps gets no tracking warning (its RMS error is the transient); the step
    finding says its band and where it counts from (3.1)."""
    from svcore import autocheck
    t = np.linspace(0, 10, 5001)
    cmd = np.where(t >= 2, 10.0, 0.0)
    tt = np.clip(t - 2, 0, None)
    zeta, wn = 0.5, 4.0
    wd = wn * np.sqrt(1 - zeta ** 2)
    y = 10 * (1 - np.exp(-zeta * wn * tt) * (np.cos(wd * tt) + zeta / np.sqrt(1 - zeta ** 2) * np.sin(wd * tt)))
    out = autocheck.pair(("Pos_cmd", t, cmd), ("Pos", t, y))
    trk = next(r for r in out if r["code"] == "tracking")
    assert trk["level"] == "ok"
    st = next(r for r in out if r["code"] in ("stepResponse", "stepNoSettle"))
    assert st["vals"]["band"] == pytest.approx(5.0) and st["vals"]["at"] == pytest.approx(2.0, abs=0.01)
    # a command that moves all the time is still judged by tracking
    ramp = t * 3.0
    out = autocheck.pair(("Pos_cmd", t, ramp), ("Pos", t, ramp * 0.5))
    assert next(r for r in out if r["code"] == "tracking")["level"] == "warning"
