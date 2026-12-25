"""IV9 on the screen: the story of a divergence - *Where to look first* and *What happened, in order* above the ranking,
on the example nav_fault (two runs of one simulated vehicle; in one things go wrong step by step), the pump pair
(param_change: a short account) and an identical pair (no account).

    python -m pytest tests/e2e/test_parted_story.py -q
"""
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, settled  # noqa: E402,F401
from test_where_parted import _answered  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
SHOTS = "/tmp/iv9s"


@pytest.fixture(autouse=True)
def _files(pg):
    for sub, f in (("nav_fault", "ref.csv"), ("nav_fault", "fault.csv"), ("param_change", "pump_kt050.csv"), ("param_change", "pump_kt055.csv")):
        dst = os.path.join(pg.env["data"], f)
        if not os.path.exists(dst):
            shutil.copy(os.path.join(EX, sub, f), dst)
    yield


def _shot(pg, name):
    """A screenshot with no message over the answer."""
    pg.evaluate("window.__sv.setState({ toasts: [] })")
    os.makedirs(SHOTS, exist_ok=True)
    pg.screenshot(path=f"{SHOTS}/{name}.png", full_page=True)


def _parted(pg, *files):
    open_files(pg, *files)
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true, cursor: { ...window.__sv.state().cursor, on: false, dual: false, t1: null, t2: null } })")
    pg.click(".investigate .inv-wc[data-mode='parted']")
    pg.wait_for_selector(".pv-section")
    _answered(pg, timeout=120000)


def _kinds(pg):
    return pg.locator(".pv-story .pv-line-ev").evaluate_all("els => els.map((e) => e.dataset.kind)")


def _texts(pg):
    return [x.replace("\u2066", "").replace("\u2068", "").replace("\u2069", "") for x in pg.locator(".pv-story .pv-ev-text").all_inner_texts()]


def test_the_account_on_nav_fault(pg):
    _parted(pg, "ref.csv", "fault.csv")
    # where to look first - one headline, above the inputs and the account
    look = pg.locator(".pv-look .pv-look-line").all_inner_texts()
    assert len(look) == 2 and "came first" in look[0] and "The first thing B did that A never did" in look[1]
    order = pg.evaluate("""[...document.querySelectorAll('.pv-look, .pv-inputs, .pv-story, .pv-heat, .pv-rank')].map(e => e.className.split(' ').find(c => c.startsWith('pv-') && c !== 'pv-answer'))""")
    assert order == ["pv-look", "pv-inputs", "pv-story", "pv-heat", "pv-rank"], order
    k = _kinds(pg)
    assert k[0] == "parted"                                                     # a parting first
    seq = [x for x in ("relation", "state", "singular", "limit", "cascade", "ends") if x in k]
    assert seq == ["relation", "state", "singular", "limit", "cascade", "ends"], k
    assert [k.index(x) for x in seq] == sorted(k.index(x) for x in seq)           # in time order
    texts = _texts(pg)
    state = texts[k.index("state")]
    assert " in B from here, where A has " in state                             # both values
    assert "the angles are singular" in texts[k.index("singular")]
    assert texts[-1].startswith("B ends here")
    assert pg.locator(".pv-story .pv-left").count() == 1                       # what the cascade's partings hold
    # the full story on demand
    brief = len(k)
    pg.click(".pv-all")
    pg.wait_for_function(f"document.querySelectorAll('.pv-story .pv-line-ev').length > {brief}")
    assert pg.locator(".pv-story .pv-line-ev.full").count() > 0
    pg.click(".pv-all")
    pg.wait_for_function(f"document.querySelectorAll('.pv-story .pv-line-ev').length === {brief}")
    # the brief lines as ticks on the heat map's time axis
    assert pg.locator(".pv-evtick").count() == brief
    pg.locator(".pv-line-ev").nth(1).hover()
    assert pg.locator(".pv-evtick.hot").count() == 1
    # the ranking's notes: the angles' artefact, the cascade's consequences, the attitude angle (no plot)
    assert pg.locator(".pv-row .pv-note", has_text="artefact of the angles").count() >= 1
    assert pg.locator(".pv-row .pv-note", has_text="after the cascade").count() >= 1
    assert pg.locator(".pv-row .pv-pseudo").count() == 1
    assert "between" in pg.locator(".pv-row[data-name='air.speed [m/s]'] .pv-when").inner_text()
    assert pg.locator(".pv-row .pv-thr").count() > 0
    _shot(pg, "nav_fault_en_light")


def test_a_line_in_one_click(pg):
    pg.set_viewport_size({"width": 1280, "height": 720})                  # a laptop: the plots must stay readable
    _parted(pg, "ref.csv", "fault.csv")
    tabs = S(pg, "s.ws.tabs.length")
    line = pg.locator(".pv-line-ev[data-kind='relation']")
    t = float(line.get_attribute("data-t"))
    line.locator(".pv-ev").click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 1}")
    assert abs(S(pg, "s.cursor.t1") - t) < 1e-9 and S(pg, "s.cursor.on")
    plots = S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.map(p => p.signals.map(x => x.sig.split('/').slice(1).join('/')))")
    # a relation's pair in ONE plot (the two that stopped tracking each other, A and B of each); as many as fit, the rest
    # one click away; no "Coloured by recording" notice for plots the app built whole (the sceptical pass)
    assert ["nav.q [deg/s]", "nav.q [deg/s]", "true.q [deg/s]", "true.q [deg/s]"] in plots
    fit = max(2, (720 - 300) // 140)
    assert len(plots) <= fit
    more = pg.locator(".toast", has_text="plots shown")
    more.wait_for()
    assert S(pg, "s.toasts.filter(t => (t.text || '').startsWith('Coloured by')).length") == 0
    more.locator("button", has_text="Show all").click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 2}")
    assert S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.length") > fit
    pg.locator(".plot").first.click()
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 1}")
    pg.locator(".plot").first.click()
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs}")


def test_the_reference_switched_to_b(pg):
    _parted(pg, "ref.csv", "fault.csv")
    pg.select_option(".pv-ref", "B")
    pg.wait_for_function("window.__sv.state().parted.settings.reference === 'B'")
    _answered(pg, timeout=120000)
    assert "B is the reference" in pg.inner_text(".pv-story-hint")
    assert any("A ends here" in x or "did that B never did" in x for x in _texts(pg) + pg.locator(".pv-look-line").all_inner_texts())
    # Swap keeps the same run the reference: its letter turns with it
    pg.click(".pv-swap")
    pg.wait_for_function("window.__sv.state().parted.settings.reference === 'A'")
    _answered(pg, timeout=120000)
    a = S(pg, "s.parted.settings.a[0]")
    assert S(pg, f"s.runs.find(r => r.id === '{a}').name") == "fault.csv"


def test_the_pump_pair_is_short(pg):
    _parted(pg, "pump_kt050.csv", "pump_kt055.csv")
    k = _kinds(pg)
    assert len(k) == 2 and "cascade" not in k, k
    _shot(pg, "pump_pair")


def test_an_identical_pair_has_no_account(pg):
    shutil.copy(os.path.join(pg.env["data"], "pump_kt050.csv"), os.path.join(pg.env["data"], "pump_copy.csv"))
    _parted(pg, "pump_kt050.csv", "pump_copy.csv")
    assert pg.locator(".pv-story").count() == 0
    assert pg.get_attribute(".pv-look", "data-same") == "1" and "No signal left its own noise." in pg.inner_text(".pv-look")


def test_the_since_last_toast_offers_compare_and_the_panel_where_they_parted(pg):
    """OR-N4: a file with the same signals as one opened before is said, with Compare. US-1: one button - *Where they
    parted* (a whole Investigate screen) is one link away in the Compare panel, not a second button of the message."""
    open_files(pg, "pump_kt050.csv")
    pg.wait_for_function("fetch('/api/runs/' + window.__sv.state().runs[0].id + '/history').then(r => r.ok)")
    open_files(pg, "pump_kt055.csv", clear=False)
    toast = pg.locator(".toast", has_text="the last file with the same signals")     # (the files of this module's other tests count too)
    toast.wait_for(timeout=20000)
    assert toast.locator("button", has_text="Where they parted").count() == 0
    toast.locator("button", has_text="Compare").click()
    link = pg.locator(".cmp-panel .cmp-parted-link")
    link.wait_for(timeout=30000)
    link.click()
    pg.wait_for_selector(".pv-section")
    _answered(pg)
    names = S(pg, "[...s.parted.settings.a, ...s.parted.settings.b].map(id => s.runs.find(r => r.id === id).name)")
    assert {"pump_kt050.csv", "pump_kt055.csv"} <= set(names), names          # (the files of this module's other tests count too)


def test_hebrew_and_dark(pg):
    _parted(pg, "ref.csv", "fault.csv")
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    pg.wait_for_function("/[\\u0590-\\u05FF]/.test(document.querySelector('.pv-story h4')?.innerText || '')")
    _answered(pg, timeout=120000)
    assert pg.evaluate("getComputedStyle(document.querySelector('.pv-story-list')).direction") == "rtl"
    assert pg.evaluate("getComputedStyle(document.querySelector('.pv-heat')).direction") == "ltr"
    text = pg.locator(".pv-story .pv-ev-text").first.inner_text()
    assert "\u2068" in text or "\u2066" in text                               # names and numbers isolated
    _shot(pg, "nav_fault_he")
    pg.evaluate("window.__sv.setState({ lang: 'en', theme: 'dark' })")
    pg.wait_for_function("document.documentElement.dir !== 'rtl'")
    pg.wait_for_timeout(600)
    _shot(pg, "nav_fault_dark")


def test_the_example_and_its_guided_line(pg):
    """Help ▸ Examples ▸ two runs, one went wrong: its line opens the account (A the reference), then plots the first
    thing B did that A never did."""
    from test_features import open_example
    open_example(pg, "navFault")
    pg.wait_for_selector(".demo-guide[data-demo='navFault'] .demo-next", timeout=30000)
    pg.click(".demo-guide .demo-next")
    pg.wait_for_selector(".pv-story")
    _answered(pg, timeout=120000)
    assert S(pg, "s.parted.settings.reference || 'A'") == "A"
    assert S(pg, "s.runs.find(r => r.id === s.parted.settings.a[0]).name") == "ref.csv"
    tabs = S(pg, "s.ws.tabs.length")
    pg.click(".demo-guide .demo-next")
    pg.wait_for_function(f"window.__sv.state().ws.tabs.length === {tabs + 1}", timeout=60000)
    assert S(pg, "s.cursor.on") and abs(S(pg, "s.cursor.t1") - 8.02) < 0.01


def test_a_pair_opened_together_is_one_since_last_message(pg):
    """The sceptical pass: the pump pair opened again together gave two messages, each file "against" the other as
    "the last file with the same signals" - one message for the pair now."""
    open_files(pg, "pump_kt050.csv", "pump_kt055.csv")
    pg.wait_for_function("fetch('/api/runs/' + window.__sv.state().runs[0].id + '/history').then(r => r.ok)")
    from test_features import clear_everything
    clear_everything(pg)
    open_files(pg, "pump_kt050.csv", "pump_kt055.csv", clear=False)
    pg.locator(".toast", has_text="the last file with the same signals").first.wait_for(timeout=20000)
    pg.wait_for_timeout(1500)                                               # the second file's answer would be in by now
    assert S(pg, "s.toasts.filter(t => (t.text || '').includes('the last file with the same signals')).length") == 1
