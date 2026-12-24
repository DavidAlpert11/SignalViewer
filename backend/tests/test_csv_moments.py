"""WA-1: a date and a clock in one cell outside ISO 8601 (Excel, many loggers), and the units in a row of their own."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore.csv_loader import append_new_rows, load_csv  # noqa: E402

T0 = 1797844443.0                                   # 2026-12-21 09:14:03, the clock as it is written


def _load(p):
    return load_csv(str(p), [str(p)])


@pytest.mark.parametrize("cell, how", [
    ("21/12/2026 09:14:0{}.250", "dmy"), ("21.12.2026 09:14:0{}.250", "dmy"), ("21-12-26 9:14:0{}.250", "dmy"),
    ("12/21/2026 09:14:0{}.250", "mdy"), ("12/21/2026 9:14:0{}.250 AM", "mdy"), ("2026/12/21 09:14:0{}.250", "iso"),
    ("21-Dec-2026 09:14:0{}.250", "name")])
def test_dates_as_excel_and_loggers_write_them(tmp_path, cell, how):
    p = tmp_path / "a.csv"
    p.write_text("Time;Speed\n" + "".join(f"{cell.format(3 + i)};{i}.5\n" for i in range(4)))
    r = _load(p)
    assert r is not None and np.allclose(r.time, T0 + 0.25 + np.arange(4), atol=1e-5)
    assert r.load_report["dateRead"] == how and r.signals["Speed"].data.tolist() == [0.5, 1.5, 2.5, 3.5]


def test_afternoon_and_midnight_of_a_twelve_hour_clock(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("Time,x\n12/21/2026 12:00:00 AM,1\n12/21/2026 12:30:00 PM,2\n12/21/2026 1:00:00 PM,3\n")
    assert np.allclose(np.diff(_load(p).time), [12.5 * 3600, 1800])


def test_the_order_of_day_and_month_nothing_tells_is_said(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("Time,x\n05/06/2026 10:00:00,1\n05/06/2026 10:00:01,2\n")
    r = _load(p)
    assert r.load_report["dateRead"] == "dmy?" and np.allclose(np.diff(r.time), 1)
    p.write_text("Time,x\n06/05/2026 23:59:59,1\n06/06/2026 00:00:00,2\n")          # over midnight: a day, not a month
    r = _load(p)
    assert r.load_report["dateRead"] == "mdy" and np.allclose(np.diff(r.time), 1)


def test_what_is_no_date_is_still_refused(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("Time,x\n31/31/2026 10:00:00,1\n30/30/2026 10:00:01,2\n")
    assert _load(p) is None


def test_a_row_of_units_gives_the_units_and_is_no_lost_row(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("Time;Speed;P out;T bearing;Valve open;Mode\n;rpm;bar;degC;-;\n"
                 "21/12/2026 09:14:03;1;2.5;24;0;IDLE\n21/12/2026 09:14:04;2;2.6;25;1;RUN\n", encoding="utf-8")
    r = _load(p)
    assert {n: s.unit for n, s in r.signals.items()} == {"Speed": "rpm", "P out": "bar", "T bearing": "degC", "Valve open": None, "Mode": None}
    assert r.load_report["unitsRow"] and r.load_report["droppedRows"] == 0 and r.sample_count == 2


def test_a_first_row_of_states_or_numbers_is_no_row_of_units(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("time,mode,x\n0,IDLE,1\n1,RUN,2\n")
    r = _load(p)
    assert not r.load_report.get("unitsRow") and r.sample_count == 2 and r.signals["x"].unit is None
    p.write_text("time,mode,x\n0,IDLE,nan\n1,RUN,2\n")
    assert not _load(p).load_report.get("unitsRow")


def test_live_rows_are_read_in_the_order_of_the_file(tmp_path):
    p = tmp_path / "a.csv"
    p.write_bytes(b"Time,x\n12/12/2026 10:00:00,1\n13/12/2026 10:00:00,2\n")
    r = _load(p)
    with open(p, "ab") as f:
        f.write(b"14/12/2026 10:00:00,3\n")
    assert append_new_rows(r) == 1 and np.allclose(np.diff(r.time), 86400) and r.signals["x"].data.tolist() == [1, 2, 3]
