"""TR20: the report carries its author - Settings ▸ Reports: Sign the reports, the organisation, the author, a footer
line and a logo (a file the app keeps); the Report's preview shows them in its header; Keep mine in this report puts
the signature in the report itself (a team's template carries it)."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from test_features import S, env, open_files, pg  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402


def _logo(path):
    from PIL import Image
    Image.new("RGB", (60, 24), (20, 90, 160)).save(path, "PNG")


def test_settings_sign_the_reports_and_the_preview_shows_it(pg):
    open_files(pg, "run_a.csv")
    logo = os.path.join(pg.env["data"], "acme.png")
    _logo(logo)
    pg.click(".topbar [aria-label='Settings']")
    settings_section(pg, "reports")
    pg.wait_for_selector(".dialog.settings .set-brand")
    assert not pg.locator(".set-brand-detail").is_visible()             # off by default
    pg.locator(".set-brand button", has_text="On").click()
    pg.locator(".set-brand-org input").fill("Acme Flight Test")
    pg.locator(".set-brand-footer input").fill("Company confidential")
    assert pg.locator(".set-brand-author input").get_attribute("placeholder")   # the computer's user name
    pg.locator(".set-brand-logo input[type=file]").set_input_files(logo)
    pg.wait_for_selector(".set-brand-logo img")
    assert os.path.exists(os.path.join(pg.env["home"], ".signalviewer", "report_logo.png"))
    pg.locator(".set-brand-keep").click()                               # the report carries it (Undo-able)
    pg.wait_for_function("() => window.__sv.state().ws.report?.brand?.org === 'Acme Flight Test'")
    assert pg.locator(".set-brand-drop").is_visible()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.settings", state="detached")
    pg.locator(".areas button[data-area=report]").click()
    pg.locator(".rd-text").fill("# Bench test\n\nThe run went well.\n")
    preview_has(pg, 'class="sv-brand-logo"', "Acme Flight Test", "Company confidential", "Bench test")
