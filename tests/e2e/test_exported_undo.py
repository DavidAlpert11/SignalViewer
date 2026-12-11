"""C2 (owner, 2026-12-10): an exported page that lets the reader change something has Undo / Redo, as the decision
page. The Sweeps report's parallel plot - its filters (a drag along an axis), the mode, the colour and the sets shown -
each a step back with the page's buttons and Ctrl+Z / Ctrl+Y; made by the command line, opened as a file."""
import os
import subprocess
import sys

import pytest

pytest.importorskip("playwright.sync_api")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_sweeps_reports_parallel_plot_undoes_each_change(browser, tmp_path, lang):
    out = str(tmp_path / f"across.{lang}.html")
    ex = os.path.join(ROOT, "examples", "sweeps")
    subprocess.run([sys.executable, "-m", "signalviewer.cli", "sweep-across", os.path.join(ex, "payload_transfer.csv"),
                    "--question", os.path.join(ex, "payload_transfer.svsweep"), "--lang", lang, "--out", out],
                   cwd=os.path.join(ROOT, "backend"), env={**os.environ, "SV_OFFLINE": "1"}, check=True, capture_output=True)
    page = browser.new_page(viewport={"width": 1300, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("file://" + out)
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    page.wait_for_function("window.__svxPar && document.querySelectorAll('#svx-par .ln').length > 0")
    st = lambda: page.evaluate("window.__svxPar.state()")
    shown = lambda: page.evaluate("document.querySelectorAll('#svx-par .ln:not(.off)').length")
    un, re_ = page.locator("#svx-par .un"), page.locator("#svx-par .re")
    assert un.is_disabled() and re_.is_disabled()
    everything = shown()
    # a drag along the first axis keeps part of the runs: one step
    page.locator("#svx-par figure").first.scroll_into_view_if_needed()
    hit = page.locator("#svx-par figure").first.locator("rect.hit").first.bounding_box()
    x = hit["x"] + hit["width"] / 2
    page.mouse.move(x, hit["y"] + 8); page.mouse.down(); page.mouse.move(x, hit["y"] + hit["height"] / 3, steps=6); page.mouse.up()
    page.wait_for_function("Object.keys(window.__svxPar.state().flt).length === 1")
    assert shown() < everything and page.evaluate("window.__svxPar.history()") == {"undo": 1, "redo": 0}
    # the colour, then every set in one plot: two more steps
    cb = page.locator("#svx-par .cb")
    first_colour = cb.input_value()
    cb.select_option(index=1)
    page.locator("#svx-par .mode").select_option("every")
    assert st()["mode"] == "every" and st()["colour"] != first_colour
    assert page.evaluate("window.__svxPar.history()")["undo"] == 3
    # back, step by step: the button, then the keys
    un.click()
    assert st()["mode"] == "chosen" and page.locator("#svx-par .mode").input_value() == "chosen"
    page.keyboard.press("Control+z")
    assert st()["colour"] == first_colour and cb.input_value() == first_colour
    page.keyboard.press("Control+z")
    assert st()["flt"] == {} and shown() == everything and un.is_disabled()
    # and forward again
    page.keyboard.press("Control+y")
    assert len(st()["flt"]) == 1 and shown() < everything
    re_.click(); re_.click()
    assert st()["mode"] == "every" and re_.is_disabled()
    # Clear the filters is a step too
    page.locator("#svx-par .rs").click()
    assert st()["flt"] == {}
    un.click()
    assert len(st()["flt"]) == 1
    assert not errors
