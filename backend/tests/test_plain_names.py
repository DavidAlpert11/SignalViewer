"""GEN (owner, 2026-12-25): names written another way - camel case, German, Hebrew, a response's own word, a CAN source in several
frames - are found as the plain ones, in the server and in the page alike (shared vectors: tests/data/plain_name_cases.json)."""
import json
import os

import pytest

from svcore import chain as ch, reportparts as rp
from svcore.objects import detect
from svcore.plain_names import one_source, pair_key, plain

DOC = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "tests", "data", "plain_name_cases.json"), encoding="utf-8"))


@pytest.mark.parametrize("c", DOC["names"], ids=[c["name"] for c in DOC["names"]])
def test_one_name(c):
    assert (plain(c["name"]), *pair_key(c["name"])) == (c["plain"], c["key"], c["cmd"])


@pytest.mark.parametrize("c", DOC["pairs"], ids=[c["names"][0] for c in DOC["pairs"]])
def test_pairs(c):
    assert [[q["setpoint"][2:], q["measured"][2:]] for q in rp.setpoint_pairs(["r/" + n for n in c["names"]], {})] == c["pairs"]


def test_sources():
    for c in DOC["sources"]:
        assert one_source(c["names"]) == c["sources"]


def _stages(names):
    ids = ["r/" + n for n in names]
    p = ch.plan(ids, detect([(i, i[2:]) for i in ids], "r", "a.csv")["candidates"])
    return p, set(p["stages"])


def test_the_stages_of_a_vehicle_however_its_names_are_written():
    camel = ["truthLat", "truthLon", "truthAlt", "truthYawDeg", "insLat", "insLon", "insAlt", "wpLat", "wpLon", "guidanceHeadingCmdDeg", "guidanceHeadingDeg", "ctrlYawRateCmd", "ctrlYawRate", "steerAngleCmdDeg", "steerAngleDeg", "imuAccX", "imuAccY", "imuAccZ"]
    p, st = _stages(camel)
    assert st >= {"sixdof", "navigation", "guidance", "control", "actuators", "sensors"} and p["truth"]["name"] == "truth" and ch.is_chain(p)
    p, st = _stages(["Rollwinkel_Soll_deg", "Rollwinkel_Ist_deg", "Querruder_Soll_deg", "Querruder_Ist_deg"])
    assert st == {"control", "actuators"} and ch.is_chain(p)
    can = ["phys.lat", "phys.lon", "phys_1.alt", "phys_1.vel_n", "phys_2.vel_e", "phys_2.vel_d", "phys_3.att_roll", "phys_3.att_pitch", "phys_4.att_yaw", "nav.lat", "nav.lon", "nav_1.alt"]
    p, st = _stages(can)
    assert st == {"sixdof", "navigation"} and {"alt", "vn", "roll", "yaw"} <= set(p["truth"]["picks"])
    # a bench and a pump stay what they are
    for names in (["pump.speed_cmd", "pump.speed", "pump.current"], ["Position_Command_deg", "Position_Response_deg", "Motor_Current_A"]):
        p, _st = _stages(names)
        assert p["truth"] is None and not p["navigation"]
