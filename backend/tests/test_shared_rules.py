"""ARCH-2: a rule the page needs at once is written twice, in Python and in TypeScript - and both are held to ONE table of examples:
tests/data/shared_rule_cases.json, read here and by frontend/src/sharedRules.test.ts. A change of a rule changes the table, and the side
that was forgotten fails. The rules with a table of their own: the map's objects (object_detect_cases), plain names (plain_name_cases), a
scene's size (scene_size_cases), setpoints (backend/tests/data/setpoint_cases), a template's matching (template_matching_ts)."""
import json
import math
import os

import numpy as np
import pytest

from app import heightprofile
from app.basemap import step_words
from app.scene3d import sun_position
from app.tilekeep import _xy
from svcore import formula, objcompare, similar
from svcore.decimate import path_thin
from svcore.mesh import default_up
from svcore.objects import addable, held_point
from svcore.relate import DIFF_FRAMES, relate
from svcore.scenesize import whole_tint
from svcore.site import _lla
from svcore.sweep import groups

with open(os.path.join(os.path.dirname(__file__), "..", "..", "tests", "data", "shared_rule_cases.json"), encoding="utf-8") as _f:
    DOC = json.load(_f)


def cases(rule):
    return pytest.mark.parametrize("c", DOC[rule], ids=lambda c: str(c.get("name", c.get("file", ""))))


def nums(v):
    return np.array([math.nan if x is None else x for x in v], float)


@cases("thin")
def test_thinning_keeps_the_same_samples(c):
    assert path_thin([nums(v) for v in c["cols"]], c["most"]).tolist() == c["keep"]


@cases("families")
def test_similar_signals(c):
    got = similar.families([(n, n) for n in c["names"]], c["loose"])
    assert [[f["key"], f["leaf"], f["how"], [[m["name"], m["seg"], m["unit"], m["cls"]] for m in f["members"]], f["unitsDiffer"], similar.reference_of(f)["name"]] for f in got] == c["families"]


@cases("angleWrap")
def test_an_angle_s_wrap(c):
    assert similar.angle_wrap(c["name"]) == c["wrap"]


@cases("relation")
def test_the_relation_of_two_objects(c):
    n = len(c["t"])
    t = np.array(c["t"], float)
    alt = c["p"]["alt"] is not None
    sig = []
    for o in (c["p"], c["s"]):
        for k in ("lat", "lon", *(("alt",) if alt else ())):
            sig.append((t, np.array(o[k], float)))
        sig += [(t, np.zeros(n)), (t, np.zeros(n)), (t, np.array(o["hdg"], float))]
    lay = {"alt": alt, "att": True, "unit": "deg"}
    for what, key in (("horiz", "horiz"), ("range", "slant"), ("dalt", "dalt"), ("bearing", "bearing"), ("relbearing", "relBearing"), ("hdgdiff", "hdgDiff"), ("aspect", "aspect"),
                      ("closure", "closure"), ("tca", "tca")):
        w = c["at0"][key]
        if key == "slant" and not alt:
            continue                                     # (the page says "no slant distance", a signal is then the horizontal one)
        got = relate(sig, {"what": what, "p": lay, "s": lay})[1][0]
        assert (None if math.isnan(got) else got) == (w if w is None else pytest.approx(w, rel=1e-6, abs=1e-5)), what


@cases("axes")
def test_the_axes_of_a_frame(c):
    assert list(DIFF_FRAMES[c["name"]]) == list(objcompare.AXES[c["name"]]) == c["axes"]


@cases("addable")
def test_what_add_all_adds(c):
    assert addable(c["object"]) is c["addable"]


@cases("height")
def test_a_height_above_the_ground_or_the_start(c, monkeypatch):
    n = len(c["alt"])
    monkeypatch.setattr(heightprofile.basemap, "ground_and_step", lambda la, lo, **k: (nums(c["ground"]), np.full(n, 30.0)))
    got = heightprofile.profile(np.arange(n), 32 + np.arange(n) * 1e-4, np.full(n, 35.0), nums(c["alt"]), alt_ref=c["ref"])
    assert got["alt"] == c["height"]


@cases("sun")
def test_the_sun_s_height(c):
    assert sun_position(c["unix"], c["lat"], c["lon"])[1] == pytest.approx(c["elevation"], abs=0.5)      # (two formulas of the same half degree)


@cases("spacing")
def test_a_spacing_in_words(c):
    assert [step_words(c["m"], "en"), step_words(c["m"], "he")] == [c["en"], c["he"]]


@cases("tint")
def test_how_much_of_a_model_takes_the_colour(c):
    assert whole_tint(c["px"]) == pytest.approx(c["tint"], abs=1e-9)


@cases("up")
def test_a_model_file_s_axis_up(c):
    assert default_up(c["file"]) == c["up"]


@cases("metres")
def test_local_metres_on_the_earth(c):
    assert list(_lla(c["east"], c["north"], c["origin"])) == pytest.approx(c["at"], abs=1e-10)


@cases("tile")
def test_the_tile_under_a_place(c):
    assert list(_xy(c["lat"], c["lon"], c["z"])) == c["xy"]


@cases("held")
def test_a_point_aimed_at_holds(c):
    """`n` samples of which `changes` moved"""
    v = np.cumsum(np.r_[0, np.ones(c["changes"]), np.zeros(max(0, c["n"] - 1 - c["changes"]))])[:c["n"]] + 1.0
    obj = {"aim": "waypoint", "picks": {"lat": {"id": "lat"}, "lon": {"id": "lon"}}}
    assert held_point(obj, lambda i: (np.arange(c["n"]), v if i == "lat" else np.ones(c["n"]))) is c["held"]


@cases("columnRef")
def test_a_column_in_an_expression(c):
    e = formula.ref(c["name"])
    assert (e, formula.column_of(e), formula.readable(f"{e} <= 3")) == (c["ref"], c["name"], f"{c['name']} <= 3")


@cases("limit")
def test_a_limit_on_one_column(c):
    got = formula.limit_of(c["name"])
    assert (list(got) if got else None) == c["limit"]


@cases("rename")
def test_a_column_under_another_name(c):
    assert formula.rename_names(c["name"], c["names"]) == c["now"]


@cases("groups")
def test_groups_of_parameter_sets(c):
    cols = {k: nums(v) for k, v in c["columns"].items()}
    ids = groups.set_ids({p: c["columns"][p] for p in c["params"]}, c["params"])
    assert ids == c["ids"]
    auto = groups.auto_masks(cols, len(ids), c["suggested"], ids)
    assert {k: np.flatnonzero(v).tolist() for k, v in auto.items()} == c["auto"]
    masks = [groups.mask({**g["group"], "source": "user"}, cols, ids) for g in c["of"]]
    assert [np.flatnonzero(m).tolist() for m in masks] == [g["sets"] for g in c["of"]]
    assert {op: np.flatnonzero(groups.combine(op, masks[0], masks[1])).tolist() for op in ("union", "intersect", "minus")} == c["firstTwo"]
