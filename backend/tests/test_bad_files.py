"""Damaged, empty, unsupported and mislabelled files: each gets a clear reason (and a code the UI
translates), never a raw exception, and never stops the other files of the same open."""
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.store import store  # noqa: E402

client = TestClient(app)
SAMPLE_ULG = os.path.join(os.path.dirname(__file__), "data", "sample.ulg")


@pytest.fixture(autouse=True)
def _clean():
    yield
    for rid in list(store.order):
        store.remove(rid)


def _write(tmp_path, name, data: bytes):
    p = tmp_path / name
    p.write_bytes(data)
    return str(p)


CASES = [
    ("empty.csv", b"", "empty"),
    ("empty.mat", b"", "empty"),
    ("empty.bin", b"", "empty"),
    ("header.csv", b"a,b\n", "csvNoRows"),
    ("words.csv", b"name,city\nx,y\nz,w\n", "csvNoNumbers"),
    ("random.csv", bytes(range(256)) * 50, "binaryText"),
    ("random.mat", b"\x01\x02junk" * 500, "badMat"),
    ("sheet.xlsx", b"PK\x03\x04", "unsupported"),
    ("noext", b"1,2\n3,4\n", "unsupported"),
    ("matlab.csv", b"MATLAB 5.0 MAT-file, junk", "wrongExt"),
]


@pytest.mark.parametrize("name,data,code", CASES, ids=[c[0] for c in CASES])   # short ids: the data is long (Windows limits env vars to 32767 chars)
def test_bad_file_has_a_clear_reason(tmp_path, name, data, code):
    p = _write(tmp_path, name, data)
    r = client.post("/api/files/open", json={"paths": [p]}).json()
    assert r["opened"] == []
    err = r["errors"][0]
    assert err["code"] == code, err
    assert "Unexpected error" not in err["message"]


def test_flight_log_with_wrong_extension(tmp_path):
    p = str(tmp_path / "flight.csv")
    shutil.copy(SAMPLE_ULG, p)
    err = client.post("/api/files/open", json={"paths": [p]}).json()["errors"][0]
    assert err["code"] == "wrongExt" and err["params"]["real"] == ".ulg"


def test_one_bad_file_does_not_stop_the_others(tmp_path):
    bad = _write(tmp_path, "bad.mat", b"not a mat file at all" * 10)
    good = _write(tmp_path, "good.csv", b"t,v\n0,1\n1,2\n2,3\n")
    r = client.post("/api/files/open", json={"paths": [bad, good]}).json()
    assert [o["name"] for o in r["opened"]] == ["good.csv"]
    assert r["errors"][0]["code"] == "badMat"


def test_utf16_text_is_not_called_binary(tmp_path):
    p = _write(tmp_path, "wide.csv", "t,v\n0,1\n1,2\n".encode("utf-16"))
    r = client.post("/api/files/open", json={"paths": [p]}).json()
    assert all(e.get("code") != "binaryText" for e in r["errors"])


def test_failed_file_is_not_added_to_recent(tmp_path):
    p = _write(tmp_path, "nothing.csv", b"")
    client.post("/api/files/open", json={"paths": [p]})
    paths = [x["path"] for x in client.get("/api/recent").json()["items"]]
    assert os.path.abspath(p) not in paths


def test_upload_reports_skipped_types():
    r = client.post("/api/files/upload", files=[("files", ("a.xlsx", b"PK", "application/octet-stream")),
                                                 ("files", ("b.csv", b"t,v\n0,1\n1,2\n", "text/csv"))]).json()
    assert r["skipped"] == ["a.xlsx"]
    assert len(r["paths"]) == 1


def test_a_time_column_without_numbers_is_named(tmp_path):
    """OR-S7: "Check the delimiter, header row and time column" did not say which of the three."""
    from app.store import LoadError, Store
    p = tmp_path / "odd.csv"
    p.write_bytes(b"time,temp\nmorning 1,1\nmorning 2,2\nmorning 3,3\n")      # (01/03/2026 10:00 opens since WA-1)
    with pytest.raises(LoadError) as e:
        Store().open_file(str(p))
    assert e.value.code == "csvNoTime" and '"time"' in str(e.value) and "morning 1" in str(e.value)


def test_a_clock_time_beside_a_date_is_the_time(tmp_path):
    """OR-S7: `Date, Time` columns (a logger's export) did not open: the clock time is the time - with the date
    joined to it since OR-S7c (1 March 2026, read day first)."""
    from app.store import Store
    p = tmp_path / "logger.csv"
    p.write_bytes(b"Date,Time,temp\n01/03/2026,10:00:00.000,1\n01/03/2026,10:00:00.500,2\n01/03/2026,10:00:01.000,3\n")
    lr = Store().open_file(str(p))
    assert list(lr.run.time) == pytest.approx([1772359200.0, 1772359200.5, 1772359201.0], abs=1e-6)
    assert list(lr.run.signals["temp"].data) == [1.0, 2.0, 3.0]


def test_a_clock_time_goes_on_through_midnight(tmp_path):
    """OR-S7b: 23:59:59.5 then 00:00:00.0 was a fall back to 0 - the rows were sorted, the night's end first."""
    from app.store import Store
    p = tmp_path / "night.csv"
    p.write_bytes(b"Time,temp\n23:59:59.000,1\n23:59:59.500,2\n00:00:00.000,3\n00:00:00.500,4\n")
    lr = Store().open_file(str(p))
    assert list(lr.run.time) == pytest.approx([86399.0, 86399.5, 86400.0, 86400.5])
    assert list(lr.run.signals["temp"].data) == [1.0, 2.0, 3.0, 4.0]                # in the file's order
    assert lr.load_report.get("midnights") == 1 and not lr.load_report.get("sorted")
    q = tmp_path / "seconds.csv"                                                    # numbers, not a clock: untouched
    q.write_bytes(b"Time,temp\n80000,1\n86000,2\n100,3\n200,4\n")
    assert "midnights" not in Store().open_file(str(q)).load_report


def test_a_date_column_is_joined_to_the_clock_time(tmp_path):
    """OR-S7c: a `Date` beside a clock time makes one moment - the day order decided by a day above 12, said as a
    guess when every day and month are <= 12; a recording over midnight keeps its order and reads as a date."""
    import datetime
    from app.store import Store
    utc = lambda x: datetime.datetime.fromtimestamp(x, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    p = tmp_path / "night.csv"
    p.write_bytes(b"Date,Time,temp\n01/03/2026,23:59:59.000,1\n01/03/2026,23:59:59.500,2\n02/03/2026,00:00:00.000,3\n02/03/2026,00:00:00.500,4\n")
    lr = Store().open_file(str(p))
    assert utc(lr.run.time[0]) == "2026-03-01 23:59:59" and lr.run.time[-1] - lr.run.time[0] == pytest.approx(1.5)
    assert lr.load_report["dateJoined"] == {"column": "Date", "order": "dmy?"} and lr.load_report["clockStart"]
    assert list(lr.run.signals["temp"].data) == [1.0, 2.0, 3.0, 4.0] and "midnights" not in lr.load_report
    q = tmp_path / "us.csv"                                                          # a day above 12 decides: month first
    q.write_bytes(b"date;time;v\n12/31/2026;23:59:58;1\n01/01/2027;00:00:02;2\n")
    lr = Store().open_file(str(q))
    assert lr.load_report["dateJoined"]["order"] == "mdy" and lr.run.time[1] - lr.run.time[0] == pytest.approx(4)
    r = tmp_path / "iso.csv"
    r.write_bytes(b"Date,Time,v\n2026-03-01,10:00:00,1\n2026-03-01,10:00:01,2\n")
    assert utc(Store().open_file(str(r)).run.time[0]) == "2026-03-01 10:00:00"


def test_a_file_whose_time_starts_again_is_said_and_opens_in_parts(tmp_path):
    """OR-S7c: three recordings appended into one file (the time starts again at 0 twice) - said (`restarts`), and
    each part opens as its own recording (`segment`, kept in its import settings, named "(2/3)")."""
    from app.store import Store
    rows = ["Time,v"] + [f"{t / 10},{k}" for k in range(3) for t in range(50)]
    p = tmp_path / "appended.csv"
    p.write_bytes(("\n".join(rows) + "\n").encode())
    st = Store()
    whole = st.open_file(str(p))
    assert whole.load_report["restarts"] == 2 and whole.load_report["sorted"]
    part = st.open_file(str(p), {"segment": 1})
    assert part.name.endswith("(2/3)") and part.run.import_settings["segment"] == 1
    assert len(part.run.time) == 50 and set(part.run.signals["v"].data) == {1.0}
    jitter = tmp_path / "jitter.csv"                                                 # rows a little out of order: no restart
    jitter.write_bytes(b"Time,v\n0,1\n0.2,2\n0.1,3\n0.3,4\n0.4,5\n0.5,6\n0.6,7\n0.7,8\n")
    assert "restarts" not in st.open_file(str(jitter)).load_report


def test_a_time_that_goes_back_is_said_on_the_progress_line(tmp_path, capsys):
    """IV (unknowns): a clock reset 5 s back in the middle of a file - the rows were sorted silently and the two halves
    interleaved (`parted` then compared a mix). Said on the [OK] line's next line, from the cache too."""
    from app.store import Store
    rows = ["Time,v"] + [f"{t / 10:.1f},{t}" for t in range(300)] + [f"{t / 10 - 5:.1f},{t}" for t in range(300, 600)]
    p = tmp_path / "reset.csv"
    p.write_bytes(("\n".join(rows) + "\n").encode())
    for _ in range(2):                                   # read, then from the cache
        lr = Store().open_file(str(p))
        out = capsys.readouterr().out
        assert lr.load_report["sorted"] and lr.load_report["timeFalls"] == 1
        assert lr.load_report["largestFall"] == pytest.approx(4.9)
        assert "[!] reset.csv: the time goes back 1 time(s), by up to 4.9 s" in out
    q = tmp_path / "fine.csv"
    q.write_bytes(b"Time,v\n0,1\n0.1,2\n0.2,3\n")
    Store().open_file(str(q))
    assert "[!]" not in capsys.readouterr().out
