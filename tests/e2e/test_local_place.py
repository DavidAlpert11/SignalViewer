"""GEN (2026-12-25; a person who saw only the screen): positions in local metres were drawn near Appenzell and nobody said why; the
track was seen from above only (it lay under the ground); no Navigation tab. Now: whose word the place is, and one press to change it;
the track above the ground; what is wrong (the height left the truth's) said and drawn first; with no place at all, a plain ground in
metres. And a healthy flight: no fall drawn, no half-moon over "moved as it was told".

    python -m pytest tests/e2e/test_local_place.py -q
"""
import os
import re
import shutil
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg  # noqa: E402,F401
from test_open_drawn import _drawn  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    import make
    import variants
    d = tmp_path_factory.mktemp("local")
    was, make.H = make.H, str(d / "m")
    os.makedirs(make.H, exist_ok=True)
    try:
        make.main()
    finally:
        make.H = was
    hall = next(p for p in (d / "m").rglob("14_*"))
    text = hall.read_text()
    (d / "hall.csv").write_bytes(text.encode())
    (d / "nowhere.csv").write_bytes(re.sub(r"origin.*", "", text.split("\n", 1)[0]).encode() + b"\n" + text.split("\n", 1)[1].encode())
    variants.healthy(0)[1].iloc[::2].to_csv(d / "acceptance.csv", index=False, float_format="%.6f")
    return d


OPEN = "(n) => { const s = window.__sv.state(); const id = s.runs.find(r => r.name === n)?.id; return id && s.chainOf[id] && !!document.querySelector('.run-answer'); }"
MAP = """() => { const s = window.__sv.state(), t = s.ws.tabs.find(x => x.check === 'map'), p = t?.plots.find(p => p.objects?.length);
  const d = s.runs.find(r => r.id === 'derived')?.signals ?? [];
  return p && { ground: p.ground ?? null, refs: p.objects.map(o => o.altRef ?? 'msl'), names: p.objects.map(o => o.name), at: d.filter(x => p.objects.some(o => o.lat === x.id)).map(x => [x.params.ref_lat, x.params.ref_lon, x.params.ref_alt]) }; }"""


def _open(pg, files, name):
    shutil.copy(files / name, os.path.join(pg.env["data"], name))
    _drawn(pg, "short")
    open_files(pg, name, clear=False)          # the view is the app's: its map is there before the check ends, and clearing the plots would empty it
    pg.wait_for_function(OPEN, arg=name, timeout=150000)
    pg.wait_for_function("document.querySelectorAll('.job').length === 0 && window.__sv.state().busy === 0", timeout=90000)
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'control')", timeout=90000)


def _tab(pg, check):
    pg.evaluate("(c) => { const s = window.__sv.state(); window.__sv.setState({ ws: { ...s.ws, activeTab: s.ws.tabs.find(t => t.check === c).id } }); }", check)


def test_a_place_that_a_note_gave_is_said_and_can_be_changed(pg, files):
    _open(pg, files, "hall.csv")
    line = pg.locator(".run-answer").inner_text()
    assert "The height of" in line and "Nothing stands out" not in line
    assert "Placed by the note in the file" in line and "47.39 N 9.65 E" in line and "Not in this recording" in line, line
    m = pg.evaluate(MAP)
    assert m["ground"] is None and set(m["refs"]) == {"msl"} and all(x == [47.3921, 9.6512, 412] for x in m["at"]), m   # the note's own height: 2 m over the ground there (by the coarse heights, before, 200 m under it)
    # what is wrong has its tab, and the height's error is the first plot in it
    first = pg.evaluate("() => { const t = window.__sv.state().ws.tabs.find(t => t.check === 'navigation'); return t && [t.plots[0].title, t.plots[0].signals.map(s => s.sig)]; }")
    assert first and "Height of est" in first[0] and ".height" in first[1][0], first
    pg.click(".ra-placed .linkbtn")
    pg.fill(".ra-start input", "32.1, 34.9, 40")
    pg.click(".ra-start .btn")
    pg.wait_for_function("(document.querySelector('.ra-placed')?.innerText || '').includes('32.10 N 34.90 E')", timeout=90000)
    pg.wait_for_function("window.__sv.state().ws.tabs.filter(t => t.check === 'map').length === 1", timeout=60000)
    m = pg.evaluate(MAP)
    assert all(x[:2] == [32.1, 34.9] for x in m["at"]) and m["at"] and pg.evaluate("window.__sv.state().ws.tabs[0].check") == "map", m


def test_no_place_at_all_is_a_plain_ground(pg, files):
    _open(pg, files, "nowhere.csv")
    m = pg.evaluate(MAP)
    assert m and m["ground"] == "grid" and set(m["names"]) == {"true", "est"}, m
    line = pg.locator(".run-answer").inner_text()
    assert "Where is this place?" in line and "Placed by" not in line, line
    assert "The height of" in line and "Nothing stands out" not in line, line                  # what is wrong is wrong wherever it was
    pg.wait_for_selector(".grid-note", timeout=60000)
    assert re.search(r"plain ground, a square is \S*2\S*00", pg.locator(".grid-note").inner_text())


def test_a_healthy_flight_has_nothing_to_explain(pg, files):
    _open(pg, files, "acceptance.csv")
    m = pg.evaluate(MAP)
    assert not any("ground" in n for n in m["names"]), m                                        # no fall drawn by itself
    tabs = pg.evaluate("window.__sv.state().ws.tabs.map(t => t.name)")
    assert tabs and not any(re.match(r"[◐✖?]", n) for n in tabs), tabs
    pg.evaluate("window.__sv.setState({ runLineAs: 'full' })")
    line = pg.locator(".run-answer").inner_text()
    assert "Nothing stands out" in line and "under the ground" not in line and line.count("waypoint") <= 1, line
    pg.evaluate("(r) => window.__sv.setState({ panel: 'log', checksRun: window.__sv.state().runs.find(x => x.name === r).id, logTab: 'checks' })", "acceptance.csv")
    pg.wait_for_selector(".checks[data-checks-ready='1']", timeout=60000)
    assert pg.locator(".hrow.warning").count() == 0
