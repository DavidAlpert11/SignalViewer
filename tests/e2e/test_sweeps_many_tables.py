"""More tables open than the app keeps in memory: each has its goal, its limits and its decision after a restart; the same file again is its own tab."""
import re

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _idle, _to_sweeps  # noqa: E402
from test_sweeps_ready_tables import _close_studies  # noqa: E402

N = 14
ACTIVE = "(() => { const s = window.__svSweeps.state(); return s.studies[s.active]; })()"


def _open(pg, path):
    pg.evaluate("(p) => window.__svSweeps.state().open(p)", str(path))
    _idle(pg)


def test_a_decision_does_not_depend_on_how_many_tables_are_open(pg, tmp_path):
    _to_sweeps(pg)
    _close_studies(pg)
    for k in range(N):
        (tmp_path / f"t{k:02d}.csv").write_text("a,b,y\n" + "".join(f"{a},{b},{a * 2 + b * .5 + k}\n" for a in (1, 2, 3, 4) for b in (1, 2)))
        _open(pg, tmp_path / f"t{k:02d}.csv")
        pg.evaluate("""(k) => { const q = { conditions: [], goals: [{ name: '', combine: 'and', conditions: [], optimize: [{ column: 'y', direction: 'min', weight: 1 }] }], goal: { column: 'y', direction: 'min' },
            chosen: { set: { a: 3, b: 2 }, why: `quieter ${k}` } }; window.__svSweeps.ask(q); }""", k)
        _idle(pg)
    pg.wait_for_function("() => window.__svSweeps.saved()")
    pg.wait_for_timeout(1500)
    pg.reload()
    _to_sweeps(pg)
    pg.wait_for_function(f"() => window.__svSweeps.state().studies.length === {N} || document.querySelector('.sw-last-open, [data-act=last-open]') || [...document.querySelectorAll('button')].some((b) => /last/i.test(b.innerText))")
    if pg.evaluate("window.__svSweeps.state().studies.length") < N:
        pg.locator("button", has_text=re.compile("last", re.I)).first.click()
    pg.wait_for_function(f"() => window.__svSweeps.state().studies.length === {N} && !window.__svSweeps.state().restoring", timeout=60000)
    for k in range(N):
        pg.locator(".sw-pills .sw-tbl-pill", has_text=f"t{k:02d}").click()
        pg.wait_for_function(f"(k) => {ACTIVE}.name.startsWith(k)", arg=f"t{k:02d}")
        _idle(pg)
        pg.locator(".sw-step-btn[data-flow=results]").click()
        pg.wait_for_function("(why) => { const x = document.querySelector('.sw-flow[data-flow=results]'); return x && x.innerText.includes(why) && x.innerText.includes('✓'); }", arg=f'"quieter {k}"')
        said = pg.locator(".sw-flow[data-flow=results]").inner_text()
        assert f"y {7 + k}" in plain(said) and "no longer open" not in said, said[:600]
    # the same file again: its tab, and all that was decided there
    _open(pg, tmp_path / "t00.csv")
    assert pg.evaluate("window.__svSweeps.state().studies.length") == N and pg.evaluate(f"{ACTIVE}.question.chosen.why") == "quieter 0"
    pg.wait_for_function("() => document.querySelector('.sw-flow[data-flow=results]').innerText.includes('quieter 0')")
    _close_studies(pg)
