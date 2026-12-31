"""TST-1: the layers of the tests (tools/layers.py) - which test runs when, the parts of GitHub's jobs, and that no test is in no layer."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import layers  # noqa: E402

ROW = {"s": 3, "tests": {"test_quick": "c", "test_real_run": "cs", "test_long": "", "test_table": {"c": ["a-1", "b[2]::x"], "s": ["a-1"]}}}


@pytest.mark.parametrize("name, core, system", [
    ("test_quick", True, False), ("test_quick[any]", True, False), ("test_real_run", True, True), ("test_long", False, False),
    ("test_table[a-1]", True, True), ("test_table[b[2]::x]", True, False), ("test_table[a-2]", False, False),
    ("test_written_today", True, False),                               # not measured: in core until it is
])
def test_the_layer_of_a_test(name, core, system):
    assert layers.in_layer(ROW, name, "core") is core and layers.in_layer(ROW, name, "system") is system


def test_a_file_never_measured_is_in_core():
    assert layers.in_layer(None, "test_x", "core") and not layers.in_layer(None, "test_x", "system")


def test_a_name_without_its_file():
    assert layers.short("backend/tests/test_a.py::TestX::test_b[x::y]") == "test_b[x::y]"


@pytest.mark.parametrize("suite, n", [("backend", 4), ("e2e", 8), ("backend", 1)])
def test_the_parts_hold_every_file_once(suite, n):
    parts = layers.parts(suite, n)
    every = [f for p in parts for f in p]
    assert len(parts) == n and all(parts) and sorted(every) == layers.suite_files(suite) and len(set(every)) == len(every)


def test_the_parts_are_equal_by_time(monkeypatch):
    size = {"a": 100, "b": 60, "c": 50, "d": 40, "e": 30, "f": 20}
    monkeypatch.setattr(layers, "load", lambda: {"backend": {f"test_{k}": {"s": v} for k, v in size.items()}, "e2e": {}})
    monkeypatch.setattr(layers, "suite_files", lambda suite: [f"backend/tests/test_{k}.py" for k in size])
    assert [sum(size[f[-4]] for f in p) for p in layers.parts("backend", 3)] == [100, 110, 90]


def test_the_times_of_a_run_on_github_are_learnt(tmp_path, monkeypatch):
    """nightly.yml keeps each part's e2e.xml: the parts are then equal by what the files took there"""
    monkeypatch.setattr(layers, "FILE", str(tmp_path / "layers.json"))
    (tmp_path / "layers.json").write_text('{"measured": {"core": 1},\n"e2e": {},\n"backend": {\n"test_a": {"s":1.0,"tests":{"test_x":"c"}}\n}}\n')
    (tmp_path / "in" / "e2e-times-1").mkdir(parents=True)
    (tmp_path / "in" / "e2e-times-1" / "e2e.xml").write_text(
        '<testsuites><testsuite><testcase classname="tests.e2e.test_map" name="a" time="2.5"/><testcase classname="tests.e2e.test_map.TestZ" name="b" time="1"/>'
        '<testcase classname="tests.e2e.test_one" name="a" time="0.5"/></testsuite></testsuites>')
    layers.times("e2e", str(tmp_path / "in"))
    got = layers.load()
    assert got["e2e"] == {"test_map": {"s": 3.5}, "test_one": {"s": 0.5}}
    assert got["backend"] == {"test_a": {"s": 1.0, "tests": {"test_x": "c"}}} and got["measured"] == {"core": 1}


def test_no_test_is_in_no_layer(capsys):
    assert layers.check() == 0, capsys.readouterr().out


def test_a_file_pytest_would_not_read_is_told(tmp_path, monkeypatch, capsys):
    (tmp_path / "backend" / "tests" / "data").mkdir(parents=True)
    (tmp_path / "tests" / "e2e").mkdir(parents=True)
    for p in ("test_good.py", "gauge_test.py", "data/made.py", "helper.py"):
        (tmp_path / "backend" / "tests" / p).write_text("def test_it():\n    pass\n" if p != "helper.py" else "def make():\n    pass\n")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.setattr(layers, "ROOT", str(tmp_path))
    monkeypatch.setattr(layers, "load", lambda: {"backend": {}, "e2e": {}})
    assert layers.check() == 1
    out = capsys.readouterr().out
    assert "gauge_test.py" in out and "helper.py" not in out and "made.py" not in out and "1 not measured" in out


def test_core_runs_the_new_and_the_chosen_and_the_area_whole(tmp_path):
    """The real pytest with the real hooks, on a small suite of its own."""
    suite = tmp_path / "suite"
    suite.mkdir()
    (suite / "conftest.py").write_text(
        f"import sys\nsys.path.insert(0, {str(os.path.join(ROOT, 'tools'))!r})\nimport layers\n"
        f"layers.load = lambda: {{'backend': {{'test_known': {ROW!r}, 'test_none': {{'s': 1, 'tests': {{'test_long': ''}}}}}}, 'e2e': {{}}}}\n"
        "from layers import pytest_addoption, pytest_collection_modifyitems, pytest_configure, pytest_ignore_collect\n")
    (suite / "test_known.py").write_text("import pytest\ndef test_quick(): pass\ndef test_long(): pass\ndef test_new(): pass\n"
                                         "@pytest.mark.parametrize('x', ['a-1', 'a-2'])\ndef test_table(x): pass\n")
    (suite / "test_none.py").write_text("def test_long(): pass\n")

    def ran(*args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST", "SV_MEASURE", "COV"))}
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only", "-p", "no:cacheprovider", "--rootdir", str(suite), str(suite), *args], capture_output=True, text=True, env=env, cwd=suite)
        return {ln.split("::")[-1] for ln in p.stdout.splitlines() if "::" in ln}, p.stdout + p.stderr

    assert ran("--layer", "core")[0] == {"test_quick", "test_new", "test_table[a-1]"}, ran("--layer", "core")[1]
    assert ran("--layer", "core", "--area", "tests/test_none.py")[0] == {"test_quick", "test_new", "test_table[a-1]", "test_long"}
    assert ran("--layer", "system")[0] == {"test_table[a-1]"}
    assert len(ran()[0]) == 5                                          # test_long is in both files


def test_the_times_are_read_from_a_log_too(tmp_path, monkeypatch, capsys):
    (tmp_path / "e2e.xml").write_text('<testsuites><testsuite><testcase classname="tests.e2e.test_a" name="x" time="2.5"/><testcase classname="tests.e2e.test_a" name="y" time="1"/></testsuite></testsuites>')
    layers.said(str(tmp_path / "e2e.xml"))
    os.remove(tmp_path / "e2e.xml")
    (tmp_path / "job.txt").write_text("before\n2026-12-28T05:00:00Z " + capsys.readouterr().out + "after\n")
    monkeypatch.setattr(layers, "load", lambda: {"measured": {}, "backend": {}, "e2e": {}})
    kept = {}
    monkeypatch.setattr(layers, "save", kept.update)
    layers.times("e2e", str(tmp_path))
    assert kept["e2e"] == {"test_a": {"s": 3.5}}


def test_the_browser_tests_reach_the_backend_helpers_from_the_back_of_the_path():
    """The two test folders share file names (test_report_doc among them): backend/tests put at the FRONT of sys.path made
    `from test_report_doc import preview_has` take the backend's file, in whichever part had not loaded the other first."""
    e2e = os.path.join(ROOT, "tests", "e2e")
    front = []
    for name in sorted(os.listdir(e2e)):
        if not name.endswith(".py"):
            continue
        with open(os.path.join(e2e, name), encoding="utf-8") as fh:
            front += [f"{name}: {line.strip()}" for line in fh if "sys.path.insert" in line and '"backend", "tests"' in line]
    assert not front, f"append, do not insert: {front}"
