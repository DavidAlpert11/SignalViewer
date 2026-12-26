"""GEN (owner, 2026-12-25): a healthy run said "Nothing stands out" beside "12 findings" with red dots. What stands out is one
list: the line over the plots, the strip's pill and marks, the rail's badge and the Checks panel say one number; what else was seen
has a name of its own and is not red. Recordings made by tools/recordings (no flight-log format)."""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_files, pg  # noqa: E402,F401
from test_open_drawn import _drawn  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    import variants
    d = tmp_path_factory.mktemp("one")
    _kind, ok = variants.healthy(0)
    _f, _a, _b, bad, _w = variants.faulty(2)                                    # the engine stops
    for n, df in (("healthy.csv", ok), ("engine.csv", bad)):
        df.iloc[::2].to_csv(d / n, index=False, float_format="%.6f")
    return d


def _open(pg, runs, name):
    import shutil
    shutil.copy(runs / name, os.path.join(pg.env["data"], name))
    _drawn(pg, "short")
    open_files(pg, name, clear=False)
    pg.wait_for_selector(".ov-head .ov-checks", timeout=90000)
    # the check has opened: its first tab, the map, in front
    pg.wait_for_function("(() => { const s = window.__sv.state(), t = s.ws.tabs.find(x => x.id === s.ws.activeTab); return t.check === 'map' && s.ws.tabs.some(x => x.check === 'control'); })()", timeout=90000)
    pg.locator(".run-answer[data-step=map]").wait_for(timeout=60000)
    pg.evaluate("window.__sv.setState({ panel: 'log', panelChosen: true })")
    pg.wait_for_selector(".checks[data-checks-ready='1']", timeout=60000)


def test_a_healthy_run_is_said_healthy_everywhere(pg, runs):
    _open(pg, runs, "healthy.csv")
    assert "Nothing stands out" in pg.locator(".run-answer").inner_text()
    pill = pg.locator(".ov-head .ov-checks")
    assert pill.get_attribute("data-found") == "0" and "none unusual" in pill.inner_text() and "quiet" in pill.get_attribute("class")
    assert pg.locator(".ov-flag").count() > 0 and pg.locator(".ov-flag.bad").count() == 0
    assert pg.locator(".rail [data-testid=checks-mark]").count() == 0
    said = pg.locator(".checks").inner_text()
    assert "Nothing stands out" in said and "finding" not in pg.inner_text("[data-testid=checks-verdict]") and pg.locator(".card[data-finding]").count() == 0


def test_what_stands_out_is_one_number_everywhere(pg, runs):
    _open(pg, runs, "engine.csv")
    n = int(pg.locator(".ov-head .ov-checks").get_attribute("data-found"))
    word = "1 finding" if n == 1 else f"{n} findings"
    assert n >= 1 and word in pg.inner_text(".ov-head .ov-checks") and word in pg.inner_text("[data-testid=checks-verdict]")
    assert pg.inner_text(".rail [data-testid=checks-mark]") == str(n) and pg.locator(".card[data-finding]").count() == n
    marked = pg.evaluate("[...document.querySelectorAll('.ov-flag')].reduce((s, x) => s + Number(x.dataset.n), 0)")
    assert marked == n, (marked, n)
    first = pg.locator(".card[data-finding] .chk-go").first.inner_text()
    assert "thrust" in first and "thrust" in pg.locator(".run-answer").inner_text()
