"""ARCH-2: the page's types of the server's answers are made from the server's own (tools/make_api_types.py)."""
import importlib.util
import os
import sys
import types
from typing import List, Optional

import pytest
from fastapi import APIRouter
from pydantic import BaseModel

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("make_api_types", os.path.join(ROOT, "tools", "make_api_types.py"))
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


def test_the_page_s_types_are_the_server_s():
    with open(gen.OUT, encoding="utf-8") as f:
        assert f.read() == gen.text(), "frontend/src/api.gen.ts is old: python tools/make_api_types.py"


class Thing(BaseModel):
    """A thing."""
    name: str
    size: Optional[float]
    marks: List[Optional[int]] = []


def _area(monkeypatch, **route):
    r = APIRouter()
    r.add_api_route("/api/thing", lambda: {"name": "x", "size": None}, **route)
    monkeypatch.setattr(gen, "AREAS", ("thing",))
    monkeypatch.setitem(sys.modules, "app.routes.thing", types.SimpleNamespace(router=r))


def test_an_old_file_is_said_and_a_new_one_is_not(monkeypatch, tmp_path, capsys):
    _area(monkeypatch, response_model=Thing)
    monkeypatch.setattr(gen, "OUT", str(tmp_path / "api.gen.ts"))
    monkeypatch.setattr("sys.argv", ["make_api_types.py", "--check"])
    assert gen.main() == 1 and "is old" in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["make_api_types.py"])
    assert gen.main() == 0
    monkeypatch.setattr("sys.argv", ["make_api_types.py", "--check"])
    assert gen.main() == 0
    text = (tmp_path / "api.gen.ts").read_text(encoding="utf-8")
    assert "/** A thing. */\nexport interface Thing {\n  name: string;\n  size: number | null;\n  marks?: (number | null)[];\n}" in text
    assert '"GET /api/thing": Thing;' in text


def test_an_answer_that_is_not_declared_stops_it(monkeypatch):
    _area(monkeypatch)
    with pytest.raises(SystemExit, match="GET /api/thing"):
        gen.text()
