"""CH2: a channel's anomalies (svcore/channel.py) - each kind injected once into a clean link and found, counted, at
its time; nothing found in the clean link."""
import struct

import numpy as np
import pytest

from svcore.bytestream import decode
from svcore.channel import KINDS, anomalies, count_signal
from svcore.example_data.make_serial_link import rx_frame, tx_frame

BYTE_S = 10 / 115200.0


def _serial(ev):
    t_out, b_out, free = [], [], 0.0
    for t, f in sorted(ev, key=lambda x: x[0]):
        at = max(t, free)
        for x in f:
            t_out.append(at)
            b_out.append(x)
            at += BYTE_S
        free = at + 0.0001
    return np.array(t_out), np.array(b_out, dtype=np.float64)


def link(fault=None, n=600, lat0=0.004, every=5):
    """A clean link: a handshake, TX SETPOINT 0x20 at 50 Hz with a counter byte, COMMAND 0x10 at 10 Hz answered by
    RX ACK 0x90 (the seq echoed) 4 ms later, RX ATTITUDE 0xA0 at 50 Hz - and one fault."""
    tx, rx = [], []

    def hs(t0, order=((0x01, 0x81), (0x02, 0x82))):
        for k, (a, b) in enumerate(order):
            tx.append((t0 + 0.01 * k, tx_frame(a, bytes([1, 0]))))
            rx.append((t0 + 0.01 * k + 0.004, rx_frame(b, bytes([1]))))
    hs(0.0)
    seq = 0
    for k in range(1, n):
        t = k * 0.02
        cnt = k & 0xFF
        if fault == "counter" and k >= 300:
            cnt = (k + 3) & 0xFF                          # 3 messages lost on the way: the counter jumps
        f = bytearray(tx_frame(0x20, bytes([cnt, 7, 9, 3])))
        if fault == "checksum" and k == 200:
            f[6] ^= 0x10
        if fault == "broken" and k == 250:
            f[2] = 0x3F                                   # the length byte hit: the frame runs past the next header
        if fault == "length" and k == 260:
            f = bytearray(tx_frame(0x20, bytes([cnt, 7, 9, 3, 0])))
        if not (fault == "gap" and 400 <= k < 440):       # SETPOINT silent 0.8 s
            tx.append((t, bytes(f)))
        if fault == "unknown" and k == 333:
            tx.append((t + 0.005, tx_frame(0x77, bytes([1, 2]))))
        if k % every == 0:
            p = bytes([seq & 0xFF, 1]) + struct.pack("<f", 1.0)
            tx.append((t + 0.002, tx_frame(0x10, p)))
            lat = lat0 + 0.0002 * (seq % 5)
            if fault == "late" and seq == 50:
                lat = 0.06
            if fault == "retry" and seq == 40:
                tx.append((t + 0.012, tx_frame(0x10, p)))
                rx.append((t + 0.012 + lat, rx_frame(0x90, bytes([seq & 0xFF, 0]))))
            elif not (fault == "unanswered" and seq in (30, 31)):
                rx.append((t + 0.002 + lat, rx_frame(0x90, bytes([seq & 0xFF, 0]))))
            seq += 1
        rx.append((t + 0.01, rx_frame(0xA0, bytes([5, 6, 7, k % 3]))))
    if fault == "reconnect":
        hs(n * 0.02 + 0.5)
    if fault == "handshake":
        hs(n * 0.02 + 0.5, ((0x02, 0x82), (0x01, 0x81)))
    return _serial(tx), _serial(rx)


def run(fault=None, **kw):
    (ta, ya), (tb, yb) = link(fault)
    return anomalies([("TX", decode([(ta, ya)])), ("RX", decode([(tb, yb)]))], **kw)


def test_a_clean_link_has_no_anomaly_and_its_patterns_are_found():
    r = run()
    assert r["total"] == 0 and set(r["counts"]) == set(KINDS)
    assert [s["header"] for s in r["sides"]] == ["AA 55", "EB 90"]
    assert [s["checksum"] for s in r["sides"]] == ["sum8", "crc16ccitt"]
    pair = [p for p in r["pairs"] if p["request"] == 0x10][0]
    assert pair["reply"] == 0x90 and pair["how"] == "id" and pair["mean"] == pytest.approx(0.0044, abs=0.0005)
    assert [(s["dir"], s["type"]) for s in r["handshake"][0]["steps"]] == [("TX", 1), ("RX", 0x81), ("TX", 2), ("RX", 0x82)]


@pytest.mark.parametrize("fault,kind,n,when", [
    ("checksum", "checksum", 1, 4.0), ("broken", "broken", 1, 5.0), ("length", "length", 1, 5.2),
    ("unknown", "unknown", 1, 6.665), ("counter", "counter", 1, 6.0), ("gap", "gap", 1, 7.98),
    ("unanswered", "unanswered", 2, 3.102), ("retry", "retry", 1, 4.112), ("late", "late", 1, 5.102),
    ("reconnect", "reconnect", 1, 12.5)])
def test_each_anomaly_is_found_counted_and_placed(fault, kind, n, when):
    r = run(fault)
    assert r["counts"][kind] == n, r["counts"]
    ev = r["events"]
    first = [ev["t"][i] for i in range(r["total"]) if ev["kind"][i] == kind][0]
    assert first == pytest.approx(when, abs=0.03)
    # the others stay quiet - but a retry repeats its seq, a broken frame is a message lost, and the replies that never
    # came are missing from the reply's own sequence: the counter says so too
    others = {k: v for k, v in r["counts"].items() if v and k != kind}
    assert set(others) <= {"retry": {"counter"}, "broken": {"counter"}, "unanswered": {"counter"}}.get(fault, set()), others


def test_a_handshake_out_of_order_is_its_own_anomaly():
    r = run("handshake")
    assert r["counts"]["reconnect"] == 1 and r["counts"]["handshake"] == 1
    i = r["events"]["kind"].index("handshake")
    assert "TX 0x02 → RX 0x82 → TX 0x01" in r["events"]["detail"][i]


def test_unknown_is_read_against_the_structure_when_there_is_one():
    r = run(None, known={"TX": [0x01, 0x02, 0x10], "RX": [0x81, 0x82, 0x90, 0xA0]})
    assert r["counts"]["unknown"] == r["sides"][0]["types"][0]["count"]      # every 0x20: not described
    assert r["byDir"]["TX"]["unknown"] > 0 and "unknown" not in r["byDir"]["RX"]


def test_the_count_so_far_steps_at_each_anomaly():
    r = run("unanswered")
    t, y = count_signal(r)
    assert y[0] == 0 and y[-1] == r["total"] == 3 and np.all(np.diff(y) >= 0)
    assert t[0] == pytest.approx(r["span"][0]) and t[-1] == pytest.approx(r["span"][1])


def test_the_op_messages_anomalies_both_ways():
    from svcore.bytestream import messages_signal
    (ta, ya), (tb, yb) = link("unanswered")
    t, y = messages_signal([(ta, ya), (tb, yb)], {"what": "anomalies", "link": True})
    assert y[-1] == 3                                   # 2 unanswered + the replies' sequence that skips them


def test_the_serial_link_example_counts():
    """The demo's faults (make_serial_link): 2 + 2 checksum errors, one broken frame, 18 commands unanswered (3 lost +
    15 in RX's dropout), one retry, the dropout's gaps on RX, one reconnect."""
    import os
    from svcore.example_data import REPO_EXAMPLES
    import csv
    rows = list(csv.reader(open(os.path.join(REPO_EXAMPLES, "serial_link", "link_tx_rx.csv"))))[1:]
    t = np.array([float(r[0]) for r in rows])
    a = np.array([float(r[1]) if r[1] else np.nan for r in rows])
    b = np.array([float(r[2]) if r[2] else np.nan for r in rows])
    r = anomalies([("TX", decode([(t, a)])), ("RX", decode([(t, b)]))])
    c = r["counts"]
    assert (c["checksum"], c["broken"], c["unanswered"], c["retry"], c["reconnect"], c["handshake"]) == (4, 1, 18, 1, 1, 0)
    assert c["gap"] == 3 and c["late"] == 0


def _counts(path):
    import csv
    rows = list(csv.reader(open(path)))[1:]
    t = np.array([float(r[0]) for r in rows])
    a = np.array([float(r[1]) if r[1] else np.nan for r in rows])
    b = np.array([float(r[2]) if r[2] else np.nan for r in rows])
    return anomalies([("TX", decode([(t, a)])), ("RX", decode([(t, b)]))])


def test_the_channel_example_writes_what_git_has_with_every_kind(tmp_path):
    """CH5: the two recordings of one link (make_channel.py's table): every anomaly kind in one of them, the counts
    different between them."""
    import os
    from svcore.example_data import REPO_EXAMPLES
    from svcore.example_data.make_channel import main
    main(str(tmp_path))
    ex = os.path.join(REPO_EXAMPLES, "channel")
    for f in ("link_run1.csv", "link_run2.csv"):
        assert (tmp_path / f).read_bytes() == open(os.path.join(ex, f), "rb").read()
    one, two = _counts(os.path.join(ex, "link_run1.csv")), _counts(os.path.join(ex, "link_run2.csv"))
    assert one["counts"] == {"checksum": 2, "broken": 1, "length": 1, "unknown": 1, "counter": 6, "gap": 3, "unanswered": 6,
                             "retry": 1, "late": 1, "reconnect": 1, "handshake": 0}
    assert two["counts"] == {"checksum": 7, "broken": 0, "length": 0, "unknown": 2, "counter": 11, "gap": 4, "unanswered": 10,
                             "retry": 1, "late": 4, "reconnect": 2, "handshake": 1}
    assert (one["total"], two["total"]) == (23, 42)
    assert all(one["counts"][k] or two["counts"][k] for k in KINDS)


def test_the_sniffers_own_anomalies_told_from_the_links():
    """CH12 (owner, 2026-11-27): a sniffer's glitch while the bytes between the devices were fine - told by how the link
    itself behaved (make_channel.py's table): a misread request that was answered, a request missing from the capture
    whose reply is there, an RX dropout through which the device's counter ran on (and the replies missing in it) -
    the capture's; a silence where the device's counter stopped - the link's."""
    import os
    from svcore.example_data import REPO_EXAMPLES
    one = _counts(os.path.join(REPO_EXAMPLES, "channel", "link_run1.csv"))
    c = one["causes"]
    assert c["checksum"] == {"link": 0, "capture": 1, "none": 1}
    assert c["gap"] == {"link": 1, "capture": 2, "none": 0} and c["unanswered"] == {"link": 0, "capture": 4, "none": 2}
    assert c["counter"]["capture"] == 1 and c["retry"] == {"link": 1, "capture": 0, "none": 0}
    assert one["byCause"] == {"link": 5, "capture": 8, "none": 10}
    ev = one["events"]
    i = next(k for k in range(one["total"]) if ev["kind"][k] == "checksum" and ev["cause"][k] == "capture")
    assert ev["t"][i] == pytest.approx(16.0, abs=0.01) and "answered" in ev["why"][i]
    # the serial link demo (no sniffer faults): its dropout and the replies missing in it are the link's (a reconnect)
    from svcore.example_data import REPO_EXAMPLES as R
    demo = _counts(os.path.join(R, "serial_link", "link_tx_rx.csv"))
    assert demo["causes"]["unanswered"]["link"] == 15 and demo["byCause"]["capture"] == 0


def test_two_clocks_apart_are_found_from_the_echoed_ids():
    """CH9: RX recorded by a logger whose clock is 2.5 s ahead - nothing answers in time; the echoed ids give the
    offset, and with RX moved by it the link reads as before."""
    (ta, ya), (tb, yb) = link("unanswered")
    a, b = decode([(ta, ya)]), decode([(tb + 2.5, yb)])
    r = anomalies([("TX", a), ("RX", b)])
    c = r["clock"]
    assert c and c["request"] == 0x10 and c["reply"] == 0x90 and c["shift"] == pytest.approx(2.5 + 0.004 - 0.001, abs=0.003)
    again = anomalies([("TX", a), ("RX", decode([(tb + 2.5 - c["shift"], yb)]))])
    assert again["clock"] is None and again["counts"]["unanswered"] == 2
    assert run("unanswered")["clock"] is None                       # one clock: nothing said


def test_similar_files_compared_what_stands_out_and_what_changed():
    """CH10: three recordings of one link - the one with many bad checksums stands out; a type only one has, and a reply
    time a file has far from the others', are said."""
    from svcore.channel import compare_files
    clean, unknown = run(), run("unknown")
    (ta, ya), (tb, yb) = link()
    slow = anomalies([("TX", decode([(ta, ya)])), ("RX", decode([(tb + 0.01, yb)]))])      # every reply 10 ms later
    noisy = {**clean, "counts": {**clean["counts"], "checksum": 9}}
    c = compare_files([("a", clean), ("b", unknown), ("c", slow), ("d", noisy)])
    assert c["standsOut"] == [{"file": "d", "kind": "checksum", "value": 9, "others": 0.0}]
    assert {"file": "b", "what": "type", "dir": "TX", "type": 0x77, "count": 1} in c["patterns"]
    lat = [x for x in c["patterns"] if x["what"] == "latency"]
    assert [x["file"] for x in lat] == ["c"] and lat[0]["value"] > 2 * lat[0]["others"]
    assert compare_files([("a", clean)]) == {"standsOut": [], "patterns": []}


def test_one_direction_alone_does_not_call_a_dropout_the_capture():
    """CH12: RX alone - an ACK's sequence number is the requester's, echoed: across the device's real dropout it jumps
    too, which is no proof that the device kept sending (only both directions, or the device's own counter, can say)."""
    import csv
    import os
    from svcore.example_data import REPO_EXAMPLES
    rows = list(csv.reader(open(os.path.join(REPO_EXAMPLES, "serial_link", "link_tx_rx.csv"))))[1:]
    t = np.array([float(r[0]) for r in rows])
    b = np.array([float(r[2]) if r[2] else np.nan for r in rows])
    r = anomalies([("RX", decode([(t, b)]))])
    assert r["counts"]["gap"] == 3 and r["byCause"]["capture"] == 0


def test_the_reply_window_is_the_streams_own():
    """REV B1: a slow device - a command a second, answered in 0.7 s: not paired within the 0.5 s default (no latency,
    no unanswered), paired when its stream says `reply: 1.0` (a link's two definitions: the longer)."""
    from svcore.bytestream import REPLY_WITHIN, reply_within
    assert reply_within() == REPLY_WITHIN == 0.5
    assert reply_within({"reply": 1.0}, {"reply": "0.2"}) == 1.0 and reply_within({"reply": "x"}, None, {"reply": -1}) == 0.5
    (ta, ya), (tb, yb) = link("unanswered", n=3000, lat0=0.7, every=50)
    sides = [("TX", decode([(ta, ya)])), ("RX", decode([(tb, yb)]))]
    assert not [p for p in anomalies(sides)["pairs"] if p["request"] == 0x10]
    r = anomalies(sides, timeout=reply_within({"reply": 1.0}))
    assert r["counts"]["unanswered"] == 2, r["counts"]
    pair = [p for p in r["pairs"] if p["request"] == 0x10][0]
    assert pair["reply"] == 0x90 and pair["mean"] == pytest.approx(0.70, abs=0.006)
