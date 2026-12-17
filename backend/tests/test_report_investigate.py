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
from app.reportparts_base import S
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
    assert ("Earlier is a candidate, not a cause" if lang == "en" else "מוקדם יותר הוא חשוד, לא סיבה") in page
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
        got = float(re.search(r"(-?[\d.]+)", when).group(1))
        assert got == pytest.approx(x["t"], abs=0.01)
        assert ("±" in when) == (x["tUncertainty"] > 0)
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
    m = re.search(r"<td>1</td><td>pump\.flow \[l/min\]</td><td>(?:about )?([\d.]+)", again)
    assert m and float(m.group(1)) == pytest.approx(12.0, abs=0.3)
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
    assert "param.kt [N*m/A]" in md and "מוקדם יותר הוא חשוד" in md
    assert freeze(s, "changed B | from 2, to 8", [a, b])["assets"] == {}
    with pytest.raises(Exception, match="needs the moment"):
        freeze(s, "changed B", [a, b])
