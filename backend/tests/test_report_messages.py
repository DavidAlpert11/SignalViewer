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
    assert lead.startswith("**In all: 3821 messages** of 10 types in 2 stream(s), 55411 bytes - 13 not in any message")
    assert "4 checksum error(s); 1 gap(s), the longest 1.51 s" in lead
    assert "| tx_byte | 1829 | 5 | 22969 | 13 (" in md and "| **all** | 3821 | 10 | 55411 |" in md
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
