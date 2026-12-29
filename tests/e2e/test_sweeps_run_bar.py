"""SWP-5 (owner, 2026-12-28: "is a button like *Play* not right, in a clear place?"): the run bar at the bottom of Run - one round button, before it in words what
the press will do, a press on a dimmed one that goes to what is missing, *Stop now* and *Finish this round*, all of it from the keyboard."""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_letters import _letter, _show  # noqa: E402
from test_sweeps_flow import _to_sweeps  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for p in (os.path.join(ROOT, "backend"), os.path.join(ROOT, "backend", "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

SHOTS = os.environ.get("SV_SHOTS")
IDLE = "!window.__svStudy.state().loopProgress?.running"


def _made(tmp_path, *, sleep=1.0, change=None):
    """A study of 3 runs a round, 2 at once, each taking `sleep` seconds."""
    from test_results_kept import PROGRAM, _study
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "program.py").write_text(PROGRAM.replace("time.sleep(.05)", f"time.sleep({sleep})"))
    (tmp_path / "mended").write_text("")
    if change:
        d = json.loads(open(path).read())
        change(d)
        open(path, "w").write(json.dumps(d))
    return path


def _open(pg, path):
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("window.__svStudy.state().study")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".sw-run .rb")


def _said(pg):
    """The runs the bar's sentence comes to."""
    return pg.locator(".rb-said").get_attribute("data-runs")


def _shot(pg, name):
    """SV_SHOTS=<folder>: the screen in both themes and both widths."""
    if not SHOTS:
        return
    os.makedirs(SHOTS, exist_ok=True)
    was = pg.viewport_size
    for theme in ("light", "dark"):
        pg.evaluate("t => window.__sv.setState({ theme: t })", theme)
        for width, high in ((1280, 760), (1920, 1080)):
            pg.set_viewport_size({"width": width, "height": high})
            pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(SHOTS, f"{name}_{theme}_{width}.png"))
    pg.set_viewport_size(was)


def test_one_press_runs_the_round_and_the_bar_says_the_next(pg, tmp_path):
    _open(pg, _made(tmp_path, sleep=2))
    play = pg.locator(".rb .rc-run")
    pg.wait_for_selector(".rb .rc-run[data-runs='3'][aria-disabled=false]")
    assert _said(pg) == "3" and pg.locator(".rb .rb-workers").input_value() == "2" and play.inner_text() == "Run"
    assert play.get_attribute("aria-label").startswith("Run 3 runs. Round 1: 3 runs")
    # said once: the title has no size, *Advanced* no settings, the page no second estimate
    assert pg.locator(".rn-answer").inner_text() == "Round 1" and pg.locator(".rn-adv-btn").inner_text() == "Advanced" and pg.locator(".rn-time, .rc-missing").count() == 0
    assert pg.locator(".sw-run .rc-run").count() == 1 and pg.locator(".rn-top button:not(.rn-run-all)").count() == 0               # one place to run from
    # beside how many: all the 60 in one press (it comes with the count of everything typed, a moment later - the check above ran before or after it)
    pg.locator(".rn-top .rn-run-all[data-runs='60']").wait_for()
    disc = pg.locator(".rb-disc").bounding_box()
    assert disc["width"] >= 44 and disc["height"] >= 44
    middle, bar = play.bounding_box(), pg.locator(".rb").bounding_box()
    assert abs(middle["x"] + middle["width"] / 2 - (bar["x"] + bar["width"] / 2)) < 2                           # in the middle of the bar
    at = pg.locator(".rb-disc").bounding_box()["x"]
    assert bar["y"] + bar["height"] <= pg.viewport_size["height"]
    _shot(pg, "ready-en")
    play.click()
    pg.wait_for_selector(".rb[data-running='1'] .lp-now")
    assert pg.locator(".rb .lp-stop-now").inner_text() == "Stop now" and pg.locator(".rb .rc-run, .rb .lp-stop-after").count() == 0   # one round: nothing follows
    assert abs(pg.locator(".rb-disc").bounding_box()["x"] - at) < 1                                             # the same place
    pg.wait_for_function("window.__svStudy.state().loopProgress?.now?.done >= 1")
    _shot(pg, "running-en")
    pg.wait_for_function(f"window.__svStudy.state().loopProgress?.points.length === 1 && {IDLE}", timeout=60000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)                                            # (its results open by themselves)
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".rb .rc-run[data-runs='3'][aria-disabled=false]")
    assert _said(pg) == "3" and pg.locator(".rn-answer").inner_text() == "Round 2" and pg.locator(".rb[data-running='0']").count() == 1
    _shot(pg, "ended-en")


def test_what_is_missing_is_said_and_the_press_goes_there(pg, tmp_path):
    _open(pg, _made(tmp_path, change=lambda d: d["search"]["params"].update(a={"text": ""})))
    pg.wait_for_selector(".rb .rc-run[aria-disabled=true]")
    assert "Missing: values for a" in pg.locator(".rb-why").inner_text()
    _shot(pg, "cannot-en")
    set_language(pg, "he")
    pg.wait_for_function("document.querySelector('.rb-why').innerText.startsWith('חסר')")
    _shot(pg, "cannot-he")
    set_language(pg, "en")
    pg.locator(".rb .rc-run").click(force=True)                          # dimmed, and still pressed
    pg.wait_for_selector(".sw-flow[data-flow=columns]")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.locator(".rb-why").click()
    pg.wait_for_selector(".sw-flow[data-flow=columns]")


def test_a_missing_command_leads_to_its_field(pg, tmp_path):
    _open(pg, _made(tmp_path, change=lambda d: d["launcher"].update(submit=[])))
    pg.wait_for_function("document.querySelector('.rb-why')?.innerText === 'Missing: the command'")
    pg.locator(".rb .rc-run").click(force=True)
    pg.wait_for_function("document.activeElement === document.querySelector('.sw-run .su-program')")


def test_finish_this_round_or_stop_now_from_the_keyboard(pg, tmp_path):
    _open(pg, _made(tmp_path, sleep=3))
    pg.wait_for_selector(".rb .rc-run[data-runs='3'][aria-disabled=false]")
    pg.locator(".rb .lp-run-mode [value=converge]").check()
    pg.wait_for_selector(".rb .lp-run[aria-disabled=false]")
    # the order of the keyboard: the words, the button, the rest
    pg.locator(".rb .rc-run").focus()
    pg.keyboard.press("Shift+Tab")
    assert pg.evaluate("!!document.activeElement.closest('.rb-words')")
    pg.keyboard.press("Tab")
    assert pg.evaluate("document.activeElement.matches('.rb .rc-run')")
    pg.keyboard.press("Tab")
    assert pg.evaluate("!!document.activeElement.closest('.rb-side')")
    _show(pg)
    assert _letter(pg, ".rb .rc-run") and _letter(pg, ".rb .rn-adv-btn")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".letters", state="detached")
    # Ctrl+Enter runs; while running it pauses and goes on
    pg.keyboard.press("Control+Enter")
    pg.wait_for_selector(".rb .lp-stop-after")
    pg.wait_for_function("window.__svStudy.state().loopProgress?.now?.running > 0")
    pg.wait_for_selector(".rb .rb-pause[aria-disabled=false]")
    pg.keyboard.press("Control+Enter")
    pg.wait_for_selector(".rb .rb-resume")
    pg.wait_for_selector(".rb-state[data-state=paused]")
    _shot(pg, "paused-en")
    pg.keyboard.press("Control+Enter")
    pg.wait_for_selector(".rb .rb-pause[aria-disabled=false]")
    # two buttons in words, no menu
    assert [pg.locator(f".rb .{c}").inner_text() for c in ("lp-stop-now", "lp-stop-after")] == ["Stop now", "Finish this round"]
    _shot(pg, "running-rounds-en")
    pg.locator(".rb .lp-stop-after").focus()
    pg.keyboard.press("Enter")
    pg.wait_for_function("document.querySelector('.rb-stop-said')?.innerText === 'Stops after this round'")
    pg.wait_for_function(IDLE, timeout=60000)
    assert pg.evaluate("window.__svStudy.state().loopProgress.points.map((p) => p.runs)") == [3]          # the round that ran is whole
    # now
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".rb .lp-run[aria-disabled=false]")
    pg.keyboard.press("Control+Enter")
    pg.wait_for_function("window.__svStudy.state().loopProgress?.now?.running > 0")
    pg.locator(".rb .lp-stop-now").focus()
    pg.keyboard.press("Enter")
    pg.wait_for_function(IDLE, timeout=30000)
    pg.wait_for_selector(".rn-came-back")
    pg.wait_for_function("document.querySelector('.rb .rc-run')?.innerText.includes('Go on with the missing')")


def test_a_round_of_152_combinations_typed_then_runs_then_two_rounds(pg, tmp_path):
    def three(d):
        d["start"]["scenarios"] = {"T1": {"wind": [0, 5, 10]}}
        d["search"]["params"]["a"] = {"text": "1:1:400"}
        d["launcher"]["params_template"] = d["launcher"]["params_template"].replace('"a": {{a}}', '"a": {{a}}, "wind": {{wind}}')
        d["launcher"]["local_workers"] = 7
    _open(pg, _made(tmp_path, sleep=0.05, change=three))
    pg.wait_for_selector(".rb .rc-run[data-runs='9']")
    st = "window.__svStudy.state().study"
    size = pg.locator(".rb .lp-size")
    size.fill("152")
    size.press("Enter")
    pg.wait_for_selector(".rb-said[data-runs='456']")
    assert pg.evaluate(f"[{st}.start.pick.n, {st}.next.batch]") == [152, 152]                 # one number for round 1 and after
    pg.wait_for_function("document.querySelector('.rb-plan').innerText.includes('× 3 scenarios')")
    pg.locator(".rb .rb-unit").select_option("runs")
    pg.wait_for_function("document.querySelector('.rb .lp-size').value === '456'")
    assert pg.evaluate(f"[{st}.next.batch, {st}.next.batch_in]") == [152, "runs"] and _said(pg) == "456"
    size.fill("500")
    size.press("Enter")
    pg.wait_for_selector(".rb-said[data-runs='501']")
    assert size.input_value() == "500" and "167 combinations" in pg.locator(".rb-said").inner_text()
    # more than one round and a big one: smaller ones are offered
    pg.locator(".rb .lp-run-mode [value=rounds]").check()
    pg.wait_for_selector(".rb-smaller")
    assert pg.locator(".rb-smaller").inner_text() == "Make it 20 rounds of 42"
    _shot(pg, "advice-en")
    pg.locator(".rb .lp-run-mode [value=runs]").check()
    pg.locator(".rb .rb-runs-n").fill("2000")
    pg.locator(".rb .rb-runs-n").press("Enter")
    pg.wait_for_selector(".rb-total[data-runs='2000']")
    # two small rounds with one press
    pg.locator(".rb .rb-unit").select_option("combos")
    size.fill("2")
    size.press("Enter")
    pg.locator(".rb .rb-rounds-n").fill("2")
    pg.locator(".rb .rb-rounds-n").press("Enter")
    pg.wait_for_function(f"{st}.next.run === 'rounds' && {st}.next.rounds === 2")
    pg.wait_for_selector(".rb-total[data-runs='12']")
    assert pg.locator(".rb-smaller").count() == 0
    pg.wait_for_selector(".rb .lp-run[aria-disabled=false]")
    assert pg.locator(".rb .lp-run").get_attribute("aria-label").startswith("Run 2 rounds")
    _shot(pg, "rounds-ready-en")
    set_language(pg, "he")
    _shot(pg, "rounds-ready-he")
    set_language(pg, "en")
    pg.keyboard.press("Control+Enter")
    pg.wait_for_function(f"window.__svStudy.state().loopProgress?.points.length === 2 && {IDLE}", timeout=90000)
    assert pg.evaluate("window.__svStudy.state().loopProgress.points.map((p) => p.runs)") == [6, 12]


def test_the_last_row_of_a_long_table_is_above_the_bar(pg, tmp_path):
    def long(d):
        d["start"]["pick"]["n"] = 60
    _open(pg, _made(tmp_path, change=long))
    pg.wait_for_selector(".rb .rc-run[data-runs='60']")
    pg.set_viewport_size({"width": 1280, "height": 760})
    pg.wait_for_timeout(1500)                                             # (the page over the table takes its height: the checks' lines)
    pg.evaluate("for (const e of document.querySelectorAll('.rb-page, .rt-wrap')) e.scrollTop = 1e6")
    pg.wait_for_timeout(300)
    row, bar = pg.locator(".rt-table tbody tr").last.bounding_box(), pg.locator(".rb").bounding_box()
    assert row["y"] + row["height"] <= bar["y"] + 1, (row, bar)
    assert bar["y"] + bar["height"] <= 760
    _shot(pg, "long-en")
    set_language(pg, "he")
    _shot(pg, "ready-he")
    play, side = pg.locator(".rb .rc-run").bounding_box(), pg.locator(".rb-side").bounding_box()
    assert side["x"] < play["x"]                                          # right to left: the rest is on the other side
    pg.set_viewport_size({"width": 1100, "height": 760})
    pg.wait_for_timeout(300)
    assert pg.locator(".rb-disc").bounding_box()["width"] >= 44 and pg.evaluate("[...document.querySelectorAll('.rb, .rb *')].every((e) => e.getBoundingClientRect().right <= innerWidth + 1)")
    set_language(pg, "en")
    _shot(pg, "narrow-en")


def test_a_round_that_waits_says_so_on_its_page_and_can_be_taken_back(pg, tmp_path):
    """FIN-1 C2: until it begins the page says until when - not that runs are starting; *Cancel*, and it is as before."""
    _open(pg, _made(tmp_path))
    pg.wait_for_selector(".rb .rc-run[data-runs='3'][aria-disabled=false]")
    pg.locator(".rb .rb-when-kind").select_option("at")
    pg.locator(".rb .rb-when-time").fill("03:33")
    pg.locator(".rb .rc-run").click()
    pg.wait_for_selector(".rn-answer:has-text('This round waits until')", timeout=60000)
    pg.locator(".rt-none", has_text="It has not begun").wait_for()
    assert "Starting the runs" not in pg.locator(".sw-run").inner_text() and "A round is running" not in pg.locator(".sw-run").inner_text()
    pg.locator(".rb .rb-cancel").click()
    pg.wait_for_function(IDLE, timeout=60000)
    pg.wait_for_selector(".rn-answer:text-is('Round 1')")
    assert not pg.evaluate("window.__svStudy.state().study.history.length")
