"""MRp: one palette everywhere - the Python definition (svcore/palette.py) is the app's (store/model.ts TRACE_COLORS,
selectors.ts AUTO_STYLES), and every part of the backend that colours lines by itself takes it from there."""
import os
import re

import numpy as np

from svcore import palette

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "frontend", "src")


def _ts_list(path: str, name: str):
    text = open(os.path.join(SRC, path), encoding="utf-8").read()
    m = re.search(r"export const %s[^=]*=\s*\[(.*?)\]" % name, text, re.S)
    assert m, "%s not found in %s" % (name, path)
    return [x.upper() if x.startswith("#") else x for x in re.findall(r'"([^"]+)"', m.group(1))]


def test_the_python_palette_is_the_apps():
    assert list(palette.TRACE_COLORS) == _ts_list("store/model.ts", "TRACE_COLORS")
    assert list(palette.AUTO_STYLES) == _ts_list("store/selectors.ts", "AUTO_STYLES")


def test_every_backend_copy_is_the_one_palette():
    from app import store, reportparts_base
    from svcore import templates
    import signalviewer
    from signalviewer import explore
    for got in (store.FILE_COLORS, reportparts_base.PALETTE, templates.PALETTE, signalviewer._COLORS, explore._COLORS):
        assert list(got) == list(palette.TRACE_COLORS)


def test_lines_of_two_recordings_take_the_recordings_colour_and_a_style_by_name():
    recs = {"a": ("a", "#111111"), "b": ("b", "#222222")}
    lines = [{"id": "a/Roll [deg]"}, {"id": "a/Pitch"}, {"id": "b/Roll"}, {"id": "b/Pitch", "style": "dash"},
             {"id": "auto/0/x", "color": "#ABCDEF"}, {"id": "a/Mode", "state": True, "color": "#888888"}]
    assert palette.color_by_recording(lines, lambda sid: recs.get(sid.split("/")[0]))
    assert [x.get("color") for x in lines] == ["#111111", "#111111", "#222222", "#222222", "#ABCDEF", "#888888"]
    assert [x.get("style") for x in lines] == [None, "dot", None, "dash", None, None]   # a given style stays
    assert lines[1].get("styleAuto") and not lines[3].get("styleAuto")
    one = [{"id": "a/Roll", "color": "#000001"}, {"id": "a/Pitch", "color": "#000002"}]
    assert not palette.color_by_recording(one, lambda sid: recs.get(sid.split("/")[0]))
    assert [x["color"] for x in one] == ["#000001", "#000002"]


def test_a_ready_part_over_two_flights_draws_each_in_its_recordings_colour(tmp_path):
    from app.store import Store
    from app.reportparts_base import Part, sig_line
    t = np.arange(200) * 0.1
    st = Store()
    ids = []
    for n in ("a", "b"):
        p = tmp_path / ("%s.csv" % n)
        np.savetxt(p, np.c_[t, np.sin(t), np.cos(t)], delimiter=",", header="Time,Roll,Pitch", comments="", fmt="%.5f")
        ids.append(st.open_file(str(p)).id)
    part = Part(st, [], {}, "en")
    part.plot("Roll", [sig_line(f"{ids[0]}/Roll", "A", 0), sig_line(f"{ids[1]}/Roll", "B", 1),
                       sig_line(f"{ids[0]}/Pitch", "A", 2), sig_line(f"{ids[1]}/Pitch", "B", 3)])
    lines = part.items[-1]["plots"][0]["signals"]
    marks = [st.mark(r)["color"] for r in ids]
    assert marks == list(palette.TRACE_COLORS[:2])
    assert [x["color"] for x in lines] == [marks[0], marks[1], marks[0], marks[1]]
    assert [x.get("style") for x in lines] == [None, None, "dot", "dot"]
    part.plot("one", [sig_line(f"{ids[0]}/Roll", "Roll", 0), sig_line(f"{ids[0]}/Pitch", "Pitch", 1)])
    assert [x["color"] for x in part.items[-1]["plots"][0]["signals"]] == list(palette.TRACE_COLORS[:2])


def test_a_colour_with_a_meaning_stays():
    recs = {"a": ("a", "#111111"), "b": ("b", "#222222")}
    from app.reportparts_base import sig_line
    lines = [sig_line("a/Roll", "A", 0, color="#ABCDEF"), sig_line("b/Roll", "B", 1)]
    palette.color_by_recording(lines, lambda sid: recs.get(sid.split("/")[0]))
    assert [x["color"] for x in lines] == ["#ABCDEF", "#222222"]
