"""CO-1 (owner, 2026-12-23): the order the user gave the columns (`column_order`) is kept with the study and is the
order of the command's pairs - and of nothing else; a scenario column with no values yet does not empty the others."""
import json
import os

import pytest

from svcore import launcher as L
from svcore import loop, scenarios
from svcore import study as studies

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


def _study(tmp, name, order=None, rename=None, wind=(0, 5), params=None, pick=True, **scen):
    d = {"version": 1, "name": "o", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                "roles": {"wind": "scenario", "miss": "output", **{k: "scenario" for k in scen}},
                                                **({"rename": rename} if rename else {}), "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": "az"}, {"name": "dist"}],
         "search": {"params": params or {"az": {"text": "1, 2"}, "dist": {"text": "3, 4"}}},
         "start": {"grid": 2, "scenarios": {"T1": {"wind": list(wind), **scen}}, **({"pick": {"how": "all"}} if pick else {})},
         "launcher": {"submit": ["prog", "{{param_count}}", "{{param_pairs}}"], "submit_mode": "run"}}
    if order is not None:
        d["column_order"] = order
    p = tmp / f"{name}.svstudy.json"
    p.write_text(json.dumps(d))
    return studies.load(str(p))


def _round(s):
    loop.start_round(s)
    return s.history[0].proposals


@pytest.mark.parametrize("order,pairs", [
    (None, ["az", "dist", "wind"]),
    (["wind", "miss", "dist", "az"], ["wind", "dist", "az"]),
    (["dist", "gone"], ["dist", "az", "wind"]),                       # the names it does not list: after, as without it
    ("wind", ["az", "dist", "wind"]),                                 # not a list: as without it
])
def test_the_pairs_go_in_the_users_order(tmp_path, order, pairs):
    s = _study(tmp_path, "a", order)
    p = _round(s)[0]
    assert L.param_pairs(s, p)[::2] == pairs


def test_only_the_pairs_change(tmp_path):
    plain, mine = _round(_study(tmp_path, "a")), _round(_study(tmp_path, "b", ["wind", "dist", "az"]))
    assert [(p.run_id, p.values) for p in plain] == [(p.run_id, p.values) for p in mine]


def test_a_tables_own_name_goes_by_the_studys(tmp_path):
    s = _study(tmp_path, "a", ["wind", "dist", "az"], rename={"distance_m": "dist"})
    p = _round(s)[0]
    assert L.pair_columns(s, p) == [("wind", "wind"), ("distance_m", "dist"), ("az", "az")]


def test_it_is_kept_through_load_and_save_and_fits_the_schema(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    s = _study(tmp_path, "a", ["wind", "az"])
    studies.save(s)
    with open(tmp_path / "a.svstudy.json", encoding="utf-8") as f:
        back = json.load(f)
    assert back["column_order"] == ["wind", "az"]
    with open(os.path.join(ROOT, "docs", "dev", "study.schema.json"), encoding="utf-8") as f:
        jsonschema.validate(back, json.load(f))
    assert "column_order" not in studies.to_dict(_study(tmp_path, "b"))


def test_a_scenario_with_no_values_is_left_out_alone(tmp_path):
    s = _study(tmp_path, "a", gust=[])
    assert scenarios.per_point(s) == 2
    got = sorted((float(p.values["az"]), float(p.values["dist"]), float(p.values["wind"])) for p in _round(s))
    assert got == [(a, d, w) for a in (1, 2) for d in (3, 4) for w in (0, 5)]
    assert all(set(p.values) == {"az", "dist", "wind"} for p in s.history[0].proposals)


def test_a_start_grid_of_typed_lists_has_sets_to_run(tmp_path):
    """Found with it: lists with no bounds (as Columns writes "10, 20") were held to 0..1 - round 1 had no set."""
    s = _study(tmp_path, "a", pick=False, params={"az": {"values": [10, 20], "text": "10, 20"}, "dist": {"values": [1000, 1500], "text": "1000, 1500"}})
    _round(s)
    assert sorted({(float(p.values["az"]), float(p.values["dist"])) for p in s.history[0].proposals}) == \
        [(10, 1000), (10, 1500), (20, 1000), (20, 1500)]
