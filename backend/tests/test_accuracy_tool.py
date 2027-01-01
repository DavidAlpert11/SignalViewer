"""tools/accuracy.py and docs/dev/ACCURACY.md: the same rows, and the command runs. Small rows and small files only -
the large ones are the command's own, never a test's."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import accuracy  # noqa: E402


def _tables():
    """{row: what} of the document's two tables of limits (the time table has no numbers: T1, T2... in its order)."""
    with open(accuracy.DOC, encoding="utf-8") as fh:
        head = fh.read().split("\n## Results", 1)[0]
    out, times, timed = {}, 0, False
    for line in head.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("|") or set(cells[0]) <= {"-"} or cells[0] == "#":
            continue
        if cells[0] == "What":
            timed = True
        elif timed:
            times += 1
            out[f"T{times}"] = cells[0]
        else:
            out[cells[0]] = cells[1]
    return out


def test_the_command_and_the_document_name_the_same_rows():
    assert {k: name for k, (name, _) in accuracy.ROWS.items()} == _tables()


def _run(*args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "accuracy.py"), *args], capture_output=True, text=True, timeout=300)


def test_quick_runs_two_cheap_rows():
    got = _run("--quick", "--rows", "4,10")
    assert got.returncode == 0, got.stdout + got.stderr
    for row in ("row 4: ", "row 10: "):
        assert any(line.startswith(row) and " - pass" in line for line in got.stdout.splitlines()), got.stdout


def test_a_row_that_is_not_built_does_not_pass(monkeypatch, capsys):
    monkeypatch.setitem(accuracy.ROWS, "14", (accuracy.ROWS["14"][0], None))        # (every row is built: one made not)
    assert accuracy.main(["--rows", "14"]) == 1
    assert "NOT BUILT" in capsys.readouterr().out


def test_results_are_added_under_the_heading_and_earlier_ones_stay(tmp_path):
    doc = tmp_path / "a.md"
    doc.write_bytes(b"# x\n\n## Results\n\nNone yet.\n")
    for n in (1, 2):
        accuracy.write_results(accuracy.markdown({"14": ("NOT BUILT", [], 0.0)}, f"run {n}"), str(doc))
    text = doc.read_text(encoding="utf-8")
    assert "None yet" not in text and text.index("### run 1") < text.index("### run 2") and text.startswith("# x\n\n## Results\n")


def test_a_quick_run_of_row_16_fails_only_by_more_than_chance_and_the_real_one_by_its_limit():
    import types

    import accuracy_why
    quick, real = types.SimpleNamespace(quick=True), types.SimpleNamespace(quick=False)
    assert accuracy_why._holds(quick, [True] * 14 + [False], .95) and not accuracy_why._holds(real, [True] * 14 + [False], .95)
    assert not accuracy_why._holds(quick, [True] * 10 + [False] * 5, .95)
    assert accuracy_why._holds(real, [True] * 95 + [False] * 5, .95) and not accuracy_why._holds(real, [True] * 94 + [False] * 6, .95)


def test_land_says_a_wrong_test_path_before_it_merges():
    import land
    assert land.missing("tests/test_nope.py tests/test_layers.py::test_x") == ["tests/test_nope.py"]
    assert land.missing("../tests/e2e/test_features.py tests/test_layers.py") == []
