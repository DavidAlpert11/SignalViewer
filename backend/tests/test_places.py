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
    for bad in ('like(v0)', 'like(v0, v0)', 'abs("x")', 'like(v0, 3)', 'like(abs(v0), "k")'):
        with pytest.raises(FormulaError):
            parse(bad, 1)
    with pytest.raises(FormulaError, match="no kept shape"):
        evaluate('like(v0, "gone")', [(T, _signal([]))], None)
    with pytest.raises(FormulaError, match="shorter than the shape"):                        # not looked in is not "none"
        evaluate('like(v0, "k")', [(T[:50], _signal([])[:50])], None, shapes={"k": _shape()})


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


def _file(path, y, name="Vib [g]", t=T):
    path.write_text(f"Time,{name}\n" + "".join(f"{a:.2f},{'' if np.isnan(b) else f'{b:.5f}'}\n" for a, b in zip(t, y)))
    return str(path)


def _checks(folder, at_most=0, shape=None):
    f = folder / "c.json"
    f.write_text(json.dumps({"checks": [{"name": "knock", "signal": "Vib", "kind": "places", "like": "knock", "at_most": at_most}],
                             "shapes": {"knock": shape or {**_shape(), "unit": "g"}}}))
    return str(f)


def test_what_was_not_judged_never_passes(tmp_path):
    """A check of at most none: nothing to look in, a hole over the one place, another unit - "not evaluated", exit 2."""
    from signalviewer.cli import main
    holed = _signal([2000])
    holed[2050:2053] = np.nan
    cases = {"holed": _file(tmp_path / "a.csv", holed), "empty": _file(tmp_path / "b.csv", np.full(len(T), np.nan)),
             "short": _file(tmp_path / "c.csv", _signal([])[:150], t=T[:150]),
             "coarse": _file(tmp_path / "d.csv", _signal([2000])[::100], t=T[::100]),
             "volts": _file(tmp_path / "e.csv", _signal([2000]), "Vib [V]")}
    checks = _checks(tmp_path)
    said = {}
    for k, path in cases.items():
        r = run_checks(path, load_checks(checks))["results"][0]
        said[k] = r["message"]
        assert r["status"] == "error" and main(["check", path, "--checks", checks]) == 2, (k, r)
    assert "0 places" in said["holed"] and "0.03 s of missing data were not looked at" in said["holed"]
    assert "shorter than the shape" in said["short"] and "too coarse" in said["coarse"] and "do not convert" in said["volts"]
    # found anyway: more than allowed is a fail whatever was not seen
    two = _signal([2000, 4000])
    two[500:510] = np.nan
    r = run_checks(_file(tmp_path / "f.csv", two), load_checks(checks))["results"][0]
    assert r["status"] == "fail" and "not looked at" in r["message"]
    # the recording's own file, its only check not judged: said as it is, not "made for other recordings"
    (tmp_path / "c.checks.json").write_text(open(checks).read())
    assert main(["check", cases["short"]]) == 2


def test_a_worse_fault_and_another_unit_are_found(tmp_path):
    checks = load_checks(_checks(tmp_path))
    big = np.random.default_rng(0).normal(0, 0.05, len(T))
    big[2000:2200] += 10 * (_signal([1000]) - _signal([]))[1000:1200]
    r = run_checks(_file(tmp_path / "a.csv", big), checks)["results"][0]
    assert r["status"] == "fail" and "larger than the one kept: x10" in r["message"] and "1/2.5" in r["message"]
    metres = load_checks(_checks(tmp_path, shape={**_shape(), "unit": "m"}))
    feet = run_checks(_file(tmp_path / "b.csv", _signal([2000]) / 0.3048, "Vib [ft]"), metres)["results"][0]
    assert feet["status"] == "fail" and "larger" not in feet["message"], feet


def test_a_damaged_shape_is_an_error_with_its_name(tmp_path):
    from signalviewer.cli import main
    bad = _checks(tmp_path, shape={"v": [1, 2], "dt": 1})
    with pytest.raises(ChecksError, match='shape "knock"'):
        load_checks(bad)
    assert main(["check", _file(tmp_path / "a.csv", _signal([])), "--checks", bad]) == 2


def test_the_app_and_the_command_line_give_one_verdict_on_a_converted_signal(tmp_path):
    """The signal is shown in another unit: the shape is kept in the file's own values, the counts and the verdicts are
    the file's. A made signal has none to keep it in."""
    from fastapi.testclient import TestClient

    from app.main import app
    a = _file(tmp_path / "a.csv", _signal([1000, 3000]))
    c = TestClient(app)
    for r in c.get("/api/runs").json():
        c.delete(f"/api/runs/{r['id']}")
    c.post("/api/files/open", json={"paths": [a]})
    ra = next(r["id"] for r in c.get("/api/runs").json() if r["name"] == "a.csv")
    sig = f"{ra}/Vib [g]"
    assert c.post("/api/transforms", json={"specs": {sig: {"scale": 9.80665, "offset": 0, "unit": "m/s^2"}}}).status_code == 200
    got = c.post("/api/places", json={"sig": sig, "a": 10, "b": 11.99}).json()
    assert got["shape"]["unit"] == "g" and max(got["shape"]["v"]) < 10 and len(got["places"]) >= 2
    body = {"kind": "like", "like": {"name": "knock", "signal": "Vib [g]", "at_most": 1}, "shape": {**got["shape"], "r": 0.75}}
    assert c.post(f"/api/runs/{ra}/beside", json=body).status_code == 200
    app_says = c.get(f"/api/runs/{ra}/checks-file").json()["results"][0]
    cli_says = run_checks(a, load_checks(str(tmp_path / "checks.json")))["results"][0]
    assert (app_says["status"], app_says["value"]) == (cli_says["status"], cli_says["value"]) == ("fail", 2)
    cond = c.post("/api/conditions/eval", json={"text": 'like({Vib [g]}, "knock")', "shapes": {"knock": body["shape"]}}).json()
    assert cond["results"][ra]["count"] == 2
    made = c.post("/api/derived", json={"op": "expr", "sources": [sig], "params": {"expr": "v0 * 2"}, "name": "twice"})
    assert made.status_code == 200, made.text
    assert c.post("/api/places", json={"sig": "derived/twice", "a": 10, "b": 11.99}).json() == {"code": "made"}
    said = c.post("/api/conditions/eval", json={"text": 'like({twice}, "knock")', "shapes": {"knock": body["shape"]}}).json()
    assert "made by a formula" in said["results"][ra]["error"]
    for r in c.get("/api/runs").json():
        c.delete(f"/api/runs/{r['id']}")


def test_the_count_is_of_all_the_list_is_capped_and_upside_down_is_counted_apart(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    y = _signal([500, 1500, 3000, 4500])
    y[3800:4000] -= (_signal([1000]) - _signal([]))[1000:1200]                 # one upside down
    a = _file(tmp_path / "a.csv", y)
    c = TestClient(app)
    for r in c.get("/api/runs").json():
        c.delete(f"/api/runs/{r['id']}")
    c.post("/api/files/open", json={"paths": [a]})
    ra = next(r["id"] for r in c.get("/api/runs").json() if r["name"] == "a.csv")
    sig = f"{ra}/Vib [g]"
    whole = c.post("/api/places", json={"sig": sig, "a": 5, "b": 6.99}).json()
    alike = sum(p["r"] >= 0.75 for p in whole["places"][1:])
    assert alike >= 3
    monkeypatch.setattr(sh, "MAX_PLACES", 2)
    got = c.post("/api/places", json={"sig": sig, "a": 5, "b": 6.99}).json()
    assert len(got["places"]) == 3 and got["places"][0]["self"]                # the marked one and the 2 most alike
    assert sum(got["counts"][ra][25:]) == alike                                # r >= 0.75: all of them counted
    assert got["counts"] == whole["counts"]
    # the loosest is looked for, so that the slider can go there
    assert c.post("/api/places", json={"sig": sig, "a": 5, "b": 6.99, "shape": {**got["shape"], "r": 0.95}}).json()["counts"] == got["counts"]
    up = c.post("/api/places/upside", json={"sig": sig, "a": 5, "b": 6.99, "shape": got["shape"]}).json()
    assert sum(up["counts"][ra][25:]) >= 1
    # the recording has a checks file of its own: the kept check goes into it too (it wins over the folder's)
    own = tmp_path / "a.checks.json"
    own.write_text(json.dumps({"checks": [{"signal": "Vib", "hi": 100}]}))
    body = {"kind": "like", "like": {"name": "knock", "signal": "Vib [g]", "at_most": 0}, "shape": got["shape"]}
    assert c.post(f"/api/runs/{ra}/beside", json=body).json()["files"] == [str(own), str(tmp_path / "checks.json")]
    assert "knock" in json.loads(own.read_text())["shapes"]
    assert c.post(f"/api/runs/{ra}/beside", json={"kind": "like", "drop": "knock", "dry": True}).json()["files"] == [str(own), str(tmp_path / "checks.json")]
    assert "knock" in json.loads(own.read_text())["shapes"]                    # asked, not done
    for r in c.get("/api/runs").json():
        c.delete(f"/api/runs/{r['id']}")


def test_like_in_a_report_made_by_the_command_line(tmp_path):
    from signalviewer.cli import main
    a = _file(tmp_path / "a.csv", _signal([1000, 3000]))
    (tmp_path / "checks.json").write_text(open(_checks(tmp_path, at_most=5)).read())
    doc = tmp_path / "r.md"
    doc.write_text('# R\n\n[[stretches like({Vib [g]}, "knock"); Vib]]\n')
    assert main(["report", a, "--doc", str(doc), "--out", str(tmp_path / "r.html")]) == 0
    said = (tmp_path / "r.html").read_text(encoding="utf-8")
    assert "no kept shape" not in said and "2 stretches" in said, said[said.find("knock") - 300:][:600]


def test_the_search_is_made_at_the_loosest_and_my_conditions_keep_their_shapes(tmp_path):
    """The slider can only filter what was looked for; a condition saved to My conditions takes its shape along."""
    from fastapi.testclient import TestClient

    from app.main import app
    from app.routes.analysis import _clean_conditions
    y = _signal([1000])
    u = np.linspace(0, 1, 200)
    y[3000:3200] += 8 * np.sin(2 * np.pi * 2.5 * u) * np.exp(-2.5 * u) + np.random.default_rng(3).normal(0, 3.5, 200)
    c = TestClient(app)
    for r in c.get("/api/runs").json():
        c.delete(f"/api/runs/{r['id']}")
    c.post("/api/files/open", json={"paths": [_file(tmp_path / "a.csv", y)]})
    ra = next(r["id"] for r in c.get("/api/runs").json() if r["name"] == "a.csv")
    got = c.post("/api/places", json={"sig": f"{ra}/Vib [g]", "a": 10, "b": 11.99}).json()
    assert [p for p in got["places"] if round(p["a"]) == 30 and p["r"] < 0.75], got["places"]
    for r in c.get("/api/runs").json():
        c.delete(f"/api/runs/{r['id']}")
    kept = _clean_conditions([{"name": "k", "text": 'like({x}, "k")', "shapes": {"k": _shape()}}])
    assert kept[0]["shapes"] == {"k": _shape()}
