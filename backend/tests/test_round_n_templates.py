"""N12: what this round added goes through a template and into the pictures - the map's trail, the attitude view's
camera, a point aimed at."""
import numpy as np

from svcore import templates as T
from study_clock import no_waiting  # noqa: F401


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
    from app import scene3d
    t = np.arange(0, 100, 1.0)
    data = {"r/uav.lat": (t, 32 + t * 1e-4), "r/uav.lon": (t, 35 + t * 1e-4),
            "r/wp.lat": (t, 32 + (t // 50) * 5e-3), "r/wp.lon": (t, 35 + (t // 50) * 5e-3)}

    class St:
        def get(self, rid):                                   # (no recording behind the signals)
            raise KeyError(rid)

        def signal(self, sid):
            return data[sid]
    spec = {"geo": {"objects": [{"name": "uav", "lat": "r/uav.lat", "lon": "r/uav.lon"},
                                {"name": "wp", "lat": "r/wp.lat", "lon": "r/wp.lon", "aim": "waypoint", "track": "points"}], "base": "offline", "cursor": 60}}
    md = scene3d.scene_data(St(), spec)
    assert [o["aim"] for o in md["objects"]] == [None, "waypoint"]
    png = scene3d.render(md, "png")
    assert png[:4] == b"\x89PNG"


def test_the_maps_trail_goes_into_the_picture_and_the_page():
    """owner, 2026-12-09: the trail set under the timeline is what the report's map shows - the picture draws only that
    part of each track (the rest faint when asked), the page starts on it."""
    from app import mapimage, scene3d
    t = np.arange(0, 100, 1.0)
    assert mapimage.trail_slice(t, 60, None) == slice(0, 100)                # no trail set: the whole track
    assert mapimage.trail_slice(t, 60, 0.0) == slice(0, 61)                  # from the start up to the object
    assert mapimage.trail_slice(t, 60, 20.0) == slice(40, 61)                # the last 20 s
    assert mapimage.trail_slice(t, 60, -1.0) == slice(60, 60)                # the object alone
    data = {"r/uav.lat": (t, 32 + t * 1e-4), "r/uav.lon": (t, 35 + t * 1e-4)}

    class St:
        def get(self, rid):                                   # (no recording behind the signals)
            raise KeyError(rid)

        def signal(self, sid):
            return data[sid]
    geo = {"objects": [{"name": "uav", "lat": "r/uav.lat", "lon": "r/uav.lon"}], "base": "offline", "cursor": 60}
    whole = scene3d.scene_data(St(), {"geo": geo})
    assert whole["tail"] is None and whole["tailGhost"] is False
    md = scene3d.scene_data(St(), {"geo": {**geo, "tail": 20, "tailGhost": True}})
    assert md["tail"] == 20.0 and md["tailGhost"] is True
    assert scene3d.scene_data(St(), {"geo": {**geo, "tail": "x"}})["tail"] is None
    # the drawn track is shorter with a trail (SVG path data), and the faint whole track brings it back
    size = {k: len(scene3d.render(m, "svg")) for k, m in (("whole", whole), ("trail", {**md, "tailGhost": False}), ("none", {**md, "tail": -1.0, "tailGhost": False}))}
    assert size["none"] < size["trail"] < size["whole"], size
    assert scene3d.render(md, "png")[:4] == b"\x89PNG"
    page = scene3d.build_html(md, fallback_png=b"x")
    assert '"tail":20.0' in page and '"tailGhost":true' in page and 'id="trailAll"' in page


def test_held_points_are_not_tracks_in_the_report():
    from svcore.objects import detect, held_point
    t = np.arange(0, 100, 1.0)
    data = {"r/wp.lat": (t, 32 + (t // 50) * 5e-3), "r/wp.lon": (t, 35 + 0 * t), "r/tgt.lat": (t, 32 + t * 1e-4), "r/tgt.lon": (t, 35 + 0 * t)}
    cands = {c["prefix"]: c for c in detect([(k, k[2:]) for k in data], "r", "f.csv")["candidates"]}
    read = lambda sid: data[sid]                                                     # noqa: E731
    assert held_point(cands["wp"], read) and not held_point(cands["tgt"], read)    # a moving target stays a track


def test_template_keeps_a_plots_own_settings():
    """FI 3: the spectrum's order marks (its speed signal by name, found in the next file), a histogram's bins and
    norm, the contours' bands, a spectrogram's top, the axes' limits and the legend's place come back as saved; a
    template without them resolves as before."""
    runs = [{"id": "r", "name": "f.csv", "format": "csv", "signals": [{"name": n} for n in ("vib", "rpm [rpm]", "egt")]}]
    tpl = {"id": "t", "name": "t", "version": 2, "slots": [{"id": "main", "name": "f"}], "tabs": [{"name": "A", "rows": 1, "cols": 4, "plots": [
        {"title": "", "mode": "fft", "signals": [{"name": "vib"}], "fftOrders": {"name": "rpm", "unit": "rpm", "blades": 3}},
        {"title": "", "mode": "hist", "signals": [{"name": "egt"}], "histBins": 40, "histNorm": "pct", "legend": "side", "legendW": 180},
        {"title": "", "mode": "spec", "signals": [{"name": "vib"}], "specFmax": 250, "xlim": [10, 20]},
        {"title": "", "mode": "contour", "signals": [{"name": "egt"}], "contourLevels": 14,
         "fftOrders": {"name": "no_such_signal", "unit": "hz"}}]}]}
    p = T.resolve(tpl, [tpl], {"main": "r"}, runs)["tabs"][0]["plots"]
    assert p[0]["fftOrders"] == {"sig": "r/rpm [rpm]", "unit": "rpm", "blades": 3}
    assert (p[1]["histBins"], p[1]["histNorm"], p[1]["legend"], p[1]["legendW"]) == (40, "pct", "side", 180)
    assert p[2]["specFmax"] == 250 and p[2]["xlim"] == [10, 20]
    assert p[3]["contourLevels"] == 14 and "fftOrders" not in p[3]            # its signal is not in this file
    look = {"curtain": True, "attitudeTrack": True, "comesDown": True, "partsStill": True, "relLines": "all", "errorSurface": False, "showReadout": False, "showEvents": True, "clean": True, "showNames": False, "showRings": False}
    own = {**tpl, "tabs": [{"name": "A", "rows": 1, "cols": 1, "runLine": "shown", "plots": [
        {"title": "", "mode": "3d", **look, "signals": [{"name": "vib", "lineStyle": "dot"}],
         "objects": [{"name": "o", "kind": "aircraft", "kindSet": True, "altRef": "home", "altGuess": True, "roles": {"lat": {"name": "vib"}, "lon": {"name": "egt"}}}]}]}]}
    m = T.resolve(own, [own], {"main": "r"}, runs)["tabs"][0]                   # what a map's Tools draw, a line's style, the line over the tab
    assert m["runLine"] == "shown" and {k: m["plots"][0][k] for k in look} == look
    assert m["plots"][0]["signals"][0]["lineStyle"] == "dot" and m["plots"][0]["objects"][0]["kindSet"] is True
    assert m["plots"][0]["objects"][0]["altGuess"] is True                      # a guess stays a guess
    old = {**tpl, "tabs": [{"name": "A", "rows": 1, "cols": 1, "plots": [{"title": "", "mode": "fft", "signals": [{"name": "vib"}]}]}]}
    q = T.resolve(old, [old], {"main": "r"}, runs)["tabs"][0]["plots"][0]
    assert not {"fftOrders", "histBins", "xlim", "legend", *look} & set(q) and "lineStyle" not in q["signals"][0]


def test_a_template_keeps_what_was_set_between_the_objects_of_a_map():
    """The pair compared, the object followed, what a point is aimed from, a velocity, the arrows and a borrowed attitude: by the
    objects' keys in the plot; what is not in this recording goes, with every reference to it."""
    ref = lambda n: {"name": n, "slot": "main"}      # noqa: E731
    ob = lambda k, p, **more: {"name": "Craft", "kind": "aircraft", "key": k, "roles": {"lat": ref(p + ".lat"), "lon": ref(p + ".lon")}, **more}      # noqa: E731
    model = {"file": "/cad/quad.obj", "scale": 0.001}
    tpl = {"id": "t", "name": "t", "version": 2, "slots": [{"id": "main", "name": "f"}], "tabs": [{"name": "A", "rows": 1, "cols": 1, "plots": [
        {"title": "", "mode": "3d", "signals": [], "refs": {"primary": "o2", "related": ["o1", "o3"], "follow": "o3", "camera": "chase"}, "objects": [
            ob("o1", "t", model=model), ob("o2", "n", attitudeSource="motion", attitudeFrom="o1", vel=[ref("vn"), ref("ve"), None], vecN=ref("wn"), vecE=ref("we")),
            ob("o3", "w", aim="waypoint", aimFrom="o1", hidden=True)]}]}]}
    def plot(names):
        runs = [{"id": "r", "name": "f.csv", "format": "csv", "signals": [{"name": n} for n in names]}]
        return T.resolve(tpl, [tpl], {"main": "r"}, runs)["tabs"][0]["plots"][0]
    names = [f"{p}.{k}" for p in "tnw" for k in ("lat", "lon")] + ["vn", "ve", "wn", "we"]
    p = plot(names)
    assert p["refs"] == {"primary": "o2", "related": ["o1", "o3"], "follow": "o3", "camera": "chase"}
    a, b, c = p["objects"]
    assert a["model"] == model and b["attitudeFrom"] == "o1" and b["vel"] == ["r/vn", "r/ve", None] and (b["vecN"], b["vecE"]) == ("r/wn", "r/we")
    assert c["aimFrom"] == "o1" and c["hidden"] is True
    p = plot([n for n in names if n[0] != "t" and n != "ve" and n != "we"])              # no truth in this recording, half a velocity
    assert p["refs"] == {"primary": "o2", "related": ["o3"], "follow": "o3", "camera": "chase"}
    assert not {"attitudeFrom", "vel", "vecN"} & set(p["objects"][0]) and "aimFrom" not in p["objects"][1]
