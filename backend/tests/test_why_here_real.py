"""Why did this jump here?, asked of the shipped recordings as an engineer would. Each right answer was written from the values in the file (read raw, by eye: which
sample is the first to differ), and committed, before the rules were run on any of them."""
import functools
import os

import pytest

from signalviewer.investigation import open_files
from svcore import jumps as J
from svcore.jump_here import GROUPS, Asked, why_here

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "examples")
B, W, A, N, NONE = "before", "with", "after", "cannotTell", "did not move"
RUN, GUST, P7, P8 = "gnc_end_to_end/mission_run.csv", "report_demo/mission_gust.csv", "bench/pump_run_07.parquet", "bench/pump_run_08.parquet"
COPTER, DOUBLETS = "copter_flight.bin", "sim_vs_flight/flight_attitude_doublets.bin"
HEAVY, PLANT, R13 = "investigate/heavy_payload.csv", "simulation/process_plant.h5", "run_013.csv"
TURN = {n: {W} for n in ("ctrl.roll_cmd", "act.aileron_l_cmd", "act.aileron_r_cmd", "mix.roll", "6dof.p", "6dof.r", "gdn.acc_y_cmd", "gdn.course_cmd", "gdn.course", "imu.gyro_x")}

# (the file, the signal, from, to, its jump truly begins in [lo, hi] - None: there is none - , {another: where it may stand})
ASKED = [
    # at 100.0 s the mission's turn begins: the command, the ailerons and the roll all leave an exact 0 in the same sample (99.9: 0, 100.0: not)
    (RUN, "6dof.att.roll", 99.5, 101, (99.9, 100.0), {**TURN, "ctrl.roll": {W, A, N}, "ins.att.roll": {W, A, N}, "ekf.att.roll": {W, A, N}}),     # (corrected after the run: its 0.0215 at 100.0 is 6 scatters off already)
    (RUN, "6dof.att.roll", 98, 103, (99.9, 100.0), TURN),
    (RUN, "ctrl.roll_cmd", 99.5, 101, (99.9, 100.0), {"6dof.att.roll": {W}, "act.aileron_l": {W}, "gdn.acc_y_cmd": {W}}),
    (RUN, "act.aileron_l", 99.5, 101, (99.9, 100.0), {"act.aileron_l_cmd": {W}, "ctrl.roll_cmd": {W}}),
    # the roll command steps at 60.0 s, the roll leaves its noise in the same sample; the speed command steps at 150.0 with the roll command
    (GUST, "ctrl.roll [deg]", 59.5, 61, (59.8, 60.0), {"ctrl.roll_cmd [deg]": {B, W, N}}),
    (GUST, "ctrl.roll_cmd [deg]", 149, 151, (149.9, 150.0), {"ctrl.speed_cmd [m/s]": {W}, "ctrl.roll [deg]": {W, A, N}}),
    (GUST, "ctrl.speed_cmd [m/s]", 169, 171, (169.9, 170.0), {"ctrl.speed [m/s]": {W, A, N}}),
    # the pump starts at 30 s: the phase changes at 30.00, the speed and the flow are exactly 0 at 30.00 and move at 30.02. (One sample apart is one moment: the phase and the
    # command are written by one clock, and the ramp starts at 30.00 with a height of 0: 0, 0.967, 1.933. So *with*, and that it was seen a sample earlier is said)
    *((f, "RPM", a, b, (30.0, 30.02), {"Phase": {W}, "Flow [l/min]": {W}}) for f in (P7, P8) for a, b in ((29.5, 30.5), (29, 31), (28, 33), (25, 35), (20, 40), (10, 50))),
    *((f, "Flow [l/min]", a, b, (30.0, 30.02), {"Phase": {W}, "RPM": {W}}) for f in (P7, P8) for a, b in ((29.52, 30.52), (29, 31), (25, 35))),
    *((f, "Phase", 29, 31, (29.98, 30.0), {"RPM": {W}, "Flow [l/min]": {W}}) for f in (P7, P8)),
    (P8, "RPM_cmd", 29, 31, (30.0, 30.02), {"RPM": {W}, "Flow [l/min]": {W}, "Phase": {W}}),
    # the stop: the temperature falls by 9 in the sample in which the phase changes; the pressure falls slowly from there
    (P7, "MotorTemp [°C]", 559, 561, (559.98, 560.0), {"Phase": {W}, "RPM": {W, A, N}}),
    (P7, "Pressure [bar]", 559, 561.5, (559.9, 560.3), {"Phase": {B, W, N}}),
    (P7, "Pressure [bar]", 411.5, 413, (411.9, 412.0), {"RPM": {NONE}, "Phase": {NONE}}),                                    # up by 6.5 for 0.2 s, and back
    # a gust: the wind, the shaking and the motors before the roll; and the way back
    (HEAVY, "Roll", 38, 39.3, (38.40, 38.44), {"Wind": {B}, "Vibe_Z": {B}, "Motor3": {B}, "Mode": {NONE}, "Motor2": {NONE}, "Payload_kg": {NONE}}),
    (HEAVY, "Roll", 39.0, 40, (39.10, 39.16), {"Motor2": {NONE}, "Mode": {NONE}}),
    # (the wind is known by 38.04, the vibration may have begun from 38.07 on: 1.6 samples of 0.02 s between them, no order any more)
    (HEAVY, "Wind", 37.5, 38.5, (37.96, 38.04), {"Roll": {A}, "Motor3": {A}, "Vibe_Z": {N}}),
    (HEAVY, "Roll", 20, 21, None, {}),
    # the setpoint steps at 600: the controller (1 s apart) and the heater (0.1 s apart) in that very sample; the inflow at 1500.0, the controller at 1501
    # (it is recorded once a second and stood at 1500: its very next sample. Less than a sample between two sampled bands is no order, so that one cannot be told any more)
    (PLANT, "controller/output_kW", 598, 604, (599, 600), {"controller/setpoint_C": {W}, "plant/heater_kW": {W, N}}),
    (PLANT, "plant/heater_kW", 598, 604, (599.9, 600), {"controller/setpoint_C": {W, N}, "controller/output_kW": {W, N}}),
    (PLANT, "controller/output_kW", 1497, 1508, (1500, 1501), {"plant/inflow_lps": {N}, "controller/setpoint_C": {NONE}}),
    # the command of the pitch falls from 66.50 on; its slope, worked out over the sample before and after, is seen one sample earlier; the pitch still sinks by 0.005 in 0.1 s from
    # its last move (15.005, 15.004, 15.000 at 66.52) and then falls by 29: never before its command
    ("sim_vs_flight/sim_attitude_doublets.mat", "ATT.DesPitch", 66.3, 66.9, (66.49, 66.5), {"RATE.PDes": {W}, "ATT.Pitch": {W, A, N}}),
    # the slope of the elevator's pitch: still settling from the move before (from 5 s), it leaves with the command at 6.00 or one sample later, not at 5.88
    ("nav_fault/ref.csv", "nav.q [deg/s]", 5.7, 6.1, (5.98, 6.02), {"ctrl.pitch_cmd [deg]": {W}}),
    # a gear change: the speed of the engine falls in the sample in which the gear changes
    (R13, "RPM", 7, 8, (7.27, 7.28), {"Gear": {W}, "DriveMode": {NONE}, "EngineTemp [°C]": {NONE}}),
    (R13, "RPM", 9.5, 10.5, (10.06, 10.07), {"Gear": {W}, "DriveMode": {NONE}}),
    # (set 2027-01-01, before the mend they ask for) a mode is written once for each change, in the sample in which the command and the attitude first differ: 34.372 s -1.30,
    # 34.412 s 6.66. The attitude's noise is 0.25: 34.412 s is 8 or 9 of them off for the roll and for the pitch, 177.412 s 6. Before or after it: never
    (COPTER, "ATT.Roll [deg]", 33.9, 35, (34.37, 34.412), {**{f"MODE.{n}": {W} for n in ("Mode", "ModeNum", "Rsn")}, "ATT.DesRoll [deg]": {W}, "ATT.DesPitch [deg]": {W, N}}),
    (COPTER, "ATT.Pitch [deg]", 60, 61, (60.37, 60.412), {"MODE.Mode": {W}, "ATT.DesPitch [deg]": {W}, "ATT.DesRoll [deg]": {W}, "ATT.Roll [deg]": {W, N}}),
    (COPTER, "ATT.Pitch [deg]", 33.9, 35, (34.37, 34.412), {"MODE.Mode": {W, N}}),
    (COPTER, "ATT.Roll [deg]", 177, 178, (177.37, 177.412), {"MODE.Mode": {W, N}, "ATT.DesRoll [deg]": {W, N}}),
    (COPTER, "ATT.DesPitch [deg]", 60, 61, (60.37, 60.412), {"MODE.Mode": {W}, "MODE.Rsn": {W}, "ATT.DesRoll [deg]": {W}}),
    # why did the mode change? each of its five changes, the first 33 s after its first entry. Nothing moved 46 and 218 s but the throttle, in that very sample
    (COPTER, "MODE.Mode", 33.9, 35, (34.412, 34.412), {"MODE.ModeNum": {W}, "MODE.Rsn": {W}, "ATT.DesRoll [deg]": {W}, "ATT.Roll [deg]": {W, N}, "ATT.DesPitch [deg]": {W, N}, "ATT.Pitch [deg]": {W, N}}),
    (COPTER, "MODE.Mode", 46, 47, (46.412, 46.412), {"MODE.ModeNum": {W}, "CTUN.ThO": {W, N}, "ATT.DesRoll [deg]": {NONE}}),     # (its roll was asked for too, as still: wrong, it was on its way back from the stick's push at 44.4)
    (COPTER, "MODE.Mode", 60, 61, (60.412, 60.412), {"MODE.Rsn": {W}, "ATT.DesRoll [deg]": {W}, "ATT.DesPitch [deg]": {W}, "ATT.Roll [deg]": {W, N}, "ATT.Pitch [deg]": {W, N}}),
    (COPTER, "MODE.Mode", 177, 178, (177.412, 177.412), {"MODE.Rsn": {W}, "ATT.DesRoll [deg]": {W, N}, "ATT.Roll [deg]": {W, N}}),
    (COPTER, "MODE.Mode", 218, 219, (218.412, 218.412), {"MODE.Rsn": {W}, "CTUN.ThO": {W, N}, "ATT.Roll [deg]": {NONE}}),
    (COPTER, "EV.Id", 241, 241.8, (241.292, 241.292), {"MODE.Mode": {NONE}}),
    # the second flight's first change is 5.87 s after its first entry, and no command moves there
    (DOUBLETS, "MODE.Mode", 101, 102, (101.37, 101.37), {"MODE.ModeNum": {W}, "ATT.DesRoll [deg]": {NONE}, "ATT.DesPitch [deg]": {NONE}}),
]


@functools.lru_cache(None)
def opened(f):
    st, recs = open_files([os.path.join(EXAMPLES, f)])
    return st, recs[0]._id


def ask(f, name, a, b):
    st, rid = opened(f)
    return why_here(st._source(), Asked(f"{rid}/{name}", a, b, runs=[rid]))


@pytest.mark.parametrize("q", ASKED, ids=lambda q: f"{os.path.basename(q[0])} {q[1]} {q[2]}-{q[3]}")
def test_the_answer_an_engineer_would_give(q):
    f, name, a, b, when, others = q
    r = ask(f, name, a, b)
    if when is None:
        assert r["jump"] is None and r["none"] == "none" and not (r["nearest"] and a <= r["nearest"] <= b)
        return
    j = r["jump"]
    assert j, r["none"]
    # the two say the same moment, and the band is no excuse
    assert j["lo"] <= when[1] + 1e-6 and j["hi"] >= when[0] - 1e-6 and when[0] - .05 <= j["t"] <= when[1] + .05 and j["hi"] - j["lo"] < 1.2, (j["t"], j["lo"], j["hi"])
    stands = {x["name"]: g for g in GROUPS for x in r[g]}
    wrong = {n: stands.get(n, NONE) for n, may in others.items() if stands.get(n, NONE) not in may}
    assert not wrong and not {x["name"] for x in r["madeFrom"]} & set(others), (wrong, r["madeFrom"])


@pytest.mark.parametrize("f,name,at", [(P7, "RPM", 30), (P8, "Flow [l/min]", 30), (HEAVY, "Roll", 38.42), (GUST, "ctrl.roll [deg]", 60), (PLANT, "controller/output_kW", 600)])
def test_the_time_of_a_jump_does_not_depend_on_the_stretch(f, name, at):
    # (the roll's next jump, at 65 s, is a larger one: a stretch with it in is about that one)
    js = [ask(f, name, at - before, at + after)["jump"] for before, after in ((.3, .6), (.5, 1), (1, 1), (1, 4), *(((5, 5), (10, 10)) if f != GUST else ((4, 4), (10, 3))))]
    assert all(js)
    for x in js:
        for y in js:
            assert x["lo"] <= y["hi"] and y["lo"] <= x["hi"] and abs(x["t"] - y["t"]) <= max(x["hi"] - x["lo"], y["hi"] - y["lo"]) + 1e-9


def test_what_is_offered_is_never_inside_what_was_asked():
    for f, names in ((P8, ("Flow [l/min]", "RPM", "Pressure [bar]", "Current [A]")), (HEAVY, ("Roll", "Battery_V", "Motor1"))):
        for name in names:
            for a in (28.5, 29.5, 38, 60, 91):
                r = ask(f, name, a, a + 1.5)
                assert r["jump"] or not r.get("nearest") or not a <= r["nearest"] <= a + 1.5, (name, a, r["nearest"])


def test_the_copters_mode_is_tallied_as_its_raw_entries_stand():
    """The roll's ten jumps of one kind, and the mode's entries as written: with it (within a sample of 0.04 s) at 34.372, before it (inside the 1 s looked
    back) once more. At 177.412 the roll's start is known only to 177.3 .. 177.412, where an entry stands: it cannot be told, and neither tally takes it."""
    # (the first sample that has moved, read raw: 152.172 is 1.08 as its two before it and 152.212 is 6.68. At 207.092 it is the sample before the first that is off, -2.22, then -1.57;
    # but the roll had just swung down to -2.46 at 206.93, in the sample in which its command turns, and so its band has to begin there or before. The climb near 60.7 has no
    # moment to be told by, -5.53 at 60.57 and then up with a noise of 0.25: that it is there is asked, not when)
    jumps = [34.372, 44.412, 60.732, 80.972, 103.372, 129.252, 152.212, 177.412, 202.972, 207.092]
    st, rid = opened(COPTER)
    entries = [float(t) for t in st._source().signal(f"{rid}/MODE.Mode")[0]][1:]
    assert entries == pytest.approx([34.412, 46.412, 60.412, 177.412, 218.412])
    assert [t for t in jumps if any(abs(e - t) <= .05 for e in entries)] == [34.372, 177.412]       # (raw: -1.36 at 177.372, 0.18 at 177.412)
    assert [t for t in jumps if any(t - 1 <= e < t - .05 for e in entries)] == [60.732]
    r = ask(COPTER, "ATT.Roll [deg]", 34, 35)
    told = r["others"]["jumps"]
    assert [x["t"] for x in told if abs(x["t"] - 60.7) > 1] == pytest.approx([t for t in jumps if t != 60.732]) and len(told) == len(jumps)
    assert told[2]["lo"] < 61 and told[2]["hi"] > 60.5
    assert told[-1]["lo"] <= 206.932 and told[-1]["hi"] >= 207.132
    c = next(x for x in r["with"] if x["name"] == "MODE.Mode")["count"]
    assert (c["n"], c["k"], c["same"], c["either"]) == (10, 1, 1, 2)
    assert (r["short"]["said"], r["short"]["none"]) == ("withFew", 8)


def test_no_growth_goes_on_where_a_speed_stood_exactly_still():
    """(the speed is 0.00 to 28.2 s, 0.07 at 30, 0.31 at 32, 3.6 at 38: a growth, and what was fitted to it let it begin at 2.9 s)"""
    st, rid = opened("uav_flight_windy.csv")
    f = J.find(*st._source().signal(f"{rid}/GroundSpeed [m/s]"))
    x = max((x for x in map(f.fit, range(len(f))) if x and x.t < 60), key=lambda x: x.size)
    assert x.size > 50 and 24 < x.lo < 30 and x.hi < 42
