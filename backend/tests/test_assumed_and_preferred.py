"""T2.10: the value a working assumption is taken to have and the value of an input rather taken - in the study's schema
(both copies the same), and with their column when it is renamed or taken out."""
import json
import os

import jsonschema
import pytest

from svcore import study_edit as se

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
SCHEMAS = [os.path.join(ROOT, *p) for p in (("docs", "dev", "study.schema.json"), ("backend", "svcore", "study.schema.json"))]


def _study():
    d = se.apply(se.new_study("s"), [{"do": "add", "name": "gain", "role": "param", "values": "0.6, 1"},
                                     {"do": "add", "name": "payload", "role": "assume", "values": "80, 100, 120"}])
    d.update(prefer={"gain": 1}, assumed={"payload": 100})
    return d


@pytest.mark.parametrize("path", SCHEMAS)
def test_the_schema_knows_them(path):
    with open(path, encoding="utf-8") as f:
        schema = json.load(f)
    jsonschema.validate(_study(), schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**_study(), "assumed": {"payload": [100, 80]}}, schema)


def test_they_follow_their_column():
    d = se.apply(_study(), [{"do": "rename", "name": "gain", "to": "k"}, {"do": "rename", "name": "payload", "to": "mass"}])
    assert d["prefer"] == {"k": 1} and d["assumed"] == {"mass": 100}
    d = se.apply(d, [{"do": "remove", "name": "k"}, {"do": "remove", "name": "mass"}])
    assert "prefer" not in d and "assumed" not in d
