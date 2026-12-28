"""HIP-1: the parallel plot as a page, as HiPlot - the page alone (no app), opened from the disk: values under the pointer, the table,
Keep / Exclude / Restore, axes moved / reversed / log, the CSV, a link with the state, and the needle."""
import csv
import io
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from app import sweep_report  # noqa: E402

N = 400


def runs():
    g = np.random.default_rng(1)
    df = pd.DataFrame({"kp": np.repeat(np.arange(1, 5), N // 4) / 10, "tau": 10 ** g.uniform(-4, 2, N), "terrain": np.tile(["sea", "hill"], N // 2),
                       "miss": g.uniform(1, 9, N), "time": g.uniform(20, 30, N)})
    df.loc[123, "miss"] = 500.0                                   # the needle
    df.loc[7, "tau"] = np.nan
    return df


@pytest.fixture()
def opened(browser, tmp_path):
    f = tmp_path / "runs.html"
    f.write_text(sweep_report.table_page(runs(), N, {"axes": ["kp", "tau", "terrain", "miss", "time"], "title": "runs.csv"}), encoding="utf-8")
    ctx = browser.new_context(viewport={"width": 1200, "height": 1000}, accept_downloads=True)
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(f.as_uri())
    ready(pg)
    yield pg
    assert not errors, errors
    ctx.close()


def ready(pg):
    pg.wait_for_function("window.__svPlotPage && document.getElementById('cv').dataset.drawing === '0'")


def state(pg):
    return pg.evaluate("window.__svPlotPage.state()")


def kept(pg):
    return pg.evaluate("window.__svPlotPage.kept()")


def at(pg, name, row):
    """A line's place on an axis, on the screen."""
    b = pg.locator("#cv").bounding_box()
    x, y = pg.evaluate("([n, i]) => window.__svPlotPage.at(n, i)", [name, row])
    return b["x"] + x, b["y"] + y


def drag(pg, name, f0, f1):
    """A range on an axis, from f0 to f1 of its height (0: its top)."""
    pg.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")       # (a table that grew brings a scroll bar, and the plot its new width)
    ready(pg)
    pg.locator("#cv").scroll_into_view_if_needed()                          # (a press on *Show all* under the table scrolls to it, where the page is longer)
    b = pg.locator("#cv").bounding_box()
    x = at(pg, name, 0)[0]
    pg.mouse.move(x, b["y"] + 40 + 346 * f0); pg.mouse.down(); pg.mouse.move(x, b["y"] + 40 + 346 * f1, steps=4); pg.mouse.up()
    ready(pg)


def axis_menu(pg, name, act):
    pg.locator(f".ax[data-col={name}] .mn").click()
    pg.locator(f"#menu button[data-act='#{act}']").click()
    ready(pg)


def test_the_needle_is_drawn_told_and_marked(opened):
    pg, df = opened, runs()
    x0, y0 = at(pg, "terrain", 123)
    x1, y1 = at(pg, "miss", 123)
    x, y = x0 + (x1 - x0) * .9, y0 + (y1 - y0) * .9
    pg.mouse.move(x, y)
    pg.wait_for_selector("#tip:visible")
    tip = pg.locator("#tip").inner_text()
    assert "#123" in tip and "500" in tip and df.terrain[123] in tip
    pg.mouse.click(x, y)                                       # a press marks it; in the table too
    assert state(pg)["p"] == 123 and pg.locator("#tb tr.pin").get_attribute("data-i") == "123"
    pg.keyboard.press("Escape")
    assert state(pg)["p"] == -1


def test_keep_exclude_step_back_restore(opened):
    pg, df = opened, runs()
    assert pg.locator("#keep").is_disabled() and not pg.locator("#restore").is_visible()
    drag(pg, "miss", 0, .5)                                    # the upper half of 1 .. 500: the needle alone
    assert kept(pg) == [123] and "1 of 400" in pg.locator("#count").inner_text()
    pg.click("#exclude"); ready(pg)
    assert 123 not in kept(pg) and len(kept(pg)) == N - 1 and state(pg)["f"] == {}
    drag(pg, "miss", 0, .5)                                    # the axis fits what is left: the half is now of 1 .. 9
    lo = state(pg)["f"]["miss"][0][0]
    rest = df.drop(123)
    assert 4 < lo < 6 and sorted(kept(pg)) == rest.index[rest.miss >= lo].tolist()
    pg.click("#keep"); ready(pg)
    two = sorted(kept(pg))
    assert two == rest.index[rest.miss >= lo].tolist() and "(2)" in pg.locator("#restore").inner_text()
    pg.click("#back"); ready(pg)
    assert len(kept(pg)) == N - 1
    pg.click("#restore"); ready(pg)
    assert len(kept(pg)) == N and not pg.locator("#restore").is_visible()


def test_axes_moved_reversed_and_log(opened):
    pg, df = opened, runs()
    # a drag of a name moves its axis - and is no press on it
    a, b = pg.locator(".ax[data-col=time] .nm").bounding_box(), at(pg, "kp", 0)
    pg.mouse.move(a["x"] + 10, a["y"] + 8); pg.mouse.down(); pg.mouse.move(b[0], a["y"] + 8, steps=6); pg.mouse.up(); ready(pg)
    assert state(pg)["a"] == ["time", "kp", "tau", "terrain", "miss"] and state(pg)["c"] == "#holds"
    axis_menu(pg, "time", "right")
    assert state(pg)["a"][:2] == ["kp", "time"]
    hi, lo = int(df.kp.idxmax()), int(df.kp.idxmin())
    assert at(pg, "kp", hi)[1] < at(pg, "kp", lo)[1]
    axis_menu(pg, "kp", "reverse")
    assert at(pg, "kp", hi)[1] > at(pg, "kp", lo)[1]
    axis_menu(pg, "tau", "log")
    t, span = np.log10(df.tau), np.log10(df.tau.max()) - np.log10(df.tau.min())
    y = [at(pg, "tau", i)[1] for i in (int(t.idxmin()), 50, int(t.idxmax()))]
    assert (y[0] - y[1]) / (y[0] - y[2]) == pytest.approx((t[50] - t.min()) / span, abs=.01)
    assert at(pg, "tau", 7)[1] > y[0] + 10                      # a missing value has its own place, under the axis
    # a range on the log axis and on the reversed one keeps what is seen in it
    drag(pg, "tau", 0, .5)
    f = state(pg)["f"]["tau"][0]
    assert f[0] == pytest.approx(10 ** ((t.max() + t.min()) / 2), rel=.05) and sorted(kept(pg)) == df.index[df.tau.between(*f)].tolist()
    axis_menu(pg, "tau", "clearAxis")
    drag(pg, "kp", 0, .2)
    assert set(df.kp[kept(pg)]) == {.1}
    pg.locator(".ax[data-col=terrain] .mn").click()
    assert pg.locator("#menu button[data-act='#log']").count() == 0      # words have no log scale


def test_the_table_and_the_csv_hold_what_was_kept(opened):
    pg, df = opened, runs()
    assert pg.locator("#tb tbody tr").count() == 200 and "200 of 400" in pg.locator("#rowsN").inner_text()   # a list that is cut says so
    pg.click("#more")
    assert pg.locator("#tb tbody tr").count() == N and not pg.locator("#more").is_visible()
    drag(pg, "terrain", 0, .5)
    pg.wait_for_function("window.__svPlotPage.kept().length === 200")
    word = df.terrain[kept(pg)[0]]
    assert sorted(kept(pg)) == df.index[df.terrain == word].tolist() and word in pg.locator("#chips").inner_text()
    pg.locator("#tb th", has_text="tau").click(); pg.locator("#tb th", has_text="tau").click()
    want = df[df.terrain == word].sort_values("tau", ascending=False, na_position="last")
    assert kept(pg) == want.index.tolist()                      # largest first, the missing one last
    with pg.expect_download() as d:
        pg.click("#csv")
    assert d.value.suggested_filename == "runs_kept.csv"
    rows = list(csv.reader(io.StringIO(open(d.value.path(), encoding="utf-8-sig", newline="").read())))
    assert rows[0] == ["Run", "kp", "tau", "terrain", "miss", "time"]
    assert [int(r[0]) for r in rows[1:]] == want.index.tolist()
    assert [r[2] and float(r[2]) for r in rows[1:]] == ["" if v != v else v for v in want.tau]              # every digit
    # a row under the pointer is its line
    pg.locator("#tb tbody tr").nth(3).hover()
    assert pg.locator("#tb tr.at").count() == 1


def test_a_link_opens_it_as_it_was(opened):
    pg = opened
    drag(pg, "miss", 0, .5); pg.click("#exclude"); ready(pg)
    axis_menu(pg, "tau", "log"); axis_menu(pg, "kp", "reverse"); axis_menu(pg, "miss", "left"); axis_menu(pg, "time", "colour")
    drag(pg, "time", .2, .6)
    pg.locator("#tb th", has_text="miss").click()
    pg.click("#zin"); ready(pg)
    was, rows = state(pg), kept(pg)
    link = pg.evaluate("window.__svPlotPage.link()")
    pg.wait_for_function("l => location.href === l", arg=link)   # the address follows what is done
    other = pg.context.new_page()
    other.goto(link); ready(other)
    assert state(other) == was and kept(other) == rows and 0 < len(rows) < N - 1
    # an address that is broken, or of another table, opens the page as it was made
    base = link.split("#")[0]
    for bad in ("#s=%7Bnot", "#s=" + "%7B%22a%22%3A%5B%22nothere%22%5D%2C%22f%22%3A%7B%22__proto__%22%3A%5B%5B1%2C2%5D%5D%7D%2C%22p%22%3A1e9%7D"):
        p2 = pg.context.new_page()
        p2.goto(base + bad); ready(p2)
        assert len(kept(p2)) == N and state(p2)["a"] == ["kp", "tau", "terrain", "miss", "time"]


def test_in_hebrew(browser, tmp_path):
    f = tmp_path / "he.html"
    f.write_text(sweep_report.table_page(runs().assign(miss=lambda d: -d.miss), N, {"axes": ["kp", "miss", "time"], "lang": "he", "title": "ריצות",
                                                                                      "labels": {"#keep": "להשאיר", "kp": "a long name of an axis"}}), encoding="utf-8")
    pg = browser.new_page(viewport={"width": 1000, "height": 900})
    pg.goto(f.as_uri()); ready(pg)
    assert pg.evaluate("document.dir") == "rtl" and pg.locator("#keep").inner_text() == "להשאיר"
    assert at(pg, "kp", 0)[0] < at(pg, "time", 0)[0]
    assert pg.locator("#tb tbody td.n span").nth(2).evaluate("e => getComputedStyle(e).direction") == "ltr"      # -5, not 5-
    first, box = pg.locator(".ax[data-col=kp]").bounding_box(), pg.locator("#wrap").bounding_box()
    assert first["x"] >= box["x"]                                # the first name is not cut by the edge
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
    pg.close()
