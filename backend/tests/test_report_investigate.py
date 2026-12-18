"""IV7: the report's parts of the two investigations - [[parted A B]] (where two runs parted) and [[changed FILE]] (what
changed between two moments) - computed when the report is built by the functions the app's routes and the command
line call: the content on the example pair in HTML and Word, both languages; the same numbers as the route and the
CLI; a live part follows its files; from the command line on new runs; the needle; the frozen form."""
import base64
import io
import json
import os
import re
import zipfile

import numpy as np
import pytest

from app.reportdoc import build_doc_docx, build_doc_html
from app.reportparts import expand_all
from app.reportparts_base import S, fmt
from app.reportparts_investigate import freeze, heat_matrix, parted_result
from app.store import Store
from signalviewer.cli import main
from svcore.example_data import make_param_change as mp

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
EX = os.path.join(ROOT, "examples", "param_change")
A, B = os.path.join(EX, "pump_kt050.csv"), os.path.join(EX, "pump_kt055.csv")
DOC = "# Runs\n\n## Parted\n\n⟦0⟧\n\n## Changed\n\n⟦1⟧\n"


@pytest.fixture(scope="module")
def pair():
    s = Store()
    return s, s.open_file(A).id, s.open_file(B).id


def _items(a, b, parted_opts=(), changed_opts=("from 2", "to 8")):
    return [{"kind": "part", "part": "parted", "arg": "", "opts": list(parted_opts), "runs": [a, b]},
            {"kind": "part", "part": "changed", "arg": "pump_kt055", "opts": list(changed_opts) + ["compare A"], "runs": [a, b]}]


def _md(s, a, b, lang="en", **kw):
    items = _items(a, b, **kw)
    md, _ = expand_all(s, DOC, items, lang)
    assert not [it for it in items if it.get("kind") == "error"], items
    return md


def _ranked(md):
    """The parted table's rows: (signal, parted at) in the table's order."""
    md = md.split("Parted, earliest first")[-1]                     # after the account's table
    return [(m.group(1), m.group(2)) for m in re.finditer(r"^\| \d+(?: \(\w\))? \| ([^|]+) \| ([^|]+) \|", md, re.M)]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_example_pair_in_html_and_word(pair, lang, tmp_path):
    s, a, b = pair
    items = _items(a, b)
    req = {"text": DOC, "items": items, "lang": lang}
    page = _cells(build_doc_html(s, dict(req)))
    assert re.search(r"<td>1 \(a\)</td><td>motor\.torque \[N\*m\]</td>", page)          # the motor's torque first
    assert re.search(r"<td>param\.kt \[N\*m/A\]</td><td>0\.05</td><td>0\.055</td>", page)   # what was changed
    assert page.count("data:image/png;base64,") >= 1                                   # the heat map
    assert ("An order of events, never a cause" if lang == "en" else "סדר של אירועים, אף פעם לא סיבה") in page
    assert (S[lang]["wc_up"] in page) and "pump_kt050.csv" in page                    # What changed, with the compared file
    if lang == "he":
        assert 'dir="rtl"' in page
    out = tmp_path / ("r_%s.docx" % lang)
    build_doc_docx(s, {"text": DOC, "items": _items(a, b), "lang": lang}, str(out))
    with zipfile.ZipFile(out) as z:
        body = z.read("word/document.xml").decode("utf-8")
        assert [n for n in z.namelist() if n.startswith("word/media/") and n.endswith(".png")]
    assert "motor.torque [N*m]" in body and "0.055" in body and "param.kt" in body


def test_the_numbers_are_the_routes_and_the_command_lines(capsys):
    """The same request answered three ways: the part's table, /api/divergence, `signalviewer-cli parted --json`."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    ra, rb = store.open_file(A, {}).id, store.open_file(B, {}).id
    try:
        md, _ = expand_all(store, "⟦0⟧", [{"kind": "part", "part": "parted", "arg": '"pump_kt050.csv" pump_kt055.csv',
                                           "opts": ["from 1", "to 35"], "runs": [ra, rb]}], "en")
        r = TestClient(app).post("/api/divergence", json={"runsA": [ra], "runsB": [rb], "range": "span", "t0": 1, "t1": 35}).json()
    finally:
        store.remove(ra)
        store.remove(rb)
    rows = _ranked(md)
    assert [n for n, _ in rows] == [x["name"] for x in r["ranked"]]
    for (_, when), x in zip(rows, r["ranked"]):
        got = [float(v) for v in re.findall(r"-?[\d.]+", when)]
        u = x["tUncertainty"]
        if u > 0:                                    # the window it lies in, as the screen and the CLI say it
            assert when.startswith("between ") and got == pytest.approx([max(1, x["t"] - u), min(35, x["t"] + u)], abs=0.01)
        else:
            assert got == pytest.approx([x["t"]], abs=0.01)
    capsys.readouterr()
    assert main(["parted", A, B, "--from", "1", "--to", "35", "--json"]) == 0
    cli = json.loads(capsys.readouterr().out)["investigation"]["ranked"]
    assert [x["name"] for x in cli] == [n for n, _ in rows]
    assert [x["t"] for x in cli] == pytest.approx([x["t"] for x in r["ranked"]], abs=1e-9)


def _report(tmp_path, files, name, lang="en"):
    out = tmp_path / name
    rc = main(["report", "--doc", os.path.join(EX, "param_change_report%s.md" % ("" if lang == "en" else ".he")), *files,
               "--out", str(out)] + (["--lang", lang] if lang != "en" else []))
    assert rc == 0
    return _cells(out.read_text(encoding="utf-8"))


def _cells(page):
    """A page's table cells without their attributes (dir, class)."""
    return re.sub(r"<td[^>]*>", "<td>", page)


def _write(path, cols):
    names = list(cols)
    lines = [",".join(names)] + [",".join("%.6g" % cols[n][i] for n in names) for i in range(len(cols["time"]))]
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def test_a_live_part_follows_its_files(tmp_path, capsys):
    a, b = tmp_path / "ref.csv", tmp_path / "new.csv"
    a.write_bytes(open(A, "rb").read())
    b.write_bytes(open(B, "rb").read())
    first = _report(tmp_path, [str(a), str(b)], "one.html")
    assert re.search(r"<td>1 \(a\)</td><td>motor\.torque", first)
    # the next version of the model: the same parameter, a fault downstream - only the flow parts, at 12 s
    cols = mp.run(0.050, 2)
    cols["pump.flow [l/min]"] = cols["pump.flow [l/min]"] + np.where(cols["time"] >= 12.0, 3.0, 0.0)
    _write(b, cols)
    again = _report(tmp_path, [str(a), str(b)], "two.html")
    m = re.search(r"<td>1</td><td>pump\.flow \[l/min\]</td><td>(?:between )?([\d.]+)(?: and ([\d.]+) s)?", again)
    assert m and (float(m.group(1)) == pytest.approx(12.0, abs=0.3) if m.group(2) is None else float(m.group(1)) <= 12.0 <= float(m.group(2)) + 0.3)
    assert "motor.torque [N*m]</td><td>" not in again.split("Parted, earliest first")[1].split("</table>")[0]
    assert "No constant differs between the runs." in again


@pytest.mark.parametrize("lang", ["en", "he"])
def test_from_the_command_line_on_new_runs(tmp_path, capsys, lang):
    """A report written once, built on a new pair of runs without opening the app (the users' skill's way)."""
    _write(tmp_path / "v1.csv", mp.run(0.040, 7))
    _write(tmp_path / "v2.csv", mp.run(0.046, 8))
    page = _report(tmp_path, [str(tmp_path / "v1.csv"), str(tmp_path / "v2.csv")], "r.html", lang)
    assert re.search(r"<td>param\.kt \[N\*m/A\]</td><td>0\.04</td><td>0\.046</td>", page)
    assert re.search(r"<td>1( \(a\))?</td><td>motor\.torque", page)
    assert "data:image/png;base64," in page and "v1.csv" in page


def _pushed(store, name, t, cols):
    from svcore.models import Run, Signal
    r = Run(file_path=name, csv_display_name=name, time=np.asarray(t, dtype=np.float64))
    for n, y in cols.items():
        r.signals[n] = Signal(name=n, data=np.asarray(y, dtype=np.float64), time=np.asarray(t, dtype=np.float64))
    r.compute_metadata()
    return store.add_pushed(name, r)[0].id


def test_the_needle_in_the_table_and_in_the_pictures_data():
    rng = np.random.default_rng(5)
    n = 400_000
    t = np.arange(n) * 1e-3                                          # 400 s at 1 kHz
    base = np.sin(t / 30.0)
    ya, yb = base + rng.normal(0, 0.01, n), base + rng.normal(0, 0.01, n)
    at = 291_717
    ya[at:at + 4] += 1.0                                             # four samples apart in 400 000
    calm = 0.5 * np.cos(t / 20.0)
    s = Store()
    a = _pushed(s, "long_a", t, {"x [m]": ya, "calm [m]": calm})
    b = _pushed(s, "long_b", t, {"x [m]": yb, "calm [m]": calm})
    md, _ = expand_all(s, "⟦0⟧", [{"kind": "part", "part": "parted", "arg": "long_a long_b", "opts": [], "runs": [a, b]}], "en")
    rows = _ranked(md)
    assert rows and rows[0][0] == "x [m]" and float(rows[0][1]) == pytest.approx(t[at], abs=0.001)
    res, _, _ = parted_result(s, [a, b], "long_a long_b", {}, S["en"])
    m = heat_matrix(res["ranked"])
    col = int((t[at] - res["range"]["t0"]) / (res["range"]["t1"] - res["range"]["t0"]) * m.shape[1])
    assert m[0, col] > 5 and np.nanmax(np.delete(m[0], col)) < 1.0      # one column lit, every sample counted
    png = base64.b64decode(re.search(r"data:image/png;base64,([A-Za-z0-9+/=]+)", md).group(1))
    from PIL import Image
    assert Image.open(io.BytesIO(png)).size[0] >= m.shape[1]           # a pixel or more per column: none lost


def test_the_options_and_what_is_said_when_they_are_wrong(pair):
    s, a, b = pair
    md = _md(s, a, b, parted_opts=("from 2", "to 30", "align start", "signals motor.torque; shaft.*", "ignore 2%", "top 1", "table"))
    rows = _ranked(md)
    assert [n for n, _ in rows] == ["motor.torque [N*m]"] and "1 more parted, later: shaft.speed [rad/s]" in md
    assert "data:image" not in md.split("## Changed")[0]                 # table: no heat map
    for opts, said in ((["align sideways"], "align: one of"), (["ignore 300%"], "ignore: a share"), (["from x"], "needs a number"),
                       (["from 2", "to 5", "event 4"], "not both")):
        items = [{"kind": "part", "part": "parted", "arg": "", "opts": opts, "runs": [a, b]}]
        expand_all(s, "⟦0⟧", items, "en")
        assert items[0]["kind"] == "error" and said in items[0]["error"], (opts, items[0])
    for opts, said in ((["align sideways"], "align: אחד מ"), (["story some"], "story: brief (ברירת המחדל)")):
        items = [{"kind": "part", "part": "parted", "arg": "", "opts": opts, "runs": [a, b]}]
        expand_all(s, "⟦0⟧", items, "he")                 # a Hebrew report explains a wrong option in Hebrew
        assert items[0]["kind"] == "error" and said in items[0]["error"], (opts, items[0])
    for arg, opts, said in (("nothing.csv", ["from 2", "to 8"], 'No open recording is named like "nothing.csv"'),
                            ("B", [], "needs the moment")):
        items = [{"kind": "part", "part": "changed", "arg": arg, "opts": opts, "runs": [a, b]}]
        expand_all(s, "⟦0⟧", items, "en")
        assert items[0]["kind"] == "error" and said in items[0]["error"], items[0]
    items = [{"kind": "part", "part": "parted", "arg": "", "opts": [], "runs": [a]}]
    md, _ = expand_all(s, "⟦0⟧", items, "en")
    assert "open two recordings" in md


def test_changed_reads_as_the_frozen_text_what_changed_adds_today(pair):
    s, a, b = pair
    md = _md(s, a, b).split("## Changed")[1]
    assert "**What changed?** - 2 – 8 s · pump_kt055.csv" in md
    assert "The first: motor.torque [N*m] at 3 s (+1 s from the span's start)" in md
    assert "| Signal | First change (s from the span's start) | Direction | Size (× its usual noise) | Likely to matter (0-100) | In pump_kt050.csv |" in md
    assert "| motor.torque [N*m] | +1 | rose |" in md and "cmd.current [A]" in md.split("|")[0]     # the moment's own signal said first


def test_the_frozen_form_is_the_same_text_its_picture_an_asset(pair):
    s, a, b = pair
    got = freeze(s, "parted pump_kt050 pump_kt055 | from 1, to 35", [a, b], "he")
    md = got["markdown"]
    assert "data:image" not in md and len(got["assets"]) == 1
    aid, asset = next(iter(got["assets"].items()))
    assert "](asset:%s)" % aid in md and asset["mime"] == "image/png" and asset["w"] > 600 and asset["h"] > 100
    assert "param.kt [N*m/A]" in md and "סדר של אירועים, אף פעם לא סיבה" in md
    assert freeze(s, "changed B | from 2, to 8", [a, b])["assets"] == {}
    with pytest.raises(Exception, match="needs the moment"):
        freeze(s, "changed B", [a, b])


# ------------------------------------------------------------------ IV9: the account of a divergence in the part
NAV = os.path.join(ROOT, "examples", "nav_fault")
NA, NB = os.path.join(NAV, "ref.csv"), os.path.join(NAV, "fault.csv")


@pytest.fixture(scope="module")
def nav():
    s = Store()
    return s, s.open_file(NA).id, s.open_file(NB).id


def _parted(s, a, b, opts=(), lang="en"):
    items = [{"kind": "part", "part": "parted", "arg": "", "opts": list(opts), "runs": [a, b]}]
    md, _ = expand_all(s, "⟦0⟧", items, lang, final=True)
    assert items[0]["kind"] == "done", items
    return md


def _story_rows(md):
    """The account's table: (number, when, what happened)."""
    part = md.split("| # | When | What happened |")[1].split("\n\n")[0] if "| # | When |" in md else \
        md.split("| # | מתי | מה קרה |")[1].split("\n\n")[0]
    return [tuple(c.strip() for c in ln.strip("|").split(" | ")) for ln in part.strip().splitlines()[1:]]


@pytest.mark.parametrize("full", [False, True])
def test_the_account_says_what_the_command_line_says(nav, capsys, full):
    """One wording: the report's English lines are the CLI's, line for line - the kinds and the numbers."""
    s, a, b = nav
    md = _parted(s, a, b, ["story full"] if full else [])
    rows = _story_rows(md)
    capsys.readouterr()
    main(["parted", NA, NB] + (["--full-story"] if full else []))
    out = capsys.readouterr().out.splitlines()
    i = next(k for k, ln in enumerate(out) if ln.startswith("What happened, in order"))
    cli = [ln.strip() for ln in out[i + 1:i + 1 + len(rows)]]
    assert len(rows) >= 10 and [r[0] for r in rows] == [str(k + 1) for k in range(len(rows))]
    assert ["%s  %s" % (when, what) for _, when, what in rows] == cli
    look = next(ln for ln in out if ln.startswith("Where to look first: "))
    assert "**Where to look first:** " + look.split(": ", 1)[1] in md


def test_the_story_off_brief_full_and_the_reference(nav):
    s, a, b = nav
    res, _, _ = parted_result(s, [a, b], "", {}, S["en"])
    brief, full = _story_rows(_parted(s, a, b)), _story_rows(_parted(s, a, b, ["story full"]))
    assert len(brief) == sum(1 for e in res["story"] if e["brief"]) < len(full) == len(res["story"])
    off = _parted(s, a, b, ["story off"])
    assert "What happened, in order" not in off and "Where to look first" not in off and "Parted, earliest first" in off
    assert "the brief account: %d of %d lines" % (len(brief), len(full)) in _parted(s, a, b)
    assert "(B is the reference;" in _parted(s, a, b, ["reference B"])
    for o, said in ((["story some"], "story: brief"), (["reference C"], "reference: A or B")):
        items = [{"kind": "part", "part": "parted", "arg": "", "opts": o, "runs": [a, b]}]
        expand_all(s, "⟦0⟧", items, "en")
        assert items[0]["kind"] == "error" and said in items[0]["error"]


def test_the_ranking_marks_artefacts_consequences_and_the_attitudes_angle(nav):
    s, a, b = nav
    md = _parted(s, a, b, ["top 40", "story off"])
    rows = {r[1]: r for r in (tuple(c.strip() for c in ln.strip("|").split(" | ")) for ln in md.splitlines()
                              if re.match(r"^\| \d+", ln))}
    assert rows["true.roll [deg]"][-1] == "an artefact of the angles"
    assert rows["imu.ax [m/s/s]"][-1] == "after the cascade - a consequence"
    assert rows["attitude angle A to B (true) [deg]"][-1] == "the two runs' attitudes compared"
    assert rows["attitude angle A to B (true) [deg]"][5] == "—"                 # no threshold of its own
    res, _, _ = parted_result(s, [a, b], "", {}, S["en"])
    x = next(x for x in res["ranked"] if x.get("thresholdAt") is not None and abs(x["thresholdAt"] - x["threshold"]) > 1e-12 * max(1, x["threshold"]))
    assert rows[x["name"]][5].startswith(fmt(x["thresholdAt"]))                 # the threshold crossed at the parting


@pytest.mark.parametrize("pair_of", ["nav", "pump"])
@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_account_in_html_and_word_on_both_examples(pair_of, lang, tmp_path, capsys):
    files = [NA, NB] if pair_of == "nav" else [A, B]
    doc = os.path.join(NAV, "nav_fault_report%s.md") if pair_of == "nav" else os.path.join(EX, "param_change_report%s.md")
    doc = doc % ("" if lang == "en" else ".he")
    for fmt_ in ("html", "docx"):
        out = tmp_path / ("r." + fmt_)
        assert main(["report", "--doc", doc, *files, "--out", str(out)] + (["--lang", "he"] if lang == "he" else [])) == 0
    page = (tmp_path / "r.html").read_text(encoding="utf-8")
    with zipfile.ZipFile(tmp_path / "r.docx") as z:
        word = z.read("word/document.xml").decode("utf-8")
    W = S[lang]
    for body in (page, word):
        assert W["st"]["look_label"] in body and ("What happened, in order" if lang == "en" else "מה קרה, לפי הסדר") in body
        assert ("never a cause" if lang == "en" else "אף פעם לא סיבה") in body
    if lang == "he":                                                         # names and numbers kept whole in RTL
        assert 'dir="rtl"' in page
        for body in (page, word):
            assert ("\u2068nav.q\u2069" if pair_of == "nav" else "\u2068motor.torque\u2069") in body


@pytest.mark.parametrize("lang", ["en", "he"])
def test_every_kind_has_its_sentence(lang):
    """Each kind of the contract (svcore/divergence_story.py) in both languages, and a kind added later by its name."""
    from app.reportparts_investigate import look_first, story_sentence
    after = {"kind": "relation", "signals": ["x", "y"], "t": 1.0, "dt": 0.5}
    events = [
        {"t": 1, "kind": "parted", "signals": ["x [m]"], "up": [True], "first": True, "artefact": [], "then": [{"t": 2, "signals": ["y"]}] * 5},
        {"t": 1, "kind": "parted", "signals": ["x", "y"], "up": [True, False], "artefact": ["y"]},
        {"t": 2, "kind": "outside", "signals": ["x"], "run": "B", "value": 3, "refRange": [0, 1], "extreme": 5, "beyond": 4, "back": 6, "after": after},
        {"t": 2, "kind": "relation", "signals": ["x", "y"], "run": "B", "value": 1, "refRange": [0, 0.1], "pairs": [["x", "y"], ["u", "v"]]},
        {"t": 3, "kind": "jump", "signals": ["x", "y"], "run": "B", "from": 0, "to": 9, "refMaxStep": 0.1},
        {"t": 4, "kind": "limit", "signals": ["x"], "run": "B", "value": -25, "side": "lower", "until": 9},
        {"t": 5, "kind": "state", "signals": ["mode"], "run": "B", "a": 0, "b": 1, "textA": "OK", "textB": "BAD", "otherSwitch": 7, "lag": 2,
         "back": 8, "scheduledBy": {"name": "speed [m/s]", "levels": [{"from": 0, "to": 1, "at": 27}]}, "after": after},
        {"t": 5, "kind": "state", "signals": ["k1", "k2"], "run": "A", "a": 6, "b": None, "otherSwitch": None, "lag": None},
        {"t": 6, "kind": "runaway", "signals": ["x"], "run": "B", "doubling": 0.3, "factor": 64},
        {"t": 6, "kind": "nodata", "signals": ["x"], "run": "B", "cause": "nan"},
        {"t": 6, "kind": "nodata", "signals": ["x"], "run": "A", "cause": "nosamples"},
        {"t": 7, "kind": "ends", "signals": [], "run": "B", "by": 2.9},
        {"t": 7, "kind": "singular", "signals": ["r", "p", "y"], "run": "B", "value": 88, "margin": 3,
         "triple": {"roll": "r [deg]", "pitch": "p [deg]", "yaw": "y [deg]"}, "artefacts": [{"t": 8, "kind": "jump", "signals": ["r"]}]},
        {"t": 8, "kind": "cascade", "signals": ["a", "b", "c"], "count": 3, "of": 4, "window": 0.7},
        {"t": 9, "kind": "somethingNew", "signals": ["x"]},
    ]
    said = [story_sentence(e, "A", lang) for e in events]
    assert all(said) and len(set(said)) == len(said)
    assert "something new" in said[-1]
    assert look_first({"parted": events[0], "event": events[2]}, "A", lang)
    if lang == "he":
        assert "\u20689\u2069" in said[4] and "\u2068x\u2069" in said[0]


def test_the_frozen_case_holds_the_account(nav):
    s, a, b = nav
    got = freeze(s, "parted | story full", [a, b], "he")
    assert "מה קרה, לפי הסדר" in got["markdown"] and "היכן להסתכל ראשון" in got["markdown"] and len(got["assets"]) == 1
    assert "| story full" not in got["markdown"]                                # a delivered text: no editing hint


def test_the_heat_maps_rows_keep_the_tables_numbers(nav, monkeypatch):
    """The attitudes' angle (no series of its own) has no row; the rows after it keep their numbers in the table."""
    import app.reportparts_investigate as ri
    got = {}
    real = ri.heat_png

    def spy(rows, *a, **k):
        got.update(names=[x["name"] for x in rows], numbers=list(k.get("numbers") or []), marks=list(k.get("marks") or []))
        return real(rows, *a, **k)
    monkeypatch.setattr(ri, "heat_png", spy)
    s, a, b = nav
    md = _parted(s, a, b)
    table = dict((n, name) for n, name in ((int(r.split(" ")[0]), name) for r, name in
                                           ((m.group(1), m.group(2)) for m in re.finditer(r"^\| (\d+(?: \(\w\))?) \| ([^|]+) \|", md.split("Parted, earliest first")[-1], re.M))))
    assert [table[n].strip() for n in got["numbers"]] == got["names"] and "attitude angle A to B (true) [deg]" not in got["names"]
    assert [n for n, _ in got["marks"]] == list(range(1, len(_story_rows(md)) + 1))


def test_the_accounts_numbers_on_the_heat_map_never_overprint():
    from app.reportparts_investigate import _mark_labels
    got = _mark_labels([(k + 1, t) for k, t in enumerate([8.02, 8.02, 8.04, 12.3, 12.4, 12.45, 20, 36.9, 37.0])], 0.0, 37.04)
    assert [lab for _, lab in got][:2] == ["1-3", "4-6"] and got[-1][1] in ("8,9", "8-9")
    assert all(b[0] - a[0] > 0.5 for a, b in zip(got, got[1:]))


def test_what_to_look_at_says_what_parted_first_and_what_was_changed(pair):
    """The example reports' answer: [[summary]]'s first line, live - the first parting and the inputs that differ."""
    s, a, b = pair
    items = [{"kind": "part", "part": "summary", "arg": "", "opts": [], "runs": [a, b]},
             {"kind": "part", "part": "parted", "arg": "", "opts": [], "runs": [a, b]}]
    md, _ = expand_all(s, "⟦0⟧\n\n## Parted\n\n⟦1⟧", items, "en", final=True)
    first = next(ln for ln in md.splitlines() if ln.startswith("- "))
    assert "parted first in motor.torque [N*m] at 3 s" in first and "what differs in the inputs: param.kt 0.05 → 0.055" in first
    items = [{"kind": "part", "part": n, "arg": "", "opts": [], "runs": [a, b]} for n in ("summary", "parted")]
    md, _ = expand_all(s, "⟦0⟧\n\n## Parted\n\n⟦1⟧", items, "he", final=True)
    assert "\u2066param.kt 0.05 → 0.055\u2069" in md                 # RTL: the change reads from the old value to the new


def test_the_analysis_refusals_are_said_in_hebrew(tmp_path, pair):
    """Follow-up 14: what svcore refuses (no common name, a signal not found, no overlap) reached a Hebrew report in
    English; `pa_err` says it in Hebrew, anything it has no words for stays as written."""
    import pandas as pd
    from app.reportparts_base import S
    from app.reportparts_investigate import said
    s, a, b = pair
    pd.DataFrame({"time": [0.0, 1.0, 2.0], "x": [1.0, 2.0, 3.0]}).to_csv(tmp_path / "other.csv", index=False)
    c = s.open_file(str(tmp_path / "other.csv")).id
    cases = (([a, c], [], "לשתי הריצות אין סיגנל באותו שם"), ([a, b], ["signals nothing_like_it"], "אין סיגנל בשם"),
             ([a, b], ["signals zz*"], "אינו מתאים ל-"), ([a, b], ["from 500", "to 600"], "הטווח מחוץ לזמן"))
    for runs, opts, want in cases:
        for lang in ("he", "en"):
            items = [{"kind": "part", "part": "parted", "arg": "", "opts": opts, "runs": runs}]
            expand_all(s, "⟦0⟧", items, lang)
            assert items[0]["kind"] == "error", (opts, items[0])
            assert (want in items[0]["error"]) == (lang == "he"), (lang, opts, items[0]["error"])
    assert said(S["he"], "Something new.") == "Something new." and said(S["en"], "A chosen file has no samples.") == "A chosen file has no samples."


def test_a_number_with_few_levels_steps_and_an_uncertain_time_is_a_window(capsys):
    """The screen's words (frontend partedStory.ts): a gain or a command steps (each run to its own value, or one run),
    a named state switches; an uncertain moment is the window it lies in, never "about ... ±"."""
    from app.reportparts_investigate import look_first, story_at, story_sentence
    torque = {"t": 3, "kind": "state", "signals": ["motor.torque [N*m]"], "run": "B", "a": 1, "b": 1.1, "was": 0, "textA": None, "textB": None,
              "otherSwitch": None, "lag": None, "back": None, "first": True}
    gain = {"t": 19.18, "kind": "state", "signals": ["ctrl.kq"], "run": "B", "a": 6, "b": 4.5, "was": 6, "textA": None, "textB": None,
            "otherSwitch": 21.72, "lag": 2.54, "back": None}
    assert story_sentence(torque, "A") == "motor.torque steps to 1.1 in B, where A steps to 1 - the first parting"
    assert story_sentence(gain, "A") == "ctrl.kq steps from 6 to 4.5 in B, where A stays at 6 (A steps to it at 21.72 s, 2.54 s later)"
    lf = {"parted": {"t": 3, "kind": "state", "signals": ["motor.torque [N*m]"], "run": "B"},
          "event": {"t": 3.66, "tUncertainty": 0.74, "kind": "outside", "signals": ["shaft.speed"], "run": "B"}}
    assert look_first(lf, "A", story=[torque]) == ("Where to look first: motor.torque parted first (3 s); the first thing B did that A never "
                                                   "did: left the reference's range - shaft.speed (between 2.92 and 4.4 s)")
    assert story_at({"t": 0.3, "tUncertainty": 0.5}, "en", (0, 10)) == "between 0 and 0.8 s"          # within the range looked at
    assert "בין" in story_at({"t": 3.66, "tUncertainty": 0.74}, "he") and "±" not in story_sentence(gain, "A", "he")
    he = look_first(lf, "A", "he", story=[torque])                          # one name: a singular verb in Hebrew
    assert "נפרד ראשון" in he and "נפרדו" not in he
    capsys.readouterr()
    assert main(["parted", A, B]) == 0
    out = capsys.readouterr().out
    assert "about" not in out and "±" not in out and "between 2.46 and 4.22 s  shaft.speed parted" in out


def test_the_parted_sections_first_line_is_in_the_pages_text_once(tmp_path):
    """The manager's sceptical pass: the Hebrew comparison's *Where the two runs parted* opened with its first line
    twice in a row in the page's text - the closed section's gist (its first sentence) and the line itself. The gist is
    drawn from an attribute now (shown only while the section is closed); the Word / PDF had it once already."""
    import re as _re
    from signalviewer.cli import main as cli
    doc = tmp_path / "cmp.md"
    doc.write_text("# השוואה\n\n## היכן שתי הריצות נפרדו\n\n[[parted]]\n", encoding="utf-8")
    out = tmp_path / "cmp.html"
    assert cli(["report", A, B, "--doc", str(doc), "--lang", "he", "--out", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    text = _re.sub(r"<[^>]+>", " ", _re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=_re.S))
    assert text.count("מיושרות מתחילת כל אחת") == 1
    assert 'data-gist="היכן' in page and ".sec-gist::after{content:attr(data-gist)}" in page


def test_hebrew_verbs_agree_with_one_signal_and_with_several():
    """The manager's sceptical pass: 'motor.torque התחלפו ראשונים' - one signal, a plural verb. Each sentence that
    names signals agrees with how many it names (a vector's components are one: its group)."""
    from app.reportparts_investigate import look_first, story_sentence
    one = {"t": 2, "kind": "outside", "signals": ["x"], "run": "B", "value": 3, "refRange": [0, 1], "extreme": 5, "beyond": 4}
    assert "x\u2069 יצא מכל" in story_sentence(one, "A", "he")
    assert "יצאו מכל" in story_sentence({**one, "signals": ["x", "y"]}, "A", "he")
    assert "יצא מכל" in story_sentence({**one, "signals": ["q.x", "q.w"], "vgroups": [{"label": "q", "names": ["q.x", "q.w"]}]}, "A", "he")
    lim = {"t": 4, "kind": "limit", "signals": ["x"], "run": "B", "value": -25, "side": "lower", "until": None}
    assert "נח על" in story_sentence(lim, "A", "he") and "נחים על" in story_sentence({**lim, "signals": ["x", "y"]}, "A", "he")
    sing = {"t": 7, "kind": "singular", "signals": ["r", "p", "y"], "run": "B", "value": 88, "margin": 3,
            "triple": {"roll": "r", "pitch": "p", "yaw": "y"}, "artefacts": [{"t": 8, "kind": "jump", "signals": ["r"]},
                                                                          {"t": 8, "kind": "parted", "signals": ["r", "y"]}]}
    s = story_sentence(sing, "A", "he")
    assert "קפץ ב-" in s and "קפצו" not in s and "נפרדו ב-" in s
    state = {"parted": {"t": 3, "kind": "state", "signals": ["mode"], "run": "B"}}
    named = [{"t": 3, "kind": "state", "signals": ["mode"], "textA": "OK", "textB": "BAD", "a": 0, "b": 1, "was": 0}]
    assert "התחלף ראשון" in look_first(state, "A", "he", story=named)
    two = {"parted": {"t": 3, "kind": "parted", "signals": ["a", "b"]}}
    assert "נפרדו ראשונים" in look_first(two, "A", "he") and "a, b parted first" in look_first(two, "A", "en")


def test_the_report_names_the_runs_by_their_tags_not_by_role():
    """The owner's decision (finding 21): the account says the recordings' own letters. Here the first recording is
    tagged B and the second A (as after the app's Swap): every letter of the part is the tag, the CLI's (no tags) is
    the arguments' order."""
    s = Store()
    a, b = s.open_file(A).id, s.open_file(B).id
    plain = _parted(s, a, b)
    s.set_mark(a, tag="B")
    s.set_mark(b, tag="A")
    swapped = _parted(s, a, b)
    assert "motor.torque steps to 1.1 in B, where A steps to 1" in plain
    assert "motor.torque steps to 1.1 in A, where B steps to 1" in swapped
    assert "(B is the reference;" in swapped and "**Where pump_kt050.csv (B) and pump_kt055.csv (A) parted**" in swapped
    assert "| Constant | B | A |" in swapped and "B below A" in swapped
    assert "(A is the reference;" in plain and "A below B" in plain


def test_the_shifts_sentences_agree_in_number():
    from app.reportparts_investigate import shift_row, shift_sentence
    base = {"t": 0, "kind": "shift", "later": 0.37, "uncertainty": 0, "signals": ["x"], "groups": [{"signals": ["x"], "shifted": True}]}
    assert "(1 signal agrees)" in shift_sentence(base) and "(סיגנל אחד מסכים)" in shift_sentence(base, "he")
    part = {**base, "groups": [{"signals": ["x"], "shifted": True}, {"signals": ["y"], "shifted": False}]}
    assert "the other signal not shifted" in shift_sentence(part) and "הסיגנל האחר אינו מוזז" in shift_sentence(part, "he")
    assert "זהה ב-B" in shift_sentence(part, "he") and "מאוחר ב-" in shift_row(part, "he")
    some = {**base, "signals": ["x", "z"], "explains": "some", "partedWith": 1, "partedWithout": 4, "first": {"name": "y", "t": 2}}
    assert "1 of 4 signals still parts" in shift_sentence(some) and "סיגנל אחד מתוך" in shift_sentence(some, "he")


def test_the_part_says_first_when_the_two_share_few_names():
    from svcore.investigate_runs import few_shared
    assert few_shared(9, 31, 1) and few_shared(10, 10, 4) and not few_shared(10, 10, 5) and not few_shared(9, 9, 9)
    s = Store()
    a, b = s.open_file(A).id, s.open_file(NA).id
    for lang, said in (("en", "These two share only 1 signal name"), ("he", "רק שם סיגנל אחד משותף")):
        md = _parted(s, a, b, lang=lang)
        assert said in md and md.index(said) < md.index("|")


def test_a_hebrew_text_builds_its_parts_in_hebrew_without_lang(tmp_path):
    """Finding 25: `report --doc X.he.md` without --lang built English parts inside a Hebrew text."""
    from signalviewer.cli import doc_lang, main as cli
    assert doc_lang("a/report.he.md", "") == "he" and doc_lang("r.md", "# השוואה\n\nהטקסט שלי [[parted A B]]") == "he"
    assert doc_lang("r.md", "# Compare\n\nmy text [[parted A B]] {{ max(x) }}") == "en" and doc_lang(None, None) == "en"
    he = os.path.join(os.path.dirname(A), "param_change_report.he.md")
    out = tmp_path / "r.html"
    assert cli(["report", A, B, "--doc", he, "--out", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    assert "היכן להסתכל ראשון" in page and "Where to look first" not in page
    assert cli(["report", A, B, "--doc", he, "--lang", "en", "--out", str(tmp_path / "e.html")]) == 0
    assert "Where to look first" in (tmp_path / "e.html").read_text(encoding="utf-8")


def test_a_relation_kept_exactly_equal_says_so():
    """Finding 27: 'where A kept it within 0 .. 0' read like a rounding - the estimate equalled its truth."""
    from app.reportparts_investigate import story_sentence
    e = {"t": 8, "kind": "relation", "signals": ["nav.q", "true.q"], "run": "B", "value": -0.01, "refRange": [0, 0], "pairs": [["nav.q", "true.q"]]}
    assert "where A kept them equal" in story_sentence(e, "A") and "שמר אותם שווים" in story_sentence(e, "A", "he")
    assert "within 0 .. 0.1" in story_sentence({**e, "refRange": [0, 0.1]}, "A")


def test_two_sums_of_noise_drifting_apart_said_quietly_in_both_languages():
    """M1: the `drift` line and where to look first when it is all that parted (the CLI prints the English)."""
    from app.reportparts_investigate import look_first, story_sentence
    dr = {"t": 0.4, "kind": "drift", "signals": ["BAT.CurrTot [Ah]", "BAT.EnrgTot [Wh]"], "tUncertainty": 0.0}
    assert story_sentence(dr, "A", "en") == ("BAT.CurrTot, BAT.EnrgTot: A and B drift apart as two sums of independent "
                                             "noise do - the difference grows like a random walk, with no event")
    assert "הילוך מקרי" in story_sentence(dr, "A", "he")
    assert look_first({"parted": dr}, "A", "en").startswith("Where to look first: only BAT.CurrTot, BAT.EnrgTot parted (0.4 s)")



def test_numbers_a_reader_can_use():
    """U1: a moment on an epoch clock keeps its hundredths; U2: two different numbers never read the same; U4: what
    changed's strength over a noise of ~0 is capped as the screen does."""
    from app.reportparts_investigate import between, nums, sec, story_sentence, strength, tsec
    from app.reportparts_base import S
    assert sec(1702912345.25) == "1702912345.25" and sec(8.02) == "8.02" and tsec(291.717) == "291.717"
    assert between(1700000012.34, 2.5, S["en"]) == "between 1700000009.84 and 1700000014.84 s"
    assert between(0.38, 0.38 - 6.384e-15, S["en"]) == "between 0 and 0.76 s"
    assert nums([35.6401, 35.6412]) == ["35.64", "35.641"] and nums([1.0, 1.0, 2.0]) == ["1", "1", "2"]
    out = {"t": 2, "kind": "outside", "signals": ["lng"], "run": "B", "value": 35.6412, "refRange": [35.6371, 35.6402],
           "extreme": 35.6431, "beyond": 1}
    assert "35.641 (A stayed within 35.637 .. 35.64)" in story_sentence(out, "A")
    jump = {"t": 2, "kind": "jump", "signals": ["lon"], "run": "B", "from": 34.8712, "to": 34.8743, "refMaxStep": 1e-4}
    assert "34.871 -> 34.874" in story_sentence(jump, "A")
    assert strength(9.94e14) == "> 999" and strength(24.8) == "24.8"


def test_the_names_not_matched_one_to_one_are_said_as_the_cli_says_them(tmp_path, capsys):
    """pairedAs, unitsDiffer and stampsDiffer: the CLI's lines, the screen's (WhereParted Inputs) - and the report's."""
    t = np.round(np.arange(0, 10, 0.1), 6)
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    _write(a, {"time": t, "ATT.Roll": np.sin(t), "Speed [km/h]": 3.6 * t, "RMC.date [d]": 0 * t + 9839, "x": np.cos(t)})
    _write(b, {"time": t, "ATT.Roll [deg]": np.sin(t), "Speed [m/s]": t, "RMC.date [d]": 0 * t + 9635, "x": np.cos(t)})
    s = Store()
    ra, rb = s.open_file(str(a)).id, s.open_file(str(b)).id
    md = _parted(s, ra, rb)
    assert "Paired apart from a unit or separator in the name (1): ATT.Roll = ATT.Roll [deg]." in md
    assert "Not compared, their units differ: Speed [km/h] / Speed [m/s]." in md
    assert "Also differ, as any two recordings' dates do: RMC.date [d] 9839 / 9635." in md
    he = _parted(s, ra, rb, lang="he")
    assert "הותאמו למרות יחידה או מפריד בשם (1)" in he and "לא הושוו, היחידות שלהם שונות" in he
    assert "שונים גם, כמו התאריכים של כל שתי הקלטות" in he
    main(["parted", str(a), str(b)])
    cli = capsys.readouterr().out
    assert "paired apart from a unit or separator in the name (1): ATT.Roll = ATT.Roll [deg]" in cli
    assert "not compared, their units differ: Speed [km/h] / Speed [m/s]" in cli
    assert "also differ, as any two recordings' dates do: RMC.date [d]" in cli


@pytest.mark.parametrize("lang,words", [("en", "A and B share no common variation"), ("he", "אין שום שונות משותפת")])
def test_the_part_says_which_same_signals_share_no_common_variation(lang, words):
    rng = np.random.default_rng(3)
    t = np.arange(0, 60, 0.01)
    s = Store()
    a = _pushed(s, "floor_a", t, {"n": rng.normal(0, 1, len(t)), "x": np.sin(t)})
    b = _pushed(s, "floor_b", t, {"n": rng.normal(0, 1, len(t)), "x": np.sin(t)})
    md, _ = expand_all(s, "⟦0⟧", [{"kind": "part", "part": "parted", "arg": "floor_a floor_b", "opts": [], "runs": [a, b]}], lang)
    assert md.count(words) == 1 and re.search(re.escape(words) + r".*\(1\): n", md)        # said once, of `n` only


@pytest.mark.parametrize("length", [60, 200])
def test_a_long_signal_name_never_fails_the_report(tmp_path, length):
    """N-W7: a name of 60 characters made the whole report fail ("the heat map has more columns than pixels"): the
    heat map's label is shortened in its middle (the table has the name whole) and the picture keeps its pixels."""
    from app.reportparts_investigate import short_name
    from signalviewer.cli import main as cli
    name = "sig_" + "x" * (length - 4) + " [A]"
    assert len(short_name(name)) == 36 and short_name(name).startswith("sig_x") and short_name(name).endswith(" [A]")
    t = np.round(np.arange(0, 60, 0.01), 6)
    for k, step in (("a", 0.0), ("b", 0.5)):
        rows = ["time,%s,short" % name] + ["%g,%.6f,%.6f" % (x, np.sin(x) + step * (x > 20), np.cos(x)) for x in t]
        (tmp_path / ("%s.csv" % k)).write_bytes(("\n".join(rows) + "\n").encode())
    (tmp_path / "p.md").write_bytes("# x\n\n[[parted]]\n".encode())
    (tmp_path / "p.he.md").write_bytes("# השוואה\n\n[[parted]]\n".encode())
    for doc, out in (("p.md", "r.html"), ("p.he.md", "r.pdf")):
        assert cli(["report", str(tmp_path / "a.csv"), str(tmp_path / "b.csv"), "--doc", str(tmp_path / doc),
                    "--out", str(tmp_path / out)]) == 0
    assert name in (tmp_path / "r.html").read_text(encoding="utf-8")



def test_signals_that_cannot_be_judged_are_never_said_the_same():
    """W4 leftover: two byte streams that never agree share no common variation - "nothing parted that can be compared",
    never "every signal stayed within its threshold" (CLI = report; the screen's stNoneUnrelated)."""
    from app.reportparts_base import S
    from app.reportparts_investigate import none_said
    res = {"same": [{"name": "rx", "unrelated": True}, {"name": "tx", "unrelated": True}, {"name": "v"}]}
    assert none_said(res, S["en"]) == ("Nothing parted that can be compared; 2 signals share no common variation - "
                                       "they cannot be judged.")
    assert "אי אפשר לשפוט אותם" in none_said(res, S["he"])
    assert "1 signal shares" in none_said({"same": [{"name": "rx", "unrelated": True}]}, S["en"])
    assert none_said({"same": [{"name": "v"}]}, S["en"]) == S["en"]["pa_none"]
    jump = {"t": 2, "kind": "jump", "signals": ["x"], "run": "B", "from": -0.0013, "to": 0.0473, "refMaxStep": 1e-4}
    from app.reportparts_investigate import story_sentence
    assert "\u2066\u2068-0.0013\u2069 → \u20680.0473\u2069\u2069" in story_sentence(jump, "A", "he")   # N-M8: reads a → b


def test_a_shifts_first_parting_is_said_within_the_range():
    """N-M2: lined up by a proposed shift, the first that still parts was said "between 5.582 and 19.14 s" in a range
    that starts at 12.345 s - every window said lies in the range asked."""
    from app.reportparts_investigate import story_sentence
    e = {"t": 12.345, "kind": "shift", "later": 12.36, "uncertainty": 0.0, "signals": ["a", "b"], "explains": "some",
         "partedWith": 2, "partedWithout": 9, "first": {"name": "ins.lat", "t": 12.36, "tUncertainty": 6.78},
         "groups": [{"signals": ["a", "b"], "shifted": True}]}
    said = story_sentence(e, "A", rng=(12.345, 200.0))
    assert "between 12.35 and 19.14 s" in said and "5.58" not in said


def test_long_names_are_shortened_alike_everywhere_and_never_read_alike():
    """Third pass: a 200-character name ran past the page and the panel; two names alike but in the middle must not
    read the same. A moment below a millisecond is never an exponent."""
    from app.reportparts_investigate import sec, short_name, short_names, story_sentence, tsec
    a = "vehicle.propulsion." + "motor_controller_left_front_" * 6 + "phase_current_alpha [A]"
    b = a.replace("left_front_motor_controller_left_front_motor", "left_frXnt_motor_controller_left_front_motor")
    assert len(short_name(a, 48)) == 48 and short_name(a, 48).endswith("current_alpha [A]")
    x, y = short_names([a, b])
    assert x != y and short_names(["short"]) == ["short"]
    said = story_sentence({"t": 3, "kind": "parted", "signals": [a, b], "up": [True, True]}, "A")
    assert a not in said and "…" in said
    assert sec(3e-4) == "0" and tsec(3e-4) == "0.0003" and sec(0.0305) == "0.0305"
