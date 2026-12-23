"""EX: the GPS receiver's example (svcore/example_data/make_gps_drive.py) - a city drive under a bridge: its NMEA log, its
serial port byte by byte, its checks, its layout (en + he) and written report."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore import protocol as P  # noqa: E402
from svcore.example_data import make_gps_drive as gd  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gps_nmea")
FILES = ["city_drive.nmea", "city_drive_uart.csv"]


def test_the_bridge_is_in_the_data():
    """The fix is lost under the bridge (71 - 75 s), the satellites and the HDOP say why, the position comes back off
    the road and high; the maker's own sentence is counted, not read."""
    run, rep = P.load_nmea(os.path.join(EX, "city_drive.nmea"), "city_drive.nmea")
    assert rep["bad"] == 0 and rep["unknown"] == {"PRCVS": 139}
    lat, fix, sats, hdop, alt = (run.signals[n] for n in ("GGA.lat [deg]", "GGA.fix", "GGA.sats", "GGA.hdop", "GGA.alt [m]"))
    lost = lat.time[~np.isfinite(lat.data)]
    assert lost.min() == pytest.approx(71.0) and lost.max() == pytest.approx(74.8) and len(lost) == 20
    assert set(fix.data[(fix.time >= 71) & (fix.time < 75)]) == {0} and fix.data[fix.time < 60].min() == 2
    assert sats.data[sats.time < 60].min() >= 11 and 6 < sats.data[(sats.time > 66) & (sats.time < 71)].min() <= 8
    assert np.nanmax(hdop.data[hdop.time < 60]) < 1.0 and np.nanmax(hdop.data) > 4
    # after the bridge: ~30 m off the road and ~15 m high, settled by 82 s
    t = np.array([75.0, 84.0])
    tr = gd.truth(t)
    la, lo = np.interp(t, lat.time, lat.data), np.interp(t, run.signals["GGA.lon [deg]"].time, run.signals["GGA.lon [deg]"].data)
    n = np.radians(la - gd.LAT0) * gd.R_EARTH - tr["n"]
    e = np.radians(lo - gd.LON0) * gd.R_EARTH * np.cos(np.radians(gd.LAT0)) - tr["e"]
    off = np.hypot(n, e)
    assert 25 < off[0] < 35 and off[1] < 5
    assert np.interp(75.0, alt.time, alt.data) - tr["alt"][0] > 10


def test_the_serial_port_decodes_to_nmea_with_the_makers_sentence():
    d = np.genfromtxt(os.path.join(EX, "city_drive_uart.csv"), delimiter=",", names=True)
    assert d["time"][0] > 50 and d["time"][-1] < 110.1                    # the minute around the bridge, the drive's clock
    s = P.suggest([(d["time"], d["rx_byte"])])
    assert s["kind"] == "text" and s["checksum"] == "nmea"
    pr = next(m for m in s["messages"] if m["id"] == "PRCVS")
    assert [f["type"] for f in pr["fields"]] == ["number"] * 3
    out = P.parse([(d["time"], d["rx_byte"])], s)
    assert out["report"]["bad"] == 1 and out["report"]["messages"]["PRCVS"] == 60
    t, cn0 = out["signals"]["PRCVS.f1"]
    _t, jam = out["signals"]["PRCVS.f2"]
    under = (t >= 71) & (t < 75)
    assert cn0[t < 60].min() > 38 and cn0[under].max() < 20             # the signal strength falls under the bridge
    assert jam.max() - jam.min() <= 5                                    # nobody jams it


def test_the_checks_fail_at_the_bridge_only():
    """Its checks file is found beside the log (not beside the serial port's file); four requirements fail, every one
    between 64 and 84 s; the speed and the altitude's range pass."""
    from app import checks as ck
    path = os.path.join(EX, "city_drive.nmea")
    assert ck.checks_file_for(path).endswith("city_drive.checks.json")
    assert ck.checks_file_for(os.path.join(EX, "city_drive_uart.csv")) is None
    res = {r["name"]: r for r in ck.run_checks(path, ck.load_checks(ck.checks_file_for(path)))["results"]}
    failed = sorted(n for n, r in res.items() if r["status"] == "fail")
    assert failed == ["A valid fix all the way (quality 1 or better)", "Altitude changes at most 4 m/s (a car on a road)",
                      "At least 6 satellites in use", "HDOP at most 2.5"], res
    assert all(r["status"] == "pass" for n, r in res.items() if n not in failed)
    assert all(64 <= r["first"] <= 84 for n, r in res.items() if "first" in r)


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_layout_and_report_fit_the_recordings(lang, suffix):
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from app.store import Store
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"city_drive.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"city_drive_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"].endswith(f"-{lang}")
    st = Store()
    rids = [st.open_file(os.path.join(EX, f)).id for f in FILES]
    runs = st.list()
    bind = tplm.auto_bind(tplm.expand(tpl, [tpl]), runs)
    assert [bind[s["id"]] for s in tpl["slots"]] == rids
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 4
    obj = res["tabs"][0]["plots"][0]["objects"][0]
    assert obj["lat"].endswith("GGA.lat [deg]") and obj["colorSig"].endswith("GGA.hdop")
    _, items, problems = prepare(st, tpl["report"]["text"], rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"summary", "trajectory", "requirements", "states", "messages"}
    values = [it for it in items if it["kind"] == "value"]
    out = evaluate_fields(values, field_context(st))
    assert not [r for r in out if r.get("error")]
    text = {v["src"].strip(): r["text"] for v, r in zip(values, out)}
    assert text["min({GGA.sats}) :.0f"] == "0" and text["max({GGA.hdop}) :.1f"] == "4.3"



def test_the_report_reads_the_port_s_sentences():
    """FI 15: `[[messages]]` on the receiver's port byte by byte - NMEA text, no binary frames - reports its sentences:
    a row per sentence id with its count and period, the one with a wrong checksum counted."""
    from app.reportparts import Part, find_streams, messages
    from app.store import Store
    st = Store()
    st.open_file(os.path.join(EX, "city_drive_uart.csv"))
    rids = [r for r in st.runs if r != "derived"]
    found = find_streams(st, rids)
    assert [s_["name"] for s_ in found] == ["rx_byte"] and found[0]["r"]["text"]
    items, extra = [], {}
    p = Part(st, items, extra, "en")
    messages(p, rids, "", {})
    md = "\n".join(p.md)
    assert "1,002 messages found: 1,001 good, 1 bad checksum" in md and "**Text sentences** - each starts with `$`" in md and "checksum NMEA." in md
    row = next(ln for ln in md.splitlines() if ln.startswith("| GNGGA |"))
    assert "| 300 |" in row and "| 0.2 |" in row
    assert "GPGSV" in md and "PRCVS" in md and items                          # the rate / interval plots
