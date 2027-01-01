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


EXAMPLE = __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


def _example():
    st = Store()
    st.open_file(EXAMPLE)
    rid = list(st.runs)[0]
    return st, rid, [{"id": o["name"], "name": o["name"], "run": rid, "cls": o["cls"], "kind": "aircraft", "color": "#1F6FC5", **{k: o["picks"][k]["id"] for k in ("lat", "lon", "alt")}}
                     for o in detect_objects(st, [rid]) if o.get("cls") in ("truth", "navigation")]


def test_the_route_says_the_gaps_and_where_there_was_no_receiver(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.routes import heights
    st, rid, objs = _example()
    monkeypatch.setattr(heights, "store", st)
    with TestClient(app, base_url="http://127.0.0.1") as c:
        ask = lambda **k: c.post("/api/track_gaps", json={"objects": objs, "reference": "6dof", "compared": "ins", **k})       # noqa: E731
        r = ask().json()
        assert [(g["id"], g["of"], round(g["d"], 1), round(g["t"], 1)) for g in r["gaps"]] == [("ins", "6dof", 25.8, 199.9), ("ekf", "6dof", 10.3, 117.0)]
        assert set(r["lost"]) == {"ins", "ekf"} and [[round(v, 1) for v in s] for s in r["lost"]["ins"]] == [[59.9, 64.0]]
        assert ask(objects=objs[:1]).json() == {"gaps": [], "lost": {}}                # one track: nothing
        assert ask(objects=[{**objs[0], "lat": "gone/x", "run": "gone"}, objs[1]]).status_code == 200      # (its file was closed meanwhile)


def test_the_reports_map_says_it_in_the_maps_words():
    from app import scene3d
    st, rid, objs = _example()
    for lang, said in (("en", "Largest gap: ins 25.8 m from 6dof, at 199.9 s · ekf 10.3 m from 6dof, at 117 s"), ("he", "הפער הגדול ביותר: ins 25.8 מ׳ מ־6dof, ב־199.9 שנ׳")):
        sd = scene3d.scene_data(st, {"lang": lang, "scene": {"objects": objs, "primary": "6dof", "secondary": "ins"}, "geo": {}})
        assert __import__("gap_words").plain(sd["gap"]["text"]).startswith(said) and sd["gap"]["t"] == pytest.approx(199.9)
        by = {o["name"]: o for o in sd["objects"]}
        assert [q["text"] for q in sd["said"] if q["kind"] == "lost"] == [["no GNSS, 4 s" if lang == "en" else "בלי GNSS, 4 שנ׳"]]
        assert by["ins"]["lost"] and not by["6dof"]["lost"]
        a, b = (np.array([np.interp(199.9, by[n]["t"], by[n][k]) for k in "en"]) for n in ("6dof", "ins"))
        assert np.hypot(*(a - b)) == pytest.approx(25.8, abs=0.3) and np.hypot(*(b - sd["gap"]["at"][:2])) < 0.3
        page = scene3d.build_html(sd, lang=lang, fallback_png=b"\x89PNG")
        assert '"gap":{"text":' in page or '"gap": {"text"' in page
    alone = scene3d.scene_data(st, {"scene": {"objects": objs[:1]}, "geo": {}})
    assert alone["gap"] is None


def test_a_reference_too_sparse_is_said_as_that(tmp_path):
    from svcore import track_gap
    t = np.r_[np.linspace(0, 20, 400), np.linspace(21, 200, 100)]
    way = lambda t, off=0.0: [t, 32 + (300 * np.sin(t / 20) + off) / M, 35 + 300 * np.cos(t / 20) / M]      # noqa: E731
    q = track_gap.gaps({"obj": {"name": "r"}, "track": way(t), "kind": "truth", "why": None}, [({"name": "n"}, way(np.arange(0, 200, 0.1), 3.0))])[0]
    assert q["sparse"] and q["shared"] == pytest.approx(0.1, abs=0.02)
    half = track_gap.gaps({"obj": {"name": "r"}, "track": way(np.arange(0, 100, 0.1)), "kind": "truth", "why": None}, [({"name": "n"}, way(np.arange(0, 200, 0.1), 3.0))])[0]
    assert not half["sparse"] and half["shared"] == pytest.approx(0.5, abs=0.02)
