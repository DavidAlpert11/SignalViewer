"""GEN 7 (owner, 2026-12-25: a file a person really has): lines above a CSV's header - a comment, a title, who recorded it -
are skipped and said; a header that is itself commented stays the header; a table from the first line on is read as it was."""
import numpy as np
import pytest

from svcore.csv_loader import CSVImportSettings, lead_lines, load_csv, preview_csv

ROWS = "\n".join("%.2f%%s%.3f%%s%d" % (k * 0.1, np.sin(k), k) for k in range(50)) + "\n"


def _file(tmp_path, head, d=",", names="time{d}speed{d}n\n"):
    p = tmp_path / "a.csv"
    p.write_bytes((head + names.format(d=d) + ROWS % ((d, d) * 50)).encode())
    return str(p)


@pytest.mark.parametrize("head,n", [("# range campaign 4, local level frame, origin 47.3921 N 9.6512 E 412 m\n", 1), ("Engine test 14\n", 1), ("% made by logger\n% 2026-01-05\n\n", 3), ("Bench 3, cold start\nOperator: somebody\n", 2),
                                    ("// a\n", 1), ("", 0), ("\ufeff# a note\n", 1)])
@pytest.mark.parametrize("d", [",", ";", "\t"])
def test_lines_above_the_header_are_skipped_and_said(tmp_path, head, n, d):
    p = _file(tmp_path, head, d)
    assert lead_lines(p)[0] == n
    run = load_csv(p, [p])
    assert run is not None and list(run.signals) == ["speed", "n"] and len(run.time) == 50 and run.time[1] == pytest.approx(0.1)
    assert bool(run.load_report.get("lead")) == bool(head.strip())
    rows, cols = preview_csv(p)
    assert cols == ["time", "speed", "n"] and len(rows) > 5
    assert run.import_settings["skip_rows"] == 0          # found again at the next reading, not kept as a person's choice


def test_what_was_read_before_is_read_the_same(tmp_path):
    p = _file(tmp_path, "", names="# time{d} speed{d} n\n")                                    # numpy.savetxt's own header
    assert lead_lines(p)[0] == 0 and len(load_csv(p, [p]).signals) == 2
    p = _file(tmp_path, "", names="")                                                           # no header at all
    assert lead_lines(p)[0] == 0 and len(load_csv(p, [p]).time) == 50
    p = _file(tmp_path, "", names="time{d}speed{d}n\ns{d}m/s{d}-\n")                             # a row of units
    run = load_csv(p, [p])
    assert run.signals["speed"].unit == "m/s" and not run.load_report.get("lead")
    p = _file(tmp_path, "one line\n")                                                           # a person's own setting stands
    assert load_csv(p, [p], CSVImportSettings(skip_rows=1)).load_report.get("lead") is None
    text = tmp_path / "t.csv"
    text.write_bytes(b"time,state,x\n0,IDLE,1\n1,RUN,2\n2,RUN,3\n3,IDLE,4\n")
    assert lead_lines(str(text))[0] == 0 and len(load_csv(str(text), [str(text)]).time) == 4
