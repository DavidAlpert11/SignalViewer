"""Where else does it look like this? (flagship 3): mark a stretch between the cursors, see every place like it in the open
files, step through them, keep it as a check - and Undo. In both languages.

    python -m pytest tests/e2e/test_where_else.py -q
"""
import json
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg, set_language, sig, span_action  # noqa: E402,F401

WORDS = {"en": ("Where else does it look like this?", "3 places like this one, in 2 files", "this one", "Keep as a check"),
         "he": ("איפה עוד זה נראה ככה?", "3 מקומות דומים, ב־2 קבצים", "המקום שסומן", "לשמור כבדיקה")}


def _rig(folder):
    """Two runs of a rig: a shudder at 10 and 30 s of the first and 20 and 40 s of the second, on a signal that wanders."""
    t = np.arange(5000) * 0.01
    u = np.linspace(0, 1, 200)
    for name, at, seed in (("rig_1", (1000, 3000), 1), ("rig_2", (2000, 4000), 2)):
        r = np.random.default_rng(seed)
        y = np.cumsum(r.normal(0, 0.03, len(t))) + r.normal(0, 0.05, len(t))
        for k in at:
            y[k:k + 200] += 6 * np.sin(2 * np.pi * 3 * u) * np.exp(-2 * u)
        np.savetxt(os.path.join(folder, f"{name}.csv"), np.column_stack([t, y, 2 * t]), delimiter=",", header="Time,Vib,Ramp", comments="", fmt="%.5f")


def _mark(pg, a, b):
    pg.evaluate(f"window.__sv.setState({{ cursor: {{ ...window.__sv.state().cursor, on: true, dual: true, t1: {a}, t2: {b}, active: 1 }} }})")


def _open(pg, lang):
    _rig(pg.env["data"])
    open_files(pg, "rig_1.csv", "rig_2.csv")
    sig(pg, "Vib").click()
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length >= 1")
    if lang == "he":
        set_language(pg, "he")


@pytest.mark.parametrize("lang", ["en", "he"])
def test_found_in_both_files_stepped_kept_and_undone(pg, lang):
    ask, headline, this_one, keep = WORDS[lang]
    checks = os.path.join(pg.env["data"], "checks.json")
    if os.path.exists(checks):
        os.remove(checks)
    _open(pg, lang)
    _mark(pg, 10, 11.99)
    span_action(pg, ask)
    pg.wait_for_function("window.__sv.state().whereElse?.places?.length > 0", timeout=30000)
    pg.wait_for_selector(".we-count")
    assert pg.inner_text(".we-count") == headline
    assert this_one in pg.inner_text(".we-at")
    # ] and [ step, as events do; the cursors are around the place and it is in view
    pg.keyboard.press("]")
    pg.wait_for_function("window.__sv.state().whereElse.at === 1")
    first = S(pg, "s.cursor.t1")
    assert min(abs(first - x) for x in (30, 20, 40)) < 0.1
    pg.keyboard.press("[")
    pg.wait_for_function("window.__sv.state().whereElse.at === 0 && Math.abs(window.__sv.state().cursor.t1 - 10) < 0.1")
    pg.click(".we-next")
    pg.wait_for_function("window.__sv.state().whereElse.at === 1")
    # a place in the other file, whose line was not on the screen: it is added, once, and Undo takes it back
    lines = "window.__sv.state().ws.tabs[0].plots[0].signals.map(s => s.sig)"
    for _ in range(4):
        pg.keyboard.press("]")
    pg.wait_for_function(f"{lines}.length === 2")
    pg.wait_for_function("window.__sv.state().whereElse.at === 1")
    assert pg.locator(".tl-event.place").count() == 4
    # the slider: stricter leaves fewer (the marked one always stays)
    pg.fill(".we-slider input", "0.95")
    pg.wait_for_function("window.__sv.state().whereElse.r === 0.95")
    strict = pg.locator(".tl-event.place").count()
    pg.fill(".we-slider input", "0.75")
    pg.wait_for_function("document.querySelectorAll('.tl-event.place').length === 4")
    assert 1 <= strict <= 4
    # ] and [ still step while the slider has the focus
    pg.locator(".we-slider input").focus()
    at = S(pg, "s.whereElse.at")
    pg.keyboard.press("]")
    pg.wait_for_function(f"window.__sv.state().whereElse.at !== {at}")
    pg.screenshot(path=f"/tmp/send/where_{lang}.png")
    # keep as a check: a condition of the session and a check beside the files
    assert pg.inner_text(".we-keep") == keep
    pg.click(".we-keep")
    assert pg.locator(".we-form").is_visible()
    pg.fill(".we-name", "shudder")
    pg.click(".we-save")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).some(c => c.text === 'like({Vib}, \"shudder\")')")
    pg.wait_for_function("(() => { const s = window.__sv.state(); const c = s.ws.conditions[0]; const r = s.condResults[c.id]; "
                         "return r && Object.values(r).reduce((n, x) => n + (x.count || 0), 0) === 4; })()", timeout=30000)
    pg.locator(".toast", has_text="shudder").wait_for()
    doc = json.load(open(checks))
    assert doc["checks"][0]["like"] == "shudder" and doc["checks"][0]["at_most"] == 0 and len(doc["shapes"]["shudder"]["v"]) > 100
    # Undo takes back both, Redo brings both
    pg.keyboard.press("Control+z")
    pg.wait_for_function("!(window.__sv.state().ws.conditions || []).length && !Object.keys(window.__sv.state().ws.shapes || {}).length")
    for _ in range(50):
        if not os.path.exists(checks):
            break
        pg.wait_for_timeout(100)
    assert not os.path.exists(checks)
    pg.keyboard.press("Control+y")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 1")
    for _ in range(50):
        if os.path.exists(checks):
            break
        pg.wait_for_timeout(100)
    assert os.path.exists(checks)
    # the condition deleted: the check is offered out of the file
    pg.evaluate("window.__sv.setState({ panel: 'investigate', whereElse: null })")
    pg.locator(".cond-more").first.click()
    menu_item(pg, "Delete" if lang == "en" else "מחיקה")
    pg.locator(".toast button", has_text="Take it out" if lang == "en" else "להוציא אותה").click()
    for _ in range(50):
        if not os.path.exists(checks):
            break
        pg.wait_for_timeout(100)
    assert not os.path.exists(checks)
    assert not S(pg, "Object.keys(s.ws.shapes || {})")


def test_several_lines_and_a_straight_one(pg):
    _open(pg, "en")
    sig(pg, "Ramp").click()
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 2")
    pg.evaluate("window.__sv.setState({ selected: null, multi: [] })")
    _mark(pg, 10, 12)
    pg.keyboard.press("Control+k")                                     # the second way in: the palette
    pg.keyboard.type("Where else")
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".we-line")
    assert pg.locator(".we-line").count() == 2
    pg.locator(".we-line", has_text="Ramp").click()                    # one press chooses
    pg.wait_for_selector(".we-why")
    assert "no shape" in pg.inner_text(".we-why")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".we-bar", state="detached")
