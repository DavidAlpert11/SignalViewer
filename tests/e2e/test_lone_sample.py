"""RB-1 (CLAUDE.md: no point is ever left out of a picture): a sample with no drawn neighbour - a one-row file, one
valid value inside a dropout, finite values beside infinite ones - has no line segment; the plot was an empty grid
while the bar said "Every sample shown". It is drawn as a marker: checked in the pixels of the plot's canvas."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_files, pg, settled  # noqa: E402,F401

COLOR = (240, 123, 63)                      # the line's colour (#F07B3F): pixels of it are counted

INK = """([r0, g0, b0]) => {
  const cv = document.querySelector('.grid .plot-canvas canvas');
  const d = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data;
  let n = 0;
  for (let i = 0; i < d.length; i += 4)
    if (d[i + 3] > 120 && Math.abs(d[i] - r0) < 40 && Math.abs(d[i + 1] - g0) < 40 && Math.abs(d[i + 2] - b0) < 40) n++;
  return n;
}"""

FILES = {
    "rb1_one_row.csv": "Time,A\n1.5,7\n",
    "rb1_dropout.csv": "Time,A\n" + "".join(f"{i * 0.1:.1f},{'50' if i == 50 else 'nan'}\n" for i in range(100)),
    "rb1_inf.csv": "Time,A\n0,1\n1,inf\n2,-inf\n3,inf\n4,2\n",
}


def _plot(pg, name):
    for n, text in FILES.items():
        with open(os.path.join(pg.env["data"], n), "wb") as f:
            f.write(text.encode())
    open_files(pg, name)
    pg.evaluate("""() => { const st = window.__sv.state(); const y = st.runs[st.runs.length - 1].signals.find((s) => s.name === 'A');
        st.commit((ws) => { ws.tabs[0].plots[0].signals = [{ sig: y.id, color: '#F07B3F', width: 1.5, scale: 1, offset: 0 }]; return ws; }); }""")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    settled(pg)
    pg.wait_for_selector(".grid .plot-canvas canvas", timeout=15000)


@pytest.mark.parametrize("name", list(FILES))
def test_a_sample_with_no_neighbour_is_drawn(pg, name):
    _plot(pg, name)
    assert pg.evaluate(f"(c) => ({INK})(c)", list(COLOR)) > 8, f"{name}: the lone sample is not drawn"


def test_infinite_values_are_said_on_the_plot(pg):
    _plot(pg, "rb1_inf.csv")
    assert "3 infinite values are not drawn" in pg.locator("[data-testid=plot-infinite]").inner_text()
    _plot(pg, "rb1_one_row.csv")
    assert pg.locator("[data-testid=plot-infinite]").count() == 0
