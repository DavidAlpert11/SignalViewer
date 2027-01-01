"""GEN (2026-12-25; a person who saw only the screen): a second file was opened and the first one's sentence stood under the
second one's name; *Next: actuators* led from one file's map to the other's tab. The line, the strip, the tabs, *Next* and every
finding are of ONE recording, and say whose they are when more than one is open; a file that is opened brings its own answer.

    python -m pytest tests/e2e/test_whose_answer.py -q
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
WORD = {"bench.csv": "elevator", "sortie.csv": "thrust", "acceptance.csv": "Nothing stands out"}      # what each one's own sentence has


@pytest.fixture(scope="module")
def three(tmp_path_factory):
    import variants
    d = tmp_path_factory.mktemp("three")
    slow = variants.faulty(12)[3]                                               # an elevator that slows down: only the loops and the servos of it
    slow = slow[["time"] + [c for c in slow.columns if c.startswith(("control.", "servo."))]]
    for n, df in (("bench.csv", slow), ("sortie.csv", variants.faulty(2)[3]), ("acceptance.csv", variants.healthy(0)[1])):
        df.iloc[::2].to_csv(d / n, index=False, float_format="%.6f")
    return d


SEEN = """() => { const s = window.__sv.state(), line = document.querySelector('.run-answer'), sel = document.querySelector('.ov-file');
  const by = Object.fromEntries(s.runs.map(r => [r.id, r.name]));
  const of = (t) => { for (const p of t.plots) for (const id of [...(p.objects ?? []).map(o => o.lat), ...p.signals.map(x => x.sig)]) {
      let k = id; for (let i = 0; i < 8 && k.startsWith('derived/'); i++) k = s.runs.find(r => r.id === 'derived')?.signals.find(x => x.id === k)?.sources?.[0] ?? '';
      if (k) return by[k.split('/')[0]]; } return null; };
  const t = s.ws.tabs.find(x => x.id === s.ws.activeTab);
  return { tab: of(t), check: t.check, line: line?.innerText ?? '', lineOf: line?.querySelector('.ra-file')?.innerText ?? null,
    strip: sel ? sel.selectedOptions[0].innerText : document.querySelector('.ov-name')?.innerText,
    tabs: [...document.querySelectorAll('.tabs .tab')].map((e, i) => [e.innerText.replace(/\\s+/g, ' ').trim(), s.ws.tabs[i].check ?? null, of(s.ws.tabs[i])]) }; }"""


def _add(pg, name):
    """Open one more file. The map of the one before may still be asking for its ground: on a loaded machine the folder's list waits."""
    for left in (2, 1, 0):
        try:
            return open_files(pg, name, clear=False)
        except Exception:
            if not left or pg.evaluate("(n) => window.__sv.state().runs.some(r => r.name === n)", name):
                raise
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(10000)


def _brought(pg, name, n):
    """`name` is open, and its answer is on the screen; `n`: how many recordings are."""
    pg.wait_for_function("(a) => { const s = window.__sv.state(); const id = s.runs.find(r => r.name === a[0])?.id; return id && s.chainOf[id] && (document.querySelector('.run-answer')?.innerText || '').includes(a[1]); }",
                         arg=[name, WORD[name]], timeout=120000)
    pg.wait_for_function("document.querySelectorAll('.job').length === 0 && window.__sv.state().busy === 0", timeout=60000)
    _one(pg, name, n)


def _one(pg, name, n):
    """Everything on the screen is of `name` - the parts come one after another: looked at again until they are, or said as they stay."""
    for left in range(40, -1, -1):
        try:
            return _seen_one(pg, name, n)
        except AssertionError:
            if not left:
                raise
            pg.wait_for_timeout(250)


def _seen_one(pg, name, n):
    got = pg.evaluate(SEEN)
    others = [w for k, w in WORD.items() if k != name]
    stem = name[:-4]
    assert got["tab"] == name and got["strip"].startswith(stem), got
    if n > 1:
        assert got["lineOf"] and stem in got["lineOf"], got
    if got["check"] == "map" or name == "bench.csv":
        assert WORD[name] in got["line"] and not any(w in got["line"] for w in others), got
    if n > 1:
        for text, check, of in got["tabs"]:                                      # every tab of a check says whose it is
            assert not check or of[:-4] in text, (text, of)


@pytest.mark.parametrize("order", [("bench.csv", "sortie.csv", "acceptance.csv"), ("acceptance.csv", "bench.csv", "sortie.csv"), ("sortie.csv", "acceptance.csv", "bench.csv")], ids=lambda o: "-".join(x[0] for x in o))
def test_a_file_that_is_opened_brings_its_own_answer_and_nothing_mixes(pg, three, order):
    for n in order:
        shutil.copy(three / n, os.path.join(pg.env["data"], n))
    _drawn(pg, "short")
    for k, n in enumerate(order):
        _add(pg, n)
        _brought(pg, n, k + 1)
        assert not pg.locator(".toast.rg-ask").count()                            # unrelated files are no parts of one recording
    # back and forth by the strip's list of files: its answer comes with it
    ids = S(pg, "Object.fromEntries(s.runs.map(r => [r.name, r.id]))")
    for n in (order[0], order[2], order[1], order[0]):
        pg.locator(".ov-file").select_option(ids[n])
        pg.wait_for_function("w => (document.querySelector('.run-answer')?.innerText || '').includes(w)", arg=WORD[n], timeout=60000)
        _one(pg, n, 3)
        # Next leads through this recording's own steps
        for _ in range(8):
            if not pg.locator(".run-answer .ra-next:not(.ra-report)").count():
                break
            on = "window.__sv.state().ws.tabs.find((t) => t.id === window.__sv.state().ws.activeTab).check"
            was = pg.evaluate(on)
            pg.locator(".run-answer .ra-next:not(.ra-report)").click()
            pg.wait_for_function(f"(was) => {on} !== was", arg=was)
            pg.locator(".run-answer").wait_for()
            _one(pg, n, 3)
    # Checks is of the recording on the screen
    pg.evaluate("window.__sv.setState({ panel: 'log', panelChosen: true })")
    pg.locator(".ov-file").select_option(ids["sortie.csv"])
    pg.wait_for_function("(document.querySelector('.card[data-finding]')?.innerText || '').includes('thrust')", timeout=60000)


def test_a_file_beside_plots_of_ones_own_says_its_answer_and_leaves_them(pg, three):
    """A person building plots of the first file is not taken away from them: the second one's sentence comes as a message."""
    for n in ("bench.csv", "sortie.csv"):
        shutil.copy(three / n, os.path.join(pg.env["data"], n))
    _drawn(pg, "short")
    _add(pg, "bench.csv")
    _brought(pg, "bench.csv", 1)
    pg.evaluate("(() => { const s = window.__sv.state(); s.commit(ws => { ws.tabs.push({ id: 'mine', name: 'Mine', rows: 1, cols: 1, active: 0, linkX: true, plots: [{ ...structuredClone(ws.tabs[0].plots[0]), id: 'pm', title: 'Mine' }] }); ws.activeTab = 'mine'; return ws; }); })()")
    open_files(pg, "sortie.csv", clear=False)
    say = pg.locator(".toast", has_text="thrust")
    say.wait_for(timeout=120000)
    assert "sortie" in say.inner_text() and S(pg, "s.ws.activeTab") == "mine"
    say.locator("button", has_text=re.compile("Show")).first.click()
    _brought(pg, "sortie.csv", 2)


def test_a_check_still_being_worked_out_does_not_bring_the_person_back_to_a_tab_they_left(pg, three):
    """The tabs of a long run's check come one after another. A person went to another tab while the first was made, and then
    to the run's map: when the rest came they were thrown back to the tab they had left (*Next*, and another file's tab)."""
    shutil.copy(three / "acceptance.csv", os.path.join(pg.env["data"], "acceptance.csv"))
    _drawn(pg, "short")
    held, free = [], []
    pg.route("**/api/derived", lambda route: route.continue_() if free else held.append(route))        # what the check works out waits here

    def next_held():
        for _ in range(1200):
            if held:
                return held.pop(0)
            pg.wait_for_timeout(100)
        raise AssertionError("the check asked for nothing more")

    open_files(pg, "acceptance.csv", clear=False)
    first = next_held()                                                # the map is drawn, its navigation is being worked out
    pg.evaluate("window.__sv.state().commit(ws => { ws.tabs.push({ id: 'mine', name: 'Mine', rows: 1, cols: 1, active: 0, linkX: true, plots: [{ id: 'pm', title: '', signals: [] }] }); ws.activeTab = 'mine'; return ws; })")
    req = first
    while "unwrap" not in (req.request.post_data or ""):               # ... up to the turning angles, before the stages' tabs
        req.continue_()
        req = next_held()
    there = S(pg, "s.ws.tabs.find(t => t.check === 'map').id")
    pg.evaluate("id => window.__sv.setState({ ws: { ...window.__sv.state().ws, activeTab: id } })", there)
    free.append(True)
    for r in [req, *held]:
        r.continue_()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.check === 'control')", timeout=120000)
    assert S(pg, "s.ws.activeTab") == there
