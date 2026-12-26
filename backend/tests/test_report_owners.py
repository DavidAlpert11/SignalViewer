"""A report of several recordings: every sentence is of one of them and says which, a count or a size is the one list's
(app/departures.py) wherever it stands, and only recordings of one kind are compared. Walked over pairs and triples of generic
recordings (tools/recordings) and of benches, English and Hebrew.

    SV_MORE=FOLDER python -m pytest tests/test_report_owners.py      # also random pairs of a folder's recordings"""
import glob
import os
import random
import re
import sys

import numpy as np
import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools", "recordings"))
from app import autoreport  # noqa: E402
from app.departures import W as DW, departures  # noqa: E402
from app.reportparts import expand_all, scan  # noqa: E402
from app.store import Store  # noqa: E402

plain = lambda s: re.sub("[\u2060\u2063-\u2069]|\\*\\*", "", s or "")                                       # noqa: E731


def _write(folder, name, cols):
    p = os.path.join(str(folder), name)
    np.savetxt(p, np.c_[tuple(cols.values())], delimiter=",", header=",".join(cols), comments="", fmt="%.6f", encoding="utf-8")
    return p


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    """name -> path: navigation solutions with no truth, a truth with a loop that left its command and stayed there, a pump, a servo's bench, two runs of one bench."""
    d = tmp_path_factory.mktemp("own")
    r = np.random.default_rng(4)
    t = np.arange(0, 230, 0.04)
    n, e = 700 * np.sin(t / 30), 500 * np.cos(t / 30)
    lat, lon = lambda x, la: la + x / 111320.0, lambda x, la, lo: lo + x / (111320.0 * np.cos(np.radians(la)))                    # noqa: E731
    h = 60 + 40 * np.sin(np.pi * t / 230)
    far = np.where((t > 95) & (t < 125), 40 * np.sin(np.pi * (t - 95) / 30) ** 2, 0.0)
    nav = {"time": t}
    for k in (1, 2, 3):
        w = np.cumsum(r.normal(0, 0.01, (3, len(t))), axis=1)
        nav.update({"INS%d.lat" % k: lat(n + w[0] + (far if k == 2 else 0), 47.39), "INS%d.lon" % k: lon(e + w[1], 47.39, 9.65), "INS%d.alt" % k: h + 0.1 * w[2]})
    out = {"nav_compare.csv": _write(d, "nav_compare.csv", nav)}
    cmd = 20 * np.sin(t / 7) + np.where(t > 60, 10, 0) - np.where(t > 190, 12, 0)
    roll = np.zeros(len(t))
    for i in range(1, len(t)):
        roll[i] = roll[i - 1] + 0.04 * 4.0 * (cmd[i - 1] - roll[i - 1])
    roll = roll + r.normal(0, 0.05, len(t)) + np.where(t > 110, 6.0, 0.0)
    truth = {"time": t, "true.lat": lat(n, 32.05), "true.lon": lon(e, 32.05, 34.85), "true.alt": h, "nav.lat": lat(n + r.normal(0, 0.15, len(t)), 32.05), "nav.lon": lon(e + r.normal(0, 0.15, len(t)), 32.05, 34.85),
             "nav.alt": h + r.normal(0, 0.2, len(t)), "ctrl.roll_cmd": cmd, "ctrl.roll": roll}
    out["flight_3.csv"] = _write(d, "flight_3.csv", truth)
    q = np.arange(0, 300, 0.05)
    for name, at in (("bench, run 1.csv", 80), ("bench, run 2.csv", 200)):
        p = 6 + r.normal(0, 0.02, len(q))
        p[(q > at) & (q < at + 3)] -= 2
        out[name] = _write(d, name, {"time": q, "Pressure [bar]": p, "Flow [l/min]": 40 + r.normal(0, 0.3, len(q)), "Temp [C]": 30 + r.normal(0, 0.1, len(q))})
    c = np.where((q % 20) < 10, 0.0, 15.0)
    y = np.zeros(len(q))
    for i in range(1, len(q)):
        y[i] = y[i - 1] + 0.05 * 5.0 * (c[i - 1] - y[i - 1])
    out["servo.csv"] = _write(d, "servo.csv", {"time": q, "Position_Command_deg": c, "Position_Response_deg": y + r.normal(0, 0.02, len(q)), "Motor_Current_A": r.normal(1, 0.1, len(q))})
    return out


def _report(paths, lang):
    s = Store()
    rids = [s.open_file(p).id for p in paths]
    text = autoreport.ready_text("auto", scan(s, rids), lang, {}, False, True)
    body, items, problems = autoreport.prepare(s, text, rids, lang)
    md, _x = expand_all(s, body, items, lang, True, True)
    bad = [it.get("error") for it in items if it.get("kind") == "error"]
    return s, rids, text, plain(md), items, problems + bad


def _sections(md):
    """[(heading, its text)] of the ## sections; the first has no heading: the opening."""
    out = [["", ""]]
    for ln in md.split("\n"):
        if ln.startswith("## "):
            out.append([ln[3:], ""])
        else:
            out[-1][1] += ln + "\n"
    return out


NUMS = {"en": (r"(\d+|one) departures?\b", r"\b0 departures|[Nn]othing to check"), "he": (r"(\d+) חריגות|(חריגה אחת)", r"\b0 חריגות|אין מה לבדוק")}


def check(paths, lang="en"):
    s, rids, text, md, items, problems = _report(paths, lang)
    names = [s.get(r).name for r in rids]
    lists = {s.get(r).name: departures(s, r, lang)["items"] for r in rids}
    wrong = ["unfilled: %s" % x for x in problems]
    secs = _sections(md)
    apart = len(scan(s, rids)["kinds"]) > 1
    # 1. the opening: what is said of a recording names it
    for para in re.split(r"\n\s*\n|\n(?=- |\d+\. )", secs[0][1]) if len(names) > 1 else ():
        para = para.strip()
        if not para or para.startswith(("#", "\u27e6")) or any(n in para for n in names):
            continue
        for w in ("the recording ends", "in this recording", "compared with the", "travelled", "stayed within", "ההקלטה נגמרת", "בהקלטה הזאת", "בהשוואה ל", "מרחק שעבר", "אין בהקלטה"):
            if w in para.lower():
                wrong.append("no owner: " + para[:160])
    # 2. a count is the list's, in the opening's line of a recording and in its section
    parts = [(n, ln) for n in names for ln in secs[0][1].split("\n") if ln.startswith("- ") and n in ln]
    parts += [(next((n for n in names if h == n), None) or "", body) for h, body in secs[1:]]
    for sec in (secs[1:] if not apart else ()):          # one kind: a paragraph that opens with a name is its recording's
        parts += [(n, p) for p in re.split(r"\n\s*\n", sec[1]) for n in names if p.startswith(n)]
    for n, body in parts:
        if n not in lists:
            continue
        have = len(lists[n])
        for m in re.finditer(NUMS[lang][0], body):
            k = 1 if m[0].startswith(("one", "חריגה")) else int(m[1])
            if k != have:
                wrong.append("%s: %r, the list has %d" % (n, body[max(0, m.start() - 30):m.end() + 20], have))
        if have and re.search(NUMS[lang][1], body):
            wrong.append("%s: says nothing was found, the list has %d" % (n, have))
        # 3. one event: its size and its times are the list's wherever its sentence stands
        dep = [x for q in lists[n] for x in [q, *q["with"]]]
        for q in dep:
            head = plain(q["head"])
            for m in re.finditer(re.escape(re.split(r"\d", head)[0]) + r"\d[\d.,]*", body) if re.search(r"\d", head) and len(re.split(r"\d", head)[0]) > 12 else ():
                if not any(plain(x["head"]).startswith(m[0].rstrip(".,")) for x in dep):
                    wrong.append("%s: %r is not the list's %r" % (n, m[0], head))
        # 4. one that was still so when the recording ended is never over
        over = {"en": " - is over", "he": " - נגמר"}[lang]
        for q in lists[n]:
            if q["open"] and plain(q["what"]) + over in body:
                wrong.append("%s: %r is said to be over, the recording ended first" % (n, q["what"]))
        # 5. the chain's table and the checks have no number of their own for it
        for ln in body.split("\n"):
            if ln.startswith("|") and ("⚠" in ln or "✖" in ln) and re.search(r"\d", ln) and "NaN" not in ln:          # (samples that are no numbers: another thing)
                q = next((q for q in dep if q["signals"] and re.search(r"(^|[^\w.])%s($|[^\w.])" % re.escape(q["signals"][-1]), plain(ln))), None)
                if q and plain(q["head"]) not in ln:
                    wrong.append("%s: %r beside the list's %r" % (n, ln[:160], plain(q["head"])))
    # 6. nothing is compared across recordings of different things
    if apart and any(w in md for w in ("No signal differs", "אף סיגנל לא שונה", " of %d runs" % len(names), "מתוך %d ריצות" % len(names))):
        wrong.append("compared across different things")
    if apart:
        for n in names:
            if n not in [h for h, _b in secs]:
                wrong.append("no section of " + n)
    return wrong


SETS = [("nav_compare.csv", "flight_3.csv"), ("servo.csv", "nav_compare.csv"), ("bench, run 1.csv", "bench, run 2.csv"), ("bench, run 1.csv", "flight_3.csv", "bench, run 2.csv"), ("flight_3.csv",)]


@pytest.mark.parametrize("names", SETS, ids=lambda x: "+".join(x))
@pytest.mark.parametrize("lang", ["en", "he"])
def test_every_sentence_has_its_recording_and_every_number_is_the_lists(files, names, lang):
    assert check([files[n] for n in names], lang) == []


@pytest.mark.skipif(not os.environ.get("SV_MORE"), reason="a folder of recordings (tools/recordings/make.py) in SV_MORE")
@pytest.mark.parametrize("k", range(int(os.environ.get("SV_MORE_N") or 12)))
def test_random_sets_of_a_folder(k):
    r = random.Random(k)
    have = [p for p in sorted(glob.glob(os.path.join(os.environ["SV_MORE"], "*.*"))) if p.lower().endswith((".csv", ".h5", ".mat", ".parquet", ".bin", ".ulg"))]
    some = r.sample(have, 2 if k % 3 else 3)
    assert check(some, "he" if k % 2 else "en") == [], some


def test_the_first_screen_says_a_good_navigation_and_until_the_end(files):
    s, rids, _t, md, _i, _p = _report([files["nav_compare.csv"], files["flight_3.csv"]], "en")
    top = _sections(md)[0][1]
    line = next(ln for ln in top.split("\n") if ln.startswith("- ") and "flight_3.csv" in ln)
    assert "Navigation: nav stayed within" in line and "to the end of the recording" in line and DW["en"]["none"] not in line
    assert "the solutions were compared only with each other" in next(ln for ln in top.split("\n") if ln.startswith("- ") and "nav_compare.csv" in ln)
    assert "hold different things" in top


def test_only_recordings_of_one_kind_are_compared_and_far_tracks_have_maps_of_their_own(files):
    s = Store()
    rids = [s.open_file(files[n]).id for n in ("nav_compare.csv", "flight_3.csv")]
    for part, opts in (("differences", []), ("comparison", []), ("trajectory", ["map"])):
        items = [{"kind": "part", "part": part, "arg": "", "opts": opts, "runs": rids}]
        md, _x = expand_all(s, "\u27e60\u27e7", items, "en")
        assert not any(it["kind"] == "error" for it in items)
        if part == "differences":
            assert "Not compared: nav_compare.csv and flight_3.csv hold different things" in md
        if part == "trajectory":
            assert sum(it["kind"] == "plots" for it in items) == 2 and "2 places too far apart for one map" in md
    one = [{"kind": "part", "part": "comparison", "arg": "", "opts": [], "runs": rids[:1]}]        # the other file was closed
    expand_all(s, "\u27e60\u27e7", one, "en")
    assert one[0]["kind"] == "done"
