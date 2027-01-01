"""ARCH-2: the routes of the map's objects and of the map answer with declared types exactly what they answered without them
(maps_recorder.py wrote it down from 1.64): the words, the numbers, whole numbers whole, what is absent absent.
Written anew since, on purpose: the height profile of named.csv (2027-01-01) - its height is in centimetres (`gps.alt_cm`), and 100 m was read as 10 km."""
import json
import os
import re

import pytest

from maps_recorder import answers, record

WAS = os.path.join(os.path.dirname(__file__), "data", "objects_maps_1_64.json")
# written down on Linux: of two moments with one largest value (a drawn line keeps the extremes) another system's, or another numpy's, last digit chooses the other (the value itself is held)
TIME_OF_LARGEST = re.compile(r"\.t_max_abs$|\.(errors|values)\..*\.t\[\d+\]$")


def _differs(a, b, at=""):
    """Where two answers differ, or "" (another computer's last digits, and its slashes, are no difference)."""
    if isinstance(a, bool) or a is None or isinstance(b, bool) or b is None:
        return "" if a is b else f"{at}: {a!r} was, {b!r} is"
    if type(a) is not type(b):
        return f"{at}: {a!r} was, {b!r} is"
    if isinstance(a, dict):
        if set(a) != set(b):
            return f"{at}: fields {sorted(set(a) ^ set(b))}"
        return next((d for k in a for d in [_differs(a[k], b[k], f"{at}.{k}")] if d), "")
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{at}: {len(a)} were, {len(b)} are"
        return next((d for i, (x, y) in enumerate(zip(a, b)) for d in [_differs(x, y, f"{at}[{i}]")] if d), "")
    if TIME_OF_LARGEST.search(at):
        return ""
    if isinstance(a, float):
        return "" if b == pytest.approx(a, rel=1e-6, abs=1e-6) else f"{at}: {a!r} was, {b!r} is"
    if isinstance(a, str) and a.startswith(("<folder>", "<examples>", "File not found: <folder>", "Folder not found: <folder>")):
        a, b = (re.sub(r"\\+", "/", x) for x in (a, b))
    return "" if a == b else f"{at}: {a!r} was, {b!r} is"


def test_every_answer_is_as_in_1_64():
    with open(WAS, encoding="utf-8") as f:
        was = json.load(f)
    now = answers(record())
    assert set(was) <= set(now)
    wrong = []
    for key, (status, w) in was.items():
        s, n = now[key]
        d = f": status {status} was, {s} is" if s != status else "" if status == 422 else _differs(w, n)      # (422: the words are pydantic's own)
        if d:
            wrong.append(key + d)
    assert not wrong, "\n".join(wrong[:20])
