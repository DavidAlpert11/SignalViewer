"""LM-1: File ▾ → Live links and settings… - one form for every link, a pill beside Live for a running one, the
recording's file with Show in folder / Copy the path; while a link is connected live mode does not stop by itself and
the recording's data quality is not announced (it is judged when the link stops).

    python -m pytest tests/e2e/test_live_links.py -q
"""
import os
import socket
import time

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, live_settings, open_files, pg, set_language  # noqa: E402,F401

NMEA = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gps_nmea", "receiver.nmea")
SVRAW = "window.__sv.state().runs.find(r => r.name.endsWith('.svraw'))"


def test_one_form_and_a_link_that_keeps_being_followed(pg):
    open_files(pg, "run_a.csv")
    live_settings(pg)
    # one form: the messages first, one Connection box; this PC by default; the file options folded
    assert pg.locator(".live-pop .link-conn").count() == 1 and pg.locator(".live-pop h3").nth(1).inner_text() == "Connect a link"
    assert pg.locator(".link-conn").input_value() == "udp:127.0.0.1:5600"
    opts = pg.locator(".link-structure option").all_inner_texts()
    assert opts[0].startswith("Bytes") and any(o.startswith("MAVLink") for o in opts) and "A structure file…" in opts
    assert not pg.locator(".live-files").evaluate("d => d.open") and pg.locator(".live-files select").count() == 2
    pg.locator(".link-structure").select_option("mav")
    assert pg.locator(".link-conn").input_value().startswith("udpin:127.0.0.1") and pg.get_by_role("button", name="Connect and record").is_visible()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    pg.locator(".link-structure").select_option(label="NMEA 0183")
    pg.locator(".link-conn").fill(f"udp:127.0.0.1:{port}")
    pg.evaluate("window.__sv.setState({ liveAutoStop: 3 })")              # "stop after no new data for" 3 s
    pg.locator(".link-listen").click()
    pg.wait_for_selector(".link-running[data-kind=link] .link-stop")
    lines = open(NMEA, "rb").read().splitlines(keepends=True)
    tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for ln in lines[:200]:
        tx.sendto(ln, ("127.0.0.1", port))
        time.sleep(0.002)
    pg.wait_for_function(f"!!{SVRAW} && window.__sv.state().streaming", timeout=30000)
    # the card: what arrived, the file by its name (not a path cut in the middle), Show in folder, Copy the path
    path = S(pg, "s.rawlink.path")
    assert pg.locator(".link-rec-name bdi").inner_text() == os.path.basename(path)
    assert pg.locator(".link-show").is_visible()
    pg.locator(".link-copy").click()
    pg.wait_for_function("navigator.clipboard.readText().then(t => t.endsWith('.svraw'))")
    assert pg.evaluate("navigator.clipboard.readText()") == path
    pg.wait_for_selector(".link-stats bdi[dir=ltr]")
    pg.keyboard.press("Escape")
    # a pill beside Live for the byte link too; nothing arrives for longer than the idle time: still followed
    pg.wait_for_selector(".topbar .link-pill")
    pg.wait_for_timeout(6500)                                             # guards "nothing happens": past the idle time, still followed
    assert S(pg, "s.streaming") is True and pg.locator(".live-btn.on").count() == 1
    rid = S(pg, "s.runs.find(r => r.name.endsWith('.svraw')).id")
    assert rid not in S(pg, "Object.keys(s.quality)")                     # no quality alarm on a file seconds old
    assert not any("findings in" in x for x in pg.locator(".toast").all_inner_texts())
    n0 = S(pg, "s.runs.find(r => r.name.endsWith('.svraw')).samples")
    for ln in lines[200:500]:                                             # bytes come again: the screen has them
        tx.sendto(ln, ("127.0.0.1", port))
        time.sleep(0.002)
    pg.wait_for_function(f"{SVRAW}.samples > {n0}", timeout=30000)
    # Hebrew: a number with its unit stays left to right
    set_language(pg, "he")
    pg.locator(".topbar .link-pill").click()
    pg.wait_for_selector(".live-pop .link-stats bdi[dir=ltr]")
    assert pg.locator(".live-pop .link-stats bdi[dir=ltr]").count() == 2
    assert "kB" in pg.locator(".live-pop .link-stats bdi[dir=ltr]").first.inner_text()
    pg.locator(".link-stop").click()
    pg.wait_for_selector(".link-listen")
    pg.wait_for_selector(".topbar .link-pill", state="detached")
    pg.wait_for_function(f"Object.keys(window.__sv.state().quality).includes('{rid}')", timeout=20000)   # judged on Stop
    assert os.path.isfile(path)
