"""SX3 (owner, 2026-12-13: "a hyper-parameter - not sure whether A or B, and for EACH the best set of the others"):
design choices nested to any depth. A table brought from outside with `kp` empty on the LQR rows and `fa` / `fb` empty
outside their filter is recognised by itself in Columns (Find in the table -> Use them), and Results shows the tree:
each branch its best set, the best child of each level, the price of the others."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import part  # noqa: E402
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_flow import _open_table, _panel  # noqa: E402
from test_sweeps_workspace import _flow  # noqa: E402


def tree_csv(folder):
    rows = ["controller,kp,filter_type,fa,fb,q,wind,err,over"]
    for wind in (0, 5):
        for kp in (1, 2):
            for fa in (0.1, 0.2):
                rows.append(f"PID,{kp},A,{fa},,,{wind},{3 - kp + fa + wind * 0.1:.3f},{kp * 2.0}")
            for fb in (1, 3):
                rows.append(f"PID,{kp},B,,{fb},,{wind},{2.5 - kp * 0.5 + fb * 0.1 + wind * 0.1:.3f},{kp * 2.0}")
        for q in (10, 20, 30):
            rows.append(f"LQR,,-,,,{q},{wind},{q / 10 + wind * 0.2:.3f},1")
    (folder / "controllers.csv").write_bytes(("\n".join(rows) + "\n").encode())


def _setup(pg, tmp_path):
    tree_csv(tmp_path)
    _open_table(pg, tmp_path, "controllers.csv")
    pg.wait_for_function("window.__svSweeps.idle()", timeout=30000)
    _flow(pg, "columns")
    for c in ("controller", "filter_type", "kp", "fa", "fb", "q"):           # the guess may differ: say what they are
        pg.locator(f"select[aria-label='Role of {c}']").select_option("param")
    pg.locator("select[aria-label='Role of wind']").select_option("hold")
    pg.wait_for_function("document.querySelector('.sw-opt-found code')?.innerText === 'controller: PID (kp, filter_type: A (fa) / B (fb)) / LQR (q)'")     # SX8: said by itself, on the page
    pg.locator(".sw-opt-found [data-answer=yes]").click()
    pg.wait_for_selector(".sw-opt-found", state="detached")
    part(pg, "options")
    pg.wait_for_selector(".sw-opt-level[data-option=controller] .sw-opt-level[data-option=filter_type]")
    # the option columns show their role as Option (compare)
    assert pg.locator("select[aria-label='Role of controller'][data-role='option']").count() == 1
    assert pg.locator("select[aria-label='Role of filter_type'][data-role='option']").count() == 1


def test_options_recognised_and_answered_branch_by_branch(pg, tmp_path):
    pg.set_viewport_size({"width": 1600, "height": 900})
    _setup(pg, tmp_path)
    shots = os.environ.get("SV_SHOTS")
    if shots:
        pg.screenshot(path=os.path.join(shots, "sx3_columns_en.png"))
    _flow(pg, "columns")
    # the goal: err, smaller is better (through the store - the Goal step's own controls are tested elsewhere)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'err', direction: 'min' } })")
    _flow(pg, "results")
    _panel(pg, "The design choices, compared")
    tree = pg.locator("[data-testid=sw-options-tree]")
    tree.wait_for()
    pg.wait_for_selector("[data-testid=sw-options-tree] li[data-branch='controller=PID / filter_type=A'] .sw-opt-goal")
    a = pg.locator("li[data-branch='controller=PID / filter_type=A']")
    assert a.locator(".sw-opt-goal").inner_text() == "1.6"
    assert "kp=2, fa=0.1" in a.locator(".sw-opt-set").inner_text()
    lqr = pg.locator("li[data-branch='controller=LQR']")
    assert lqr.locator(".sw-opt-goal").inner_text() == "2"
    assert "q=10" in lqr.locator(".sw-opt-set").inner_text() and "kp" not in lqr.locator(".sw-opt-set").inner_text()
    assert "against PID" in lqr.inner_text()
    if shots:
        tree.scroll_into_view_if_needed()
        pg.screenshot(path=os.path.join(shots, "sx3_results_en.png"))
        set_language(pg, "he")
        pg.wait_for_timeout(500)
        tree.scroll_into_view_if_needed()
        pg.screenshot(path=os.path.join(shots, "sx3_results_he.png"))
        _flow(pg, "columns")
        pg.screenshot(path=os.path.join(shots, "sx3_columns_he.png"))


def test_a_suggestion_waits_on_the_page_and_no_takes_it_away(pg, tmp_path):
    """What the app found by itself is a line of the page, not of a menu's part; *No* is an answer: it does not come
    back, and *Find in the table* still finds it."""
    tree_csv(tmp_path)
    _open_table(pg, tmp_path, "controllers.csv")
    _flow(pg, "columns")
    for c in ("controller", "filter_type", "kp", "fa", "fb", "q"):
        pg.locator(f"select[aria-label='Role of {c}']").select_option("param")
    line = pg.locator(".ec-page .sw-opt-found")
    line.wait_for()
    if os.environ.get("SV_SHOTS"):
        for lang in ("he", "en"):
            set_language(pg, lang)
            pg.wait_for_timeout(500)
            pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], f"found_{lang}.png"))
    line.locator("[data-answer=no]").click()
    pg.wait_for_selector(".sw-opt-found", state="detached")
    _flow(pg, "results")
    _flow(pg, "columns")
    pg.wait_for_timeout(1200)
    assert pg.locator(".sw-opt-found").count() == 0
    part(pg, "options").locator("button", has_text="Find in the table").click()
    pg.locator(".sw-opt-looked code").wait_for()
