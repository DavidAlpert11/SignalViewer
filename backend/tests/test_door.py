"""A large file in parts behind its old name (svcore/door.py): what a test or a caller puts at `loop.X` is what the part that uses X sees."""
import ast
import os
import threading

import pytest

from svcore import launcher, loop
from svcore.rounds import loop_goal, loop_state

DOORS = [launcher, loop]


@pytest.mark.parametrize("door", DOORS, ids=lambda d: d.__name__)
def test_every_name_has_one_home_and_a_part_leans_only_on_those_before_it(door):
    names = [k for p in door._PARTS for k, home in door._HOME.items() if home is p]
    assert len(names) == len(set(names)) == len(door._HOME)
    pkg, before = door._PARTS[0].__package__, []
    for part in door._PARTS:
        with open(part.__file__, encoding="utf-8") as h:
            tree = ast.parse(h.read())
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom):
                assert not (n.module or "").startswith(pkg + "."), f"{part.__name__} copies a name: {ast.unparse(n)}"
                if n.module == pkg and door is loop:
                    assert {a.name for a in n.names} <= set(before), part.__name__
        before.append(part.__name__.rpartition(".")[2])
    for name, home in door._HOME.items():
        assert getattr(door, name) is getattr(home, name)


def test_two_parts_never_have_one_name():
    seen: dict = {}
    for part in loop._PARTS:
        with open(part.__file__, encoding="utf-8") as h:
            for n in ast.parse(h.read()).body:
                for name in [n.name] if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else [t.id for t in ast.walk(n) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)]:
                    assert seen.setdefault(name, part.__name__) == part.__name__, name


def test_what_is_put_at_the_door_reaches_the_part_and_is_taken_back(monkeypatch, tmp_path):
    was = loop_state._ENTRY
    with monkeypatch.context() as m:
        m.setattr(loop, "_ENTRY", {"x": {}})
        m.setattr(loop, "_ENTRY", {"y": {}})                                # twice: the first is not what comes back in the end
        assert loop_state._ENTRY == {"y": {}} == loop._ENTRY
        m.setattr(loop, "_hear_manager", lambda path: True)                  # read by another function of the same part
        assert loop_goal.busy(loop.studies.Study(path=str(tmp_path / "a.study.json")))
    assert loop_state._ENTRY is was is loop._ENTRY


def test_an_imported_name_put_at_the_door_reaches_every_part_that_imports_it(monkeypatch):
    """a full disk is made by loop.atomic_write: three parts write"""
    parts = [p for p in loop._PARTS if "atomic_write" in vars(p)]
    was, other = loop.atomic_write, object()
    with monkeypatch.context() as m:
        m.setattr(loop, "atomic_write", other)
        assert len(parts) > 1 and all(vars(p)["atomic_write"] is other for p in parts)
    assert all(vars(p)["atomic_write"] is was for p in parts)


def test_a_name_no_part_has_is_refused_and_what_a_part_imports_is_reached():
    for door in DOORS:
        with pytest.raises(AttributeError, match="no part of svcore"):
            door.no_such_name = 1
        with pytest.raises(AttributeError):
            door.no_such_name
        with pytest.raises(AttributeError):
            del door.no_such_name
    assert loop.L is launcher and loop.os is os and isinstance(loop._LOCK, type(threading.Lock()))
