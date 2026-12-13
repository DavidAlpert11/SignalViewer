"""The student's review (docs/dev/review_student.md), the parts outside Sweeps: units on made signals (M3), picking a
signal into a formula (M4) and the like.

    python -m pytest tests/e2e/test_student_review.py -q
"""
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, sig  # noqa: E402,F401


def _meas_csv(d: Path):
    t = np.arange(0, 5, 0.02)
    with open(d / "step_meas.csv", "w") as f:
        f.write("t [s],cmd,pitch [deg]\n" + "".join(f"{a:.2f},{float(a >= 1):g},{30 * (a >= 1.05):.3f}\n" for a in t))


def _formula_mode(pg):
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("fx")


def test_made_signal_has_its_unit(pg):
    _meas_csv(Path(pg.env["data"]))
    open_files(pg, "step_meas.csv")
    _formula_mode(pg)
    pg.fill(".fx-input", "{pitch [deg]} * pi / 180")
    pg.locator(".analysis .afield", has_text="Result name").locator("input").fill("pitch_rad")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'derived' && r.signals.some(s => s.name === 'pitch_rad [rad]'))")
    # a unit typed wins
    pg.fill(".fx-input", "{pitch [deg]} * 2")
    pg.locator(".analysis .afield", has_text="Result name").locator("input").fill("twice")
    pg.locator(".analysis .res-unit input").fill("deg")
    pg.get_by_role("button", name="Create signal", exact=True).click()
    pg.wait_for_function("window.__sv.state().runs.some(r => r.format === 'derived' && r.signals.some(s => s.name === 'twice [deg]'))")


def test_compare_pairs_names_that_differ(pg):
    d = Path(pg.env["data"])
    t = np.arange(0, 5, 0.01)
    y = 1 - np.exp(-2 * t)
    with open(d / "pair_sim.csv", "w") as f:
        f.write("time,tout,y\n" + "".join(f"{a:.2f},{a:.2f},{b:.6f}\n" for a, b in zip(t, y)))
    with open(d / "pair_meas.csv", "w") as f:
        f.write("time,pitch_deg\n" + "".join(f"{a:.2f},{30 * b:.6f}\n" for a, b in zip(t, y)))
    open_files(pg, "pair_sim.csv", "pair_meas.csv")
    pg.click("[aria-label='Compare runs']")
    pg.locator(".cmp-pairs-toggle").click()
    assert pg.locator(".sim-row", has_text="tout").count() == 0              # a time vector is not a signal to compare
    pg.select_option(".cmp-pair-a", "y")
    pg.select_option(".cmp-pair-b", "pitch_deg")
    pg.fill(".cmp-pair-gain", "0.0333333333")
    pg.locator(".cmp-pair-btn").click()
    pg.wait_for_selector(".cmp-pair-list li[data-pair=y]")
    pg.wait_for_function("[...document.querySelectorAll('.sim-row')].some(r => r.textContent.includes('y'))", timeout=30000)
    assert S(pg, "s.compareTol.signals.y.as") == "pitch_deg"


def test_caption_for_the_report(pg):
    _meas_csv(Path(pg.env["data"]))
    open_files(pg, "step_meas.csv")
    sig(pg, "pitch").click()
    pg.wait_for_selector(".plot .chip")
    pg.locator(".plot .plot-more").first.click()
    pg.locator(".menu.ctx button", has_text="Caption for the report").click()
    pg.fill(".dialog textarea", "The measured step")
    pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].caption === 'The measured step'")
    pg.keyboard.press("Control+z")                                   # one Undo
    pg.wait_for_function("!window.__sv.state().ws.tabs[0].plots[0].caption")


def test_formula_picks_a_signal_and_reads_in_hebrew(pg):
    _meas_csv(Path(pg.env["data"]))
    open_files(pg, "step_meas.csv")
    _formula_mode(pg)
    pg.fill(".fx-input", "2 * ")
    pg.locator(".fx-input").click()
    pg.keyboard.press("End")
    pg.select_option(".fx-insert", label="pitch [deg]")                        # M4: picked, not typed
    pg.wait_for_function("document.querySelector('.fx-input').value.includes('{pitch [deg]}')")
    assert pg.locator(".fx-input").input_value().startswith("2 * ")
    # C7: in Hebrew the code inside the help reads left to right
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.fill(".fx-input", "")
    code = pg.locator(".fx-help .fx-code").first
    code.wait_for()
    assert code.get_attribute("dir") == "ltr" and code.inner_text() == "{Speed [m/s]}"
    assert pg.locator(".fx-quick button", has_text="abs(").evaluate("b => getComputedStyle(b).direction") == "ltr"


def test_older_messages_fold(pg):
    long = "A long message that says a lot about what was made and where it went, and what to do next with it. " * 2
    for k in range(3):
        pg.evaluate(f"window.__sv.state().toast({{ kind: 'info', text: '{k}: ' + {long!r}, ms: 20000 }})")
    pg.wait_for_function("document.querySelectorAll('.toast').length === 3")
    hs = pg.evaluate("[...document.querySelectorAll('.toast')].map(t => t.getBoundingClientRect().height)")
    assert hs[0] < hs[2] and hs[1] < hs[2], hs                          # the newest whole, the older on one line
    assert pg.locator(".toast.older").count() == 2


def test_open_dialog_shows_delete_only_on_the_picked_file(pg):
    from test_features import goto_folder
    pg.keyboard.press("Control+o")
    goto_folder(pg, pg.env["data"])
    rows = pg.locator(".fs-dialog .fs-item")
    rows.first.wait_for()
    rows.nth(1).hover()
    assert not rows.nth(1).locator(".fs-delete").is_visible()                 # passing over a file shows no bin
    rows.nth(1).locator(".fs-row").click()
    rows.nth(1).locator(".fs-delete").wait_for(state="visible")              # the picked one has its actions
