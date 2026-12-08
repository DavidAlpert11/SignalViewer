"""N12: what this round added goes through a template and into the pictures - the map's trail, the attitude view's
camera, a point aimed at."""
import numpy as np

from svcore import templates as T


def test_template_keeps_the_trail_the_attitude_camera_and_the_aim():
    runs = [{"id": "r", "name": "f.csv", "format": "csv", "signals": [{"name": n} for n in ("wp.lat", "wp.lon", "uav.lat", "uav.lon")]}]
    tpl = {"id": "t", "name": "t", "version": 2, "slots": [{"id": "main", "name": "f"}], "tabs": [{"name": "Map", "rows": 1, "cols": 2, "plots": [
        {"title": "", "mode": "3d", "signals": [], "tail": 30, "tailGhost": True, "objects": [
            {"name": "uav", "kind": "aircraft", "roles": {"lat": {"name": "uav.lat"}, "lon": {"name": "uav.lon"}}},
            {"name": "wp", "kind": "aircraft", "aim": "waypoint", "roles": {"lat": {"name": "wp.lat"}, "lon": {"name": "wp.lon"}}}]},
        {"title": "", "mode": "att", "signals": [], "attAz": 270, "attEl": 5, "attRelative": True, "objects": [
            {"name": "uav", "kind": "aircraft", "roles": {"lat": {"name": "uav.lat"}, "lon": {"name": "uav.lon"}}}]}]}]}
    r = T.resolve(tpl, [tpl], {"main": "r"}, runs)
    plots = r["tabs"][0]["plots"]
    assert plots[0]["tail"] == 30 and plots[0]["tailGhost"] is True
    assert [o.get("aim") for o in plots[0]["objects"]] == [None, "waypoint"]
    assert plots[1]["mode"] == "att" and plots[1]["attAz"] == 270 and plots[1]["attRelative"] is True


def test_a_point_aimed_at_in_the_map_picture():
    from app import mapimage
    t = np.arange(0, 100, 1.0)
    data = {"r/uav.lat": (t, 32 + t * 1e-4), "r/uav.lon": (t, 35 + t * 1e-4),
            "r/wp.lat": (t, 32 + (t // 50) * 5e-3), "r/wp.lon": (t, 35 + (t // 50) * 5e-3)}

    class St:
        def signal(self, sid):
            return data[sid]
    spec = {"geo": {"objects": [{"name": "uav", "lat": "r/uav.lat", "lon": "r/uav.lon"},
                                {"name": "wp", "lat": "r/wp.lat", "lon": "r/wp.lon", "aim": "waypoint", "track": "points"}], "base": "offline", "cursor": 60}}
    md = mapimage.map_data(St(), spec)
    assert [o["aim"] for o in md["objects"]] == [None, "waypoint"]
    png = mapimage.render(md, "png")
    assert png[:4] == b"\x89PNG"


def test_held_points_are_not_tracks_in_the_report():
    from svcore.objects import detect, held_point
    t = np.arange(0, 100, 1.0)
    data = {"r/wp.lat": (t, 32 + (t // 50) * 5e-3), "r/wp.lon": (t, 35 + 0 * t), "r/tgt.lat": (t, 32 + t * 1e-4), "r/tgt.lon": (t, 35 + 0 * t)}
    cands = {c["prefix"]: c for c in detect([(k, k[2:]) for k in data], "r", "f.csv")["candidates"]}
    read = lambda sid: data[sid]                                                     # noqa: E731
    assert held_point(cands["wp"], read) and not held_point(cands["tgt"], read)    # a moving target stays a track
