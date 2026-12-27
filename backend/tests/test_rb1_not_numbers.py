"""RB-1: one text cell ("ERR") in a column of numbers does not make the column text (and so a Scenario): the column
stays numbers, the cell is empty, and the table's note says how many, the first one and its row."""
import numpy as np
import pandas as pd

from svcore import sweep
from svcore.sweep import io as sio
from study_clock import no_waiting  # noqa: F401


def _table(tmp_path, cells):
    p = tmp_path / "t.csv"
    p.write_text("kp,margin,label\n" + "".join(f"{i},{c},case{i % 3}\n" for i, c in enumerate(cells)))
    return str(p)


def test_a_few_text_cells_in_a_number_column_are_empty_and_said(tmp_path):
    cells = [str(i * 0.5) for i in range(20)]
    cells[16], cells[18] = "ERR", "-"
    df = sweep.read_any(_table(tmp_path, cells))
    assert pd.api.types.is_numeric_dtype(df["margin"]) and int(df["margin"].isna().sum()) == 2
    assert np.isclose(df["margin"].iloc[3], 1.5)
    assert df.attrs["not_numbers"] == [{"column": "margin", "n": 2, "first": "ERR", "row": 18}]
    cols = {c["name"]: c for c in sweep.describe(df)}
    assert cols["margin"]["kind"] == "number" and cols["margin"]["role"] == "output"
    assert cols["label"]["kind"] == "text"                      # a real text column stays text, with no note


def test_a_text_column_with_some_numbers_stays_text(tmp_path):
    df = sweep.read_any(_table(tmp_path, ["a", "b", "1", "2", "c", "d", "e", "3"]))
    assert not pd.api.types.is_numeric_dtype(df["margin"]) and not df.attrs.get("not_numbers")


def test_the_route_s_answer_carries_the_note(tmp_path):
    from app.routes import sweep as route
    cells = [str(i) for i in range(12)]
    cells[3] = "ERR"
    out = route.open_table(_table(tmp_path, cells))
    assert out["notNumbers"] == [{"column": "margin", "n": 1, "first": "ERR", "row": 5}]
    assert next(c for c in out["columns"] if c["name"] == "margin")["kind"] == "number"


def test_a_folder_of_one_row_files_keeps_the_column_numeric(tmp_path):
    for i in range(12):
        (tmp_path / f"s{i:02d}.csv").write_text(f"kp,margin\n{i},{'ERR' if i == 5 else i * 2}\n")
    df = sio.read_folder(str(tmp_path))
    assert pd.api.types.is_numeric_dtype(df["margin"]) and int(df["margin"].isna().sum()) == 1
    assert df.attrs["not_numbers"][0]["n"] == 1
