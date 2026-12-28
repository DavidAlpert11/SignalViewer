"""RB-1: CSV rows with more or fewer values than the header are left out by the parser - now counted (droppedRows,
badRows) so the file's note says it; they vanished with droppedRows = 0."""
from svcore import csv_loader
from study_clock import no_waiting  # noqa: F401


def _load(path):
    from svcore.csv_loader import load_csv
    return load_csv(str(path), [str(path)])


def test_rows_of_the_wrong_length_are_counted(tmp_path):
    p = tmp_path / "ragged.csv"
    p.write_bytes(b"t,A,B\n0.0,1,2\n0.1,1\n0.2,1,2,3,4\n0.3,5,6\n")
    run = _load(p)
    rep = run.load_report
    assert len(run.time) == 2 and rep["badRows"] == 2 and rep["droppedRows"] == 2


def test_a_regular_file_has_no_such_note(tmp_path):
    p = tmp_path / "ok.csv"
    p.write_bytes(b"t,A,B\n0.0,1,2\n0.1,1,3\n0.2,1,2\n")
    assert not _load(p).load_report.get("badRows")


def test_the_pandas_reader_counts_them_too(tmp_path):
    p = tmp_path / "long.csv"
    p.write_bytes(b"t,A,B\n0.0,1,2\n0.2,1,2,3,4\n0.3,5,6\n")
    stats = {}
    out = csv_loader._parse_pandas_chunked(str(p), ["t", "A", "B"], 1, ",", "utf-8", stats=stats)
    assert len(out["t"]) == 2 and stats["badRows"] == 1
