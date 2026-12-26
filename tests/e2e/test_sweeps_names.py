"""A column by any name a person's table has - a space, a unit in brackets, a `#`: renamed in Columns in the middle of a study, its limit and the
goal go with it (the page said the condition "cannot be read", HTTP 500); a table whose header has such names is asked the same."""
import json
import os
import pathlib
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _idle, _open_table, _step, _to_sweeps  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for p in (os.path.join(ROOT, "backend"), os.path.join(ROOT, "backend", "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)


def _plain(x):
    return "".join(c for c in x if c not in "\u2066\u2067\u2068\u2069")


def test_a_renamed_result_keeps_its_limit_and_goal(pg):
    from test_counted import study
    folder = pathlib.Path(pg.env["out"]) / "names"
    folder.mkdir(parents=True, exist_ok=True)
    study(folder, [(1, a, w, 20 + abs(a - 40) / 2 + w, "done") for a in (0, 20, 40, 60, 80) for w in (0, 5)])
    (folder / "next" / "round_1" / "collected_T1.csv").write_bytes((folder / "next" / "collected_T1.csv").read_bytes())
    f = folder / "t.svstudy.json"
    d = json.loads(f.read_text())
    d["tables"][0]["paths"] = ["next/round_*/collected_T1.csv"]
    f.write_text(json.dumps(d))
    bad = []
    pg.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 and "/api/sweep" in r.url else None)
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", str(folder / "t.svstudy.json"))
    pg.wait_for_function("window.__svStudy.state().result?.rows.length > 0")
    pg.wait_for_selector(".sw-study-wrap")
    pg.wait_for_function("window.__svSweeps.idle()")
    pg.locator(".sw-step-btn[data-flow=columns]").click()
    pg.wait_for_selector("tr[data-col='miss'] .sw-col-name input")
    pg.wait_for_timeout(800)                                 # (the page of a study just opened settles)
    for old, new in (("miss", "miss distance #2 [m]"), ("az", "azimuth (deg)")):
        box = pg.locator(f"tr[data-col='{old}'] .sw-col-name input").first
        box.fill(new)
        box.press("Enter")
        pg.wait_for_selector(f"tr[data-col='{new}']")
    pg.wait_for_function("window.__svStudy.state().study.tables[0].constraints[0] === 'col(\"miss distance #2 [m]\") < 40'")
    pg.wait_for_function("window.__svStudy.state().result?.counts.feasible === 3")
    assert "40" in pg.locator("tr[data-col='miss distance #2 [m]']").inner_text() + " ".join(x.input_value() for x in pg.locator("tr[data-col='miss distance #2 [m]'] input").all())
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_function("(() => { const x = (document.querySelector('.sw-study-wrap')?.innerText || '').replace(/[\\u2066-\\u2069]/g, ''); return x.includes('between two that ran') || x.includes('cannot be read'); })()", timeout=30000)      # (the round is made: "Reading the table..." till then)
    run = _plain(pg.locator(".sw-study-wrap").inner_text())
    assert "cannot be read" not in run and "around the 3 best" in run and "azimuth (deg) between two that ran" in run, run
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.wait_for_selector(".sw-open-whole, .fr")
    if pg.locator(".sw-open-whole").count():
        pg.locator(".sw-open-whole").click()
    # the runs' table has the study's names of now, before any other round: the limit and the goal are under them
    pg.wait_for_function("(document.querySelector('.fr')?.innerText || '').replace(/[\\u2066-\\u2069]/g, '').includes('miss distance #2 [m] 25')")
    text = _plain(pg.locator(".fr").inner_text())
    assert "azimuth (deg) 40" in text and "miss distance #2 [m] < 40" in text and "col(" not in text, text
    assert not bad, bad


def test_a_table_with_such_a_header(pg, tmp_path):
    a, m = "gain [%]", "miss distance (worst) #1"
    (tmp_path / "own.csv").write_text(f"{a},{m}\n" + "".join(f"{g},{10 + abs(g - 3)}\n" for g in range(1, 7)))
    bad = []
    pg.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 and "/api/sweep" in r.url else None)
    _to_sweeps(pg)
    _open_table(pg, str(tmp_path), "own.csv")
    q = {"column": m, "op": "<=", "value": 11, "mode": "all"}
    pg.evaluate("([q, m]) => window.__svSweeps.ask({conditions: [q], goals: [{name: '', combine: 'and', conditions: [q], optimize: [{column: m, direction: 'min', weight: 1}]}], goal: {column: m, direction: 'min'}})", [q, m])
    _idle(pg)
    _step(pg, "results")
    pg.wait_for_function("(document.querySelector('.fr')?.innerText || '').replace(/[\\u2066-\\u2069]/g, '').includes('gain [%] 3')")
    assert f"{m} 10" in _plain(pg.locator(".fr").inner_text()) and not bad, json.dumps(bad)
