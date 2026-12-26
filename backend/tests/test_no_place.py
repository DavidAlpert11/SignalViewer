"""A recording in local metres that nothing places is on no map: not at sea, not over "coarse heights", in no country's credits."""
import os
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import scene3d  # noqa: E402


class _Store:
    def __init__(self, ref=0.0, run="derived"):
        self.t = np.arange(0.0, 100.0)
        self.d = {"lat": ref + self.t * 5e-4, "lon": ref + self.t * 1e-4, "alt": 40 + self.t * 10}
        self.run = run
        self.derived = {k: SimpleNamespace(params={"ref_lat": ref, "ref_lon": ref, "ref_alt": 0.0}) for k in self.d}

    def signal(self, sid):
        return self.t, self.d[sid.split("/")[-1]]

    def labels(self, sid):
        return None

    def get(self, rid):
        raise KeyError(rid)


def _sd(st, **geo):
    o = {"name": "Shot", "kind": "missile", "color": "#1F6FC5", **{k: f"{st.run}/{k}" for k in ("lat", "lon", "alt")}}
    return scene3d.scene_data(st, {"title": "", "geo": {"objects": [o], "base": "offline", **geo}, "scene": {"objects": [o]}})


def test_no_place_no_sea_no_terrain_no_credits():
    for sd in (_sd(_Store()), _sd(_Store(), ground="grid"), _sd(_Store(run="r"), ground="grid")):
        assert sd["base"] == "grid:500" and sd["step"] is None and not np.any(sd["heights"]) and not np.any(sd["far"]["heights"])
        for lang, said in (("en", "Its place is not known: a plain ground, a square is 500 m"), ("he", "המקום לא ידוע")):
            page = scene3d.build_html(sd, lang=lang, fallback_png=b"x")
            data = page[page.index("const D ="):page.index("const D =") + 4_000_000]
            assert '"coarse":false' in data and "Terrain Tiles" not in page and "Natural Earth" not in page
            assert said in page or said.encode("unicode_escape").decode() in page
    img, used = scene3d._ground_image(sd["bounds"], sd["base"], False)
    assert used == {"grid"} and img.min() > 80 and np.ptp(img.astype(int).mean(axis=2)) > 30       # paper and lines, no blue
    assert np.abs(img[..., 2].astype(int) - img[..., 0]).max() < 40
    assert len(scene3d.render(sd)) > 10_000


def test_a_placed_one_is_on_its_map():
    assert _sd(_Store(ref=32.0))["base"] == "offline" and _sd(_Store(run="r"))["base"] == "offline"
