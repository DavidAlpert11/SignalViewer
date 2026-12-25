"""The top of Results and Data (docs/dev/reviews/sf/top_of_results.md): by its state, in English and Hebrew at 1440 x 900 - five rows at
most above the picture, none of them wraps or is cut, the picture is whole, and what is wrong is in sight."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import limit  # noqa: E402
from test_features import env, goto_folder, pg  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _close_studies, _idle, _open_table, _step, _to_sweeps  # noqa: E402

ROWS = """() => {
  const seen = (e) => e.getClientRects().length > 0 && e.getBoundingClientRect().height > 0;
  const rows = [...document.querySelectorAll('.fr-top, .tp-chips, .fr-answer, .fr-lead, .fr-note')].filter(seen);
  // the lines of text in a row, by where its pieces are: a row that wraps has two
  const lines = (e) => { const r = document.createRange(); r.selectNodeContents(e); const y = [...r.getClientRects()].filter((b) => b.width > 0 && b.height > 0).map((b) => (b.top + b.bottom) / 2).sort((a, b) => a - b);
    return y.reduce((k, v, i) => k + (i && v - y[i - 1] > 11 ? 1 : 0), y.length ? 1 : 0); };
  const op = document.querySelector('.fr-fig .op, .rv-body .op')?.getBoundingClientRect(), fr = document.querySelector('.fr').getBoundingClientRect();
  return { rows: rows.map((e) => ({ of: e.className, lines: lines(e), cut: [...e.querySelectorAll('*'), e].some((x) => seen(x) && x.scrollWidth > x.clientWidth + 1 && x.clientWidth > 0 && getComputedStyle(x).display !== 'inline'),
             out: e.getBoundingClientRect().left < fr.left - 1 || e.getBoundingClientRect().right > fr.right + 1, text: e.innerText })),
    head: document.querySelector('.fr-head').getBoundingClientRect().height, picture: op && [op.height, op.bottom <= innerHeight], amber: document.querySelectorAll('.tp-chips .tp-warn').length, more: document.querySelectorAll('.tp-more').length };
}"""


def _see(pg, state=None, picture=True):
    """Both languages, one after another; the texts of the English rows."""
    said = ""
    for lang in ("he", "en"):
        pg.evaluate("(lang) => window.__sv.setState({ lang })", lang)
        pg.wait_for_function("(d) => document.documentElement.dir === d", arg="rtl" if lang == "he" else "ltr")
        _idle(pg)
        pg.wait_for_timeout(300)
        if state:
            pg.wait_for_selector(f".rv-body[data-state={state}][data-busy='0']")
        got = pg.evaluate(ROWS)
        rows = got["rows"]
        assert 2 <= len(rows) <= 5, (lang, rows)
        assert all(r["lines"] == 1 and not r["cut"] and not r["out"] for r in rows), (lang, rows)
        assert got["head"] <= 175, (lang, got)
        if picture:
            assert got["picture"] and got["picture"][0] >= 380 and got["picture"][1], (lang, got)
        if lang == "he":                                                        # (the owner's words)
            title = pg.locator(".fr-answer").evaluate("e => [e.innerText, !!e.querySelector('bdi:dir(ltr)')]")
            assert not (title[1] and any("\u05d0" <= c <= "\u05ea" for c in title[0])), title       # a sentence reads right to left, whatever word begins it
            assert "עומד" not in " ".join(r["text"] for r in rows), rows
        said = "\n".join(r["text"] for r in rows)
    return "".join(c for c in said if c not in "\u2066\u2067\u2068\u2069")


@pytest.fixture()
def wide(pg):
    pg.set_viewport_size({"width": 1440, "height": 900})
    yield pg
    pg.evaluate("window.__sv.setState({ lang: 'en' })")


def _table(pg, folder, name, text, roles, ask):
    (folder / name).write_text(text)
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, folder, name)
    _step(pg, "roles")
    for c, r in roles.items():
        if pg.locator(f"select[aria-label='Role of {c}']").get_attribute("data-role") != r:
            pg.locator(f"select[aria-label='Role of {c}']").select_option(r)
    pg.evaluate("(q) => window.__svSweeps.ask(q)", ask)


def _results(pg):
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.wait_for_selector(".rv-body")
    pg.wait_for_selector(".rv-body[data-busy='0']")
    _idle(pg)


def test_solid_sensitive_chosen_and_none(wide, tmp_path):
    pg, rows = wide, []
    for a in range(20, 141, 20):
        for d in range(1000, 2251, 250):
            for g in (1, 1.4, 1.8):
                for load in (80, 100, 120):
                    broad = 8 + abs(a - 65) * .28 + abs(d - 1800) / 70 + 9 * abs(g - 1.4) + (1.15 * (load - 100) if load > 100 else 0)
                    lone = 9 + .6 * abs(a - 120) + abs(d - 1250) / 12 + 45 * abs(g - 1.8) + .1 * abs(load - 100)
                    rows.append(f"{a},{d},{g},{load},{min(broad, lone):.3f}\n")
    _table(pg, tmp_path, "two.csv", "azimuth,distance,gain,payload,miss\n" + "".join(rows), {"azimuth": "param", "distance": "param", "gain": "param", "payload": "assume", "miss": "output"},
           {"goal": {"column": "miss", "direction": "min"}, "assumed": {"payload": 100}})
    _results(pg)
    assert "no limit is set" in _see(pg)                                        # never "solid" with nothing to be solid by
    assert pg.locator(".tp-strip").count() == 0                                  # one table, nothing wrong: no second row
    _step(pg, "roles")
    limit(pg, "miss", "<=", 26)
    _results(pg)
    lead = _see(pg, "ok")
    assert "Lowest miss: 9, but sensitive. Solid: " in lead and "beside it meet the limit" in lead and "if payload is 120" in lead, lead
    circled = pg.locator(".rv-both .fr-num").inner_text()
    assert pg.locator(".op text", has_text=circled).count() >= 1                 # the second row's number is a mark in the picture
    pg.locator("[data-act=choose]").click()
    pg.locator(".cho-way").nth(1).click()
    pg.fill(".cho-why .input", "it stays good")
    pg.locator(".cho-ok").click()
    pg.wait_for_selector("[data-testid=sw-chosen]")
    chosen = _see(pg)
    assert 'Why: "it stays good"' in chosen and "★ is lower: 9" in chosen and "if payload is 120" in chosen, chosen
    # the page for the boss says it too (G4)
    pg.locator("[data-act=boss]").click()
    pg.wait_for_selector(".tp-boss-page[data-busy='0']")
    assert "★ is lower: 9" in "".join(c for c in pg.locator(".tp-boss-frame").get_attribute("srcdoc") if c not in "\u2066\u2067\u2068\u2069")
    pg.keyboard.press("Escape")
    # a row ticked moves nothing above it (V5); the neighbours are a column when asked for, sorted by their share (G11)
    pg.locator("[data-act=all]").first.click()
    assert "eighbours" not in pg.locator(".sw-sets-table thead").inner_text()
    pg.locator(".sw-every").click()
    pg.locator(".sw-colpick-btn").click()
    pg.locator(".sw-colpick-pop label", has_text="Neighbours within the limit").locator("input").click()
    pg.keyboard.press("Escape")
    near = pg.locator(".sw-sets-table th", has_text="Neighbours within the limit")
    near.click()
    near.click()
    pg.wait_for_function("/^(\\d+) of \\1$/.test([...document.querySelectorAll('.sw-sets-table tbody tr')][0].lastElementChild.innerText)")
    near.click()
    top = "() => [...document.querySelectorAll('.fr-list .sw-colpick-btn, .fr-list thead, .fr-list tbody tr')].slice(0, 5).map((e) => Math.round(e.getBoundingClientRect().top))"
    was = pg.evaluate(top)
    pg.locator(".sw-sets-table tbody input").nth(1).check()
    pg.wait_for_selector(".sw-ticked-foot")
    assert pg.evaluate(top) == was and "choose" in pg.locator(".sw-sets-table tbody input").nth(1).get_attribute("title")
    pg.locator(".sw-step-btn[data-flow=data]").click()
    assert "combinations meet the limit" in _see(pg, picture=False)
    # setting a limit moves nothing on Columns
    _step(pg, "roles")
    col = "() => [...document.querySelectorAll('.sw-goal-table tr[data-col]')].map((e) => Math.round(e.getBoundingClientRect().top))"
    was = pg.evaluate(col)
    limit(pg, "miss", "<=", 5)
    _idle(pg)
    pg.wait_for_timeout(500)
    assert pg.evaluate(col) == was
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'miss', direction: 'min' }, assumed: { payload: 100 } })")
    _results(pg)
    pg.locator("[data-act=unchoose]").click()
    if pg.locator(".fr-back").count():
        pg.locator(".fr-back").first.click()
    none = _see(pg, "none_holds")
    assert "No combination meets the limit" in none and "The closest is " in none, none


def test_may_be_luck(wide, tmp_path):
    pg = wide
    rows = [f"{a},{b},{10 + (a * 7919 + b * 104729 + 31 * a * b) % 97 / 5}\n" for a in range(1, 8) for b in range(1, 8)]
    _table(pg, tmp_path, "noise.csv", "p,q,miss\n" + "".join(rows), {"p": "param", "q": "param", "miss": "output"}, {"goal": {"column": "miss", "direction": "min"}})
    _results(pg)
    said = _see(pg, "luck")
    assert "luck" in said and "olid" not in said, said


def test_runs_that_did_not_come_back(wide, tmp_path):
    """The program refuses two values of azimuth: how many, at what and why, the best of the others with no star, and that running them
    again would fail the same way."""
    from test_sweeps_results import _study
    pg, folder = wide, tmp_path / "wing"
    _study(folder)
    table, file = folder / "next" / "round_1" / "collected_T1.csv", folder / "wing.svstudy.json"
    head, *rows = table.read_text().splitlines()
    table.write_text("\n".join([head] + [r if int(r.split(",")[0]) < 140 else ",".join([*r.split(",")[:4], "", *r.split(",")[5:7], "failed"]) for r in rows]) + "\n")
    out = folder / "stat" / "wing" / "round_1"                                    # the program's own files of those that came back
    out.mkdir(parents=True)
    for r in (x.split(",") for x in rows):
        if int(r[0]) < 140:
            (out / f"result_{r[5][1:]}.csv").write_text("azimuth,gain,payload,wind,miss\n" + ",".join(r[:5]) + "\n")
    d = json.loads(file.read_text())
    for run in d["history"][0]["proposals"]:
        run["state"] = "failed" if run["values"]["azimuth"] >= 140 else "done"
    file.write_text(json.dumps(d))
    _to_sweeps(pg)
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text="wing.svstudy.json").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-steps")
    _results(pg)
    said = _see(pg, "missing")
    assert "24 of 96 runs did not come back" in said and "○Best of the" in said and "miss 10 at azimuth 60, gain 2" in said and "★" not in said, said
    assert "All 24 at azimuth 140 and 160: " in said and "they will probably fail the same way" in said, said
    assert pg.locator(".op [data-mark=star]").count() == 0


def test_no_combination_has_every_scenario(wide, tmp_path):
    """G2: every run at wind 5 crashed - nothing can be judged, and that is what is said: not "none meets the limit", no best, no star."""
    from test_sweeps_results import _study
    pg, folder = wide, tmp_path / "wing"
    _study(folder)
    table, file = folder / "next" / "round_1" / "collected_T1.csv", folder / "wing.svstudy.json"
    head, *rows = table.read_text().splitlines()
    table.write_text("\n".join([head] + [r if r.split(",")[3] == "0" else ",".join([*r.split(",")[:4], "", *r.split(",")[5:7], "failed"]) for r in rows]) + "\n")
    d = json.loads(file.read_text())
    for run in d["history"][0]["proposals"]:
        run["state"] = "failed" if run["values"]["wind"] else "done"
    file.write_text(json.dumps(d))
    _to_sweeps(pg)
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text="wing.svstudy.json").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-steps")
    _results(pg)
    said = _see(pg, "incomplete")
    assert "No combination has a result at every wind: wind 5 is missing" in said and "Without wind 5, the lowest miss" in said, said
    assert "★" not in said and "none meets" not in said and pg.locator(".op [data-mark=star]").count() == 0
    assert "★" not in pg.locator(".fr-figbar h2").inner_text() and pg.locator(".fr .btn.primary").count() == 1


def test_tables_of_one_scenario_each(wide, tmp_path):
    pg = wide
    for n, k in (("A", 30), ("B", 12)):
        (tmp_path / f"design_{n}.csv").write_text("Kp,wind,over,fuel\n" + "".join(f"{1 + i / 10 + ord(n) / 1000:.3f},{i % 2 * 5},{i},{20 - i / 3 + (n == 'B')}\n" for i in range(k)))
    _to_sweeps(pg)
    _close_studies(pg)
    pg.locator(".sw-welcome .sw-open-any").click()
    goto_folder(pg, str(tmp_path))
    for i, n in enumerate("AB"):
        pg.locator(".dialog .fs-row", has_text=f"design_{n}.csv").click(modifiers=["Control"] if i else [])
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".tp-chip >> nth=1")
    pg.wait_for_function("window.__svSweeps.idle()")
    _step(pg, "roles")
    for c, r in (("Kp", "param"), ("wind", "hold"), ("over", "output"), ("fuel", "output")):
        if pg.locator(f"select[aria-label='Role of {c}']").get_attribute("data-role") != r:
            pg.locator(f"select[aria-label='Role of {c}']").select_option(r)
        pg.wait_for_function("window.__svSweeps.idle()")
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'fuel', direction: 'min' } })")
    limit(pg, "over", "<=", 9)
    _results(pg)
    said = _see(pg, "by_scenario", picture=False)
    assert "Lowest fuel that meets the limit: " in said and " at wind 0, " in said and "where they were measured" in said and "design_A 30, design_B 12" in said, said
    small = pg.locator("[data-testid=sw-small]")
    assert small.locator(".fr-star").count() == 2                                # the best of each wind, in its own cell
    assert pg.locator(".fr-fig .op").evaluate("e => e.getBoundingClientRect().bottom <= innerHeight")


def _rows(*r):
    """(round, az, wind, miss; None: failed), as test_counted.study takes them."""
    return [(k, az, w, m, "done" if m is not None else "failed") for k, az, w, m in r]


# (rows; the study's own; does a round run now; the state, the headline, a line, the black button)
STATES = {
    "never_sent": (_rows((1, 40, 0, 1.), (1, 60, 0, 2.), (1, 80, 0, 9.), (1, 60, 5, 4.)), {"start": {"grid": 3, "scenarios": {"T1": {"wind": [0, 5]}}}}, False,
                   "az 60", "1 of 3 combinations was also run at wind 5"),
    "unmatched": ([(1, 40, 0, 15., "done"), (1, 60, 0, 2., "done"), (2, 80, 0, 1., "unmatched"), (2, 100, 0, 1., "unmatched")], {}, False,
                  "2 of 2 runs came back and did not match what was sent", "Best of those that came back: miss 2 at az 60"),
    "incomplete": (_rows((1, 40, 0, 15.), (1, 60, 0, 2.)), {"start": {"grid": 3, "scenarios": {"T1": {"wind": [0, 5]}}}}, False,
                   "No combination has a result at every wind: wind 5 is missing", "Nothing was run at wind 5 yet"),
    "so_far": ([(1, 40, 0, 15., "done"), (1, 60, 0, 2., "done"), (1, 80, 0, None, "submitted"), (1, 100, 0, None, "submitted")], {}, True,
               "az 60", "So far 2 of 4 runs came back"),
}


@pytest.mark.parametrize("state", list(STATES))
def test_a_best_that_is_not_final_has_no_star(wide, tmp_path, state):
    """The head's states where the best may still change (W9): each says so in its own words, the mark is the empty circle on the page
    and in the picture's title, and one button is the first."""
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
    import pandas as pd
    from test_counted import study
    pg, (rows, own, runs, title, line) = wide, STATES[state]
    winds = any(r[2] for r in rows) or "start" in own
    folder = tmp_path / state
    folder.mkdir()
    study(folder, rows, winds=winds, limits=("miss <= 30",), launcher={"mode": "run", "submit": ["sim", "--az", "{{az}}"], "results": "res"}, **own)
    table, file = pd.read_csv(folder / "next" / "collected_T1.csv"), folder / "t.svstudy.json"      # a file per round, as the app writes them
    for k, x in table.groupby("round"):
        x[x.state != "submitted"].to_csv(folder / "next" / f"round_{k}" / "collected_T1.csv", index=False)
    file.write_text(file.read_text().replace("next/collected_T1.csv", "next/round_*/collected_T1.csv"))
    if runs:
        for f in (folder / "next").glob("round_*/submit.json"):
            f.write_text("{}")
    _to_sweeps(pg)
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text="t.svstudy.json").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-steps")
    _results(pg)
    said = _see(pg, state)
    answer = pg.locator(".fr-answer").inner_text().replace(" ", "").strip()
    assert title in said and line in said and "★" not in said, said
    assert pg.locator(".op [data-mark=star]").count() == 0 and "★" not in pg.locator(".fr-figbar h2").inner_text()
    assert "★" not in pg.locator(".fr").inner_text().replace("around ★", ""), pg.locator(".fr").inner_text()
    assert pg.locator(".tp-warn .btn").count() == 0                              # the headline's own buttons, once
    if state == "never_sent":                                                    # beside each: where it has a result
        assert "wind" in pg.locator("[data-testid=sw-places] .pl-say").first.inner_text()
        part = pg.locator("[data-testid=sw-places] tbody[data-place=part]")      # after the ranked one, with no number and why
        assert part.count() == 2 and all("no rank" in x and "–" in x for x in part.all_inner_texts()), part.all_inner_texts()
    assert pg.locator(".fr .btn.primary").count() == 1, pg.locator(".fr-acts").inner_text()
    # the study's own card, beside its rounds in Run, prints the same head
    from test_sweeps_workspace import _flow, _run_tab
    _flow(pg, "next")
    _run_tab(pg, "rounds")
    card = pg.locator(f"[data-testid=sw-best-run][data-state={state}]")
    card.wait_for()
    assert "★" not in card.inner_text() and card.locator(".card-title").inner_text().replace(" ", "").strip() == answer, card.inner_text()


def test_no_run_has_the_result(wide, tmp_path):
    pg = wide
    _table(pg, tmp_path, "empty.csv", "p,q,miss,time\n" + "".join(f"{a},{b},,{a + b}\n" for a in range(1, 5) for b in range(1, 5)), {"p": "param", "q": "param", "miss": "output", "time": "output"},
           {"goal": {"column": "miss", "direction": "min"}})
    _results(pg)
    assert "No run has a value of miss" in _see(pg, "nothing", picture=False)


# where the ends of a colour key are, from left to right, with the colours beside them
ENDS = """(e) => { const at = (x) => x.getBoundingClientRect(), lo = e.querySelector('[data-end=lo]'), hi = e.querySelector('[data-end=hi]'), bar = e.querySelector('.ramp-bar'),
  stops = getComputedStyle(bar).backgroundImage.match(/rgba?\\([^)]*\\)/g);
  return { order: at(lo).right <= at(bar).left + 1 && at(bar).right <= at(hi).left + 1, lo: lo.innerText, hi: hi.innerText, first: stops[0], last: stops[stops.length - 1], css: getComputedStyle(bar).backgroundImage.slice(0, 40) }; }"""


def test_a_colour_key_says_the_same_in_both_directions(wide, tmp_path):
    """J23: in Hebrew the numbers beside a colour scale changed sides and the colours did not - the key said the opposite of the lines. The
    low end stands beside the low end's colour, in Data's key."""
    pg = wide
    _table(pg, tmp_path, "map.csv", "a,b,miss\n" + "".join(f"{a},{b},{a * 10 + b}\n" for a in range(1, 6) for b in range(1, 6)), {"a": "param", "b": "param", "miss": "output"},
           {"goal": {"column": "miss", "direction": "min"}})
    pg.locator(".sw-step-btn[data-flow=data]").click()
    pg.wait_for_selector(".sw-colour-key")                                       # (no limit: the lines are coloured by the goal)
    seen = {}
    for lang in ("en", "he"):
        pg.evaluate("(lang) => window.__sv.setState({ lang })", lang)
        pg.wait_for_function("(d) => document.documentElement.dir === d", arg="rtl" if lang == "he" else "ltr")
        pg.wait_for_selector(".sw-colour-key .ramp-key")
        got = pg.locator(".sw-colour-key .ramp-key").first.evaluate(ENDS)
        assert got["order"] and float(got["lo"]) == 11 and float(got["hi"]) == 55, (lang, got)
        assert got["first"] == "rgb(68, 1, 84)" and got["last"] == "rgb(253, 231, 37)", got        # dark is low, yellow is high - as the lines are drawn
        seen[lang] = got
    assert seen["en"] == seen["he"]
