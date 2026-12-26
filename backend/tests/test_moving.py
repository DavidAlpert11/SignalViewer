"""WA-14: what moves on a vehicle, found by its names - the right part, the right way, and nothing guessed."""
import base64
import json
import os
import re
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import moving  # noqa: E402

T = np.linspace(0, 10, 1001)
MODELS = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "public", "models")


def _turn(sigs, kind, unit=None, t=T):
    return {(q["node"], q["axis"]): q["deg"] for q in moving.turned(list(sigs), lambda n: (T, np.broadcast_to(sigs[n], T.shape).astype(float)), kind, t, unit)}


@pytest.mark.parametrize("names, kind, want", [
    (["act.aileron_l_cmd", "act.aileron_l", "act.aileron_r", "act.vtail_l", "act.vtail_r", "act.motor", "6dof.p"], "uav",
     {"aileron_l": "act.aileron_l", "aileron_r": "act.aileron_r", "elevator_l": "act.vtail_l", "elevator_r": "act.vtail_r", "prop": "act.motor"}),
    (["act.elevator [deg]", "act.rudder_cmd"], "aircraft", {"elevator": "act.elevator [deg]", "rudder": "act.rudder_cmd"}),
    (["RCOU.C1 [PWM]", "RCOU.C2 [PWM]", "RCOU.C3 [PWM]", "RCOU.C4 [PWM]", "RCOU.C5 [PWM]"], "drone", {f"rotor_{k}": f"RCOU.C{k} [PWM]" for k in "1234"}),
    (["Motor1", "Motor2", "Motor3"], "drone", {}),                                                  # three of four: nothing is guessed
    (["WheelSpeeds.fl [km/h]", "WheelSpeeds.fr [km/h]", "Steering.angle [deg]", "Steering.rate [deg/s]", "Drive.vehicle_speed"], "vehicle",
     {"wheel_fl": "WheelSpeeds.fl [km/h]", "wheel_fr": "WheelSpeeds.fr [km/h]", "steer": "Steering.angle [deg]", "speed": "Drive.vehicle_speed"}),
    (["mail", "tail_temp", "detail", "failure", "throttle_error"], "uav", {})])
def test_the_parts_are_found_by_their_names(names, kind, want):
    assert moving.find(names, kind) == want


def test_units_and_ways():
    d = _turn({"ail": 0.2, "elevator [rad]": 0.1, "rudder": 1700.0}, "aircraft")
    assert d[("aileron_l", "z")][0] == pytest.approx(5) and d[("aileron_r", "z")][0] == pytest.approx(-5)      # -1 .. 1; one signal, two ways
    assert d[("elevator_l", "z")][0] == pytest.approx(5.73, abs=0.01) and d[("rudder", "y")][0] == pytest.approx(-10)
    assert _turn({"elevator": 200.0}, "uav")[("elevator_l", "z")][0] == 45                             # never folded over


def test_a_locked_wheel_stops_while_the_others_turn_and_no_turn_is_lost_between_the_samples():
    v = np.full(T.size, 36.0)                                                                              # km/h: 10 m/s
    lock = np.where((T > 4) & (T < 6), 0.0, v)
    few = np.linspace(0, 10, 11)
    d = _turn({"WheelSpeeds.fl [km/h]": v, "WheelSpeeds.rr [km/h]": lock}, "vehicle", t=few)
    per_s = 360 * 10 / (2 * np.pi * moving.WHEEL)
    assert -d[("wheel_fl", "z")][-1] == pytest.approx(10 * per_s, rel=0.01)
    rr = d[("wheel_rr", "z")]
    assert abs(rr[6] - rr[5]) < 0.01 * per_s and abs(rr[3] - rr[2]) == pytest.approx(per_s, rel=0.01)


def test_neighbouring_rotors_turn_opposite_ways_and_a_stopped_one_stands():
    d = _turn({"RCOU.C1 [PWM]": 1500, "RCOU.C2 [PWM]": 1500, "RCOU.C3 [PWM]": 1500, "RCOU.C4 [PWM]": 1000}, "drone")
    assert d[("rotor_1", "y")][-1] == pytest.approx(360 * moving.SHOWN * 0.5 * 10) and d[("rotor_3", "y")][-1] == -d[("rotor_1", "y")][-1]
    assert np.all(d[("rotor_4", "y")] == 0)


def test_the_vehicle_drawn():
    assert moving.vehicle_of(["WheelSpeeds.fl", "GPS.lat"]) == "vehicle" and moving.vehicle_of(["lat", "lon"]) == "aircraft"
    assert moving.vehicle_of(["RCOU.C%d" % k for k in range(1, 5)]) == "drone"


SURFACES = ["aileron_l", "aileron_r", "elevator_l", "elevator_r"]


@pytest.mark.parametrize("kind, nodes", [("aircraft", SURFACES + ["rudder"]), ("uav", SURFACES + ["prop"]), ("drone", ["rotor_1", "rotor_2", "rotor_3", "rotor_4"]),
                                         ("missile", ["elevator_l", "elevator_r", "rudder"]), ("ship", []), ("vehicle", ["wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr"])])
def test_every_model_has_its_moving_nodes_its_accent_and_stays_small(kind, nodes):
    b = open(os.path.join(MODELS, kind + ".glb"), "rb").read()
    j = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
    at = {n["name"]: n.get("translation") for n in j["nodes"]}
    assert set(nodes) | {"base"} == set(at) and all(at[n] for n in nodes) and len(b) < 340_000
    for n in j["nodes"]:                                                       # a hinge may lean with its wing, never point the other way
        x, y, z, w = n.get("rotation") or (0, 0, 0, 1)
        assert (1 - 2 * (x * x + z * z) if n["name"] == "rudder" else 1 - 2 * (x * x + y * y)) > 0.7
    # the object's colour: one material, known by its name in the report and by the ratio of its colour in the app's shader
    ts = open(os.path.join(MODELS, "..", "..", "src", "components", "globe3dParts.ts"), encoding="utf-8").read()
    accent = json.loads(re.search(r"ACCENT[^=]*= (\[[^\]]*\])", ts).group(1))                # type: ignore[union-attr]
    mats = {m["name"]: m["pbrMetallicRoughness"]["baseColorFactor"][:3] for m in j["materials"]}
    assert mats.pop("accent") == accent and all(p.get("material") is not None for m in j["meshes"] for p in m["primitives"])
    for r, g, bl in mats.values():
        assert abs(g / r - accent[1] / accent[0]) > 0.2 or abs(bl / r - accent[2] / accent[0]) > 0.2


def test_the_reports_model_is_the_files(monkeypatch):
    from app import scene3d
    monkeypatch.setattr(scene3d, "MODEL_DIRS", [MODELS])                        # the sources, not an older build beside them
    scene3d.model.cache_clear()
    got = scene3d.model("aircraft")["parts"]                                    # type: ignore[index]
    assert {q["node"] for q in got if q["tint"]} >= {"base", "rudder", "aileron_l"} and not all(q["tint"] for q in got)
    for q in got:
        p, i = np.frombuffer(base64.b64decode(q["p"]), "<i2") * q["k"], np.frombuffer(base64.b64decode(q["i"]), "<u2")
        assert len(p) == len(base64.b64decode(q["n"])) == 3 * len(base64.b64decode(q["a"])) and i.max() < len(p) // 3
    length = np.concatenate([np.frombuffer(base64.b64decode(q["p"]), "<i2")[::3] * q["k"] for q in got if q["node"] == "base"])
    assert np.ptp(length) == pytest.approx(37.6, abs=0.1)                       # metres, as in the file
    scene3d.model.cache_clear()


def test_the_reports_scene_turns_the_same_parts(tmp_path):
    from app import scene3d
    from app.store import Store
    t = np.arange(0, 60, 0.1)
    p = tmp_path / "car.csv"
    np.savetxt(p, np.column_stack([t, 32 + t * 1e-5, 35 + t * 1e-5, *([36.0 + 0 * t] * 4), 80 * np.sin(t / 5)]), delimiter=",",
               header="time,GPS.lat,GPS.lon,WheelSpeeds.fl [km/h],WheelSpeeds.fr [km/h],WheelSpeeds.rl [km/h],WheelSpeeds.rr [km/h],Steering.angle [deg]", comments="", fmt="%.7f")
    s = Store()
    rid = s.open_file(str(p)).id
    assert s.describe(s.get(rid))["vehicle"] == "vehicle"
    sd = scene3d.scene_data(s, {"title": "", "geo": {"objects": [{"name": "GPS", "kind": "vehicle", "color": "#123456", "lat": f"{rid}/GPS.lat", "lon": f"{rid}/GPS.lon"}]}})
    mv = sd["objects"][0]["moving"]
    assert [(q["node"], q["axis"]) for q in mv[:2]] == [("wheel_fl", "y"), ("wheel_fl", "z")] and len(mv) == 6           # steered, then rolled
    assert np.abs(mv[0]["deg"]).max() == pytest.approx(80 / moving.STEER, rel=0.02) and all(len(q["deg"]) == len(sd["objects"][0]["t"]) for q in mv)
    still = scene3d.scene_data(s, {"title": "", "scene": {"partsStill": True, "objects": [{"name": "GPS", "kind": "vehicle", "color": "#123456", "lat": f"{rid}/GPS.lat", "lon": f"{rid}/GPS.lon"}]}})
    assert not still["objects"][0].get("moving")                                # the map's Tools: the parts stand still
    parts = scene3d.model("vehicle")["parts"]
    assert {"wheel_fl", "base"} <= {q["node"] for q in parts}
