"""RG9 (owner, 2026-12-16: "how many messages were found in all, how long a message took - a histogram"): the
messages part's totals and its histograms, on the serial link example (TX and RX of one link)."""
import os

from app.reportparts import expand_all
from app.store import Store

LINK = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "serial_link", "link_tx_rx.csv")


def test_the_totals_and_the_histograms():
    st = Store()
    rid = st.open_file(LINK).id
    items = [{"kind": "part", "part": "messages", "arg": "", "opts": [], "runs": [rid]}]
    md = expand_all(st, "⟦0⟧", items, "en")[0]
    lead = md.strip().split("\n\n")[0]
    # every message counted, both directions; the bytes in no message (a broken frame's, outside one) said
    # MSG-1: the one count - a broken frame is a message found too (1829 + 1); real singular and plural
    assert lead.startswith("**In all: 3,822 messages** of 10 types in 2 streams, 55,411 bytes - 13 not in any message")
    assert "4 checksum errors; 1 gap of 1.51 s." in lead
    assert "| tx_byte | 1830 | 5 | 22969 | 13 (" in md and "| **all** | 3822 | 10 | 55411 |" in md
    hists = [it for it in items if it.get("kind") == "plots" and it["plots"][0]["mode"] == "hist"]
    per_type, latency, duration = hists
    assert per_type["grid"]["cols"] == 2 and [sp["title"] for sp in per_type["plots"]][:2] == ["tx_byte 0x20", "tx_byte 0x10"]
    assert all(len(sp["signals"]) == 1 for sp in per_type["plots"])        # a type every 20 ms and one every 20 s: no shared axis
    assert latency["plots"][0]["title"].startswith("How long a request waited") and latency["plots"][0]["histNorm"] == "pct"
    assert duration["plots"][0]["title"].startswith("How long a message took on the line")
    # the histograms count every interval (the page's histogram reads the part's series: all of them)
    from app.report import plot_data
    from app.reportparts import WithExtra
    _md, extra = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "messages", "arg": "", "opts": [], "runs": [rid]}], "en")
    d = plot_data(WithExtra(st, extra), per_type["plots"][0], True)
    assert d["hist"]["series"][0]["n"] == 1496                                 # 1497 messages of 0x20: 1496 intervals


def test_a_perfect_clocks_histogram_is_drawn():
    """RG12 (the e2e of the serial link example): the next day's TX has types at an exact period - each interval's
    histogram is drawn, none says its signals are not open"""
    from app.report import plot_data
    from app.reportparts import WithExtra
    st = Store()
    rids = [st.open_file(p).id for p in (LINK, LINK.replace("link_tx_rx.csv", "link_tx_rx_day2.csv"))]
    items = [{"kind": "part", "part": "messages", "arg": "", "opts": [], "runs": rids}]
    _md, extra = expand_all(st, "\u27e60\u27e7", items, "en")
    specs = [sp for it in items if it.get("kind") == "plots" for sp in it["plots"] if sp["mode"] == "hist"]
    assert specs and all(plot_data(WithExtra(st, extra), sp, True).get("hist") for sp in specs)


def _defined(st, lang="en"):
    import json
    ex = os.path.dirname(LINK)
    a, b = (st.open_file(p).id for p in (LINK, LINK.replace("link_tx_rx.csv", "link_tx_rx_day2.csv")))
    S = lambda n: json.load(open(os.path.join(ex, n), encoding="utf-8"))
    defs = [{"id": "m", "sources": [f"{a}/tx_byte", f"{a}/rx_byte"], "carries": "pair",
             "structures": {"TX": S("link_tx.svmsg.json"), "RX": S("link_rx.svmsg.json")}}]
    return expand_all(st, "⟦0⟧", [{"kind": "part", "part": "messages", "arg": "", "opts": [], "runs": [a, b], "streams": defs}], lang)[0]


def test_the_names_given_in_step_3_one_packet_table_per_framing_and_one_count():
    """MSG-1 (the review's item 7): the message types by the names of the stream's structure, the packet's make-up
    once per distinct framing, no list of the first 40 types, the count the Messages panel gives, real plurals."""
    md = _defined(Store())
    assert "| SETPOINT (0x20) | 1497 |" in md and "| ATTITUDE (0xA0) | 1423 |" in md
    assert "5 kinds: HELLO (0x01), CONFIG (0x02), HEARTBEAT (0x05), COMMAND (0x10), SETPOINT (0x20)" in md
    assert "HEARTBEAT (0x05): 1 byte," in md and "1 bytes" not in md
    assert "| tx_byte COMMAND (0x10) | rx_byte ACK (0x90) |" in md and "**Unanswered** (COMMAND): 18" in md
    # one naming of a direction: the defined "tx_byte TX" and the next day's "tx_byte" are both tx_byte
    assert "tx_byte TX" not in md and "**tx_byte** (link_tx_rx.csv)" in md and "**tx_byte** (link_tx_rx_day2.csv)" in md
    assert "**1,830 messages found: 1,827 good, 2 bad checksum, 1 broken** in" in md
    assert "**2,093 messages found: 2,092 good, 1 bad checksum**" in md
    # two framings in four streams: two packet tables, the other two say whose they repeat; the same names there
    assert md.count("**The packet** - what every message") == 2
    assert "**The packet** - the same as in tx_byte (link_tx_rx.csv)." in md and "the same as in rx_byte (link_tx_rx.csv)." in md
    assert "| SETPOINT (0x20) | 1499 |" in md
    assert "The messages in order" not in md and "(s)" not in md.replace("(s) |", "").replace("(s):", "").replace("at (s)", "")
    assert "1 errors" not in md and "1 broken frames" not in md


def test_the_part_in_hebrew_singular_forms():
    md = _defined(Store(), "he")
    assert "נמצאו 1,830 הודעות: 1,827 תקינות, 2 עם checksum שגוי, אחת שבורה" in md
    assert "פער אחד של 1.51 ש'" in md and "בית אחד" in md and "| checksum |" in md
    assert "1 מסגרות" not in md and "המסגרת =" not in md
