"""1.40 (owner, 2026-11-29: "allow a template for decoding messages and for the messages' structure"): a stream's
whole set-up saved as a decoding template; a file with the same signal names is offered it on opening (a toast) and
on the Messages page, and one click decodes it into recordings.

    python -m pytest tests/e2e/test_decoding_templates.py -q
"""
import json
import os
import shutil

import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg  # noqa: E402,F401

DEMO = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "serial_link")


def _messages(pg):
    pg.keyboard.press("Control+k")
    pg.keyboard.type("Messages")
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".page.messages, .side.messages")


def test_a_decoding_template_decodes_another_file_in_one_click(pg):
    for n in ("link_a.csv", "link_b.csv"):
        shutil.copy(os.path.join(DEMO, "link_tx_rx.csv"), os.path.join(pg.env["data"], n))
    tx = json.load(open(os.path.join(DEMO, "link_tx.svmsg.json")))
    rx = json.load(open(os.path.join(DEMO, "link_rx.svmsg.json")))
    open_files(pg, "link_a.csv")
    rid = S(pg, "s.runs.find(r => r.name === 'link_a.csv').id")
    # the stream defined as the user would (TX / RX pair, a structure each)
    pg.evaluate("""([rid, tx, rx]) => { const ws = structuredClone(window.__sv.state().ws);
        ws.messageStreams = [{ id: 'm1', sources: [rid + '/tx_byte', rid + '/rx_byte'], carries: 'pair', structures: { TX: tx, RX: rx } }];
        window.__sv.state().commit(() => ws); }""", [rid, tx, rx])
    _messages(pg)
    pg.locator(f".msgp-stream[data-key='{rid}/tx_byte,{rid}/rx_byte'] .msgp-stream-more").click()
    pg.locator(".menu.ctx button", has_text="Save as a decoding template").click()
    pg.locator(".dialog.small input").fill("Ground link")
    pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_selector(".toast:has-text('Ground link')")
    pg.wait_for_selector(".dt-list li:has-text('Ground link')")
    # another file with the same signals: offered on opening, decoded in one click
    open_files(pg, "link_b.csv", clear=False)
    rb = S(pg, "s.runs.find(r => r.name === 'link_b.csv').id")
    offer = pg.locator(f".dt-offer[data-run='{rb}']")                 # MSG-1: the offer is the panel's card, no toast over it
    offer.wait_for(timeout=20000)
    assert "Ground link" in offer.inner_text()
    pg.locator(f".dt-offer[data-run='{rb}'] .dt-decode").click()
    pg.wait_for_function(f"(window.__sv.state().ws.messageStreams || []).some(m => m.sources[0] === '{rb}/tx_byte' && (m.made || []).length === 2)", timeout=30000)
    assert S(pg, "s.runs.filter(r => r.name.endsWith('- messages')).length") >= 2
    assert pg.locator(f".dt-offer[data-run='{rb}']").count() == 0
