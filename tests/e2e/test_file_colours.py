"""M34 FR4: one colour rule for two runs - the same signal from several files in one plot takes each file's colour
(A blue, B rose), in every way such a plot is made; a colour set by hand stays."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, open_example, pg, sig  # noqa: E402,F401

# the plots that hold one line of each file (the same signal of A and of B): [signal, its colour, its file's colour]
PAIRS = """() => { const s = window.__sv.state(); const col = Object.fromEntries(s.runs.map((r) => [r.id, r.color.toUpperCase()]));
  const file = (x) => x.sig.split('/')[0];
  return s.ws.tabs.flatMap((t) => t.plots.filter((p) => p.signals.length === 2 && file(p.signals[0]) !== file(p.signals[1]))
    .flatMap((p) => p.signals.map((x) => [x.sig, x.color.toUpperCase(), col[file(x)]]))); }"""

LINES = """() => { const s = window.__sv.state(); const col = Object.fromEntries(s.runs.map((r) => [r.id, r.color.toUpperCase()]));
  return s.ws.tabs.flatMap((t) => t.plots.flatMap((p) => p.signals.map((x) => [x.sig, x.color.toUpperCase(), col[x.sig.split('/')[0]]]))); }"""


def test_a_simulation_against_its_flight_in_the_files_colours(pg):
    pg.locator(".ex-card").first.wait_for()
    open_example(pg, "simVsFlight")                                            # EX: its welcome card
    pg.wait_for_selector(".demo-guide[data-demo='simVsFlight']", timeout=30000)
    pg.wait_for_function("window.__sv.state().ws.tabs.length === 4")
    lines = pg.evaluate(PAIRS)                                                 # EX: its layout - the model and the flight, pair by pair
    assert len(lines) >= 10
    # the chips' A / B badges are drawn in the files' two colours ...
    tags = pg.eval_on_selector_all(".plot .chip .file-tag", "els => els.map((e) => getComputedStyle(e).getPropertyValue('--tag').trim().toUpperCase())")
    assert tags and set(tags) == {c for _, _, c in lines}
    # ... and so is every line of a pair: A blue, B rose (a badge and its line never in two colours)
    for sigid, color, file_color in lines:
        assert color == file_color, (sigid, color, file_color)


def test_a_hand_colour_stays_when_its_namesake_joins(pg):
    open_files(pg, "run_a.csv", "run_b.csv")
    pg.evaluate("window.__sv.setState({ linkRuns: false })")
    sig(pg, "Speed", 0).click()
    pg.wait_for_selector(".plot .chip")
    pg.evaluate("""window.__sv.state().commit((w) => { w.tabs[0].plots[0].signals[0].color = '#123456'; return w; })""")
    sig(pg, "Speed", 1).click()                                     # the same signal of file B joins
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")
    lines = pg.evaluate(LINES)
    assert lines[0][1] == "#123456"                                       # set by hand: kept
    assert lines[1][1] == lines[1][2]                                     # the newcomer: its file's colour


CONTRAST = """() => {
  const lum = (c) => { const m = c.match(/[\\d.]+/g).slice(0, 3).map((v) => { v = +v / 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]; };
  return [...document.querySelectorAll('.file-tag')].map((e) => { const cs = getComputedStyle(e); const a = lum(cs.color), b = lum(cs.backgroundColor);
    return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); }); }"""


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_a_file_tags_letter_reads_on_its_colour(pg, theme):
    """R48-F2: dark letters on a light badge, white on a dark one - at least 4.5:1 for every colour, also a pale yellow."""
    open_files(pg, "run_a.csv", "run_b.csv")
    pg.evaluate(f"""window.__sv.setState({{ theme: '{theme}', runs: window.__sv.state().runs.map((r, i) => ({{ ...r, color: ['#F0E442', '#D55E00', '#004C7A'][i % 3] }})) }})""")
    pg.wait_for_selector(".file-tag")
    ratios = pg.evaluate(CONTRAST)
    assert len(ratios) >= 2 and min(ratios) >= 4.5, ratios
