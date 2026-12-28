"""SWP-1: *From a results file* on a new study - only the names of a CSV / Excel file are read."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _ask(path):
    return client.post("/api/sweeps/setup/file-header", json={"path": str(path)})


@pytest.mark.parametrize("text", ["angle,wind,miss_m\n10,0,3\n", "angle,wind,miss_m\n",
                                  "Test report\nangle;wind;miss_m\ndeg;m/s;m\n10;0;3,5\n20;5;4\n"])
def test_the_line_of_names(tmp_path, text):
    f = tmp_path / "results.csv"
    f.write_bytes(text.encode())
    assert _ask(f).json() == {"names": ["angle", "wind", "miss_m"]}


def test_an_excel_file(tmp_path):
    f = tmp_path / "results.xlsx"
    pd.DataFrame({"angle": [1], "miss_m": [2]}).to_excel(f, index=False)
    assert _ask(f).json() == {"names": ["angle", "miss_m"]}


def test_a_file_that_is_not_there_is_said(tmp_path):
    r = _ask(tmp_path / "none.csv")
    assert r.status_code == 400 and "could not be read" in r.json()["detail"]
