"""CSV files from other locales and loggers: a decimal comma (1,5 with ';' between columns) and
ISO 8601 date-times in the time column."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore.csv_loader import detect_decimal_comma, load_csv  # noqa: E402


def _load(p):
    return load_csv(str(p), [str(p)])


def test_decimal_comma_is_read_as_numbers(tmp_path):
    p = tmp_path / "eu.csv"
    p.write_text("time;speed;mode\n0,0;1,5;IDLE\n0,5;-2,25;RUN\n1,0;3;RUN\n")
    r = _load(p)
    assert r.time.tolist() == [0.0, 0.5, 1.0]
    assert r.signals["speed"].data.tolist() == [1.5, -2.25, 3.0] and r.signals["speed"].labels is None
    assert r.signals["mode"].labels == {0: "IDLE", 1: "RUN"}


def test_decimal_point_files_are_untouched(tmp_path):
    p = tmp_path / "us.csv"
    p.write_text("time;speed\n0.0;1.5\n0.5;2.5\n")
    assert not detect_decimal_comma(str(p), ";")
    assert _load(p).signals["speed"].data.tolist() == [1.5, 2.5]
    q = tmp_path / "comma.csv"
    q.write_text("time,speed\n0,1\n1,2\n")              # a comma delimiter is never a decimal comma
    assert not detect_decimal_comma(str(q), ",")


@pytest.mark.parametrize("stamp", ["2026-01-01T10:00:0{}", "2026-01-01T10:00:0{}Z", "2026-01-01 10:00:0{}"])
def test_iso_date_times_are_seconds_since_1970(tmp_path, stamp):
    p = tmp_path / "iso.csv"
    p.write_text("timestamp,a\n" + "".join(f"{stamp.format(i)},{i}\n" for i in range(3)))
    r = _load(p)
    t0 = 1767261600.0                                   # 2026-01-01 10:00:00 UTC
    assert np.allclose(r.time, [t0, t0 + 1, t0 + 2])


def test_first_column_that_does_not_go_up_is_not_the_time(tmp_path):
    """No column named as a time: the first one was the time anyway, and the rows were SORTED by it."""
    p = tmp_path / "t.csv"
    p.write_text("a,b\n5,1\n3,2\n9,3\n")
    r = _load(p)
    assert r.time.tolist() == [0.0, 1.0, 2.0] and r.time_source is None
    assert r.signals["a"].data.tolist() == [5.0, 3.0, 9.0] and r.signals["b"].data.tolist() == [1.0, 2.0, 3.0]
    q = tmp_path / "names.csv"                            # text first: it opened with no data before
    q.write_text("name,v\nfoo,1\nbar,2\n")
    r = _load(q)
    assert r.signals["name"].labels == {0: "foo", 1: "bar"} and r.signals["v"].data.tolist() == [1.0, 2.0]
    m = tmp_path / "mono.csv"                             # a first column that goes up is still the time
    m.write_text("a,b\n1,2\n3,4\n5,6\n")
    assert _load(m).time.tolist() == [1.0, 3.0, 5.0]
    n = tmp_path / "named.csv"                            # a named time column is sorted, as before
    n.write_text("time,a\n0,1\n1,2\n0.5,3\n")
    r = _load(n)
    assert r.time.tolist() == [0.0, 0.5, 1.0] and r.signals["a"].data.tolist() == [1.0, 3.0, 2.0]


def test_row_number_time_goes_on_in_live_mode(tmp_path):
    from svcore.csv_loader import append_new_rows
    p = tmp_path / "live.csv"
    p.write_text("a,b\n5,1\n3,2\n")
    r = _load(p)
    with open(p, "a") as f:
        f.write("7,3\n1,4\n")
    assert append_new_rows(r) == 2
    assert r.time.tolist() == [0.0, 1.0, 2.0, 3.0] and r.signals["a"].data.tolist() == [5.0, 3.0, 7.0, 1.0]


def test_a_headerless_file_keeps_its_first_row(tmp_path):
    """A first line of only numbers is data (names Col0, Col1 ...), not a header - it was dropped without a word."""
    from svcore.csv_loader import preview_csv
    p = tmp_path / "nohdr.csv"
    p.write_text("0,1,2\n1,2,3\n2,3,4\n3,4,5\n")
    r = _load(p)
    assert r.time.tolist() == [0.0, 1.0, 2.0, 3.0] and list(r.signals) == ["Col1", "Col2"]
    rows, names = preview_csv(str(p))
    assert names == ["Col0", "Col1", "Col2"] and rows[0] == ["0", "1", "2"]
    h = tmp_path / "hdr.csv"                                         # a header with a number-like name next to words
    h.write_text("time,2nd\n0,1\n1,2\n")
    assert list(_load(h).signals) == ["2nd"]


def test_a_latin1_file_is_read_as_windows_1252_not_with_replacement_characters(tmp_path):
    from svcore.csv_loader import preview_csv
    p = tmp_path / "latin.csv"
    p.write_bytes("time,temp\u00e9\n0,1\n1,2\n2,3\n".encode("cp1252"))
    r = _load(p)
    assert list(r.signals) == ["temp\u00e9"] and r.encoding == "cp1252"
    assert preview_csv(str(p))[1] == ["time", "temp\u00e9"]
    u = tmp_path / "utf.csv"                                         # valid UTF-8 stays UTF-8
    u.write_bytes("time,temp\u00e9\n0,1\n1,2\n".encode("utf-8"))
    assert list(_load(u).signals) == ["temp\u00e9"] and _load(u).encoding.startswith("utf-8")


def test_a_hebrew_windows_file_is_read_as_windows_1255(tmp_path):
    p = tmp_path / "heb.csv"
    p.write_bytes("זמן,טמפרטורה\n0,1\n1,2\n2,3\n".encode("cp1255"))
    r = _load(p)
    assert list(r.signals) == ["טמפרטורה"] and r.encoding == "cp1255"
    m = tmp_path / "mixed.csv"                                       # a Latin accent next to Hebrew letters is not Latin-1 text
    m.write_bytes("time,גובה\n0,1\n1,2\n".encode("cp1255"))
    assert list(_load(m).signals) == ["גובה"] and _load(m).encoding == "cp1255"
    f = tmp_path / "fr.csv"                                          # French / German Latin-1 stays Windows-1252
    f.write_bytes("time,été,Größe\n0,1,2\n1,2,3\n".encode("cp1252"))
    assert list(_load(f).signals) == ["été", "Größe"] and _load(f).encoding == "cp1252"


def test_a_short_headerless_semicolon_decimal_comma_file_keeps_its_first_row(tmp_path):
    from svcore.csv_loader import detect_delimiter
    p = tmp_path / "small.csv"
    p.write_text("1,5;2,5\n3,5;4,5\n5,5;6,5\n")
    assert detect_delimiter(str(p)) == ";"
    r = _load(p)
    assert [len(s.data) for s in r.signals.values()] == [3] and list(r.signals) == ["Col1"]
    q = tmp_path / "plain.csv"                                       # a comma file with a stray semicolon-free layout is untouched
    q.write_text("a,b\n1,2\n3,4\n")
    assert detect_delimiter(str(q)) == ","
