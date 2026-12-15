"""TR20: the report carries its author - a logo, the organisation, the author and a footer line in the header of the
page (and its Confluence copy), PDF and Word; off by default (today's header); a template's own wins."""
import base64
import io
import zipfile

import pytest

from app import prefs, report_brand
from app.reportdoc import build_doc_docx, build_doc_html, build_doc_pdf
from app.store import Store

def _png() -> bytes:
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", (40, 20), (20, 90, 160)).save(out, "PNG")
    return out.getvalue()


PNG = _png()
REQ = {"text": "# Bench test\n\nThe text.", "items": [], "lang": "en"}


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path))
    return tmp_path


def _sign(**kw):
    prefs.update_ui_settings({"reportBrand": True, **kw})


def test_off_by_default_the_header_is_todays(home):
    assert report_brand.brand(REQ) is None
    page = build_doc_html(Store(), REQ)
    assert "sv-brand" not in page and "Bench test" in page


def test_the_logo_is_checked_and_kept(home):
    with pytest.raises(report_brand.BrandError, match="PNG, JPG or SVG"):
        report_brand.set_logo("logo.gif", base64.b64encode(b"GIF89a").decode())
    with pytest.raises(report_brand.BrandError, match="not a PNG"):
        report_brand.set_logo("logo.png", base64.b64encode(b"hello").decode())
    with pytest.raises(report_brand.BrandError, match="at most 512 KB"):
        report_brand.set_logo("logo.png", base64.b64encode(PNG + b"0" * (600 * 1024)).decode())
    with pytest.raises(report_brand.BrandError, match="scripts"):
        report_brand.set_logo("logo.svg", base64.b64encode(b'<svg onload="x()"></svg>').decode())
    url = report_brand.set_logo("logo.png", base64.b64encode(PNG).decode())
    assert url.startswith("data:image/png;base64,") and (home / "report_logo.png").exists()
    report_brand.set_logo("logo.svg", base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"/>').decode())
    assert not (home / "report_logo.png").exists() and (home / "report_logo.svg").exists()     # one logo
    report_brand.clear_logo()
    assert report_brand.settings()["logo"] is None


def test_the_page_pdf_and_word_carry_it(home, tmp_path):
    report_brand.set_logo("logo.png", base64.b64encode(PNG).decode())
    _sign(reportOrg="Acme Flight Test", reportAuthor="Dana Levi", reportFooter="Company confidential")
    page = build_doc_html(Store(), REQ)
    head = page[page.index("<header>"):page.index("</header>")]
    assert 'class="sv-brand-logo"' in head and "Acme Flight Test" in head and "· Dana Levi" in head
    assert "Company confidential" in page
    build_doc_pdf(Store(), REQ, str(tmp_path / "r.pdf"))
    assert (tmp_path / "r.pdf").stat().st_size > 1000
    build_doc_docx(Store(), REQ, str(tmp_path / "r.docx"))
    z = zipfile.ZipFile(tmp_path / "r.docx")
    header = "".join(z.read(n).decode("utf-8") for n in z.namelist() if n.startswith("word/header"))
    footer = "".join(z.read(n).decode("utf-8") for n in z.namelist() if n.startswith("word/footer"))
    assert "Acme Flight Test" in header and "<pic:pic" in header
    assert "Dana Levi" in footer and "Company confidential" in footer
    assert "Bench test" in header and "Page " in header and "PAGE" in header      # BR1: the title and a page-number field


def test_word_has_the_title_and_page_unsigned_and_in_hebrew(home, tmp_path):
    """BR1: without a signature too, as the PDF; a Hebrew report's header runs right to left"""
    for lang, page in (("en", "Page "), ("he", "עמוד ")):
        out = tmp_path / ("r_%s.docx" % lang)
        build_doc_docx(Store(), {**REQ, "lang": lang, "text": "# בדיקת ספסל\n\nטקסט." if lang == "he" else REQ["text"]}, str(out))
        header = "".join(zipfile.ZipFile(out).read(n).decode("utf-8") for n in zipfile.ZipFile(out).namelist() if n.startswith("word/header"))
        assert page in header and 'w:fldCharType="begin"' in header and "PAGE" in header
        assert ("בדיקת ספסל" in header and "<w:bidi" in header) if lang == "he" else ("Bench test" in header and "<w:bidi" not in header)


def test_the_author_is_the_computers_user_and_a_template_wins(home, monkeypatch):
    monkeypatch.setattr(report_brand, "os_user", lambda: "dlevi")
    _sign(reportOrg="Acme")
    assert report_brand.brand(REQ)["author"] == "dlevi"
    team = {**REQ, "brand": {"org": "Team Rotor", "logo": "data:image/png;base64," + base64.b64encode(PNG).decode()}}
    b = report_brand.brand(team)
    assert b["org"] == "Team Rotor" and b["author"] == "dlevi" and b["logo"][0] == "image/png"
    prefs.update_ui_settings({"reportBrand": False})
    b = report_brand.brand(team)                         # the template's own, even with the user's off
    assert b["org"] == "Team Rotor" and b["author"] == ""
    he = build_doc_html(Store(), {**team, "lang": "he"})
    assert 'dir="rtl"' in he and "Team Rotor" in he


def test_the_endpoints(home):
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    r = c.put("/api/report/brand/logo", json={"name": "x.png", "data": base64.b64encode(b"nope").decode()})
    assert r.status_code == 400 and "not a PNG" in r.json()["detail"]
    assert c.put("/api/report/brand/logo", json={"name": "x.png", "data": base64.b64encode(PNG).decode()}).json()["logo"]
    got = c.get("/api/report/brand").json()
    assert got["on"] is False and got["logo"].startswith("data:image/png") and "user" in got
    assert c.delete("/api/report/brand/logo").json() == {"logo": None}
