"""The colour of an error: one file for the app's map and the report's; told apart by everybody, on a light map and a dark one."""
import json
import os
import re

import numpy as np

HERE = os.path.dirname(__file__)
COLORS = json.load(open(os.path.join(HERE, "..", "svcore", "error_scale.json"), encoding="utf-8"))["colors"]


def _lin(c):
    v = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def _bright(v):
    return float(v @ [0.2126, 0.7152, 0.0722])


def _contrast(a, b):
    hi, lo = sorted((_bright(_lin(a)), _bright(_lin(b))), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_every_colour_is_read_on_a_light_ground_and_on_a_dark_one():
    for c in COLORS:
        assert _contrast(c, "#ffffff") >= 2.8 and _contrast(c, "#0b1016") >= 3, (c, _contrast(c, "#ffffff"), _contrast(c, "#0b1016"))


def test_the_ends_are_told_apart_without_red_or_green():
    """As an eye without one of the two sees them (Machado 2009, full): the ends stay far apart, further than green and red did."""
    eyes = {"no green": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
            "no red": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]}
    for name, m in eyes.items():
        gap = lambda a, b: float(np.linalg.norm(np.array(m) @ _lin(a) - np.array(m) @ _lin(b)))      # noqa: E731
        assert gap(COLORS[0], COLORS[-1]) > 0.4 > gap("#2da44e", "#e5534b"), (name, gap(COLORS[0], COLORS[-1]), gap("#2da44e", "#e5534b"))
        assert min(gap(COLORS[0], COLORS[1]), gap(COLORS[1], COLORS[2])) > 0.15, name


def test_no_other_place_has_a_scale_of_its_own():
    root = os.path.join(HERE, "..", "..")
    page = open(os.path.join(root, "backend", "app", "report_assets", "scene3d.html"), encoding="utf-8").read()
    css = open(os.path.join(root, "frontend", "src", "index.css"), encoding="utf-8").read()
    assert "D.err" in page and not re.search(r"0x2da44e|--err-", page + css)
    assert "error_scale.json" in open(os.path.join(root, "frontend", "src", "relation.ts"), encoding="utf-8").read()
