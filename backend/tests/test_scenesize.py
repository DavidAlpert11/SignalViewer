"""INS-L: the size of a 3D scene and of what is drawn in it - the same cases as the app's (frontend/src/sceneSize.test.ts)."""
import json
import os

import pytest

from svcore.scenesize import pole_of, reach_of, scene_size, stands_still

DOC = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "tests", "data", "scene_size_cases.json"), encoding="utf-8"))


@pytest.mark.parametrize("c", DOC["cases"], ids=[c["name"] for c in DOC["cases"]])
def test_same_as_the_app(c):
    size = scene_size(c["tracks"], c["places"])
    assert size == pytest.approx(c["expect"]["size"], abs=0.05)
    assert pole_of(size) == pytest.approx(c["expect"]["pole"], abs=0.005) and reach_of(c["own"], size, c.get("stated")) == pytest.approx(c["expect"]["reach"], abs=0.005)


def test_a_model_is_never_larger_than_its_scene_allows():
    for size in (3.0, 30.0, 300.0, 3e5):
        assert 2 * reach_of(8.0, size) <= max(size / 20, 0) + 1e-9 and pole_of(size) <= 30


@pytest.mark.parametrize("c", DOC["still"], ids=[c["name"] for c in DOC["still"]])
def test_what_stands_still_as_the_app_says(c):
    assert stands_still(c) is c["expect"]
