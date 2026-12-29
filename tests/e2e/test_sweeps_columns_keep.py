"""SWP-4 (the owner, 2026-12-28: "where columns are added and deleted - is that the place to save the columns?"): *Save
these columns…* and *Load columns…* beside the table's own buttons - the set-ups there are, the columns and their limits
ticked, never how it runs; into a study with columns it asks: replace, or add the missing ones; one Undo."""
import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import limit, new_column, set_kind  # noqa: E402
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_workspace import _field, _to_sweeps  # noqa: E402

NAMES = "[...document.querySelectorAll('.pl-cols tr[data-col]')].map((r) => r.dataset.col).join()"
STUDY = "window.__svStudy.state().study"


def _values(pg, name, text):
    _field(pg, f".pl-cols tr[data-col='{name}'] .pl-text", text)


def _names(pg, want):
    pg.wait_for_function(f"{NAMES} === {want!r}")


def test_save_the_columns_new_study_load_them_and_undo(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector(".bg-begin")
    assert pg.locator(".bg-load-columns").count() == 0                            # none saved yet
    for name, values in (("kp", "1, 2"), ("wind", "0, 5"), ("miss", "")):
        new_column(pg, name)
        if values:
            _values(pg, name, values)
    set_kind(pg, "kp", "param")
    set_kind(pg, "wind", "hold")
    set_kind(pg, "miss", "output")
    limit(pg, "miss", "<=", 30)
    _names(pg, "kp,wind,miss")
    pg.locator(".pl-save-columns").click()
    ticks = pg.locator(".su-setup-part input")
    pg.wait_for_selector(".su-setup-save:enabled")
    assert [ticks.nth(i).is_checked() for i in range(3)] == [True, True, False]   # the columns and their limits, not how it runs
    pg.locator(".su-setup-save").click()
    pg.locator(".savename input").fill("wing columns")
    pg.locator(".dialog:has(.savename) .dialog-foot .btn.primary").click()
    pg.wait_for_selector(".su-setup", state="detached")

    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="New study").click()
    pg.locator(".sw-start-nothing").click()
    pg.locator(".bg-load-columns").click()                                        # one of the ways to begin
    pg.locator(".su-setup .sw-tpl-item[data-setup='wing columns']").click()
    pg.locator(".su-setup-take:enabled").click()                                  # nothing of his to replace: nothing is asked
    _names(pg, "kp,wind,miss")
    assert pg.evaluate(f"{STUDY}.tables[0].constraints") == ["miss <= 30"]
    assert pg.evaluate(f"{STUDY}.search.params.kp.text") == "1, 2" and pg.evaluate(f"{STUDY}.start.scenarios.T1.wind") == [0, 5]
    pg.keyboard.press("Control+z")                                                # one Undo
    pg.wait_for_selector(".bg-begin")

    new_column(pg, "extra")
    _names(pg, "extra")
    pg.locator(".pl-load-columns").click()
    pg.locator(".su-setup .sw-tpl-item[data-setup='wing columns']").click()
    pg.locator(".su-setup-missing:enabled").click()
    _names(pg, "extra,kp,wind,miss")
    assert pg.evaluate(f"{STUDY}.tables[0].constraints") == ["miss <= 30"]
    pg.keyboard.press("Control+z")
    _names(pg, "extra")
    pg.locator(".pl-load-columns").click()
    pg.locator(".su-setup .sw-tpl-item[data-setup='wing columns']").click()
    pg.wait_for_selector(".su-setup-take:enabled")                                # (the file is read first)
    assert pg.locator(".su-setup-take").inner_text() == "Replace my columns"
    pg.locator(".su-setup-take:enabled").click()
    _names(pg, "kp,wind,miss")
    pg.keyboard.press("Control+z")
    _names(pg, "extra")
