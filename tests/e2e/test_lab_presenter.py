"""RL-I: a lab folder (SV_LAB_DIR) gives every user of the machine its templates and default settings - read-only, the
user's own on top - and the presenter view (Settings and Ctrl+K) makes the text and the plot lines larger in one switch."""
import json
import os
import subprocess
import sys
import time
import urllib.request

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from test_features import ROOT, S, _csv, _free_port, open_files, sig  # noqa: E402

TAB = {"name": "T", "rows": 1, "cols": 1, "plots": [{"title": "P", "signals": [{"name": "Speed", "slot": "main"}]}]}


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    home, d, lab = (tmp_path_factory.mktemp(x) for x in ("home", "data", "lab"))
    t = np.arange(0, 30, 0.01)
    _csv(d / "run_a.csv", ["Time", "Speed"], [t, 20 + 10 * np.tanh(t - 5)])
    (lab / "templates").mkdir()
    (lab / "templates" / "Servo-lab.json").write_text(json.dumps(
        {"version": 2, "name": "Servo lab", "slots": [{"id": "main", "name": "File"}], "tabs": [TAB]}), encoding="utf-8")
    (lab / "settings.json").write_text(json.dumps({"theme": "dark"}), encoding="utf-8")
    port = _free_port()
    proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "run.py"), "--port", str(port), "--no-open"],
                            env=dict(os.environ, HOME=str(home), USERPROFILE=str(home), SV_LAB_DIR=str(lab)),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(80):
        try:
            urllib.request.urlopen(url, timeout=1); break
        except Exception:
            time.sleep(0.25)
    yield {"url": url, "data": str(d), "home": str(home), "lab": str(lab)}
    proc.terminate()


@pytest.fixture()
def pg(env, browser):
    ctx = browser.new_context(viewport={"width": 1024, "height": 768}, locale="en-US")    # a projector's screen
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(env["url"])
    page.wait_for_selector(".app")
    page.env = env
    yield page
    ctx.close()
    assert not errors, errors


def test_lab_defaults_templates_and_the_presenter_view(pg):
    # the lab's default (dark) is taken; the user never chose a theme
    pg.wait_for_function("window.__sv.state().theme === 'dark'")
    tpl = pg.evaluate("fetch('/api/templates').then(r => r.json())")
    lab = [x for x in tpl["builtin"] if x.get("lab")]
    assert [x["name"] for x in lab] == ["Servo lab"] and tpl["templates"] == []

    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    base = pg.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")

    pg.click(".topbar [aria-label='Settings']")
    settings_section(pg, "files")
    row = pg.locator(".dialog.settings .set-lab")
    row.wait_for()
    row.scroll_into_view_if_needed()
    assert row.is_visible()
    txt = row.text_content() or ""
    assert pg.env["lab"] in txt and "1 templates · 1 settings" in txt, txt
    settings_section(pg, "look")
    pg.locator(".dialog.settings .set-presenter button[role=radio]", has_text="On").click()
    pg.keyboard.press("Escape")
    pg.wait_for_function("document.documentElement.classList.contains('presenter')")
    big = pg.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")
    assert big == pytest.approx(base * 1.35, abs=0.6)
    assert S(pg, "s.presenter") is True
    # the line's own width is not changed (the work is not touched - nothing to undo)
    assert S(pg, "s.ws.tabs[0].plots[0].signals[0].width") == 2          # MR4: the default width

    # kept in the user's own settings, the lab's file untouched
    path = os.path.join(pg.env["home"], ".signalviewer", "ui_settings.json")
    end = time.monotonic() + 10
    while time.monotonic() < end and not (os.path.exists(path) and json.load(open(path, encoding="utf-8")).get("presenter")):
        pg.wait_for_timeout(50)
    assert json.load(open(path, encoding="utf-8"))["presenter"] is True
    assert json.load(open(os.path.join(pg.env["lab"], "settings.json"), encoding="utf-8")) == {"theme": "dark"}

    # Ctrl+K turns it off
    pg.keyboard.press("Control+k")
    pg.keyboard.type("Presenter view")
    item = pg.locator(".pal-item[data-cmd=presenter]")
    assert "turn off" in item.inner_text()
    item.click()
    pg.wait_for_function("!document.documentElement.classList.contains('presenter')")
    assert pg.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)") == pytest.approx(base, abs=0.1)
