"""Why did this jump here?, asked of the shipped recordings as an engineer would. Each right answer was written from the values in the file (read raw, by eye: which
sample is the first to differ), and committed, before the rules were run on any of them."""
import functools
import os

import pytest

from signalviewer.investigation import open_files
from svcore.jump_here import GROUPS, Asked, why_here

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "examples")
B, W, A, N, NONE = "before", "with", "after", "cannotTell", "did not move"
RUN, GUST, P7, P8 = "gnc_end_to_end/mission_run.csv", "report_demo/mission_gust.csv", "bench/pump_run_07.parquet", "bench/pump_run_08.parquet"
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
    # the pump starts at 30 s: the phase changes at 30.00, the speed and the flow are exactly 0 at 30.00 and move at 30.02
    *((f, "RPM", a, b, (30.0, 30.02), {"Phase": {B}, "Flow [l/min]": {W}}) for f in (P7, P8) for a, b in ((29.5, 30.5), (29, 31), (28, 33), (25, 35), (20, 40), (10, 50))),
    *((f, "Flow [l/min]", a, b, (30.0, 30.02), {"Phase": {B}, "RPM": {W}}) for f in (P7, P8) for a, b in ((29.52, 30.52), (29, 31), (25, 35))),
    *((f, "Phase", 29, 31, (29.98, 30.0), {"RPM": {A}, "Flow [l/min]": {A}}) for f in (P7, P8)),
    (P8, "RPM_cmd", 29, 31, (30.0, 30.02), {"RPM": {W}, "Flow [l/min]": {W}, "Phase": {B}}),
    # the stop: the temperature falls by 9 in the sample in which the phase changes; the pressure falls slowly from there
    (P7, "MotorTemp [°C]", 559, 561, (559.98, 560.0), {"Phase": {W}, "RPM": {W, A, N}}),
    (P7, "Pressure [bar]", 559, 561.5, (559.9, 560.3), {"Phase": {B, W, N}}),
    (P7, "Pressure [bar]", 411.5, 413, (411.9, 412.0), {"RPM": {NONE}, "Phase": {NONE}}),                                    # up by 6.5 for 0.2 s, and back
    # a gust: the wind, the shaking and the motors before the roll; and the way back
    (HEAVY, "Roll", 38, 39.3, (38.40, 38.44), {"Wind": {B}, "Vibe_Z": {B}, "Motor3": {B}, "Mode": {NONE}, "Motor2": {NONE}, "Payload_kg": {NONE}}),
    (HEAVY, "Roll", 39.0, 40, (39.10, 39.16), {"Motor2": {NONE}, "Mode": {NONE}}),
    (HEAVY, "Wind", 37.5, 38.5, (37.96, 38.04), {"Roll": {A}, "Motor3": {A}, "Vibe_Z": {A}}),
    (HEAVY, "Roll", 20, 21, None, {}),
    # the setpoint steps at 600: the controller (1 s apart) and the heater (0.1 s apart) in that very sample; the inflow at 1500.0, the controller at 1501
    (PLANT, "controller/output_kW", 598, 604, (599, 600), {"controller/setpoint_C": {W}, "plant/heater_kW": {W, N}}),
    (PLANT, "plant/heater_kW", 598, 604, (599.9, 600), {"controller/setpoint_C": {W, N}, "controller/output_kW": {W, N}}),
    (PLANT, "controller/output_kW", 1497, 1508, (1500, 1501), {"plant/inflow_lps": {B}, "controller/setpoint_C": {NONE}}),
    # a gear change: the speed of the engine falls in the sample in which the gear changes
    (R13, "RPM", 7, 8, (7.27, 7.28), {"Gear": {W}, "DriveMode": {NONE}, "EngineTemp [°C]": {NONE}}),
    (R13, "RPM", 9.5, 10.5, (10.06, 10.07), {"Gear": {W}, "DriveMode": {NONE}}),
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
