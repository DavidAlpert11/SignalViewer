"""Makes gap_words.json: every kind of line the map has for a gap, with the words of both languages (python backend/tests/gap_words.py). The page's own words
(frontend/src/components/globe/gap.ts) and the report's (app/gap_seen.py) are both held to it: globe/gap.test.ts, test_gap_words.py."""
import json
import os
import re

NAMES = {"a": "ins", "b": "6dof", "c": "ekf 2"}
G = {"id": "a", "of": "b", "d": 25.852, "t": 199.9, "lat": 0, "lon": 0, "lag": 0.0, "scatter": None, "far": [], "often": None, "then": None, "go": 199.9, "shift": None, "shared": None, "sparse": False, "upright": True, "height": None}
FAR = [{"of": "a", "d": 812.4, "t": 110, "n": 1}, {"of": "b", "d": 300, "t": 12.25, "n": 2}, {"of": "b", "d": 40.04, "t": 13, "n": 1}]
CASES = {
    "one": [G], "sideways": [{**G, "upright": False, "d": 3.2, "t": 9}], "small": [{**G, "d": 0.5372}], "far": [{**G, "d": 2540}],
    "two": [G, {**G, "id": "c", "d": 10.31, "t": 117}], "three": [G, {**G, "id": "c", "d": 10}, {**G, "id": "c", "d": 9}],
    "height": [{**G, "height": {"max": -40.2, "t": 90, "all": None}}], "height all along": [{**G, "height": {"max": 22, "t": 90, "all": 20.06}}], "others": [{**G, "of": None}],
    "wild": [{**G, "far": FAR}], "an end alone": [{**G, "d": 1994, "t": 0, "then": {"d": 12.06, "t": 200, "side": "first"}, "far": FAR[:1]}], "the other end": [{**G, "then": {"d": 3, "t": 7, "side": "last"}, "often": "a", "far": FAR}],
    "again and again": [{**G, "far": [{"of": "b", "d": 900, "t": 3, "n": 1}, *FAR], "often": "b"}, {**G, "id": "c", "d": 10.31}], "late": [{**G, "shift": {"s": 2.51, "left": 3.04}}], "early": [{**G, "shift": {"s": -0.4, "left": 0.3}}],
    "shared": [{**G, "shared": 0.402}], "sparse": [{**G, "shared": 0.1, "sparse": True}], "receiver": [{**G, "scatter": 4.21}], "receiver, little of it": [{**G, "scatter": 1}],
    "its delay": [{**G, "lag": 0.25}], "a clock": [{**G, "t": 1772359200.5}], "all of it": [{**G, "far": FAR[:1], "shared": 0.5, "lag": 0.1, "upright": False}, {**G, "id": "c", "far": FAR[1:]}]}


def plain(s):
    return re.sub("[\u2066-\u2069\u200e\u200f]", "", s)


def said(gaps, lang):
    from app.gap_seen import line
    return plain(line(gaps, NAMES.get, "metric", lang))


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gap_words.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"names": NAMES, "cases": {k: {"gaps": v, "en": said(v, "en"), "he": said(v, "he")} for k, v in CASES.items()}}, f, ensure_ascii=False, indent=1)
