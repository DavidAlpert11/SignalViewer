"""TR20 (owner, 2026-12-07: "so the report is something people really use - let an organisation or a person add a logo
that identifies them as the report's writer"): the report's signature - a logo, the organisation, the author and a
footer line ("Company confidential") - put in the header of every written report (the page and its Confluence copy,
PDF, Word).

Off by default: nothing changes until the user turns *Sign the reports* on in Settings ▸ Reports. The words are the
app's settings (ui_settings.json: reportBrand, reportOrg, reportAuthor, reportFooter); the logo is a file of its own in
the settings folder (report_logo.png / .jpg / .svg), at most LOGO_MAX bytes. A report template may carry its own
(`req["brand"]`: {org, author, footer, logo: a data URL} - a team's template): it wins over the user's, field by field."""
import base64
import getpass
import os
import re
from typing import Any, Dict, Optional

from app import prefs

LOGO_MAX = 512 * 1024
LOGO_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "svg": "image/svg+xml"}
_LOGO = "report_logo"
_DATA_URL = re.compile(r"^data:(image/(?:png|jpeg|svg\+xml));base64,([A-Za-z0-9+/=\s]+)$")


class BrandError(ValueError):
    pass


def os_user() -> str:
    """The computer's user name - the author when none is typed."""
    try:
        return getpass.getuser()
    except Exception:
        return ""


def _logo_path() -> Optional[str]:
    for ext in ("png", "jpg", "svg"):
        p = prefs._path(f"{_LOGO}.{ext}")
        if os.path.isfile(p):
            return p
    return None


def logo_data_url() -> Optional[str]:
    p = _logo_path()
    if not p:
        return None
    with open(p, "rb") as f:
        raw = f.read(LOGO_MAX + 1)
    if len(raw) > LOGO_MAX:
        return None
    return "data:%s;base64,%s" % (LOGO_TYPES[p.rsplit(".", 1)[1]], base64.b64encode(raw).decode("ascii"))


def _check(raw: bytes, ext: str) -> None:
    if len(raw) > LOGO_MAX:
        raise BrandError(f"The logo is {len(raw) // 1024} KB - at most {LOGO_MAX // 1024} KB: save it smaller (a few hundred pixels wide is plenty)")
    head = raw[:512].lstrip()
    ok = {"png": raw[:8] == b"\x89PNG\r\n\x1a\n", "jpg": raw[:3] == b"\xff\xd8\xff",
          "svg": head.startswith(b"<") and b"<svg" in raw[:4096]}[ext]
    if not ok:
        raise BrandError(f"This file is not a {ext.upper()} picture - choose a PNG, JPG or SVG logo")
    if ext == "svg" and re.search(rb"<script|\son\w+\s*=|javascript:", raw, re.I):
        raise BrandError("This SVG has scripts in it - save it as a plain SVG or a PNG")


def set_logo(name: str, data_b64: str) -> str:
    """Keep the logo (base64 of the file) in the settings folder, replacing any earlier one. Returns its data URL."""
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    ext = "jpg" if ext == "jpeg" else ext
    if ext not in ("png", "jpg", "svg"):
        raise BrandError("A logo is a PNG, JPG or SVG file")
    try:
        raw = base64.b64decode(data_b64, validate=False)
    except Exception:
        raise BrandError("The logo could not be read - choose the file again") from None
    _check(raw, ext)
    clear_logo()
    path = prefs._path(f"{_LOGO}.{ext}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(raw)
    return logo_data_url() or ""


def clear_logo() -> None:
    for ext in ("png", "jpg", "svg"):
        try:
            os.remove(prefs._path(f"{_LOGO}.{ext}"))
        except FileNotFoundError:
            pass


def settings() -> Dict[str, Any]:
    """What Settings ▸ Reports shows: on, the words, the logo (a data URL) and the computer's user name."""
    s = prefs.ui_settings()
    return {"on": s.get("reportBrand") is True, "org": str(s.get("reportOrg") or ""), "author": str(s.get("reportAuthor") or ""),
            "footer": str(s.get("reportFooter") or ""), "logo": logo_data_url(), "user": os_user()}


def brand(req: Optional[Dict] = None) -> Optional[Dict[str, Any]]:
    """The signature of a report: the template's own (req["brand"]) over the user's when on; None = today's header.
    {org, author, footer, logo: (mime, bytes) | None}."""
    own = (req or {}).get("brand") if isinstance((req or {}).get("brand"), dict) else None
    s = settings()
    if not s["on"] and not own:
        return None
    out: Dict[str, Any] = {"org": s["org"], "author": s["author"] or s["user"], "footer": s["footer"], "logo": s["logo"]} \
        if s["on"] else {"org": "", "author": "", "footer": "", "logo": None}
    for k in ("org", "author", "footer", "logo"):
        v = (own or {}).get(k)
        if isinstance(v, str) and v.strip():
            out[k] = v.strip()
    logo = None
    m = _DATA_URL.match(out["logo"] or "")
    if m:
        try:
            raw = base64.b64decode(m.group(2))
            if len(raw) <= LOGO_MAX:
                logo = (m.group(1), raw)
        except Exception:
            logo = None
    out["logo"] = logo
    if not any((out["org"], out["author"], out["footer"], logo)):
        return None
    return out


def logo_png(b: Dict[str, Any], height_px: int = 96) -> Optional[bytes]:
    """The logo as PNG bytes for PDF and Word (an SVG drawn by cairosvg when there; else left out of those two)."""
    if not b.get("logo"):
        return None
    mime, raw = b["logo"]
    if mime in ("image/png", "image/jpeg"):
        if mime == "image/png":
            return raw
        try:                                   # Word takes a JPEG; matplotlib reads it through Pillow
            from io import BytesIO

            from PIL import Image
            out = BytesIO()
            Image.open(BytesIO(raw)).convert("RGBA").save(out, "PNG")
            return out.getvalue()
        except Exception:
            return None
    try:
        import cairosvg  # type: ignore[import-not-found]
        return cairosvg.svg2png(bytestring=raw, output_height=height_px)
    except Exception:
        return None


def html_header(b: Optional[Dict[str, Any]]) -> str:
    """The page's header line: the logo, then the organisation (the page's direction puts it right in Hebrew)."""
    import html
    if not b or not (b.get("logo") or b.get("org")):
        return ""
    img = ""
    if b.get("logo"):
        mime, raw = b["logo"]
        img = '<img class="sv-brand-logo" alt="%s" src="data:%s;base64,%s">' % (
            html.escape(b.get("org") or "logo", quote=True), mime, base64.b64encode(raw).decode("ascii"))
    org = '<span class="sv-brand-org">%s</span>' % html.escape(b["org"]) if b.get("org") else ""
    return '<div class="sv-brand">%s%s</div>' % (img, org)


BRAND_CSS = (".sv-brand{display:flex;align-items:center;gap:10px;margin:0 0 4px}"
             ".sv-brand-logo{max-height:48px;max-width:200px;object-fit:contain}"
             ".sv-brand-org{font-weight:600;color:var(--muted);font-size:14px}"
             ".sv-brand-foot{color:var(--muted);font-size:12px;text-align:center;margin-top:24px}")
