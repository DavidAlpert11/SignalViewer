"""TST-1: the layers of the tests (tools/layers.py) - which test runs when, the parts of GitHub's jobs, and that no test is in no layer."""
import base64
import io
import json
import os
import subprocess
import sys
import tarfile
import textwrap

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import arch  # noqa: E402
import layers  # noqa: E402
import make_test_map  # noqa: E402
import quick_check  # noqa: E402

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
    assert "gauge_test.py" in out and "helper.py" not in out and "made.py" not in out and "NEVER MEASURED: 1 tests, 1 whole files among them" in out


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


# ------------------------------------------------------------------ quick_check.py --fast
def _steps(changed, reads=()):
    return [(s[0], " ".join(s[1])) for s in quick_check.steps(changed, set(reads), "BASE")]


@pytest.mark.parametrize("changed, reads, names", [
    (["docs/GUIDE.md", "CLAUDE.md", ".claude/skills/sv-checks/SKILL.md"], [], []),
    (["frontend/src/App.tsx"], [], ["vitest", "tsc", "lint", "arch"]),
    (["backend/svcore/units.py"], [], ["mypy", "arch", "layers", "types"]),
    (["tools/layers.py", "docs/GUIDE.md"], [], ["mypy", "arch", "layers", "types"]),
    (["frontend/src/App.tsx", "backend/app/main.py"], [], ["vitest", "tsc", "mypy", "lint", "arch", "layers", "types"]),
    (["frontend/src/api.gen.ts"], [], ["vitest", "tsc", "lint", "arch", "types"]),
    (["docs/naming.md"], ["docs/naming.md"], ["vitest", "tsc", "arch"]),                  # a page the screen's tests read
    (["tests/e2e/test_map_export.py"], [], ["arch", "layers"]),
])
def test_fast_runs_only_the_side_that_changed(changed, reads, names):
    assert [n for n, _ in _steps(changed, reads)] == names


def test_fast_vitest_and_tsc():
    said = dict(_steps(["frontend/src/App.tsx"]))
    assert said["vitest"].endswith("vitest run --changed BASE")
    assert "--incremental --tsBuildInfoFile node_modules/.tmp/fast-app.tsbuildinfo" in said["tsc"]
    for every in (["frontend/package-lock.json"], ["frontend/tsconfig.app.json"], ["frontend/src/a_deleted_file.ts"]):
        assert dict(_steps(every))["vitest"].endswith("vitest run"), every
    assert [c.split()[-1] for n, c in _steps(["frontend/vite.config.ts"]) if n == "tsc"][-1] == "tsconfig.node.json"


def test_what_the_screen_imports_from_outside_it():
    assert {"docs/naming.md", "backend/app/report_assets/viewer.js", "backend/svcore/object_names.json"} <= quick_check.screen_reads()


def test_the_tests_that_name_a_tool_or_a_data_file():
    assert "tests/test_layers.py" in arch.naming(["tools/quick_check.py"])
    assert arch.naming(["docs/GUIDE.md", "backend/svcore/units.py", "backend/tests/conftest.py"]) == set()


def test_fast_takes_the_shortest_first_and_the_changed_ones_always():
    rows = {f"test_{k}": {"s": s} for k, s in (("a", 40), ("b", 25), ("c", 20), ("d", 5), ("changed", 50))}
    files = [f"tests/test_{k}.py" for k in ("a", "b", "c", "d", "new")]
    run, left, cost = quick_check.pick(files, [], rows)
    assert run == ["tests/test_d.py", "tests/test_c.py", "tests/test_b.py"] and left == ["tests/test_new.py", "tests/test_a.py"]
    assert cost["tests/test_new.py"] == quick_check.UNMEASURED > 0                     # never measured: slow, not free
    run, left, _ = quick_check.pick([*files, "tests/test_changed.py"], ["backend/tests/test_changed.py"], rows)
    assert run == ["tests/test_changed.py", "tests/test_d.py"] and len(left) == 4      # it counts in the budget, and runs whatever it costs
    assert quick_check.pick(files, ["backend/tests/test_new.py"], rows)[0][0] == "tests/test_new.py"


@pytest.fixture
def fast(monkeypatch):
    """--fast with nothing started: what it would run is kept"""
    ran = []

    def go(changed, known=(), code=0):
        monkeypatch.setattr(quick_check, "names", lambda ref: changed)
        monkeypatch.setattr(quick_check, "screen_reads", lambda: set())
        monkeypatch.setattr(quick_check, "own_copy", lambda path: None)
        monkeypatch.setattr(quick_check, "run", lambda step: ran.append(step[0]) or (step[0], 0, "", .0))
        monkeypatch.setattr(arch, "touched", lambda ref: (set(known), [], {}))
        monkeypatch.setattr(arch, "naming", lambda changed: set())
        monkeypatch.setattr(arch, "nearness", lambda files, changed: {})
        monkeypatch.setattr(layers, "load", lambda: {"backend": {"test_short": {"s": 2}, "test_long": {"s": 900}}})
        monkeypatch.setattr(subprocess, "call", lambda cmd, cwd: ran.append(cmd[cmd.index("worksteal") + 1:]) or code)
        return quick_check.fast("BASE", set()), ran
    return go


def test_fast_names_what_it_left_out_and_ends_saying_what_was_not_run(fast, capsys):
    code, ran = fast(["backend/app/main.py"], ["tests/test_short.py", "tests/test_long.py"])
    lines = capsys.readouterr().out.strip().splitlines()
    assert code == 0 and ran[-1] == ["tests/test_short.py"]
    assert "-- left out, 900 s: cd backend && python -m pytest -q -n auto --dist worksteal tests/test_long.py" in lines
    assert lines[-1].startswith("-- green for what was run (mypy, arch, layers, types, pytest (1 files))")
    assert "Not run: vitest, tsc, lint, " in lines[-1] and "e2e" in lines[-1]
    assert "still to run on a finished task: python tools/quick_check.py" in lines[-1]


def test_fast_keeps_the_exit_code(fast, capsys):
    assert fast(["backend/app/main.py"], ["tests/test_short.py"], code=1)[0] == 1
    assert capsys.readouterr().out.strip().splitlines()[-1].startswith("-- not green")


def test_fast_with_documents_only(fast, capsys):
    assert fast(["docs/GUIDE.md"]) == (0, [])
    assert "only documents" in capsys.readouterr().out


# ------------------------------------------------------------------ the budget of the core
def test_the_budget_of_the_core_is_a_share_of_the_run():
    """the same run on a runner three times slower chooses the same tests"""
    ran = {("f.py", i): {f"tests/test_{i % 40}.py::test_{i}|run"} for i in range(400)}

    def chosen(slow):
        return make_test_map.choose(ran, {f"tests/test_{i % 40}.py::test_{i}": {"call": slow * 10 * (1 + i % 3)} for i in range(400)})[0]
    assert 0 < len(chosen(1)) < 100 and chosen(1) == chosen(3)


def test_the_nearest_come_before_the_shortest():
    rows = {f"test_{k}": {"s": s} for k, s in (("far", 1), ("named", 50), ("says", 20))}
    near = {"tests/test_far.py": 2, "tests/test_named.py": 0, "tests/test_says.py": 1}
    run, left, _ = quick_check.pick(list(near), [], rows, near)
    assert run == ["tests/test_named.py", "tests/test_far.py"] and left == ["tests/test_says.py"]
    near = arch.nearness(["tests/test_units_one_table.py", "tests/test_layers.py"], ["backend/svcore/units.py"])
    assert near == {"tests/test_units_one_table.py": 0, "tests/test_layers.py": 1}


def test_a_line_outside_every_function():
    source = "X = 1\n# said\n\nclass A:\n    y = 2\n\n    def f(self):\n        return X\n\n\n@route('/a')\ndef g():\n    pass\n"
    assert all(arch.outside_functions(source, {i}) for i in (1, 4, 5, 11))
    assert not arch.outside_functions(source, {2, 3, 7, 8, 12, 13})


def test_a_changed_table_brings_the_tests_that_name_its_module(monkeypatch):
    """the foot in units.py, a line of a table: the map knows functions only, and --fast said green (2026-12-31)"""
    with open(os.path.join(ROOT, "backend", "svcore", "units.py"), encoding="utf-8") as h:
        at = next(i for i, line in enumerate(h, 1) if line.startswith('_add("length", 0.3048'))
    monkeypatch.setattr(arch, "changed", lambda ref: {"backend/svcore/units.py": {at}})
    assert "tests/test_units_one_table.py" in arch.touched("BASE")[0]


def test_a_part_of_a_file_brings_what_the_file_s_name_brings():
    """the tests say loop.X, whichever file of svcore/rounds/ has X"""
    part, door = "backend/svcore/rounds/loop_goal.py", "backend/svcore/loop.py"
    assert all(os.path.isfile(os.path.join(ROOT, d)) and os.path.isdir(os.path.join(ROOT, parts)) for parts, d in arch.DOORS.items())
    assert arch.by_name(part) >= arch.by_name(door)
    assert arch.nearness(["tests/test_loop.py", "tests/test_layers.py"], [part]) == {"tests/test_loop.py": 0, "tests/test_layers.py": 1}


def test_a_file_of_the_screen_brings_the_backend_tests_that_read_it():
    assert "tests/test_units_one_table.py" in arch.naming(["frontend/src/units.ts"])
    assert arch.nearness(["tests/test_units_one_table.py"], ["frontend/src/units.ts"]) == {"tests/test_units_one_table.py": 0}


def test_fast_runs_the_closest_files_first():
    cost = {"a": 9, "b": 5, "c": 4, "d": 1}
    assert quick_check.closest(["a", "b", "c", "d"], cost) == ["a", "b"]
    assert quick_check.closest(["x", "d"], {"x": 50, "d": 1}) == ["x"]          # a long one is still run


def test_a_measure_is_read_back_from_its_log():
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:xz") as t:
        for name in ("test_layers.json", "test_map.json"):
            text = json.dumps({"of": name}).encode()
            about = tarfile.TarInfo(name)
            about.size = len(text)
            t.addfile(about, io.BytesIO(text))
    said = ["##[group]Run echo MEASURE-BEGIN; tar", "MEASURE-BEGIN", *textwrap.wrap(base64.b64encode(packed.getvalue()).decode(), 180), "MEASURE-END", "after"]
    got = layers.from_log("\n".join(f"2026-12-31T17:49:20.7222852Z {x}" for x in said))
    assert {k: json.loads(v)["of"] for k, v in got.items()} == {"test_layers.json": "test_layers.json", "test_map.json": "test_map.json"}


def test_a_large_file_that_runs_away_is_said():
    assert arch.grown({"a.py": 2840, "b.py": 1200}, {"a.py": 3752, "b.py": 1250, "new.py": 1001}) == {"a.py": (2840, 3752)}     # (a new one over 1,000 is counted apart)


def test_a_changed_constant_brings_the_tests_of_what_reads_it(tmp_path, monkeypatch):
    """its readers here and elsewhere (imported, renamed, <module>.NAME), through a constant made of it, and the tests that say its name"""
    files = {"backend/svcore/a.py": "LIMIT = 3\nTWICE = LIMIT * 2\nALONE = 1\n\ndef low(x):\n    return x < LIMIT\n\ndef other():\n    return 1\n",
             "backend/svcore/b.py": "from svcore.a import TWICE as TOP\n\ndef clip(x):\n    return min(x, TOP)\n",
             "backend/app/c.py": "from svcore import a as limits\n\ndef shown():\n    return limits.LIMIT\n",
             "backend/tests/test_says.py": "def test_it():\n    assert a.LIMIT\n", "backend/tests/test_unrelated.py": "import svcore.a\n"}
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.setattr(arch, "ROOT", str(tmp_path))
    tm = {"tests": ["test_low.py", "test_clip.py", "test_shown.py", "test_else.py"],
          "files": {"svcore/a.py": {"low": [0], "other": [3]}, "svcore/b.py": {"clip": [1]}, "app/c.py": {"shown": [2]}}}

    def of(*names):
        return arch.readers("backend/svcore/a.py", set(names), tm)
    assert of("LIMIT") == {"tests/test_low.py", "tests/test_clip.py", "tests/test_shown.py", "tests/test_says.py"}
    assert of("ALONE") is None                                                    # nothing reads it: nothing narrower is safe
    assert arch.outside_names(files["backend/svcore/a.py"], {1}) == {"LIMIT"}
    for source, line in (("class A:\n    x = 1\n", 2), ("REG = {}\nREG['a'] = 1\n", 2), ("add(1)\n", 1), ("@route\ndef f():\n    pass\n", 1)):
        assert arch.outside_names(source, {line}) is None, source
    for read_as_it_loads in ("\nSEEN = []\nfor n in range(LIMIT):\n    SEEN.append(n)\n", "\nclass K:\n    top = LIMIT\n", "\nBY_NAME = globals()['LIMIT']\n"):
        (tmp_path / "backend/svcore/a.py").write_text(files["backend/svcore/a.py"] + read_as_it_loads)
        assert of("LIMIT") is None, read_as_it_loads
    (tmp_path / "backend/svcore/a.py").write_text(files["backend/svcore/a.py"] + "\ndef new():\n    return LIMIT\n")
    assert of("LIMIT") is None                                                    # a reader no measured run knows


def test_the_count_of_fixed_sleeps_only_falls(tmp_path, monkeypatch, capsys):
    (tmp_path / "tests" / "e2e").mkdir(parents=True)
    (tmp_path / "backend" / "tests").mkdir(parents=True)
    (tmp_path / "tests" / "e2e" / "test_a.py").write_text(
        "def test_a(pg):\n    pg.wait_for_timeout(500); time.sleep(.2)\n    pg.wait_for_timeout(wait)\n    time.sleep(2)\n")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.setattr(layers, "ROOT", str(tmp_path))
    monkeypatch.setattr(layers, "load", lambda: {"backend": {}, "e2e": {}})
    assert layers.sleeps() == 3                                                   # a wait of a length worked out is not one
    monkeypatch.setattr(layers, "SLEEPS", 2)
    assert layers.check() == 1 and "MORE FIXED SLEEPS  3" in capsys.readouterr().out
    monkeypatch.setattr(layers, "SLEEPS", 4)
    assert layers.check() == 0 and "set SLEEPS" in capsys.readouterr().out


def test_a_part_behind_a_door_is_read_through_the_door_too(tmp_path, monkeypatch):
    """loop.X in the app is the X of a part (svcore/door.py): its readers are followed, and what the door imports for mypy alone stops nothing"""
    files = {"backend/svcore/rounds/loop_goal.py": "LOOK = 3\n\ndef near(x):\n    return x\n",
             "backend/svcore/loop.py": "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from svcore.rounds.loop_goal import *\n",
             "backend/app/c.py": "from svcore import loop\n\ndef shown():\n    return loop.LOOK\n", "backend/tests/test_x.py": "def test_it():\n    pass\n"}
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.setattr(arch, "ROOT", str(tmp_path))
    tm = {"tests": ["test_shown.py"], "files": {"app/c.py": {"shown": [0]}}}
    assert arch.readers("backend/svcore/rounds/loop_goal.py", {"LOOK"}, tm) == {"tests/test_shown.py"}


def test_a_test_that_left_is_said(tmp_path, monkeypatch):
    def git(*a):
        subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@a", *a], cwd=tmp_path, check=True, capture_output=True)
    at = tmp_path / "tests" / "e2e"
    at.mkdir(parents=True)
    (tmp_path / "backend" / "tests").mkdir(parents=True)
    (at / "test_a.py").write_text("def test_one():\n    pass\n\n\ndef test_two():\n    pass\n")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "x")
    monkeypatch.setattr(layers, "ROOT", str(tmp_path))
    assert layers.gone("HEAD") == []
    (at / "test_a.py").write_text("def test_story():\n    pass\n")                 # written over
    (at / "test_b.py").write_text("def test_two():\n    pass\n")                   # moved: still there
    assert layers.gone("HEAD") == ["test_one"]
