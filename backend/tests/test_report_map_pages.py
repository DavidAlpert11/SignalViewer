"""REV A3 / A4 (review of 1.51.0): the offline map page of a Hebrew report speaks Hebrew (the time's unit, the footer's
"Embedded ..." line, the sources' words), and the offline map is drawn sharp past its last level of data."""
import os
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import basemap, mapimage, scene3d  # noqa: E402

pytestmark = pytest.mark.skipif(not basemap.available(), reason="the offline basemap data is not here")

ASSETS = os.path.join(os.path.dirname(__file__), "..", "app", "report_assets")


def _page(lang):
    t = np.arange(50.0)

    class St:
        def get(self, rid):                                   # (no recording behind the signals)
            raise KeyError(rid)

        def signal(self, sid):
            return t, (32.7840 if sid.endswith("lat") else 35.6422) + t * 4e-5
    spec = {"mode": "3d", "title": "GPS", "geo": {"objects": [{"name": "GPS", "color": "#3d8bfd", "lat": "r/lat", "lon": "r/lon"}]}}
    return scene3d.build_html(scene3d.scene_data(St(), spec), lang=lang, fallback_png=b"x")


def _shown(page):
    """The page's visible text of the footer (its HTML comment is for engineers, in English)."""
    return re.search(r"<footer>(.*?)</footer>", page, re.S).group(1)


def test_a_hebrew_map_page_says_its_time_and_footer_in_hebrew():
    page = _page("he")
    foot = _shown(page)
    assert "מוטמעים:" in foot and "Embedded" not in foot
    assert "<!-- Embedded:" in page                                   # the comment stays for whoever reads the source
    assert '"sec":"ש\'"' in page.replace("\\u05e9", "ש")
    en = _page("en")
    assert "Embedded:" in _shown(en) and '"sec":"s"' in en
    for name in ("scene3d.html", "relation.js", "viewer.js"):    # no second unit written in the pages
        src = open(os.path.join(ASSETS, name), encoding="utf-8").read()
        assert '" s"' not in src and '} s ' not in src and '} s`' not in src, name


def test_the_hebrew_words_of_the_pages_match_the_english_ones():
    en, he = mapimage.PAGE_STRINGS["en"], mapimage.PAGE_STRINGS["he"]
    assert set(en) == set(he) and set(en["kinds"]) == set(he["kinds"]) == set(scene3d.KINDS)
    assert mapimage.attribution_in("x · © OpenStreetMap contributors (ODbL)", "he") == "x · © התורמים של OpenStreetMap (ODbL)"
    assert mapimage.attribution_in("© OpenStreetMap contributors", "en") == "© OpenStreetMap contributors"


def test_the_offline_map_is_drawn_past_its_datas_last_level():
    """A4: a 200 m flight is not a stretched tile of zoom 14. The app's own map too, since a new session
    opens on the drawing (M2: a road was an orange band 60 m wide with stepped edges)."""
    from app import tiles
    assert tiles.addressable("offline_topo", 18, 0, 0) and basemap.render_tile("offline_topo", 19, 0, 0) is None
    assert basemap.render_tile("offline_topo", 17, 77700, 52500) == basemap.render_tile("offline_topo", 17, 77700, 52500, deep=True)
