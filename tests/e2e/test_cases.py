"""IV6: investigation cases - every What changed? and Where they parted is kept as a case (settings, a snapshot of the
answer, the user's notes, conclusion and status), saved with the session, opened again (run again on the data as it is
now, and told when the answer differs from the snapshot), shown in the plots, run on other recordings, kept as a
template (My investigations). On the example pair (examples/param_change).

    python -m pytest tests/e2e/test_cases.py -q
"""
import json
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, goto_folder, open_files, pg, save_as, settled  # noqa: E402,F401

PAIR = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "param_change")
FILES = ("pump_kt050.csv", "pump_kt055.csv")
TORQUE = "motor.torque [N*m]"
SHOTS = "/tmp/iv6"


@pytest.fixture(autouse=True)
def _pair(pg):
    for f in FILES:
        dst = os.path.join(pg.env["data"], f)
        if not os.path.exists(dst):
            shutil.copy(os.path.join(PAIR, f), dst)
    yield


def _answered(pg, timeout=60000):
    pg.wait_for_function("""(() => { const s = document.querySelector('.pv-section');
      return s && s.dataset.busy === '0' && s.dataset.n !== '' && window.__sv.state().busy === 0; })()""", timeout=timeout)


def _cases(pg):
    return S(pg, "s.ws.cases || []")


def _open_pair(pg):
    open_files(pg, *FILES)
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true })")
    pg.wait_for_selector(".investigate .inv-wc[data-mode='parted']")
    pg.click(".investigate .inv-wc")
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)


def _open_session(pg, name):
    pg.keyboard.press("Control+Shift+O")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text=name).click()
    pg.click(".dialog-foot .btn.primary")


def test_a_case_is_made_once_kept_with_its_notes_and_opens_in_the_next_session(pg):
    _open_pair(pg)
    a, b = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    c = _cases(pg)[0]
    assert c["kind"] == "divergence" and c["settings"]["a"] == [a] and c["settings"]["b"] == [b]
    assert [f["name"] for f in c["files"]] == list(FILES)
    assert c["snapshot"]["top"][0]["name"] == TORQUE and c["snapshot"]["top"][0]["t"] == 3
    assert S(pg, "s.caseOpen") == c["id"]
    assert S(pg, "s.journal.filter(j => j.caseId).slice(-1)[0].caseId") == c["id"]   # the journal's line links to it
    assert S(pg, "s.wsRev !== s.savedRev")                                          # something new to keep
    pg.wait_for_selector(f".cs-row.open[data-id='{c['id']}'] .cs-notes")             # the case shown: its row unfolded
    # the sceptical pass: "Notes into the report too" - the box beside its words, on one line (it sat mid-row)
    box = pg.locator(f".cs-row[data-id='{c['id']}'] .cs-notes-rep input").bounding_box()
    words = pg.locator(f".cs-row[data-id='{c['id']}'] .cs-notes-rep").bounding_box()
    assert box["width"] < 30 and abs(box["x"] - words["x"]) < 4 and words["height"] < 30
    # the question shaped while the case is fresh: the same case follows it, in its one Undo step
    past = S(pg, "s.past.length")
    pg.click(".pv-swap")
    pg.wait_for_function(f"window.__sv.state().ws.cases[0].settings.a[0] === '{b}'", timeout=30000)
    _answered(pg)
    assert len(_cases(pg)) == 1 and S(pg, "s.past.length") == past
    pg.click(".pv-swap")
    pg.wait_for_function(f"window.__sv.state().ws.cases[0].settings.a[0] === '{a}'", timeout=30000)
    _answered(pg)
    # the user's words: notes, a conclusion, a status - one Undo step each
    row = pg.locator(f".cs-row[data-id='{c['id']}']")
    row.locator(".cs-notes").fill("kt raised by 10 % in B")
    row.locator(".cs-conclusion").click()
    pg.wait_for_function("window.__sv.state().ws.cases[0].notes === 'kt raised by 10 % in B'")
    row.locator(".cs-conclusion").fill("the torque parted first; the rest follows the chain")
    row.locator(".cs-conclusion").press("Enter")
    row.locator(".cs-status").select_option("explained")
    pg.wait_for_function("window.__sv.state().ws.cases[0].status === 'explained' && !!window.__sv.state().ws.cases[0].conclusion")
    os.makedirs(SHOTS, exist_ok=True)
    pg.screenshot(path=os.path.join(SHOTS, "cases_en.png"))
    # saved, opened in the next session: the case with its notes; a click runs it again - the same answer
    pg.keyboard.press("Control+s"); save_as(pg, "cases_kt")
    pg.wait_for_selector(".toast:has-text('Saved')")
    pg.evaluate("() => window.__sv.setState({ toasts: [], parted: null, journal: [], ws: { ...window.__sv.state().ws, cases: [] } })")
    pg.evaluate("() => window.__sv.state().markSaved()")
    _open_session(pg, "cases_kt.svsession")
    pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1 && window.__sv.state().busy === 0", timeout=30000)
    k = _cases(pg)[0]
    assert k["notes"] == "kt raised by 10 % in B" and k["status"] == "explained" and k["conclusion"].startswith("the torque")
    assert S(pg, "s.caseOpen") is None and S(pg, "s.parted") is None
    assert "the torque parted first" in pg.locator(f".cs-row[data-id='{k['id']}'] .cs-concl-line").inner_text()
    past = S(pg, "s.past.length")
    pg.click(f".cs-row[data-id='{k['id']}'] .cs-name")
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    pg.wait_for_selector(".cs-notice[data-differs='0']", timeout=30000)
    assert len(_cases(pg)) == 1 and S(pg, "s.past.length") == past                  # asked again: nothing written
    assert not S(pg, "s.wsRev !== s.savedRev")                                      # nor unsaved


def test_the_answer_differs_from_the_snapshot_and_says_how(pg):
    _open_pair(pg)
    cid = _cases(pg)[0]["id"]
    # the snapshot of an older answer: another signal first, the torque later (as if kt had changed again since)
    pg.evaluate("""() => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
      const sn = ws.cases[0].snapshot;
      const lv = sn.top.find(x => x.name === 'tank.level [m]');
      sn.top = [{ name: 'tank.level [m]', t: 1 }, { name: 'motor.torque [N*m]', t: 5 }, ...sn.top.filter(x => x !== lv).slice(1)];
      window.__sv.setState({ ws, parted: null, caseOpen: null, caseFresh: null }); }""")
    pg.click(f".cs-row[data-id='{cid}'] .cs-name")
    _answered(pg)
    pg.wait_for_selector(".cs-notice[data-differs='1']", timeout=30000)
    lines = pg.locator(".cs-notice .cs-diff li").all_inner_texts()
    text = " | ".join(lines)
    assert "the first is now motor.torque [N*m] (was tank.level [m])" in text.replace("\u2068", "").replace("\u2069", "")
    assert any("motor.torque [N*m] at 3 s (was 5 s" in x.replace("\u2068", "").replace("\u2069", "") for x in lines)
    assert any("other order" in x for x in lines)
    assert _cases(pg)[0]["snapshot"]["top"][0]["name"] == "tank.level [m]"    # never replaced by itself
    pg.click(".cs-keep")                                                          # ... only when asked
    pg.wait_for_function("window.__sv.state().ws.cases[0].snapshot.top[0].name === 'motor.torque [N*m]'")
    pg.wait_for_selector(".cs-notice[data-differs='0']")
    pg.locator(".cs-notice").click()
    pg.keyboard.press("Control+z")
    pg.wait_for_function("window.__sv.state().ws.cases[0].snapshot.top[0].name === 'tank.level [m]'")


def test_show_in_the_plots_and_a_case_whose_files_are_not_open(pg):
    _open_pair(pg)
    cid = _cases(pg)[0]["id"]
    pg.click(f".cs-row[data-id='{cid}'] .cs-more")
    pg.locator(".menu.ctx button", has_text="Show in the plots").click()
    pg.wait_for_function("window.__sv.state().cursor.on && window.__sv.state().cursor.t1 === 3")   # the first parting
    pg.wait_for_selector(".side.investigate")                                      # the plots beside the answer
    # a case of files not open (another session's): it says which, and asks the same of the recordings open now
    pg.evaluate("""() => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
      ws.cases.push({ ...ws.cases[0], id: 'case_old', name: 'Last week', files: [{ id: 'q1', name: 'pump_old_a.csv' }, { id: 'q2', name: 'pump_old_b.csv' }],
        settings: { ...ws.cases[0].settings, a: ['q1'], b: ['q2'] } });
      window.__sv.setState({ ws, parted: null, caseOpen: null, caseFresh: null }); }""")
    pg.click(".cs-row[data-id='case_old'] .cs-name")
    pg.wait_for_selector(".cs-row[data-id='case_old'] .cs-missing")
    assert "pump_old_a.csv" in pg.locator(".cs-row[data-id='case_old'] .cs-missing").inner_text()
    assert S(pg, "s.parted") is None                                                # nothing ran
    pg.click(".cs-row[data-id='case_old'] .cs-which")                               # two open, two needed: those
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    a, b = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    assert S(pg, "s.parted.settings.a") == [a] and S(pg, "s.parted.settings.b") == [b]
    assert len(_cases(pg)) == 2                                                     # the first case's question again


def test_a_case_as_a_template_runs_on_the_recordings_open_now(pg):
    _open_pair(pg)
    cid = _cases(pg)[0]["id"]
    pg.click(f".cs-row[data-id='{cid}'] .cs-more")
    pg.locator(".menu.ctx button", has_text="Save as a template").click()
    pg.wait_for_selector(".toast:has-text('My investigations')")
    mine = json.load(open(os.path.join(pg.env["home"], ".signalviewer", "my_investigations.json")))["templates"]
    assert mine[-1]["kind"] == "divergence" and "a" not in mine[-1]["settings"] and mine[-1]["settings"]["range"] == "whole"
    pg.evaluate("() => window.__sv.setState({ parted: null, caseOpen: null, caseFresh: null, ws: { ...window.__sv.state().ws, cases: [] } })")
    pg.click(".cs-mine")
    pg.locator(".menu.ctx button", has_text=mine[-1]["name"]).first.click()
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)


def test_an_old_session_without_cases_opens_and_makes_them(pg):
    open_files(pg, *FILES)
    settled(pg)
    pg.keyboard.press("Control+s"); save_as(pg, "no_cases")
    pg.wait_for_selector(".toast:has-text('Saved')")
    path = os.path.join(pg.env["out"], "no_cases.svsession")
    doc = json.load(open(path, encoding="utf-8"))
    doc["ws"].pop("cases", None)
    for j in doc.get("journal", []):
        j.pop("caseId", None)
    json.dump(doc, open(path, "w", encoding="utf-8"))
    _open_session(pg, "no_cases.svsession")
    pg.wait_for_function("window.__sv.state().busy === 0 && window.__sv.state().runs.length >= 2", timeout=30000)
    assert S(pg, "s.ws.cases === undefined")
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true })")
    pg.wait_for_selector(".cs-empty")
    pg.click(".investigate .inv-wc")
    _answered(pg)
    pg.wait_for_function("(window.__sv.state().ws.cases || []).length === 1", timeout=30000)


def test_hebrew(pg):
    _open_pair(pg)
    cid = _cases(pg)[0]["id"]
    pg.locator(f".cs-row[data-id='{cid}'] .cs-notes").fill("הקבוע kt שונה")
    pg.locator(f".cs-row[data-id='{cid}'] .cs-conclusion").click()
    pg.wait_for_function("!!window.__sv.state().ws.cases[0].notes")
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.cs-list h3')?.innerText || '')")
    assert pg.locator(".cs-status option:checked").first.inner_text() == "פתוח"
    os.makedirs(SHOTS, exist_ok=True)
    pg.screenshot(path=os.path.join(SHOTS, "cases_he.png"))


def _plot(pg, names):
    """The first plot of the first tab shows these signals of the first file."""
    pg.evaluate("""(names) => { const s = window.__sv.state(); const a = s.runs.find(r => r.format !== 'derived').id;
      s.commit(ws => { ws.tabs[0].plots[0].signals = names.map((n, i) => ({ sig: a + '/' + n, color: ['#0072B2', '#D55E00'][i % 2],
        width: 1.5, scale: 1, offset: 0 })); return ws; }); }""", names)


def test_a_what_changed_case_of_the_tabs_signals_reads_the_signals_it_named(pg):
    """IV7b (5): opened again, a case of the tab's signals reads the ones it NAMED - not what the tab shows now - and
    says which it has no more."""
    open_files(pg, *FILES)
    _plot(pg, [TORQUE, "shaft.speed [rad/s]"])
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 2, t2: 8, active: 1 } })")
    pg.wait_for_selector(".investigate .inv-wc[data-mode='span']")
    pg.click(".investigate .inv-wc")
    pg.wait_for_selector(".wc-section .wc-scope")
    pg.select_option(".wc-scope", "tab")
    pg.wait_for_function("(window.__sv.state().ws.cases || []).some(c => c.settings.scope === 'tab')", timeout=30000)
    c = next(x for x in _cases(pg) if x["settings"]["scope"] == "tab")
    assert sorted(c["settings"]["signals"]) == sorted([TORQUE, "shaft.speed [rad/s]"])
    n = len(_cases(pg))
    _plot(pg, ["pump.flow [l/min]"])                                    # the tab shows something else now
    pg.evaluate("window.__sv.setState({ whatChanged: null, caseOpen: null, caseFresh: null })")
    pg.click(f".cs-row[data-id='{c['id']}'] .cs-name")
    pg.wait_for_selector(".cs-notice[data-differs='0']", timeout=30000)  # the same question: the same answer
    assert len(_cases(pg)) == n
    # the kind's own call (Check every case again) asks what the view asked: the same answer
    pg.click(".cs-check")
    pg.wait_for_function(f"window.__sv.state().caseChecking === null && !!window.__sv.state().caseDiff['{c['id']}']", timeout=60000)
    assert S(pg, f"s.caseDiff['{c['id']}'].diff") is None and S(pg, f"s.caseDiff['{c['id']}'].error") is None
    # a named signal the recording has no more: said
    pg.evaluate("""(id) => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
      const c = ws.cases.find(x => x.id === id); c.settings.signals = [...c.settings.signals, 'gone.signal'];
      window.__sv.setState({ ws, whatChanged: null, caseOpen: null, caseFresh: null }); }""", c["id"])
    pg.click(f".cs-row[data-id='{c['id']}'] .cs-name")
    pg.wait_for_selector(".wc-gone")
    assert "gone.signal" in pg.inner_text(".wc-gone")


def test_check_every_case_again_marks_each_and_writes_nothing(pg):
    """IV7b (6): new runs came - one action runs every case whose files are open and marks it the same / differs (the
    words on demand) / files not open; no Undo step, nothing unsaved. And the list's filter by status (8)."""
    _open_pair(pg)
    cid = _cases(pg)[0]["id"]
    pg.evaluate("""() => { const s = window.__sv.state(); const ws = structuredClone(s.ws);
      ws.cases.push({ ...structuredClone(ws.cases[0]), id: 'case_same', name: 'Kept as it was' });
      ws.cases[0].snapshot.top[0].t = 9;
      ws.cases.push({ ...ws.cases[0], id: 'case_old', name: 'Last week', status: 'explained', files: [{ id: 'q1', name: 'pump_old_a.csv' }],
        settings: { ...ws.cases[0].settings, a: ['q1'] } });
      window.__sv.setState({ ws, parted: null, caseOpen: null, caseFresh: null }); }""")
    pg.evaluate("() => window.__sv.state().markSaved()")
    past = S(pg, "s.past.length")
    pg.click(".cs-check")
    pg.wait_for_function("window.__sv.state().caseChecking === null && Object.keys(window.__sv.state().caseDiff).length === 2", timeout=60000)
    assert pg.get_attribute(f".cs-row[data-id='{cid}'] .cs-mark", "data-mark") == "differs"
    assert pg.get_attribute(".cs-row[data-id='case_same'] .cs-mark", "data-mark") == "same"
    assert pg.get_attribute(".cs-row[data-id='case_old'] .cs-mark", "data-mark") == "gone"
    assert S(pg, "s.past.length") == past and not S(pg, "s.wsRev !== s.savedRev")
    assert pg.locator(".toast", has_text="1 the same, 1 differ").count() == 1
    pg.click(f".cs-row[data-id='{cid}'] .cs-mark")                        # the words on demand
    pg.wait_for_selector(f".cs-row[data-id='{cid}'] .cs-diffbox")
    assert "motor.torque [N*m] at 3 s (was 9 s" in pg.inner_text(f".cs-row[data-id='{cid}'] .cs-diffbox").replace("\u2068", "").replace("\u2069", "")
    # the filter: only the explained ones
    pg.click(".cs-filter button[data-status='explained']")
    pg.wait_for_function("document.querySelectorAll('.cs-row').length === 1")
    assert pg.locator(".cs-row[data-id='case_old']").count() == 1
    pg.click(".cs-filter button[data-status='all']")
    pg.wait_for_function("document.querySelectorAll('.cs-row').length === 3")
