"""The needle (owner, 2026-11-17: "in analysis it is critical to see every point - a skip can hide the problem";
CLAUDE.md: no point is ever left out of a picture). One run far out among 200,000 must be drawn - in the pixels -
in the Sweeps parallel plot above the cap (Data: a table with no parameter yet, and a line per run; density: the default), and one sample
far out among 300,000 in the pixels of a time plot (ACCURACY row 11). What the other views are sent (X-Y, 3D, map track, error traces,
envelope) is checked in backend/tests/test_needle.py."""
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_files, pg, settled  # noqa: E402,F401
from test_sweeps_big_table import _big_table, _cap  # noqa: E402
from test_sweeps_flow import _idle, _open_table, _step, _tab  # noqa: E402
from columns_ui import set_kind  # noqa: E402

NEEDLE_ROW, NEEDLE = 123_457, 40.0          # every other run's error is below ~20


# ink in the top of the plot near the error axis (the last axis), left of its tick labels: only a run with an error
# near the top of the axis passes there
INK = """() => {
  const cv = document.querySelector('.pp canvas'), names = [...document.querySelectorAll('.pp-axis-name')];
  const ax = names.find((b) => b.textContent.trim() === 'error');
  const r = cv.getBoundingClientRect(), a = ax.getBoundingClientRect(), dpr = cv.width / r.width;
  const xa = a.left + a.width / 2 - r.left;
  const x0 = Math.round((xa - 120) * dpr), x1 = Math.round((xa - 40) * dpr), y0 = Math.round(40 * dpr), y1 = Math.round(90 * dpr);
  const d = cv.getContext('2d').getImageData(x0, y0, x1 - x0, y1 - y0).data;
  let ink = 0;
  for (let i = 3; i < d.length; i += 4) if (d[i] > 40) ink++;
  return ink;
}"""


def _needle_table(folder):
    df = _big_table(folder)
    df.loc[NEEDLE_ROW, "error"] = NEEDLE
    df.to_csv(os.path.join(folder, "big_sweep.csv"), index=False)


def _drawn(pg):
    pg.wait_for_selector(".pp canvas[data-density='1']", timeout=60000)
    pg.wait_for_function("document.querySelector('.sw-count[data-exact=\"1\"]') && document.querySelector('.pp canvas').dataset.drawing === '0'",
                         timeout=60000)


def _no_parameter(pg):
    """The table as it is before any column is chosen: every input an output."""
    _step(pg, "roles")
    for c in ("gain", "rate"):
        set_kind(pg, f"{c}", "output")
        pg.wait_for_function(f"document.querySelector(\".sw-goal-table tr[data-col='{c}'][data-role='output']\")")
    _step(pg, "raw")


def test_the_needle_is_drawn_with_no_parameter_and_a_line_per_run(pg, tmp_path):
    _needle_table(tmp_path)
    _cap(pg, "50,000", "Every run (density)")
    _open_table(pg, tmp_path, "big_sweep.csv")
    _tab(pg, "runs")
    _idle(pg)
    _drawn(pg)
    assert pg.evaluate(INK) > 20, "the needle is not drawn with a line per run"
    assert "200,000 of 200,000" in pg.locator(".sw-plotbar .sw-count").inner_text()
    assert pg.locator(".sw-density").count() == 1                                  # said what the shades are
    _no_parameter(pg)
    _drawn(pg)
    assert pg.evaluate(INK) > 20, "the needle is not drawn for a table with no parameter"
    assert "200,000 of 200,000" in pg.locator(".sw-plotbar .sw-count").inner_text()
    # the table under the plot has it: sorted, the largest first
    for _ in range(2):
        pg.locator(".sw-raw th", has_text="error").click()
    pg.wait_for_function("document.querySelector('.sw-raw tbody tr td:last-child').innerText === '40'")


def test_a_sample_is_a_choice_and_is_said(pg, tmp_path):
    """Settings: above the cap, a sample instead - said under the plot (a rare run may be missing from it)."""
    _big_table(tmp_path)
    _cap(pg, "50,000", "A sample")
    _open_table(pg, tmp_path, "big_sweep.csv")
    _tab(pg, "runs")
    pg.wait_for_selector(".sw-sampled:has-text('Drawing 50,000 of 200,000 runs')")
    assert pg.locator(".pp canvas").get_attribute("data-density") == "0"


# the coloured pixels (the line's; the grid and the axes are grey) of the upper half of the time plot's drawing area: the recording's noise
# lies in its lowest twentieth, so only the spike reaches up there. Where they are, as parts of the area's width
HIGH = """() => {
  const cv = document.querySelector('.plot canvas'), over = document.querySelector('.plot .u-over').getBoundingClientRect(), r = cv.getBoundingClientRect();
  const k = cv.width / r.width, x0 = Math.round((over.left - r.left) * k), y0 = Math.round((over.top - r.top) * k);
  const w = Math.round(over.width * k), h = Math.round(over.height * k / 2), d = cv.getContext('2d').getImageData(x0, y0, w, h).data, at = [];
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 100 && Math.max(d[i], d[i + 1], d[i + 2]) - Math.min(d[i], d[i + 1], d[i + 2]) > 60) at.push((i / 4 % w) / w);
  return at;
}"""


def test_one_sample_far_out_is_drawn_on_a_time_plot(pg):
    n, at = 300_000, 173_456
    y = np.random.default_rng(1).uniform(-1, 1, n)
    y[at] = 40.0
    np.savetxt(os.path.join(pg.env["data"], "needle_time.csv"), np.column_stack([np.arange(n) * .001, y]), delimiter=",", header="Time,v", comments="", fmt="%.6g")
    open_files(pg, "needle_time.csv")
    pg.evaluate("""(() => { const s = window.__sv.state(), sig = s.runs.find((r) => r.name.startsWith('needle_time')).signals[0].id;
      s.commit((ws) => { ws.tabs.find((t) => t.id === ws.activeTab).plots[0].signals = [{ sig, color: '#e03030', width: 1.5, scale: 1, offset: 0 }]; return ws; }); })()""")
    pg.wait_for_selector(".plot .u-over")
    settled(pg)
    pg.wait_for_function(f"({HIGH})().length > 20", timeout=30000)
    seen = pg.evaluate(HIGH)
    assert all(abs(x - at / n) < .01 for x in seen), (min(seen), max(seen), at / n)    # the spike, at its moment
