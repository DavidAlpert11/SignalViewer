"""PF-1: the build's hashed files are kept by the window for good; the page that names them never is, so a new build
is seen at the next start:  python -m pytest backend/tests/test_static_cache.py"""
import os
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import DIST, HashedAssets, app  # noqa: E402


def test_hashed_names_are_kept_and_plain_names_are_not(tmp_path):
    (tmp_path / "index-hgfEz95L.js").write_bytes(b"console.log(1)")
    (tmp_path / "i18n-core-C1YOEy2n.js").write_bytes(b"x")
    (tmp_path / "ibm-plex-sans-latin-600-normal-CuJfVYMP.woff2").write_bytes(b"x")
    (tmp_path / "logo.svg").write_bytes(b"<svg/>")
    (tmp_path / "data-table.json").write_bytes(b"{}")                 # a word after the dash, not a hash of 8
    small = FastAPI()
    small.mount("/assets", HashedAssets(directory=str(tmp_path)), name="assets")
    c = TestClient(small)
    for name in ("index-hgfEz95L.js", "i18n-core-C1YOEy2n.js", "ibm-plex-sans-latin-600-normal-CuJfVYMP.woff2"):
        r = c.get(f"/assets/{name}")
        assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=31536000, immutable", name
    for name in ("logo.svg", "data-table.json"):
        r = c.get(f"/assets/{name}")
        assert r.status_code == 200 and "immutable" not in r.headers.get("cache-control", ""), name
    assert c.get("/assets/gone-AAAAAAAA.js").status_code == 404


def test_the_page_itself_is_never_kept():
    import pytest
    if not os.path.isfile(os.path.join(DIST, "index.html")):
        pytest.skip("no built UI here")
    c = TestClient(app)
    for path in ("/", "/index.html", "/some/route"):
        r = c.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache", path
    name = next(n for n in sorted(os.listdir(os.path.join(DIST, "assets"))) if n.startswith("index-") and n.endswith(".js"))
    assert "immutable" in c.get(f"/assets/{name}").headers["cache-control"]
