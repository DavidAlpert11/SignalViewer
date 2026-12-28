"""PT-1: the points a track was sent to and how it ended - and what must never be called a crash."""
import numpy as np
import pytest

from svcore import chain, outcomes

M = 1 / 110540.0


def flight(speed=20.0, height=100.0, down=2.0, rest=10.0, cut=None):
    """climbs at 5 m/s, flies north, comes down at `down` m/s and stands; `cut`: the recording stops there"""
    dt, up, over = 0.1, height / 5.0, 60.0
    t = np.arange(0, up + over + height / down + rest, dt)
    h = np.interp(t, [0, up, up + over, up + over + height / down], [0, height, height, 0])
    v = np.where(h > 0.01, speed, 0.0)
    n = np.cumsum(v) * dt
    keep = t <= (cut if cut is not None else t[-1])
    return t[keep], 32.0 + n[keep] * M, np.full(keep.sum(), 35.0), 500.0 + h[keep]


def test_a_landing_is_a_landing_and_a_hit_is_an_impact():
    assert outcomes.the_end(*flight(down=2.0))["kind"] == "landed"
    hit = outcomes.the_end(*flight(down=40.0))
    assert hit["kind"] == "impact" and hit["by"] == "sink" and hit["sink"] == pytest.approx(40.0, rel=0.1) and abs(hit["up"]) < 3
    # it ends at the hit itself, with nothing after it: as much of an impact
    t, la, lo, al = flight(down=40.0, rest=0.0)
    assert outcomes.the_end(t, la, lo, al)["kind"] == "impact"


@pytest.mark.parametrize("down", [2.0, 40.0])
def test_a_recording_cut_in_the_air_is_never_a_crash(down):
    end = outcomes.the_end(*flight(down=down, cut=80.0 + 40.0 / down))
    assert end["kind"] == "air" and end["up"] == pytest.approx(60.0, abs=5)


def test_the_log_says_it_crashed():
    said = [{"t": 30.0, "text": "Mode AUTO"}, {"t": 50.0, "text": "Crash: Disarming"}]
    end = outcomes.the_end(*flight(), events=said)
    assert (end["kind"], end["by"], end["t"], end["text"]) == ("impact", "message", 50.0, "Crash: Disarming")
    for text in ("Crash dump data detected", "crash check disabled", "SIM Hit ground at 0.61 m/s", "Crashing is not a word of it"):
        assert outcomes.the_end(*flight(), events=[{"t": 50.0, "text": text}])["kind"] == "landed", text
    assert outcomes.the_end(*flight(), events=[{"t": 50.0, "text": "SIM Hit ground at 11.3 m/s"}])["kind"] == "impact"


def test_what_never_left_the_ground_has_no_end():
    t = np.arange(0, 60, 0.1)
    assert outcomes.the_end(t, 32 + t * 10 * M, np.full(len(t), 35.0), 100 + np.sin(t)) is None
    assert outcomes.the_end(t, 32 + t * 10 * M, np.full(len(t), 35.0), None) is None


def test_the_ground_under_it_is_the_terrains():
    t, la, lo, al = flight(down=40.0, rest=0.0)
    # over a valley 60 m deep: it "ended" at the height it started from, 60 m in the air
    end = outcomes.the_end(t, la, lo, al, ground=np.interp(t, [0, 80], [500, 440]), events=())
    assert end is None or end["kind"] == "air"
    # two frames that do not meet (a simulation at the sea level, over mountains): level with its own start
    assert outcomes.the_end(t, la, lo, al, ground=np.full(len(t), 2000.0))["kind"] == "impact"


def test_standing_still_after_a_hard_stop_is_the_ground_whatever_the_terrain_says():
    t, la, lo, al = flight(down=40.0)
    assert outcomes.the_end(t, la, lo, al, ground=np.full(len(t), 200.0))["kind"] == "impact"      # 300 m over the terrain, by its own heights
    t, la, lo, al = flight(down=40.0, rest=0.0)                              # nothing after it: it cannot be told
    assert outcomes.the_end(t, la, lo, al, ground=np.full(len(t), 200.0))["kind"] == "air"


def held(t, pts):
    k = np.minimum((np.arange(len(t)) * len(pts)) // len(t), len(pts) - 1)
    return (t, np.array([p[0] for p in pts])[k]), (t, np.array([p[1] for p in pts])[k])


def test_each_waypoint_reached_missed_or_on_the_way():
    t, la, lo, al = flight()
    o = chain.options({})
    third = len(t) // 3
    near, far = (la[third - 5], 35.0), (la[2 * third - 5], 35.0 + 300 / 94000)
    a, b = held(t, [near, far, (la[-1] + 0.05, 35.0)])
    got = outcomes.points([(t, la), (t, lo), (t, al)], [{"id": "w", "role": "waypoint", "lat": a, "lon": b}], o)
    assert [g["state"] for g in got][:2] == ["reached", "missed"] and got[-1].get("last") and [g["k"] for g in got] == [1, 2, 3]
    assert got[1]["pass"] == pytest.approx(300, rel=0.03)
    # the same rule as the Checks' own path
    legs = chain.path_check([(t, la), (t, lo), (t, al)], chain.held_points(a, b), [], o)["legs"]
    assert [x["reached"] for x in legs] == [g["state"] == "reached" for g in got]
    # a command that follows the vehicle is no point to reach
    assert outcomes.points([(t, la), (t, lo)], [{"id": "c", "role": "command", "lat": (t, la), "lon": (t, lo)}], o) == []


def test_a_target_has_its_miss():
    t, la, lo, al = flight()
    tg = {"id": "g", "role": "target", "lat": (t, np.full(len(t), la[400])), "lon": (t, np.full(len(t), 35.0 + 40 / 94370))}
    got = outcomes.points([(t, la), (t, lo), (t, al)], [tg], chain.options({}))
    assert len(got) == 1 and got[0]["pass"] == pytest.approx(40, rel=0.05) and got[0]["t"] == pytest.approx(t[400], abs=0.3)


def test_a_predicted_fall_is_not_an_impact(tmp_path):
    """"Continue to the ground" ends at the ground at 40 m/s because it was worked out so: the map must not say it hit it (2026-12-27)."""
    from app.outcomes import of_track
    from app.store import Store
    t, la, lo, al = flight(cut=60.0)
    p = tmp_path / "cut.csv"
    np.savetxt(p, np.c_[t, la, lo, al], delimiter=",", fmt="%.9f", comments="", header="time,u.lat,u.lon,u.alt")
    s = Store()
    r = s.open_file(str(p)).id
    src = [f"{r}/u.{k}" for k in ("lat", "lon", "alt")]
    assert of_track(s, *src, [])["end"]["kind"] == "air"
    ids = ["derived/" + s.add_derived("ballistic", src, {"out": k}, f"u to the ground.{k}").name for k in ("lat", "lon", "alt")]
    assert of_track(s, *ids, [])["end"] is None


def test_a_position_made_here_has_its_outcome_and_its_numbers(tmp_path):
    from app.flightdata import of_object
    from app.objecttrack import ObjectTrackRequest
    from app.outcomes import of_track
    from app.store import Store
    t, la, lo, al = flight(down=40.0)
    p = tmp_path / "hit.csv"
    np.savetxt(p, np.c_[t, la, lo, al], delimiter=",", fmt="%.9f", comments="", header="time,u.lat,u.lon,u.alt")
    s = Store()
    r = s.open_file(str(p)).id
    ids = ["derived/" + s.add_derived("affine", [f"{r}/u.{k}"], {"gain": 1, "bias": 0}, f"moved.{k}").name for k in ("lat", "lon", "alt")]
    assert of_track(s, *ids, [])["end"]["kind"] == "impact"
    assert {x["key"] for x in of_object(s, ObjectTrackRequest(lat=ids[0], lon=ids[1], alt=ids[2]), "uav")["rows"]} >= {"mach", "nz"}


@pytest.mark.parametrize("noise,rate", ((0, 5), (.5, 5), (1, 5), (1, 1)))
def test_a_noisy_height_does_not_move_the_landing(noise, rate):
    """The ground was the lowest height there was: with 1 m of noise the touchdown was found 5 s late at 5 Hz and 20 s late at 1 Hz, 240 - 600 m along the runway."""
    from svcore import outcomes
    for seed in range(4):
        r = np.random.default_rng(seed)
        t = np.arange(0, 300, 1 / rate)
        x = np.where(t < 100, 60 * t, 6000 + np.minimum(60 * (t - 100) - 1.3 * (t - 100) ** 2, 700) * (t < 123) + 700 * (t >= 123))
        h = np.maximum(300 - 3 * t, 0.0) + noise * r.normal(size=len(t))
        end = outcomes.the_end(t, np.full(len(t), 32.0), 34.0 + np.degrees(x / 6378137 / np.cos(np.radians(32))), h, np.zeros(len(t)))
        assert end["kind"] == "landed" and abs(end["t"] - 100) < 1.6, (seed, end)
