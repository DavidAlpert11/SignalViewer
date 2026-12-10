"""REV A3 / A4 (review of 1.51.0): the offline map and 3D pages of a Hebrew report speak Hebrew (the time's unit, the
footer's "Embedded ..." line, the sources' words), and a small track's map is embedded with sharp tiles - the zoom
levels chosen from the track's size, the offline map drawn past its last level of data."""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import basemap, mapimage, scene3d  # noqa: E402

pytestmark = pytest.mark.skipif(not basemap.available(), reason="the offline basemap data is not here")

ASSETS = os.path.join(os.path.dirname(__file__), "..", "app", "report_assets")


def _md(span_deg, lat=32.7840, lon=35.6422):
    t = list(range(50))
    la = [lat + span_deg * k / 49 for k in t]
    lo = [lon + span_deg * k / 49 for k in t]
    b = (min(la), min(lo), max(la), max(lo))
    return {"title": "GPS", "base": "offline", "bounds": b, "minSpan": 200.0, "cursor": None, "units": "metric",
            "objects": [{"name": "GPS", "color": "#3d8bfd", "t": t, "lat": la, "lon": lo, "alt": None}]}


def _shown(page):
    """The page's visible text of the footer (its HTML comment is for engineers, in English)."""
    return re.search(r"<footer>(.*?)</footer>", page, re.S).group(1)


def test_a_hebrew_map_page_says_its_time_and_footer_in_hebrew():
    page = mapimage.build_html(_md(0.002), budget=256 * 1024, lang="he")
    foot = _shown(page)
    assert "מוטמעים:" in foot and "Embedded" not in foot
    assert "<!-- Embedded:" in page                                   # the comment stays for whoever reads the source
    assert '"sec":"ש\'"' in page.replace("\\u05e9", "ש")
    en = mapimage.build_html(_md(0.002), budget=256 * 1024, lang="en")
    assert "Embedded:" in _shown(en) and '"sec":"s"' in en
    for name in ("map.html", "scene3d.html", "relation.js", "viewer.js"):    # no second unit written in the pages
        src = open(os.path.join(ASSETS, name), encoding="utf-8").read()
        assert '" s"' not in src and '} s ' not in src and '} s`' not in src, name


def test_the_hebrew_words_of_the_pages_match_the_english_ones():
    en, he = mapimage.PAGE_STRINGS["en"], mapimage.PAGE_STRINGS["he"]
    assert set(en) == set(he) and set(en["kinds"]) == set(he["kinds"]) == set(scene3d.KINDS)
    assert mapimage.attribution_in("x · © OpenStreetMap contributors (ODbL)", "he") == "x · © התורמים של OpenStreetMap (ODbL)"
    assert mapimage.attribution_in("© OpenStreetMap contributors", "en") == "© OpenStreetMap contributors"


def test_a_small_track_gets_sharp_tiles_and_a_long_one_its_levels():
    """A4: a 200 m flight got zoom 13-14 only (stretched 16 times on screen); its levels now reach 17-18. A 20 km
    flight keeps the coarse levels that fit it."""
    small, lv, _ = mapimage._tiles_for(_md(0.002), False, 2 * 1024 * 1024)
    assert lv and max(lv) >= 17 and min(lv) >= 15, lv
    assert all(v.startswith("data:image/") for v in small.values())
    big, lv2, _ = mapimage._tiles_for(_md(0.2), False, 200 * 1024)            # (a small budget: fewer tiles drawn)
    assert lv2 and min(lv2) <= 11 and max(lv2) <= 12, lv2
    # the app's own tile server still ends at the data's last level (its map stretches that one itself)
    from app import tiles
    assert not tiles.addressable("offline_topo", 15, 0, 0) and basemap.render_tile("offline_topo", 17, 0, 0) is None
    assert basemap.render_tile("offline_topo", 17, 77700, 52500, deep=True)
