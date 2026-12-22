"""
E1: Export recording… - a part of a recording as a new file (TopBar, beside Save; Ctrl+K): the signals on
screen at a chosen rate, as Parquet - and the file opens again in the app with the same signals.
"""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, file_menu, open_files, pg, save_as, sig  # noqa: E402,F401


def test_export_part_at_a_rate_and_open_it_again(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    sig(pg, "Gear").click()
    file_menu(pg, "Export recording…")
    dlg = pg.locator(".xr-dialog")
    dlg.wait_for()
    assert "(2)" in dlg.locator("label", has_text="In the plots on screen").inner_text()
    dlg.locator("label", has_text="One time base at").locator("input[type=radio]").check()
    dlg.locator(".xr-hz").fill("20")
    dlg.locator(".xr-go").click()
    save_as(pg, "part.parquet")
    pg.wait_for_selector(".toast:has-text('part.parquet')")
    out = os.path.join(pg.env["out"], "part.parquet")
    import pandas as pd
    df = pd.read_parquet(out)
    assert list(df.columns) == ["Time", "Speed", "Gear"] and len(df) == 600   # 0 .. 29.95 s at 20 Hz
    assert set(df["Gear"].unique()) <= {0.0, 1.0, 2.0, 3.0, 4.0}                      # held, never between
    assert os.path.exists(os.path.join(pg.env["out"], "part.export.json"))
    # Ctrl+K reaches the same dialog
    pg.keyboard.press("Control+k"); pg.keyboard.type("Export recording"); pg.keyboard.press("Enter")
    pg.locator(".xr-dialog").wait_for()
    pg.keyboard.press("Escape")
    pg.locator(".xr-dialog").wait_for(state="detached")


def test_a_bad_condition_is_reported_before_the_file_is_asked_for(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    file_menu(pg, "Export recording…")
    dlg = pg.locator(".xr-dialog")
    dlg.wait_for()
    dlg.locator("label", has_text="Only where").locator("input[type=radio]").check()
    dlg.locator(".xr-cond").fill("Spd > 12")
    dlg.locator(".xr-go").click()
    pg.wait_for_selector(".toast:has-text('does not have: Spd')")
    assert "Did you mean" in pg.locator(".toast").last.inner_text()
    assert pg.locator(".savename").count() == 0         # no file picker was opened


def test_between_the_cursors_is_always_listed_and_exports_that_span(pg):
    """RW-1.10: *Between the cursors* is in the Time group even before two cursors stand (greyed, with what to do) -
    it was simply absent; with two cursors it is the default and the file holds that span. *Time from 0* is in Time."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    file_menu(pg, "Export recording…")
    dlg = pg.locator(".xr-dialog")
    dlg.wait_for()
    row = dlg.locator(".xr-time-cursors")
    assert row.locator("input").is_disabled() and "two cursors" in row.inner_text()
    assert dlg.locator("fieldset", has_text="All of it").locator(".xr-from0").count() == 1     # inside the Time group
    pg.keyboard.press("Escape")
    dlg.wait_for(state="detached")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 5, t2: 10, active: 1 } })")
    file_menu(pg, "Export recording…")
    dlg.wait_for()
    assert row.locator("input").is_checked() and row.locator(".hint").count() == 0
    dlg.locator(".xr-go").click()
    save_as(pg, "span.csv")
    pg.wait_for_selector(".toast:has-text('span.csv')")
    import pandas as pd
    df = pd.read_csv(os.path.join(pg.env["out"], "span.csv"))
    t = df[df.columns[0]]
    assert 5 - 1e-6 <= t.min() <= 5.06 and 9.94 <= t.max() <= 10 + 1e-6, (t.min(), t.max())
