"""Where else, through the app (flagship 3): the search over the open files, like() in a condition, a check of places like a
shape - the app, a checks file and the command line, and undoing it."""
import json

import numpy as np
import pytest

from app.checks import NEWER, ChecksError, load_checks, run_checks
from svcore import requirements as req
from svcore import shape as sh
from svcore.conditions import evaluate_condition, names_in
from svcore.formula import FormulaError, evaluate, parse

T = np.arange(6000) * 0.01


def _signal(at, seed=0):
    y = np.random.default_rng(seed).normal(0, 0.05, len(T))
    u = np.linspace(0, 1, 200)
    for k in at:
        y[k:k + 200] += 8 * np.sin(2 * np.pi * 2.5 * u) * np.exp(-2.5 * u)
    return y


def _csv(path, y):
    path.write_text("Time,Vib,Mode\n" + "".join(f"{a:.2f},{b:.5f},{int(a // 20)}\n" for a, b in zip(T, y)))
    return str(path)


def _shape():
    return {**sh.make(T, _signal([1000]), 10.0, 11.99), "r": 0.75}


def test_like_gives_stretches_through_the_conditions():
    y = _signal([1000, 3000])
    got = evaluate_condition('like({Vib}, "a knock 2")', {"Vib": (T, y)}.get, lambda n: None, None, shapes={"a knock 2": _shape()})
    assert got["count"] == 2 and got["intervals"][0] == pytest.approx([10, 11.99], abs=0.05)
    assert names_in('like(Vib, "Mode Speed")') == ["Vib"]                    # the words in quotes are no signals
    both = evaluate_condition('like(Vib, "k") and t > 20', {"Vib": (T, y)}.get, lambda n: None, None, shapes={"k": _shape()})
    assert both["count"] == 1


def test_like_says_what_is_wrong():
    for bad in ('like(v0)', 'like(v0, v0)', 'abs("x")', 'like(v0, 3)'):
        with pytest.raises(FormulaError):
            parse(bad, 1)
    with pytest.raises(FormulaError, match="no kept shape"):
        evaluate('like(v0, "gone")', [(T, _signal([]))], None)
    assert not evaluate('like(v0, "k")', [(T[:50], _signal([])[:50])], None, shapes={"k": _shape()})[1].any()      # a short file has none


def test_places_is_a_requirement():
    y, s = _signal([1000, 3000]), _shape()
    none = req.places(T, y, s, "knock", at_most=0)
    assert not none["pass"] and none["value"] == 2 and none["at"] == pytest.approx(10, abs=0.05)
    assert '2 places like "knock" (at most 0)' in none["message"] and "%" not in none["message"]
    assert req.places(T, y, s, "knock", at_most=2)["pass"] and not req.places(T, y, s, "knock", at_least=3)["pass"]
    assert "at_most" in req.validate({"signal": "x", "kind": "places", "like": "k"})


def test_a_checks_file_by_hand_and_one_without_its_shape(tmp_path):
    f = tmp_path / "checks.json"
    f.write_text(json.dumps({"checks": [{"signal": "Vib", "kind": "places", "like": "knock", "at_most": 0}], "shapes": {"knock": _shape()}}))
    r = run_checks(_csv(tmp_path / "a.csv", _signal([2000])), load_checks(str(f)))["results"][0]
    assert r["status"] == "fail" and r["value"] == 1 and r["first"] == pytest.approx(20, abs=0.05)
    f.write_text(json.dumps({"checks": [{"signal": "Vib", "kind": "places", "like": "knock", "at_most": 0}]}))
    with pytest.raises(ChecksError, match="no shape named"):
        load_checks(str(f))


def test_search_keep_check_and_undo(tmp_path):
    """The whole way in the app: found in both open files (the marked one first), kept as a check beside them, the next
    recording judged by it in the command line, and taken out again."""
    from fastapi.testclient import TestClient

    from app.main import app
    from signalviewer.cli import main
    a, b = _csv(tmp_path / "a.csv", _signal([1000, 3000])), _csv(tmp_path / "b.csv", _signal([500], 1))
    c = TestClient(app)
    for r in c.get("/api/runs").json():
        c.delete(f"/api/runs/{r['id']}")
    assert c.post("/api/files/open", json={"paths": [a, b]}).status_code == 200
    ra, rb = [r["id"] for r in c.get("/api/runs").json() if r["name"] in ("a.csv", "b.csv")]
    got = c.post("/api/places", json={"sig": f"{ra}/Vib", "a": 10, "b": 11.99}).json()
    places = got["places"]
    assert places[0]["self"] and places[0]["rid"] == ra and places[0]["a"] == pytest.approx(10, abs=0.05)
    assert sorted((p["rid"] == rb, round(p["a"])) for p in places if p["r"] >= 0.75) == [(False, 10), (False, 30), (True, 5)]
    assert c.post("/api/places", json={"sig": f"{ra}/Mode", "a": 1, "b": 30}).json().get("code") in ("state", "flat")
    assert c.post("/api/places", json={"sig": f"{ra}/Vib", "a": 1, "b": 1.02}).json() == {"code": "short"}

    cond = c.post("/api/conditions/eval", json={"text": 'like({Vib}, "knock")', "shapes": {"knock": {**got["shape"], "r": 0.75}}}).json()["results"]
    assert cond[ra]["count"] == 2 and cond[rb]["count"] == 1

    body = {"kind": "like", "like": {"name": "knock", "signal": "Vib", "at_most": 0}, "shape": {**got["shape"], "r": 0.75}}
    kept = c.post(f"/api/runs/{ra}/beside", json=body).json()
    near = tmp_path / "checks.json"
    assert kept["files"] == [str(near)]
    again = c.post(f"/api/runs/{ra}/beside", json=body)
    assert again.status_code == 400 and "another name" in again.json()["detail"]
    doc = json.loads(near.read_text())
    assert "kind" not in doc["checks"][0] and doc["checks"][0]["during"]["state"] == NEWER
    assert c.get(f"/api/runs/{rb}/checks-file").json()["results"][0]["status"] == "fail"
    nxt = _csv(tmp_path / "next.csv", _signal([], 2))
    assert main(["check", nxt]) == 0 and main(["check", a]) == 1

    assert c.post(f"/api/runs/{ra}/beside", json={"kind": "like", "drop": "knock"}).json()["files"] == [str(near)]
    assert not near.exists()
    near.write_text(json.dumps({"checks": [{"signal": "Vib", "hi": 100}]}))
    c.post(f"/api/runs/{ra}/beside", json=body)
    c.post(f"/api/runs/{ra}/beside", json={"kind": "like", "drop": "knock"})
    assert json.loads(near.read_text()) == {"checks": [{"signal": "Vib", "hi": 100}]}
    for r in c.get("/api/runs").json():
        c.delete(f"/api/runs/{r['id']}")
