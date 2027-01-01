"""A large file in parts, behind the name it always had: `launcher.X` is X of `svcore/launch/`, `loop.X` of `svcore/rounds/`.

The door (`svcore/launcher.py`, `svcore/loop.py`) holds no code: it names its parts, and ``set_up`` makes every name of theirs
reachable through it - now, and not as it was when this was loaded: also when a test puts something else there.
"""
from __future__ import annotations

import sys
from types import FunctionType, ModuleType
from typing import Any, Dict, List, Sequence


def _own(part: ModuleType) -> Dict[str, ModuleType]:
    """The names a part has of its own (not what it imports)."""
    return {k: part for k, v in vars(part).items() if not k.startswith("__") and not isinstance(v, ModuleType) and k != "annotations"
            and not (isinstance(v, (FunctionType, type)) and v.__module__ != part.__name__) and getattr(v, "__module__", None) != "typing"}


class Door(ModuleType):
    _HOME: Dict[str, ModuleType]             # each name: the part that has it
    _PARTS: Sequence[ModuleType]
    _WAS: Dict[str, List[List[Any]]]         # what the parts had before something else was put there through the door

    def _has(self, name: str) -> List[ModuleType]:
        """The part whose name it is; for one that only came with an import (loop.L, loop.atomic_write): every part that imports it."""
        if name in self._HOME:
            return [self._HOME[name]]
        return [] if name.startswith("__") else [p for p in self._PARTS if name in vars(p)]

    def __getattr__(self, name: str) -> Any:
        has = self._has(name)
        if not has:
            raise AttributeError(f"module {self.__name__!r} has no attribute {name!r}")
        return getattr(has[0], name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name.startswith("__"):
            return super().__setattr__(name, value)
        has = self._has(name)
        if not has:
            raise AttributeError(f"no part of {self.__name__} has {name!r}: put here, it would change nothing")
        self._WAS.setdefault(name, []).append([getattr(p, name) for p in has])
        for p in has:
            setattr(p, name, value)

    def __delattr__(self, name: str) -> None:
        """What was put here is taken back: the parts have what they had before (pytest 9.2 undoes a patch this way, as the name is not in this module's own dict)."""
        if not self._WAS.get(name):
            raise AttributeError(f"nothing was put at {name!r} here")
        for p, was in zip(self._has(name), self._WAS[name].pop()):
            setattr(p, name, was)


def set_up(door: str, parts: Sequence[ModuleType]) -> None:
    """The module of this name becomes the door of its parts."""
    m = sys.modules[door]
    vars(m).update(_HOME={k: p for part in parts for k, p in _own(part).items()}, _WAS={}, _PARTS=parts)
    m.__class__ = Door
