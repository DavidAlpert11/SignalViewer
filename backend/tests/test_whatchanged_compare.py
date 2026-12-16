"""MR7: What changed? looks at one recording at a time; another one is run the same way against its own usual level,
in a window lined up with the event's (from the start / as aligned / from a state's start), as its own column."""
import numpy as np
import pytest

from svcore import firstchange as fc

RNG = np.random.default_rng(7)
T = np.round(np.arange(0, 20, 0.01), 2)              # 100 Hz


def _csv(path, t, cols):
    names = list(cols)
    fmt = lambda v: v if isinstance(v, str) else f"{v:.5f}"   # noqa: E731
    rows = "".join(",".join([f"{x:.2f}"] + [fmt(cols[n][i]) for n in names]) + "\n" for i, x in enumerate(t))
    path.write_bytes(("Time," + ",".join(names) + "\n" + rows).encode())
    return str(path)


def _noise():
    return RNG.normal(0, 0.05, len(T))


def test_the_shift_for_each_line_up():
    assert fc.compare_shift("aligned", 10, 0, 100) == 0.0
    assert fc.compare_shift("start", 10, 0, 100) == pytest.approx(100)
    assert fc.compare_shift("start", 10, None, 100) is None
    # the occurrence the event is in (the 2nd entry of AUTO, at 8), the 2nd in B
    assert fc.compare_shift("state", 10, 0, 0, [2.0, 8.0, 15.0], [50.0, 70.0]) == pytest.approx(62)
    assert fc.compare_shift("state", 10, 0, 0, [2.0, 8.0], [50.0]) == pytest.approx(42)       # B has fewer: its last
    assert fc.compare_shift("state", 1, 0, 0, [2.0, 8.0], [50.0]) is None                     # the event is before it
    assert fc.compare_shift("state", 10, 0, 0, [2.0], []) is None                             # B never enters it


def test_state_starts_and_the_value_at_a_moment():
    t = np.arange(10.0)
    y = np.array([3, 3, 1, 1, 3, 3, 3, 1, 3, 3], dtype=float)
    assert fc.state_starts(t, y, 3) == [0.0, 4.0, 8.0]
    assert fc.value_at(t, y, 7.5) == 1.0 and fc.value_at(t, y, -1) is None


def test_the_column_by_name_with_the_missing_ones():
    col = fc.compared_column([{"id": "b/X", "name": "X", "status": "changed", "t": 1.0, "rel": 0.2, "up": True,
                               "strength": 9.0, "spark": [1, 2]}], ["X", "Z"])
    assert col["X"]["status"] == "changed" and col["X"]["rel"] == 0.2 and "spark" not in col["X"]
    assert col["Z"] == {"status": "missing"}


@pytest.fixture
def two(tmp_path):
    """A: X steps up at 10.3, Y stays, Z only here, Mode enters AUTO at 8. B (its clock starts at 100): X steps at
    106.2 (100 + 6.2 - not at A's moment from the start, but 2.2 s into AUTO, which B enters at 104), Y stays."""
    from app.store import store
    mode_a = np.where(T >= 8, "AUTO", "STAB")
    mode_b = np.where(T >= 4, "AUTO", "CRUISE")
    a = _csv(tmp_path / "a.csv", T, {"X": _noise() + 5 * (T >= 10.3), "Y": _noise(), "Z": _noise(), "Mode": mode_a})
    b = _csv(tmp_path / "b.csv", T + 100, {"X": _noise() + 5 * (T >= 6.2), "Y": _noise(), "Mode": mode_b})
    ra, rb = store.open_file(a, {}).id, store.open_file(b, {}).id
    yield ra, rb
    store.remove(ra)
    store.remove(rb)


def _post(body):
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app).post("/api/firstchange", json=body).json()


def test_one_recording_only_and_no_compared_column_unless_asked(two):
    ra, rb = two
    r = _post({"a": 10, "b": 11, "runs": [ra], "recording": [ra]})
    assert {x["id"].split("/")[0] for x in r["items"]} == {ra}          # no row of B
    assert r["compared"] is None
    assert all(not x.get("inRef") for x in r["items"])                  # B does not touch A's ranking
    x = next(i for i in r["items"] if i["name"] == "X")
    assert x["status"] == "changed" and abs(x["t"] - 10.3) < 0.05


def test_compared_from_the_start_its_own_usual_level_a_column_by_name(two):
    ra, rb = two
    alone = _post({"a": 10, "b": 11, "runs": [ra], "recording": [ra]})
    r = _post({"a": 10, "b": 11, "runs": [ra], "recording": [ra], "compare": [rb], "align": "start"})
    c = r["compared"]
    assert c["shift"] == pytest.approx(100) and c["align"] == "start"
    # from the start: B's window is 110-111 s - X stepped at 106.2, long before its usual level is read there
    assert c["items"]["X"]["status"] == "same" and c["items"]["Y"]["status"] == "same"
    assert c["items"]["Z"] == {"status": "missing"}
    assert [x["id"] for x in r["items"]] == [x["id"] for x in alone["items"]]   # the ranking is A's alone


def test_compared_from_a_states_start(two):
    ra, rb = two
    r = _post({"a": 10, "b": 11, "runs": [ra], "recording": [ra], "compare": [rb], "align": "state", "state": "Mode"})
    c = r["compared"]
    assert c["state"]["text"] == "AUTO"
    assert c["shift"] == pytest.approx(96)                              # AUTO at 8 in A, at 104 in B
    x = c["items"]["X"]
    assert x["status"] == "changed" and x["up"] and abs(x["t"] - 106.2) < 0.05 and abs(x["rel"] - 0.2) < 0.05
    assert x["id"] == f"{rb}/X"


def test_compared_as_aligned_and_a_state_b_does_not_have(two):
    ra, rb = two
    r = _post({"a": 10, "b": 11, "runs": [ra], "recording": [ra], "compare": [rb], "align": "aligned"})
    assert r["compared"]["shift"] == 0.0
    assert all(v["status"] in ("nodata", "missing") for v in r["compared"]["items"].values())   # B is at 100-120
    r = _post({"a": 10, "b": 11, "runs": [ra], "recording": [ra], "compare": [rb], "align": "state", "state": "Z"})
    assert r["compared"]["shift"] is None and r["compared"]["why"] == "nostate"
