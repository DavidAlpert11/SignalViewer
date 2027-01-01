"""
26.U7: a per-signal data-quality summary when a file opens - a note (with Show), a badge on the file,
a mark on its signals, and the dialog listing each signal's missing values, gaps, repeated or backwards
time stamps and rate changes; a clean file says nothing.
"""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import ask, env, open_files, pg, S, sig  # noqa: E402,F401


def _write(folder):
    rows = ["time,Good,Holes,Mode"]
    t = 0.0
    for i in range(600):
        t = i * 0.01 if i < 300 else 3.0 + (i - 300) * 0.1 + (2.0 if i >= 450 else 0)   # 100 Hz, 10 Hz, a 2 s gap
        holes = "" if 100 <= i < 140 else f"{(i % 9) * 0.37:.3f}"
        rows.append(f"{t:.3f},{(i % 5) * 1.3:.2f},{holes},{1 if i < 200 else 2}")
    rows.append(rows[-1])                                         # a repeated last row: a repeated time
    with open(os.path.join(folder, "messy.csv"), "w") as f:
        f.write("\n".join(rows) + "\n")


def test_messy_file_is_summarised(pg):
    _write(pg.env["data"])
    open_files(pg, "messy.csv")
    pg.wait_for_function("(window.__sv.state().toasts || []).some(t => t.text.includes('the data itself has'))", timeout=20000)
    note = S(pg, "s.toasts.find(t => t.text.includes('the data itself has')).text")
    assert "messy.csv" in note and "2 of 3 signals" in note and "missing values (1)" in note and "gaps (2)" in note and "rate changes (2)" in note
    badge = pg.locator(".run-head .dq-badge")
    assert badge.inner_text().strip() == "!"
    assert sig(pg, "Holes").locator(".dq-sig").count() == 1 and sig(pg, "Mode").locator(".dq-sig").count() == 0   # a state: logged on change
    assert "40 samples missing" in sig(pg, "Holes").locator(".dq-sig").get_attribute("title")
    # US-1: the "!" of a signal goes to the place - the signal joins the active plot, the plots zoom to its first gap
    sig(pg, "Good").locator(".dq-sig").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.some(x => x.sig.endsWith('/Good')) && window.__sv.state().cursor.on")
    t1 = S(pg, "s.cursor.t1")
    assert abs(t1 - 17.9) < 0.11, t1                                                  # the 2 s hole after row 449
    r = S(pg, "Object.values(s.ranges)[0]")
    assert r[0] < t1 < r[1] and r[1] - r[0] < 10
    # the whole table of every signal is in the file's menu (the badge and the note open the Checks panel)
    pg.locator(".run-head").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Data quality…").click()
    dlg = pg.locator(".dq-dialog")
    dlg.wait_for()
    text = dlg.inner_text()
    assert "Holes" in text and "40 samples missing" in text and "rate changes from 100 to 10 Hz" in text
    assert "gap(s) with no data" in text and "same time as the one before" in text
    assert "Mode" not in dlg.locator("tbody").inner_text()                           # nothing to say about it
    dlg.locator("button", has_text="Every signal").click()
    assert "Mode" in dlg.locator("tbody").inner_text()
    dlg.locator("tbody button", has_text="Holes").click()                            # plot it
    pg.wait_for_selector(".dq-dialog", state="detached")
    assert any(x["sig"].endswith("/Holes") for x in S(pg, "s.ws.tabs[0].plots[0].signals"))


def _bench(folder):
    """The first-time reviewer's file: 100 Hz, rows 45-48 s missing, a 4-sample spike of +2.5 on Pressure at 30 s."""
    import numpy as np
    rng = np.random.default_rng(1)
    t = np.arange(0, 60, 0.01)
    speed = 20 + 10 * np.tanh(t - 5) - 8 * np.tanh(t - 40) + rng.normal(0, 0.05, t.size)
    temp = 60 + 0.5 * t + 2 * np.sin(t / 3)
    press = 1.0 + 0.1 * np.sin(2 * np.pi * 0.5 * t) + rng.normal(0, 0.005, t.size)
    press[3000:3004] += 2.5
    rows = np.c_[t, speed, temp, press]
    rows = np.r_[rows[:4500], rows[4800:]]
    with open(os.path.join(folder, "bench.csv"), "w") as f:
        f.write("Time,Speed,Temp,Pressure\n" + "\n".join(",".join(f"{x:.5g}" for x in r) for r in rows) + "\n")


def test_one_finding_per_cause_one_door_and_a_card_goes_to_the_place(pg):
    """US-1 (a first-time user's review): one hole in the rows was five cards, a flag and a wrong "frozen sensor?", said
    in six words through five doors; the spike was in no list; a card's name only plotted the signal."""
    _bench(pg.env["data"])
    open_files(pg, "bench.csv")
    pg.wait_for_function("(window.__sv.state().toasts || []).some(t => t.text.includes('the data itself has'))", timeout=20000)
    # the pill, the rail's mark and the panel say one number in one word: the hole (once) and the spike
    pill = pg.locator(".ov-head .ov-checks")
    ask(pg)
    pill.wait_for(timeout=20000)
    pg.wait_for_function("document.querySelector('.ov-head .ov-checks')?.innerText === '2 findings'", timeout=20000)
    assert pg.locator(".rail [data-testid=checks-mark]").inner_text() == "2"
    assert pg.locator(".ov-hint").count() == 0
    # two cursors of the user's, around something else
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: true, t1: 10, t2: 12, active: 1 } })")
    # the note's Show is the same door as the pill and the file's "!": the Checks panel on this file
    pg.locator(".toast", has_text="the data itself has").locator("button", has_text="Show").click()
    panel = pg.locator("aside.log-panel")
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1']", timeout=20000)
    assert panel.locator("[data-testid=checks-verdict]").inner_text() == "2 findings"
    cards = panel.locator("section[data-found=both] .card.warn")
    assert cards.count() == 2, cards.all_inner_texts()
    hole = panel.locator(".card[data-quality]")
    assert hole.count() == 1 and hole.get_attribute("data-quality-n") == "3" and "all 3 signals" in hole.inner_text()
    assert panel.locator(".card[data-flag=gap]").count() == 1 and panel.locator(".card[data-flag=stuck]").count() == 0       # the hole's own card
    spike = panel.locator(".card[data-flag=spike][data-flag-signal=Pressure]")
    assert spike.count() == 1 and "jumped to 3.51 and back" in spike.inner_text()       # the farthest of its four samples: 3.4972, 3.5033, 3.512, 3.5071
    # the spike's name goes there: Pressure joins the active plot, the plots zoom to 30 s, the two cursors stay
    spike.locator(".chk-go").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.some(x => x.sig.endsWith('/Pressure'))")
    r = S(pg, "Object.values(s.ranges)[0]")
    assert r[0] < 30 < r[1] and r[1] - r[0] < 5, r
    assert S(pg, "[s.cursor.t1, s.cursor.t2]") == [10, 12]
    # the hole's card with no pair set: the cursors on its edges
    pg.evaluate("window.__sv.setState({ cursor: { on: false, dual: false, t1: null, t2: null, active: 1 } })")
    hole.locator(".chk-go").click()
    pg.wait_for_function("window.__sv.state().cursor.on && Math.abs(window.__sv.state().cursor.t1 - 44.99) < 0.02")
    r = S(pg, "Object.values(s.ranges)[0]")
    assert r[0] < 44.99 and r[1] > 48, r
    # the file's "!" opens the same panel
    pg.evaluate("window.__sv.setState({ panel: 'data' })")
    pg.wait_for_selector("aside.log-panel", state="detached")
    pg.locator(".run-head .dq-badge").click()
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1']", timeout=20000)


def test_a_clean_file_says_nothing_and_the_menu_opens_the_summary(pg):
    open_files(pg, "run_a.csv")
    pg.wait_for_function("Object.keys(window.__sv.state().quality).length === 1", timeout=20000)
    assert pg.locator(".run-head .dq-badge").count() == 0
    assert S(pg, "s.toasts.filter(t => t.text.includes('findings')).length") == 0
    pg.locator(".run-head").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Data quality…").click()
    assert "Nothing to say" in pg.locator(".dq-dialog").inner_text()
