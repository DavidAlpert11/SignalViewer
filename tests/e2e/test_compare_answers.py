"""CMP-1 on the screen: a press on a signal in Compare shows the two lines and, under them on the same time axis, their difference
with the allowed band and what leaves it in red; three answers; two answers side by side; the two proposals of a tolerance."""
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import goto_folder  # noqa: E402
from test_template_tabs import pg  # noqa: E402,F401

T = np.arange(0, 40, .01)


def write(folder, name, cols):
    p = os.path.join(folder, name)
    np.savetxt(p, np.column_stack([T, *cols.values()]), delimiter=",", header="Time," + ",".join(cols), comments="", fmt="%.6f")
    text = open(p).read().replace("nan", "")
    open(p, "w").write(text)
    return p


@pytest.fixture()
def pair(tmp_path):
    n = lambda s: .05 * np.random.default_rng(s).standard_normal(len(T))                          # noqa: E731
    quiet = np.where(T < 20, np.sin(T), 20 * np.sin(T))
    walk = lambda t: np.interp(t, np.arange(-2, 44), np.random.default_rng(5).normal(size=46).cumsum())       # noqa: E731
    has = (T < 10) | (T >= 18)
    a = {"flap [deg]": quiet + n(1), "gap": np.sin(T) + n(2), "late": walk(T), "tiny": np.sin(T), "good": np.cos(T) + n(3)}
    b = {"flap [deg]": quiet + n(4) + 2 * ((T > 8) & (T < 11)), "gap": np.where(has, np.sin(T) + n(5), np.nan), "late": walk(T - .5),
         "tiny": np.sin(T) + 1e-5 * (T > 7), "good": np.cos(T) + n(6)}
    return write(str(tmp_path), "ref.csv", a), write(str(tmp_path), "run.csv", b)


def compare(pg, files, tol="10"):
    pg.keyboard.press("Control+o")
    goto_folder(pg, os.path.dirname(files[0]))
    for i, f in enumerate(files):
        row = pg.locator(".dialog .dialog-body .fs-row", has_text=os.path.basename(f)).first
        row.wait_for()
        row.click(modifiers=["Control"] if i else [])
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.length === " + str(len(files)))
    pg.evaluate("window.__sv.setState({ panel: 'compare' })")
    pg.wait_for_selector(".sim-row", timeout=30000)
    if tol:
        pg.evaluate("p => window.__sv.setState({ compareTol: { default: { pct_range: Number(p) }, signals: {} } })", tol)
        pg.wait_for_selector(".sim-row .sim-pass", timeout=30000)


def bare(s):
    return s.replace("\u2066", "").replace("\u2069", "")


def press(pg, name):
    pg.locator(".sim-row", has_text=name).first.click()
    pg.wait_for_function("n => document.querySelector('.cmp-block .card-title')?.textContent.startsWith(n) && document.querySelector('.cmp-band .diff-line')", arg=name, timeout=20000)
    return bare(pg.locator(".cmp-said").first.inner_text())


def test_the_difference_stands_under_the_lines_on_their_time_axis(pg, pair):
    compare(pg, pair)
    said = press(pg, "flap")
    assert "× its noise" in said and "from 8" in said and "no," in said
    pg.wait_for_selector(".cmp-band .diff-line-out")
    assert pg.locator(".cmp-band .diff-band").count() == 1 and pg.locator(".cmp-panel .diff-chart").count() == 0       # one picture of it
    plot = "document.querySelector(`[data-plot=\"${window.__sv.state().compareDiff.plotId}\"] .u-over`).getBoundingClientRect()"
    lined = f"""() => {{ const o = {plot}, z = document.querySelector('.cmp-band .diff-zero').getBoundingClientRect();
        return Math.abs(z.left - o.left) < 3 && Math.abs(z.right - o.right) < 3 && z.top > o.bottom; }}"""
    pg.wait_for_function(lined)
    # the band is a tenth of the range THERE: narrow in the quiet half, wide in the loud one
    h = pg.evaluate("""() => { const p = document.querySelector('.cmp-band .diff-band-edge'), b = p.getBBox(), n = p.getTotalLength(), z = +document.querySelector('.cmp-band .diff-zero').getAttribute('y1');
        const at = f => { let q; for (let i = 0; i <= 400; i++) { q = p.getPointAtLength(n * i / 400); if (q.x >= b.x + b.width * f) return z - q.y; } }; return [at(.2), at(.8)]; }""")
    assert h[1] > 5 * h[0] > 0, h
    # it follows the plot's zoom, and the cursor
    pg.evaluate("const s = window.__sv.state(), t = s.ws.tabs.find(x => x.id === s.ws.activeTab); window.__sv.setState({ ranges: { ...s.ranges, [t.linkX ? t.id : t.plots[0].id]: [7, 12] } })")
    pg.wait_for_function("document.querySelector('.cmp-band .diff-tick:last-of-type').textContent.startsWith('12')")
    pg.wait_for_function(lined)
    pg.locator(".cmp-band .diff-outs button").first.click()
    pg.wait_for_function("window.__sv.state().cursor.on && document.querySelector('.cmp-band .diff-cursor')")
    if os.environ.get("SV_SHOTS"):
        pg.evaluate("window.__sv.setState({ ranges: {}, cursor: { ...window.__sv.state().cursor, on: false } })")
        pg.wait_for_timeout(1200)
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "compare_difference.png"))
    # another tab has none; back, it is there; its own button closes it until the next press
    pg.evaluate("const w = window.__sv.state().ws; window.__sv.setState({ ws: { ...w, activeTab: w.tabs[0].id } })")
    pg.wait_for_function("!document.querySelector('.cmp-band')")
    press(pg, "good")
    x, box = pg.locator(".cmp-band-close").bounding_box(), pg.locator(".cmp-band").bounding_box()
    assert x["y"] < box["y"] + 6 and x["x"] > box["x"] + box["width"] - 50                        # on its title line, at the end
    pg.click(".cmp-band-close")
    pg.wait_for_function("!document.querySelector('.cmp-band')")
    press(pg, "flap")


def test_three_answers_and_two_side_by_side(pg, pair):
    compare(pg, pair)
    row = lambda n: pg.locator(".sim-row", has_text=n).first                                       # noqa: E731
    assert row("flap").locator(".sim-fail").count() == 1 and row("good").locator(".sim-pass").count() == 1
    assert row("gap").locator(".sim-unsure").count() == 1 and row("gap").locator(".sim-pass").count() == 0 and "20% missing" in bare(row("gap").inner_text())
    card = pg.locator(".judge-verdict").inner_text()
    assert "2 of 4 signals outside" in card and "1 cannot be told" in card                          # flap and the late one
    assert "cannot tell: 20% of the time has no data" in press(pg, "gap")
    # inside the tolerance and different all the same: both are said
    said = press(pg, "tiny")
    assert "beyond its digits" in said and "from 7" in said and "yes" in said
    said = press(pg, "late")
    assert "0.5 s later" in said and "otherwise the same" in said
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.querySelector('.cmp-said').textContent.includes('מאוחר יותר')")
    if os.environ.get("SV_SHOTS"):
        press(pg, "flap"); pg.wait_for_timeout(1000)
        pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], "compare_he.png"))


def test_a_tolerance_proposed_is_set_only_when_accepted(pg, tmp_path):
    files = [write(str(tmp_path), f"good{k}.csv", {"kept": np.sin(T), "speed": 5 * np.sin(T) * (1 + .02 * k)}) for k in range(3)]
    compare(pg, files, tol=None)
    pg.evaluate("window.__sv.setState({ compareTol: { default: {}, signals: { kept: { abs: 7 } } } })")
    pg.locator(".sim-settings-toggle").click()
    pg.click(".tol-propose")
    pg.wait_for_selector(".tol-proposed")
    said = bare(pg.locator(".tol-proposed").inner_text())
    assert "any two of these 3 files" in said and "±0.2" in said and "1 have a tolerance of their own" in said
    assert pg.evaluate("window.__sv.state().compareTol.signals.speed") is None
    pg.click(".tol-proposed .btn.primary")
    pg.wait_for_function("window.__sv.state().compareTol.signals.speed?.abs === 0.2")
    assert pg.evaluate("window.__sv.state().compareTol.signals.kept.abs") == 7
    pg.wait_for_function("document.querySelectorAll('.sim-row .sim-pass').length === 2")
