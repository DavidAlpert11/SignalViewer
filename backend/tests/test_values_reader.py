"""SF-2: values as people type them - understood, or one question, never taken silently as one value."""
import pytest

from svcore import run_pool
from svcore.values_reader import read


@pytest.mark.parametrize("typed, text, count, kind", [
    ("20 to 80 step 5", "20:5:80", 13, "range"),
    ("20 עד 80 בקפיצות של 5", "20:5:80", 13, "range"),
    ("20 עד 80, בקפיצות של 5", "20:5:80", 13, "range"),
    ("מ-20 עד 80 כל 20", "20:20:80", 4, "range"),
    ("from 0 to 1 in steps of 0.25", "0:0.25:1", 5, "range"),
    ("20 to 80 in 7 values", "20:10:80", 7, "range"),
    ("20 עד 80, 4 ערכים", "20:20:80", 4, "range"),
    ("80 to 20 step 20", "80:-20:20", 4, "range"),
    ("20:5:80", "20:5:80", 13, "range"),
    ("20,40,60", "20,40,60", 3, "list"),
    ("20 40 60", "20, 40, 60", 3, "list"),
    ("1500 ו 2000", "1500, 2000", 2, "list"),
    ("1500 ו-2000", "1500, 2000", 2, "list"),
    ("1500 and 2000", "1500, 2000", 2, "list"),
    ("20, 40 and 60", "20, 40, 60", 3, "list"),
    ("-20", "-20", 1, "list"),
    ("-20 -10 0", "-20, -10, 0", 3, "list"),
    ("-20--10 step 5", "-20:5:-10", 3, "range"),
    ("\u221220 to 20 by 20", "-20:20:20", 3, "range"),
    ("1:1:15, 18", "1:1:15, 18", 16, "list"),
    ("1, 8:10", "1, 8:10", 4, "list"),
    ("1e-3, 0.5", "1e-3, 0.5", 2, "list"),
])
def test_understood(typed, text, count, kind):
    r = read(typed)
    assert (r["text"], r["count"], r["kind"], r["ask"], r["error"]) == (text, count, kind, None, None)
    assert len(run_pool.parse_values(r["text"])) == count                    # the app reads the same


@pytest.mark.parametrize("typed, a, b", [
    ("20 to 80", "20", "80"), ("20 עד 80", "20", "80"), ("מ-20 עד 80", "20", "80"), ("בין 20 ל-80", "20", "80"), ("20-80", "20", "80"),
    ("20 - 80", "20", "80"), ("20..80", "20", "80"), ("20–80", "20", "80"), ("50:70", "50", "70"), ("between 20 and 80", "20", "80"),
    ("-20--10", "-20", "-10"), ("0.5 to 2", "0.5", "2"), ("20-100", "20", "100"),
])
def test_a_range_without_a_step_is_a_question(typed, a, b):
    r = read(typed)
    assert r["text"] is None and r["error"] is None and r["ask"]["code"] == "which_step"
    assert (r["ask"]["args"]["start"], r["ask"]["args"]["end"]) == (a, b)
    assert 2 <= len(r["ask"]["choices"]) <= 3
    for c in r["ask"]["choices"]:                                            # each choice ends on the end
        got = read(c["text"])
        assert got["count"] == c["count"] and got["last"] == float(b)
        assert "0.5" in typed or got["whole"]                                # whole numbers get whole steps


def test_offered_steps_are_round():
    assert [c["step"] for c in read("20 to 80")["ask"]["choices"]] == [20, 10, 5]
    assert [c["step"] for c in read("50:70")["ask"]["choices"]] == [5, 2, 1]
    assert read("1, 2, 20-40")["ask"]["choices"][0]["text"].startswith("1, 2, 20:")
    assert read("0 to 61")["ask"]["choices"][0]["step"] == 1


@pytest.mark.parametrize("typed, code, fix", [
    ("20 m, 40 m", "units", "20, 40"), ("20m", "units", "20"), ("0 to 90 step 10 deg", "units", "0:10:90"), ("20 מעלות", "units", "20"),
    ("80:5:20", "step_wrong_way", "80:-5:20"), ("0:0.0000001:10", "too_many", None), ("fast", "not_numbers", None), ("", "empty", None),
    ("20 to", "not_understood", None), ("nan", "not_numbers", None), ("1e400", "not_numbers", None),
])
def test_errors_have_a_code_and_a_fix(typed, code, fix):
    r = read(typed)
    assert r["text"] is None and r["error"]["code"] == code and r["error"]["fix"] == fix and r["error"]["text"]


def test_text_values_and_thousands():
    r = read("calm, gusts", words=True)
    assert (r["kind"], r["values"], r["count"]) == ("text", ["calm", "gusts"], 2)
    assert read("3DOF, 6DOF", words=True)["values"] == ["3DOF", "6DOF"]
    assert read("0 m/s, 5 m/s", words=True)["error"]["code"] == "units"
    assert [c["text"] for c in read("1,000")["ask"]["choices"]] == ["1000", "1, 0"]
    assert read("100,200,300")["count"] == 3
    assert read("log 1:100")["kind"] == "open" and read("range 0:5")["count"] is None
