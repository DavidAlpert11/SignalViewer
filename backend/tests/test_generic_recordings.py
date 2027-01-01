"""GEN (owner, 2026-12-25): "the wow must come from generic recordings too - full ones and ones with parts missing, different
kinds of files". Small recordings of a plane, a car, a missile and a bench with one planted fault, made by tools/recordings (the
measure over the whole matrix and other seeds: tools/recordings/measure.py): the fault is the first line, whatever is recorded and
whatever the names; a healthy run says nothing stands out; the same content says the same in every kind of file."""
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

from app.departures import departures, front, text_of
from app.reportparts import _chain_files
from app.reportparts_chain import run_chain
from app.store import Store

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
import make  # noqa: E402
import sim  # noqa: E402
import variants  # noqa: E402

D = np.degrees


def plain(s):
    return re.sub("[\u2066-\u2069]|\\*\\*", "", str(s))


def _look(path, lang="en"):
    s = Store()
    rid = s.open_file(str(path)).id
    chain = run_chain(s, rid, None, lang) if _chain_files(s, [rid]) else None
    d = departures(s, rid, lang, chain)
    return [plain(text_of(q, lang)) for q in d["items"]], chain, {k: v if isinstance(v, (list, dict)) else plain(v) for k, v in front(s, rid, lang, chain).items()}


def _write(tmp_path, df, name="a.csv", head=""):
    p = tmp_path / name
    p.write_bytes((head + df.to_csv(index=False, float_format="%.6f", lineterminator="\n")).encode("utf-8"))
    return p


@pytest.fixture(scope="module")
def way():
    """One plane, four ways it goes wrong - flown once."""
    wps = [(900, 0, 90), (1300, 700, 115), (700, 1300, 115), (-100, 1100, 95)]
    fly = lambda **k: sim.fixed_wing(wps, T=130, seed=5, **k)                               # noqa: E731
    ok = fly()
    t0 = make.turn(ok, "roll_c", 2, .3, 4)
    return {"ok": ok, "stuck": (fly(fault=("ail_stuck", *t0)), t0), "slow": (fly(fault=("ele_rate", 60)), 60), "engine": (fly(fault=("engine", 78)), 78)}


def _loops(s, ref="_ref", names=None):
    c = {"t": s["t"]}
    for k, x in (("fcs.roll", "roll"), ("fcs.pitch", "pitch"), ("fcs.p", "p"), ("act.aileron", "da"), ("act.elevator", "de")):
        n = (names or {}).get(k, k)
        c[n + ref], c[(names or {}).get(k + "=", n)] = D(s[x + "_c"]), D(s[x])
    return pd.DataFrame(c)


def test_a_healthy_run_says_nothing_stands_out(tmp_path, way):
    s = way["ok"]
    items, chain, f = _look(_write(tmp_path, make.full_fw(s, make.nav(s, 11), make.gnss(s, 12), make.dots)))
    assert items == [] and f["none"] == "Nothing stands out." and f["lines"] == []
    assert "in the air" in f["note"] and "before waypoint" in f["note"]                     # it ended on its way: said, and no waypoint missed
    assert chain["answer"]["heights"]["ref"] == "home" and "drawn as above the place where it began" in f["note"] and "under the ground" not in f["note"]
    assert not [e["label"] for st in chain["stages"].values() for e in st["elements"] if e["status"] == "error"]


def test_a_track_is_never_drawn_under_the_ground():
    """Heights that begin at the place, where the ground is 600 m over the sea: read as above the start, and said; a car's
    are on the ground; heights above the sea stay."""
    from app import basemap
    from app.heightprofile import heights_read
    if not basemap.available():
        pytest.skip("no ground heights here")
    t = np.arange(0, 100, 0.5)
    lat, lon = 47.3921 + t * 1e-5, 9.6512 + t * 1e-5
    g = float(np.asarray(basemap.ground_at(lat[:1], lon[:1], fetch=False))[0])
    assert g > 300
    h = heights_read(t, lat, lon, 60 + 0.1 * t)
    assert h["ref"] == "home" and h["under"] == pytest.approx(g - 65, abs=60) and h["base"] == pytest.approx(g, abs=1)
    assert heights_read(t, lat, lon, 60 + 0 * t, "vehicle")["ref"] == "ground"
    assert heights_read(t, lat, lon, g + 80 + 0.1 * t)["ref"] == "msl"
    assert heights_read(t, 0 * t, 0 * t, t)["ref"] == "msl"


def test_heights_that_begin_at_zero_where_the_ground_is_far_under_the_sea():
    """Beside the Kinneret, 210 m under the sea: a flight whose heights begin at 0 did not begin 210 m over the lake (M1: the GNC example opened as a
    plain file was drawn there, "363 m above the ground" beside a plot that says 150). Read as above the start; every other beginning stays."""
    from app import basemap
    from app.heightprofile import heights_read
    if not basemap.available():
        pytest.skip("no ground heights here")
    t = np.arange(0, 100, 0.5)
    lat, lon = 32.80 + t * 1e-5, 35.60 + 0 * t
    g = float(np.asarray(basemap.ground_at(lat[:1], lon[:1], fetch=False))[0])
    assert g < -200
    up = np.minimum(1.5 * t, 100)
    for first in (0.3, -2.0, 4.9):
        h = heights_read(t, lat, lon, first + up)
        assert h["ref"] == "home" and h["guess"] is True and h["under"] == 0 and h["base"] == pytest.approx(g, abs=1), first
    for first in (8.0, 120.0, g, g + 3):                       # begins higher, or at the lake's own height: above the sea, as written
        assert heights_read(t, lat, lon, first + up)["ref"] == "msl", first
    assert heights_read(t, 31.9 + 0 * t, 34.3 + 0 * t, 0.3 + up)["ref"] == "msl"      # over the open sea the two are one, and nothing is changed


LOW = [("the Kinneret", 32.80, 35.60), ("the Dead Sea", 31.50, 35.48)]


@pytest.mark.parametrize("name,lat0,lon0", LOW)
def test_heights_above_the_sea_that_pass_zero_there_stay_above_the_sea(name, lat0, lon0):
    """The reviewer's flights (2027-01-01): read as above the start they went under the ground, and the track, its curtain and its height went with them."""
    from app import basemap
    from app.heightprofile import heights_read
    t = np.arange(0, 600, 1.0)
    lat, lon = lat0 + t * 1e-5, np.full(600, lon0)
    g, up = np.asarray(basemap.ground_at(lat, lon, fetch=False), dtype=float), np.clip(np.minimum(t / 3, (600 - t) / 3), 0, 100)
    sea = {"zeros before the first fix": np.where(t < 5, 0, g + up), "one zero": np.where(t < 1, 0, g + up), "zeros, then in the air": np.where(t < 5, 0, 300 + up),
           "a cruise at 3 m": 3 + 5 * np.sin(t / 50), "round 2 m, 20 up and down": 2 + 20 * np.sin(t / 60), "from 3 m down to the ground": 3 + (g - 3) * np.clip(t / 400, 0, 1)}
    for what, a in sea.items():
        h = heights_read(t, lat, lon, a)
        assert h["ref"] == "msl" and not h.get("guess"), (name, what, h)
    for low in (np.where(t > 580, -8, up), up - 14 * (t > 560)):      # a barometer that drifted by the landing: still above the start
        h = heights_read(t, lat, lon, low)
        assert h["ref"] == "home" and h["guess"] is True, (name, h)
    h = heights_read(t, lat, lon, up)                          # what is left is read so, and said to be a guess
    assert h["ref"] == "home" and h["guess"] is True


def test_control_and_actuators_alone(tmp_path, way):
    """07 and 08: no place in the recording - each stage it has is judged by itself, what it has not is said."""
    s, t0 = way["stuck"]
    items, chain, f = _look(_write(tmp_path, _loops(s)))
    assert set(chain["stages"]) >= {"control", "actuators"}
    assert items[0].startswith("act.aileron stopped moving and stood at") and "%.1f" % t0[0] in items[0]
    assert f["absent"] == "Not in this recording: a physics model, sensors, navigation, guidance." and "act.aileron" in plain(f["stages"]["actuators"]["head"])
    s, t = way["slow"]
    items, _c, _f = _look(_write(tmp_path, _loops(s), "b.csv"))
    assert items[0].startswith("act.elevator moved no faster than 20") and len(items) == 1
    # the same recording in German, a word for the answer too; and in Hebrew
    de = {"fcs.roll": "Rollwinkel", "fcs.pitch": "Nickwinkel", "fcs.p": "Rollrate", "act.aileron": "Querruder", "act.elevator": "Hoehenruder"}
    s, t0 = way["stuck"]
    items, chain, _f = _look(_write(tmp_path, _loops(s, "_Soll_deg", {**de, **{k + "=": v + "_Ist_deg" for k, v in de.items()}}), "c.csv"))
    assert chain and items[0].startswith("Querruder_Ist_deg stopped moving")
    he = {"fcs.roll": "בקרה.גלגול", "fcs.pitch": "בקרה.עלרוד", "fcs.p": "בקרה.קצב_גלגול", "act.aileron": "הגאים.מאזנות", "act.elevator": "הגאים.הגה_גובה"}
    items, chain, _f = _look(_write(tmp_path, _loops(s, "_פקודה", he), "d.csv"), "he")
    assert chain and items[0].startswith("הגאים.מאזנות הפסיק לזוז")


def test_an_engine_that_died_and_a_recording_cut_off(tmp_path, way):
    s, t = way["engine"]
    s = {k: v[s["t"] < 88] for k, v in s.items()}
    items, _c, f = _look(_write(tmp_path, make.full_fw(s, make.nav(s, 11), make.gnss(s, 12), make.dots)))
    assert items[0].startswith("phys.thrust gave nothing, from 78.0 s to the end") and "servo.throttle" in items[0]
    assert "The recording ends in the air" in f["note"]


def test_a_receiver_whose_clock_is_late_and_one_that_was_lost(tmp_path, way):
    s = way["ok"]
    items, _c, _f = _look(_write(tmp_path, make.full_fw(s, make.nav(s, 11), make.gnss(s, 12, clock=1.2), make.dots)))
    assert re.match(r"gnss is 1\.3\d? s late, so it shows the place \d+(\.\d)? m back", items[0]) and len(items) == 1
    items, _c, _f = _look(_write(tmp_path, make.full_fw(s, make.nav(s, 11), make.gnss(s, 12, out=(60, 85)), make.dots), "b.csv"))
    assert len(items) == 1 and items[0].startswith("gnss has no samples, for 25 s (59.9")


def test_only_the_physics_model(tmp_path, way):
    s = way["ok"]
    t = s["t"]
    east = s["e"] + np.cumsum(np.where((t > 60) & (t < 90), .3 * s["ve"], 0)) * (t[1] - t[0])
    a, b = sim.lla(s["n"], east, 47.4, 9.6)
    items, chain, f = _look(_write(tmp_path, pd.DataFrame({"time": t, "model_latitude": a, "model_longitude": b, "model_altitude": s["h"], "model_vel_n": s["vn"], "model_vel_e": s["ve"], "model_vel_d": s["vd"], "model_phi": D(s["roll"]), "model_theta": D(s["pitch"]), "model_psi": D(s["yaw"])})))
    assert items[0].startswith("The position of model did not move as its own velocity says") and "guidance" in f["absent"]


def test_local_metres_a_miss_a_note_with_the_origin_and_one_typed(tmp_path):
    k = 10
    _f, t0, _t1, _df, _w = variants.faulty(k)
    m, miss = sim.missile(seed=k, fault=("fin2", t0))
    c = {"Time [s]": m["t"], "Physics.ned.x [m]": m["n"], "Physics.ned.y [m]": m["e"], "Physics.ned.z [m]": -m["h"], "Physics.vel.n [m/s]": m["vn"], "Physics.vel.e [m/s]": m["ve"], "Physics.vel.d [m/s]": m["vd"],
         "Target.ned.x [m]": m["tn"], "Target.ned.y [m]": m["te"], "Target.ned.z [m]": -m["th"]}
    for j in "1234":
        c[f"Fins.fin{j}_cmd [deg]"], c[f"Fins.fin{j} [deg]"] = m[f"f{j}_c"], m["f" + j]
    p = _write(tmp_path, pd.DataFrame(c))
    items, chain, fr = _look(p)
    assert items[0].startswith("Target was missed by") and float(re.search(r"by ([\d.]+) m", items[0]).group(1)) == pytest.approx(miss, rel=0.02)
    assert items[1].startswith("Fins.fin2 stopped moving")
    assert chain["plan"]["unplacedLocal"] == ["Physics"] and "nothing says where they start" in fr["note"]
    # the note above the table says where it started; else a person does
    from svcore import names as nm
    from svcore.site import origin_beside
    q = _write(tmp_path, pd.DataFrame(c), "b.csv", "# campaign 4, origin 47.3921 N 9.6512 E 412 m\n")
    assert origin_beside(str(q))["at"] == [47.3921, 9.6512, 412.0]
    _items, chain, fr = _look(q)
    assert chain["plan"]["unplacedLocal"] == [] and "no map" not in fr["note"]
    nm.set_origin(nm.own_file(str(p)), [31.0, -34.9])
    assert origin_beside(str(p))["at"] == [31.0, -34.9, 0.0]
    with pytest.raises(nm.NamesError):
        nm.set_origin(nm.own_file(str(p)), [131.0, 34.9, 0])


def test_the_same_content_says_the_same_in_every_kind_of_file(tmp_path, way, monkeypatch):
    pytest.importorskip("mcap")
    s = way["ok"]
    df = make.full_fw(s, make.nav(s, 11, drift=(50, 80, 40, .9)), make.gnss(s, 12, out=(48, 80)), make.dots)
    df.insert(1, "mode", "CRUISE")
    monkeypatch.setattr(make, "H", str(tmp_path))
    make.kinds(df)
    for f in ("k_csv.csv", "k_parquet.parquet", "k_mat5.mat", "k_mat73.mat", "k_hdf5.h5", "k_mcap.mcap", "k_ulog.ulg", "k_dataflash.bin", "k_can.log"):
        items, chain, _f = _look(tmp_path / "kinds" / f)
        assert chain and "sixdof" in chain["stages"] and "navigation" in chain["stages"], f
        assert len(items) == 1 and re.search(r"^(gnss|GNS) has no samples.*meanwhile the horizontal error of (nav|NAV) reached 39\.9 m and came back", items[0]), (f, items)      # one loss, and what came with it
