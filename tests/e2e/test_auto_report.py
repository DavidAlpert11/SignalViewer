"""AR (owner, 2026-12-10: "automatic reports for recordings and Sweeps - something good, it is important"): the
automatic report made by the command line, opened as a file with no server - its answer and key numbers on the first
screen above the folded sections (AR 1), no latitude / longitude plots beside its map (AR 2), and its map opening on
the whole track although it was folded shut when the page loaded (AR 3)."""
import os
import subprocess
import sys

import pytest

pytest.importorskip("playwright.sync_api")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _report(tmp_path, name, lang="en"):
    out = tmp_path / ("%s.%s.html" % (name, lang))
    env = {**os.environ, "SV_OFFLINE": "1"}
    subprocess.run([sys.executable, "-m", "signalviewer.cli", "report", "--auto", os.path.join(ROOT, "examples", name),
                    "--lang", lang, "--out", str(out)], cwd=os.path.join(ROOT, "backend"), env=env, check=True, capture_output=True)
    return str(out)


def test_the_automatic_report_answers_first_and_its_map_shows_the_whole_track(browser, tmp_path):
    path = _report(tmp_path, "uav_flight.csv")
    page = browser.new_page(viewport={"width": 1300, "height": 900})
    page.goto("file://" + path)
    page.wait_for_selector("details.sec")
    first = page.locator("main").inner_text()[:900]                    # TM: the question, the identity, then a glance
    assert "Did this recording meet its declared criteria" in first and "At a glance:" in first and "Travelled" in first
    top = page.evaluate("document.querySelector('details.sec').getBoundingClientRect().top")
    assert top < 900                                                   # the answer and the sections on the first screen
    titles = page.evaluate("[...document.querySelectorAll('p.ptitle')].map(e => e.textContent)")   # folded: hidden
    assert titles and not any("GPS.Lat" in t or "GPS.Lng" in t for t in titles)     # RP-1: no plot per signal; the track is the map's
    # the map: folded shut at load, opened by the reader - every point of the track inside its frame
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    frame_el = page.locator("iframe").first
    frame_el.scroll_into_view_if_needed()
    frame = frame_el.element_handle().content_frame()
    frame.wait_for_function("typeof objs !== 'undefined' && cv.clientWidth > 0")
    page.wait_for_timeout(500)
    inside = frame.evaluate("""() => { const W = cv.width, H = cv.height; let n = 0, out = 0;
        for (const o of objs) for (let i = 0; i < o.X.length; i++) { const [x, y] = toPx(o.X[i], o.Y[i]); n++;
          if (x < 0 || y < 0 || x > W || y > H) out++; }
        return [n, out]; }""")
    assert inside[0] > 100 and inside[1] == 0, inside
    page.close()


def test_the_automatic_report_in_hebrew(browser, tmp_path):
    page = browser.new_page()
    page.goto("file://" + _report(tmp_path, "uav_flight.csv", "he"))
    page.wait_for_selector("details.sec")
    first = page.locator("main").inner_text()[:900]
    assert "האם ההקלטה עמדה בקריטריונים שהוצהרו" in first and "במבט אחד:" in first
    assert page.evaluate("document.documentElement.dir") == "rtl"
    page.close()
