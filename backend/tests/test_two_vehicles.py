"""What the run's line, the chain and the map say of one recording is one thing: a sample that stands alone is said beside the gap (svcore/wild.py), and
in a recording of two vehicles each solution is measured from its own (svcore/reference.py own_reference)."""
import numpy as np
import pytest

from app import gap_seen, run_nav
from app.departures import departures
from app.reportparts import detect_objects
from app.reportparts_chain import run_chain
from app.run_gaps import channels
from app.store import Store

M = 111_194.93
T = np.arange(0, 300, 0.2)
GAP = {"lead": 30.0, "wing": 4.0}


def _open(tmp_path, truth=True, wild=False, names=("lead.{}", "wing.{}"), receivers=True):
    rng = np.random.default_rng(4)
    n, e, c = 300 * np.sin(T / 20), 300 * np.cos(T / 20), {"Time": T}
    for k, who in enumerate(names):
        off = list(GAP.values())[k] * np.exp(-((T - 150 - 40 * k) / 12) ** 2)
        tracks = {"nav": (off, 0), "gps": (rng.normal(0, 1, len(T)), rng.normal(0, 1, len(T)))} if receivers else {"nav": (off, 0)}
        if truth:
            tracks["truth"] = (0, 0)
        for kind, (dn, de) in tracks.items():
            kind = who.format(kind)
            c[f"{kind}.lat [deg]"] = 32 + (n + 2000 * k + dn) / M
            c[f"{kind}.lon [deg]"] = 35 + (e + de) / M / np.cos(np.radians(32))
    if wild:
        c[names[0].format("nav") + ".lat [deg]"][500] += 800 / M
    p = tmp_path / "two.csv"
    np.savetxt(p, np.c_[tuple(c.values())], delimiter=",", header=",".join(c), comments="", fmt="%.9f")
    st = Store()
    st.open_file(str(p))
    return st, list(st.runs)[0]


def _map(st, rid):
    ask = [{"id": "o%d" % i, "name": o["name"], "run": rid, "cls": o["cls"], **{k: o["picks"][k]["id"] for k in ("lat", "lon")}} for i, o in enumerate(detect_objects(st, [rid]))]
    name = {o["id"]: o["name"] for o in ask}
    return {name[g["id"]]: (name[g["of"]], g["d"], g["t"], [name[f["of"]] for f in g["far"]]) for g in gap_seen.seen(st, ask, ask[0]["id"])}


@pytest.mark.parametrize("names", [("lead.{}", "wing.{}"), ("{}", "{}2")])                # by their names; where they have none, by where they are
def test_each_solution_against_the_truth_of_its_own_vehicle(tmp_path, names):
    st, rid = _open(tmp_path, names=names)
    a = run_nav.navigation(st, rid)
    run = {n["name"]: (n.get("of") or a["ref"], n["max"], n["t"], [f["of"] for f in n["far"]]) for n in a["nav"]}
    assert run == _map(st, rid)
    x, y = (k.format("nav") for k in names)
    assert run[x][0] == names[0].format("truth") and run[x][1] == pytest.approx(30, abs=0.1) and run[y][0] == names[1].format("truth") and run[y][1] == pytest.approx(4, abs=0.1)
    assert "own vehicle" in a["said"]["against"] and "הכלי שלו" in run_nav.navigation(st, rid, "he")["said"]["against"]
    assert {c["words"]["r"].strip("\u2068\u2069") for c in channels(st, rid)[1] if c["id"] == "nav:" + y} == {names[1].format("truth")}
    for el in [e for s in ("sensors", "navigation") for e in run_chain(st, rid)["stages"][s]["elements"]]:
        assert max([abs(v) for v in (el["numbers"].get("posMax"), el["numbers"].get("rms"), el["numbers"].get("bias")) if v is not None] or [0]) < 40, el["element"]
    assert not any("20" + d in q["head"] for q in departures(st, rid)["items"] for d in "0123")


def test_with_no_truth_each_against_its_own_receiver(tmp_path):
    st, rid = _open(tmp_path, truth=False)
    a = run_nav.navigation(st, rid)
    assert {n["name"]: n.get("of") or a["ref"] for n in a["nav"]} == {"lead.nav": "lead.gps", "wing.nav": "wing.gps"} and max(n["max"] for n in a["nav"]) < 40
    assert "not the truth" in a["said"]["against"]


def test_what_a_person_chose_is_what_all_are_compared_with(tmp_path, monkeypatch):
    st, rid = _open(tmp_path)
    monkeypatch.setattr(run_nav, "reference_of", lambda *_a: "lead.truth")
    a = run_nav.navigation(st, rid)
    assert a["ref"] == "lead.truth" and not any(n.get("of") for n in a["nav"]) and a["nav"][0]["max"] > 1900


def test_a_sample_alone_is_said_by_the_run_as_by_the_map(tmp_path):
    st, rid = _open(tmp_path, wild=True, names=("{}",))
    a = run_nav.navigation(st, rid)
    n = a["nav"][0]
    assert n["max"] == pytest.approx(30, abs=0.1) and [(f["of"], f["n"], round(f["t"])) for f in n["far"]] == [("nav", 1, 100)]
    assert _map(st, rid)["nav"] == ("truth", n["max"], n["t"], ["nav"])
    assert "One sample of \u2068nav\u2069 stands alone, 798 m off, at 100.0 s." in a["said"]["head"] and "stands alone" not in a["said"]["short"]
    assert "עומדת לבדה" in run_nav.navigation(st, rid, "he")["said"]["head"]
    it = next(q for q in departures(st, rid)["items"] if q["kind"] == "nav")
    assert "29.9" in it["head"] and any("stands alone" in x for x in it["more"])


def test_solutions_alone_too(tmp_path):
    from svcore import reference as rf
    tr = lambda off: [T, 32 + (300 * np.sin(T / 20) + off) / M, 35 + 300 * np.cos(T / 20) / M]                # noqa: E731
    b = tr(3 * np.sin(T / 9))
    b[1][700] += 900 / M
    g = rf.together([({"name": "a"}, tr(0)), ({"name": "b"}, b)])
    assert g["max"] < 4 and [(f["of"], round(f["d"])) for f in g["far"]] == [("b", 898)]
