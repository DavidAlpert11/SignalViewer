"""L12: the shared object-detection vectors (tests/data/object_detect_cases.json) - the expectations were made
by the app's rules (Vitest, frontend/src/objectVectors.test.ts); Python's svcore/objects.py must give exactly
the same objects, picks, origins and near misses. Plus: Python reads the same table file as the app."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import objects  # noqa: E402

DOC = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "tests", "data", "object_detect_cases.json"), encoding="utf-8"))


def summary(c):
    p = c["picks"]
    return {"prefix": c["prefix"], "name": c["name"], "cls": c["cls"], "pos": c["pos"], "attitude": c["attitude"], "full": c["full"],
            "missing": c["missing"], "picks": {r: f"{p[r]['name']}|{p[r]['rule']}" for r in sorted(p)},
            "origin": (f"{c['origin']['via']}|{c['origin']['rule']}" + ("|moves" if c["origin"].get("moves") else "")) if c.get("origin") else None,
            "badUnit": c.get("badUnit"), "lane": f"{c['lane']['ekf']}:{c['lane']['n']}" if c.get("lane") else None,
            "nearMisses": [f"{m['name']}|{m['role']}|{m['why']}" for m in c["nearMisses"]],
            **({"frameGuess": True} if c.get("frameGuess") else {}), **({"aim": c["aim"]} if c.get("aim") else {})}


def run(names):
    d = objects.detect([(f"r/{n}", n) for n in names], "r", "case.csv")
    return {"candidates": [summary(c) for c in d["candidates"]], "incomplete": [i["prefix"] for i in d["incomplete"]],
            "nearMisses": [f"{m['name']}|{m['role']}|{m['why']}" for m in d["nearMisses"]]}


@pytest.mark.parametrize("case", DOC["cases"], ids=[c["name"] for c in DOC["cases"]])
def test_same_as_the_app(case):
    assert run(case["names"]) == case["expect"]


def test_one_table_file():
    src = open(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "objectDetect.ts"), encoding="utf-8").read()
    assert "backend/svcore/object_names.json" in src and objects.KNOWN_GROUPS["XKF1"]["origin"] == ["ORGN[0]", "ORGN"]


@pytest.mark.parametrize("sep", [".", "_"])
@pytest.mark.parametrize("word", objects.CLASS_WORDS["truth"])
def test_every_truth_word_names_the_truth_of_a_recording(tmp_path, word, sep):
    """a CSV with <word>.lat / lon / alt beside a navigation solution: the word's object is the truth, in every place that asks"""
    from app.reportparts import detect_objects, flown_object
    from app.store import Store
    p = tmp_path / "a.csv"
    cols = [f"{g}{sep}{k}" for g in ("nav", word) for k in ("lat", "lon", "alt")]
    p.write_text("time," + ",".join(cols) + "\n" + "\n".join(f"{i},32.{i:03d},35,{i},32.{i:03d}1,35,{i}" for i in range(30)) + "\n", encoding="utf-8")
    s = Store()
    objs = detect_objects(s, [s.open_file(str(p)).id])
    assert {o["name"]: o["cls"] for o in objs} == {"nav": "navigation", word: "truth"}
    assert flown_object(objs)["name"] == word


def test_a_flat_triple_in_metres_is_a_position_and_a_velocity_of_the_same_words_is_not():
    """pos_east_m / pos_north_m / pos_up_m, as pos.east is (2026-12-25)."""
    c = run(["roll_deg", "pos_east_m", "pos_north_m", "pos_up_m"])["candidates"][0]
    assert [c["pos"], *(c["picks"][k].split("|")[0] for k in ("px", "py", "pz"))] == ["enu", "pos_east_m", "pos_north_m", "pos_up_m"]
    assert run(["vel_east", "vel_north", "vel_up"])["candidates"] == []


def test_an_rtk_receiver_is_a_receiver_and_the_reference_when_there_is_no_truth():
    from app.reportparts import flown_object
    from svcore.reference import choose
    t = np.arange(0, 60, 0.5)
    d = objects.detect([(f"r/{g}.{k}", f"{g}.{k}") for g in ("nav", "rtk") for k in ("lat", "lon", "alt")])["candidates"]
    assert {c["name"]: c["cls"] for c in d} == {"nav": "navigation", "rtk": "receiver"}
    assert choose(d, lambda i: (t, 32 + t * 1e-5))["obj"]["name"] == "rtk"             # compared with it ...
    assert flown_object(d)["name"] == "nav"                                            # ... and the way flown is the navigation's
