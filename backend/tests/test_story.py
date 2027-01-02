"""P10: Story mode's moments (svcore/story.py) on the Mount Tabor flight that tools/make_live_report_media.py
builds - truth, nav drifting 6 m north by the end, gps."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
from svcore.story import WORDS, moments  # noqa: E402

EVENTS = [{"t": 62.0, "text": "GPS: 9 satellites", "level": "warning"}, {"t": 150.0, "text": "nav drifts north", "level": "note"},
          {"t": 231.0, "text": "EKF variance", "level": "error"}]


@pytest.fixture(scope="module")
def tabor(tmp_path_factory):
    import csv as _csv

    import make_live_report_media as media
    path = str(tmp_path_factory.mktemp("story") / "tabor.csv")
    media.flight_csv(path)
    with open(path) as f:
        rows = list(_csv.reader(f))
    head, data = rows[0], np.array(rows[1:], dtype=float)
    col = {k: data[:, i] for i, k in enumerate(head)}
    t = col["time"]
    ground = np.full(len(t), 250.0)
    return [{"name": n, "t": t, "lat": col[f"{n}.lat"], "lon": col[f"{n}.lon"], "alt": col[f"{n}.alt"], "ground": ground,
             "roll": col.get(f"{n}.att.roll")} for n in ("truth", "nav", "gps")]


def test_tabor_moments(tabor):
    ms = moments(tabor, EVENTS, {"primary": "truth", "secondary": "nav"})
    kinds = [m["kind"] for m in ms]
    assert len(ms) <= 12
    assert all(b["t"] - a["t"] >= 3 for a, b in zip(ms, ms[1:]))          # never two within 3 s, sorted
    err = next(m for m in ms if m["kind"] == "largest_error")
    assert err["t"] > 250 and "6." in err["text"] and "north" in err["text"] and err["object"] == "nav"
    assert "highest" in kinds and "fastest" in kinds
    assert [m["text"] for m in ms if m["kind"] == "event"] == ["GPS: 9 satellites", "nav drifts north", "EKF variance"]
    assert {m["level"] for m in ms if m["kind"] == "event"} == {"warning", "note", "error"}


def test_two_vehicles_closest_and_farthest(tabor):
    far = dict(tabor[2], name="other", lat=tabor[2]["lat"] + 0.01)           # ~1.1 km north: another vehicle
    ms = moments([tabor[0], far], [], {"primary": "truth", "secondary": "other"})
    kinds = [m["kind"] for m in ms]
    assert "closest" in kinds and "farthest" in kinds and "largest_error" not in kinds


def test_takeoff_landing_places_and_limits():
    t = np.arange(0, 200, 0.5)
    agl = np.clip(np.minimum(t - 20, 170 - t) * 5, 0, 1000)
    lat, lon = 32 + t * 1e-5, np.full(len(t), 35.0)
    o = {"name": "uav", "t": t, "lat": lat, "lon": lon, "alt": 100 + agl, "ground": np.full(len(t), 100.0), "roll": 40 * np.sin(t / 10)}
    pl = [{"name": "Runway 27", "lat": 32 + 100 * 1e-5, "lon": 35.0}]
    ms = moments([o], [{"t": 1.0 * k, "text": f"e{k}", "level": "note"} for k in range(0, 200, 4)], places=pl)
    assert len(ms) == 12                                                          # at most 12, the strongest first
    ms = moments([o], [], places=pl, units="imperial")
    kinds = {m["kind"]: m for m in ms}
    assert kinds["takeoff"]["t"] == pytest.approx(21, abs=1.5) and kinds["landing"]["t"] == pytest.approx(169, abs=1.5)
    assert kinds["place"]["title"] == "Over Runway 27"
    assert kinds["steepest"]["text"].startswith("uav banks 40°")
    assert "ft" in kinds["highest"]["text"]


def test_hebrew_for_every_kind(tabor):
    en, he = WORDS["en"], WORDS["he"]
    assert set(en) == set(he)
    ms = moments(tabor, EVENTS, {"primary": "truth", "secondary": "nav"}, lang="he")
    err = next(m for m in ms if m["kind"] == "largest_error")
    assert "צפונית" in err["text"] and err["title"] == "השגיאה הכי גדולה"


def test_reports_have_the_flight_in_moments(tmp_path):
    """P10: a live report's replay carries the Story per tab; PDF / Word open with "The flight in N moments"."""
    import json
    import re

    import make_live_report_media as media
    import signalviewer as sv
    from app import report, report_office
    csv = str(tmp_path / "tabor.csv")
    media.flight_csv(csv)
    rec = sv.load(csv)
    scene = sv._scene_spec(rec, ["truth", "nav", "gps"], cursor=150.0)
    req = {"format": "html", "title": "T", "lang": "en", "tabs": [{"name": "F", "plots": [{**scene, "title": "Map"}]}, {"name": "G", "plots": []}],
           "replay": {"t": 0, "extent": [0, 299.9], "events": EVENTS, "storyLength": 45}}
    html = report.build_html(rec._store, req)
    data = json.loads(re.search(r'id="data"[^>]*>(.*?)</script>', html, re.S).group(1)) if 'id="data"' in html else None
    assert '"storyLength":45' in html.replace(" ", "") and "largest_error" in html
    if data:
        assert len(data["replay"]["story"]) == 2 and not [m for m in data["replay"]["story"][1] if m["kind"] != "event"]
    secs, pics = report._story_parts(rec._store, {"lang": "en", "tabs": req["tabs"], "notes": []})
    assert secs[0]["title"].startswith("The flight in ") and secs[0]["table"]["rows"] and 1 <= len(pics) <= 4
    pdf = str(tmp_path / "r.pdf")
    report_office.build_pdf(rec._store, {**req, "format": "pdf"}, pdf)
    assert os.path.getsize(pdf) > 50_000


def test_the_film_says_the_lists_number(tmp_path):
    """One event, one size (a navigation engineer read 41.6 in the line, 41.1 in the film and 29 beside the vehicle): a solution
    that left is said in the film with the numbers, and against what, of the one list of what departed."""
    from test_hebrew_whole import three_solutions
    from app.departures import departures, short_of
    from app.report import story_of
    from app.store import Store
    f = tmp_path / "nav.csv"
    three_solutions().to_csv(f, index=False)
    s = Store()
    rid = s.open_file(str(f)).id
    obj = lambda n: {"name": n, "lat": f"{rid}/{n}.lat", "lon": f"{rid}/{n}.lon", "alt": f"{rid}/{n}.alt"}        # noqa: E731
    tab = {"plots": [{"mode": "3d", "scene": {"objects": [obj("ins1"), obj("ins2"), obj("ins3")], "primary": "ins1", "secondary": "ins2"}}]}
    for lang in ("en", "he"):
        it = next(i for i in departures(s, rid, lang)["items"] if i["stage"] == "navigation")
        m = next(m for m in story_of(s, tab, {"events": []}, lang) if m["kind"] == "largest_error")
        assert m["text"] == short_of(it, lang) + "." and m["t"] == round(it["at"], 3), m
    assert "from the middle of them" in short_of(next(i for i in departures(s, rid, "en")["items"] if i["stage"] == "navigation"), "en")
    # a pair the list does not speak of: over the ground, and it says so
    tab["plots"][0]["scene"].update(objects=[obj("ins1"), obj("ins3")], secondary="ins3")
    m = next(m for m in story_of(s, tab, {"events": []}, "en") if m["kind"] == "largest_error")
    assert "over the ground" in m["text"] and m["text"].startswith("ins3 is ")


def test_a_hands_breadth_is_no_moment(tabor):
    """0.4 m between a solution and the truth on a flight of kilometres was the story's first card, of a shot that missed by 87 m."""
    close = dict(tabor[0], name="nav", lat=tabor[0]["lat"] + 0.4 / 111320)
    ms = moments([tabor[0], close], [], {"primary": "truth", "secondary": "nav"})
    assert "largest_error" not in [m["kind"] for m in ms]


def test_nothing_is_taken_from_inside_a_hole():
    """M4: a receiver lost for a minute in a turn: the straight line across it was told as the largest error (24.5 m of 3.4)."""
    import numpy as np
    from svcore.story import moments
    t = np.arange(0, 400, 0.5)
    lat, lon = 32 + 300 * np.sin(t / 30) / 111195, 35 + 300 * np.cos(t / 30) / 94300
    keep = (t < 200) | (t > 240)
    off = 3 * np.exp(-((t - 100) / 8) ** 2) / 111195
    for also in ({}, {"cls": "truth"}):
        got = moments([{"name": "truth", "t": t, "lat": lat, "lon": lon, "alt": None, **also}, {"name": "gps", "t": t[keep], "lat": (lat + off)[keep], "lon": lon[keep], "alt": None}], [], {"primary": "truth", "secondary": "gps"})
        m = next(x for x in got if x["kind"] == "largest_error")
        assert abs(m["t"] - 100) < 1 and "3.0 m north" in m["text"], m
    # two vehicles: neither their nearest nor their farthest is inside it
    far = moments([{"name": "a", "t": t, "lat": lat, "lon": lon, "alt": None}, {"name": "b", "t": t[keep], "lat": 32 + 0 * t[keep], "lon": 35 + 0 * t[keep] + (t[keep] - 220) ** 2 * 1e-6, "alt": None}], [], {"primary": "a", "secondary": "b"})
    assert not any(200 < x["t"] < 240 for x in far if x["kind"] in ("closest", "farthest"))
