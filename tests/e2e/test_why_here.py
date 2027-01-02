"""Why did this jump here?: asked on a line at its jump, and between two cursors about the line under the pointer - the answer is a picture in the plots' place (WhyHere.tsx,
Spread.tsx): one sentence, a row a signal in the order of time with the band in which it began, the rest folded with its counts. No score, and no line from one to
another. Leaving it leaves the plots as they were. No signal chosen: What changed as it was."""
import os
import re
import shutil

import numpy as np
import pytest

from conftest import plain
from test_features import ROOT, S, env, open_files, pg, set_language  # noqa: F401


@pytest.fixture
def heavy(pg):  # noqa: F811
    d = os.path.join(pg.env["data"], "why")
    os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "examples", "investigate", "heavy_payload.csv"), d)
    data, pg.env["data"] = pg.env["data"], d
    open_files(pg, "heavy_payload.csv")
    pg.env["data"] = data
    pg.locator(".sig", has_text=re.compile(r"^\s*Roll")).first.dblclick()
    pg.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.plots.some((p) => p.signals.some((s) => s.sig.endsWith('/Roll'))))")
    show(pg, 36, 42)
    return pg


def show(p, a, b):
    p.evaluate("""([a, b]) => { const st = window.__sv.state(), tb = st.ws.tabs.find((t) => t.id === st.ws.activeTab);
      window.__sv.setState({ ranges: Object.fromEntries(tb.plots.flatMap((x) => [[x.id, [a, b]], [tb.id, [a, b]]])) }); }""", [a, b])
    p.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.plot-loading')")


def right_click_at(p, t, a=36, b=42):
    """On the upright of the jump, half way up the plot."""
    box = p.locator(".plot .u-over").first.bounding_box()
    p.mouse.click(box["x"] + (t - a) / (b - a) * box["width"], box["y"] + box["height"] / 2, button="right")


def answered(p):
    """The answer and its curves are on the screen."""
    p.wait_for_selector(".wh-section[data-ready='1'] .sp[data-ready='1']", timeout=60000)


def ask(p, signal, a, b, at=None):
    p.evaluate("""([n, a, b, at]) => { const id = window.__sv.state().runs.flatMap((r) => r.signals).find((x) => x.name.startsWith(n)).id;
      window.__sv.setState({ why: { about: id, a, b, ...(at === null ? {} : { at }) } }); }""", [signal, a, b, at])
    answered(p)


def example(p, folder, *parts):
    d = os.path.join(p.env["data"], folder)
    os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "examples", *parts), d)
    data, p.env["data"] = p.env["data"], d
    open_files(p, parts[-1])
    p.env["data"] = data


def ask_roll(p):
    right_click_at(p, 38.44)
    p.locator(".menu.ctx button", has_text="Why did Roll jump here?").click()
    answered(p)


def rows(p):
    return p.locator(".sp-rows > .sp-row")


def names(p):
    return rows(p).evaluate_all("(xs) => xs.map((x) => x.dataset.name)")


def row(p, name):
    return p.locator(f'.sp-rows > .sp-row[data-name="{name}"]')


def opened(p, name):
    """The row's text with the rest of it shown."""
    more = row(p, name).locator(".sp-more")
    if more.get_attribute("aria-expanded") == "false":
        more.click()
    row(p, name).locator(".sp-rest").wait_for()
    return plain(row(p, name).inner_text())


def first(p):
    return plain(p.locator(".wh-first").inner_text())


AS_IT_WAS = """(() => { const s = window.__sv.state();
  return JSON.stringify([s.ws, s.ranges, s.cursor, s.panel, s.panelFull, s.inspectorOpen, s.whatChanged, s.changeMarks, s.past?.length ?? null, document.querySelectorAll('.plot').length]); })()"""


def test_asked_on_the_line_at_its_jump(heavy):
    p = heavy
    right_click_at(p, 38.44)
    item = p.locator(".menu.ctx button", has_text="Why did Roll jump here?")
    assert item.count() == 1
    item.click()
    answered(p)
    assert plain(p.locator(".why h2").inner_text()) == "Why did Roll jump here?"
    t = float(p.locator(".wh-jump").get_attribute("data-t"))
    assert abs(t - 38.43) < .05
    assert first(p) == "Most likely worth a look: Wind moved before it, more often than chance."
    # the size, when and within what; where was looked is in the fold
    assert plain(p.locator(".wh-fact").inner_text()) == "Roll rose by 15 in 0.04 s, from 38.44 s. Known only roughly: between 38.38 and 38.44 s."
    assert names(p) == ["Wind", "Vibe_Z", "Motor3", "Roll"]
    wind = plain(row(p, "Wind").locator(".sp-say").inner_text()).splitlines()
    assert wind[:2] == ["moved 0.42 s before it", "Before all 3 of its jumps, more often than chance; never without one"] and wind[2:] == ["More"]
    # the rest of a row: what it cannot be told from, and why where the bands do not touch
    said = opened(p, "Wind")
    assert "Whether it came before Vibe_Z or after cannot be told." in said and "Too near to order for how they were recorded there" in said
    # the rest is folded with its count, and opens in its groups: nothing is lost
    assert p.locator(".wh-group").count() == 0 and plain(p.locator(".wh-fold").inner_text()) == "Show the rest: 2 more moved before it, 7 did not move"
    assert "Looked from" not in plain(p.locator(".why").inner_text())
    p.locator(".wh-fold").click()
    rest = p.locator(".wh-group[data-group=before] .wh-row").evaluate_all("(xs) => xs.map((x) => x.dataset.name)")
    assert sorted(rest) == ["Battery_V", "Motor1"]
    assert "Looked from" in plain(p.locator(".wh-looked").inner_text()) and plain(p.locator(".wh-still").inner_text()) == "7 signals did not move."
    # no score, no arrows of who leads whom; and the fixed line, once
    assert p.locator(".why .wc-score, .why .wc-chain, .why .wc-why").count() == 0
    assert plain(p.locator(".why").inner_text()).count("something not recorded may have moved both") == 1
    # the card is not in the Investigate panel too
    assert p.locator(".wc-section, .side .wh-section").count() == 0


def test_every_row_has_its_curve_and_its_band_and_no_line_goes_from_one_to_another(heavy):
    p = heavy
    ask_roll(p)
    got = rows(p).evaluate_all("""(xs) => xs.map((x) => { const b = (q) => { const r = x.querySelector(q)?.getBoundingClientRect(); return r && [r.left, r.right, r.top, r.bottom]; };
      return { own: b('.sp-own'), band: b('.sp-band'), asked: b('.sp-asked'), draw: b('.sp-draw'), behind: x.querySelectorAll('.sp-behind').length, tags: [...new Set([...x.querySelectorAll('svg *')].map((e) => e.tagName))] }; })""")
    for x in got:
        assert x["behind"] == 2 and set(x["tags"]) == {"path", "rect"}
        assert x["own"][0] <= x["draw"][0] + 1 and x["own"][1] >= x["draw"][1] - 1            # (from edge to edge)
        assert all(abs(q - r) < 1 for q, r in zip(x["asked"][:2], got[0]["asked"][:2]))        # the asked jump's band goes through them all
    bands = [x["band"] for x in got]
    assert bands[3] is None and bands[0][1] < bands[1][0] and all(b[1] < got[0]["asked"][0] for b in bands[:3])
    assert p.locator(".sp").evaluate("(s) => [...s.querySelectorAll('svg')].every((x) => x.closest('.sp-draw') || x.closest('.sp-more')) && s.querySelectorAll('.sp-draw svg').length === 4 && !s.querySelector('line, marker')")
    assert plain(p.locator(".sp-key").inner_text()).endswith("The 2 other jumps of Roll, each laid on this one's start")
    # the window goes by the bands: a second or so, not the stretch that was on the plot
    a, b = map(float, p.locator(".sp").get_attribute("data-window").split())
    assert 37 < a < 38 and 38.44 < b < 39.5
    assert p.errors == []


# where the chart is, to the pixel - once it fills its plot beside the Inspector, and as one reading: between two there may be another chart, or none
PLACE = """() => { const r = (q) => document.querySelector(q)?.getBoundingClientRect(), o = r('.plot .u-over'), x = r('.plot'), i = r('.inspector');
  return window.__sv.state().busy === 0 && o && o.width > 300 && i && x.right <= i.left + 1 && o.right <= x.right && o.right > x.right - 40
    && [x, r('.plot .u-wrap'), o].map((b) => [b.left, b.top, b.width, b.height].map(Math.round).join()).join(' | '); }"""


def settled(p):
    return p.wait_for_function(PLACE).json_value()


def comes_back(p, at):
    """The chart is where it was; a failure says where it is."""
    try:
        p.wait_for_function(f"(at) => ({PLACE})() === at", arg=at, timeout=15000)
    except Exception:
        raise AssertionError(f"the chart was at {at}, and is at {p.evaluate(PLACE)}") from None


@pytest.mark.parametrize("how", ["Escape", "button"])
def test_leaving_it_leaves_all_as_it_was(heavy, how):
    p = heavy
    p.evaluate("window.__sv.setState((s) => ({ inspectorOpen: true, cursor: { ...s.cursor, on: true, dual: false, t1: 37.25 } }))")
    p.wait_for_selector(".inspector")
    at = settled(p)
    was = p.evaluate(AS_IT_WAS)
    ask_roll(p)
    assert not p.locator(".plot").first.is_visible() and p.locator(".inspector").count() == 0
    p.locator(".wh-fold").click()
    if how == "Escape":
        p.keyboard.press("Escape")
    else:
        p.locator(".wh-leave").click()
    p.wait_for_selector(".why", state="detached")
    comes_back(p, at)
    p.locator(".inspector").wait_for()
    assert p.evaluate(AS_IT_WAS) == was and p.errors == []


def test_in_whatever_order_things_come_back_the_chart_is_where_it_was(heavy):
    """The Inspector, the fold and the chart's own data, each held to the other side of leaving: forced, never waited for."""
    p = heavy
    ins, off = "window.__sv.setState({ inspectorOpen: %s })", "window.__sv.setState({ why: null })"
    why = "(() => { const id = window.__sv.state().runs[0].signals.find((x) => x.name === 'Roll').id; window.__sv.setState({ why: { about: id, a: 38, b: 39 } }); })()"
    frame = "await new Promise((r) => requestAnimationFrame(() => r()))"
    shut, show_it = ins % "false", ins % "true"
    p.evaluate(show_it)
    at = settled(p)
    wide, narrow = {"width": 1440, "height": 900}, {"width": 1100, "height": 700}
    held, hold = [], []
    p.route("**/api/data", lambda r: held.append(r) if hold else r.continue_())

    def free():
        hold.clear()
        while held:
            held.pop().continue_()
    for steps in (
        [shut, f"async () => {{ {show_it}; {why}; }}", off],                                  # asked while the chart is made for the room that is left
        [shut, f"async () => {{ {show_it}; {frame}; {why}; }}", off],
        [shut, why, show_it, off],                                                            # the Inspector opened under it
        [shut, why, f"async () => {{ {off}; {show_it}; }}"],                                  # both come back at once, and one a frame after the other
        [shut, why, f"async () => {{ {off}; {frame}; {show_it}; }}"],
        [f"async () => {{ {why}; {frame}; {off}; {frame}; {why}; {frame}; {off}; }}"],
        [why, narrow, wide, off], [why, narrow, off, wide],                                   # the side panel folds and comes back, before it is left and after
        [lambda: hold.append(1), shut, show_it, why, free, off],                              # the chart's data comes while it is hidden
        [lambda: hold.append(1), why, off, free],                                             # ... and after it is shown again
    ):
        for x in steps:
            x() if callable(x) else p.set_viewport_size(x) if isinstance(x, dict) else p.evaluate(x)
        comes_back(p, at)
    assert p.errors == []


def test_by_keyboard_and_the_text_is_met_in_the_order_of_time(heavy):
    p = heavy
    ask_roll(p)
    # the page has the focus: what is said first is its name
    assert p.evaluate("document.activeElement.getAttribute('aria-label')") == "Why did Roll jump here?"
    p.keyboard.press("Shift+Tab")
    assert p.evaluate("document.activeElement.className").endswith("wh-leave")
    met = []
    for _ in range(12):
        p.keyboard.press("Tab")
        met.append(plain(p.evaluate("(document.activeElement.getAttribute('aria-label') ?? document.activeElement.innerText).trim()")))
    want = ["Wind", "More about Wind", "Vibe_Z", "More about Vibe_Z", "Motor3", "More about Motor3"]
    assert met[:6] == want and "Show the rest" in " ".join(met) and "38.44" in met
    # each row is text before it is a picture, and the picture is not read
    text = plain(p.locator(".sp-rows").inner_text())
    assert [text.index(n) for n in ("Wind\n", "Vibe_Z\n", "Motor3\n", "Roll\n")] == sorted(text.index(n) for n in ("Wind\n", "Vibe_Z\n", "Motor3\n", "Roll\n"))
    assert p.locator(".sp-rows").evaluate("(x) => x.tagName === 'OL' && [...x.querySelectorAll('svg')].every((s) => s.getAttribute('aria-hidden') === 'true')")
    more = row(p, "Vibe_Z").locator(".sp-more")
    more.focus()
    p.keyboard.press("Enter")
    assert more.get_attribute("aria-expanded") == "true" and row(p, "Vibe_Z").locator(".sp-rest").is_visible()
    p.keyboard.press("Enter")
    assert more.get_attribute("aria-expanded") == "false" and row(p, "Vibe_Z").locator(".sp-rest").count() == 0
    # a press anywhere on the row does the same
    row(p, "Vibe_Z").locator(".sp-draw").click()
    assert more.get_attribute("aria-expanded") == "true"
    # what is pressed is at least 24 px high
    small = p.locator(".why button").evaluate_all("(xs) => xs.filter((x) => x.getBoundingClientRect().height < 23.5).map((x) => x.className)")
    assert small == []
    # Esc in a field gives up what was typed in it, and only the next one leaves
    field = p.locator(".wh-another input").first
    field.fill("12")
    p.keyboard.press("Escape")
    assert field.input_value() != "12" and p.locator(".why").count() == 1
    p.keyboard.press("Escape")
    p.wait_for_selector(".why", state="detached")


def test_another_stretch_the_nearest_jump_and_the_other_ones(heavy):
    p = heavy
    ask_roll(p)
    a, b = S(p, "[s.why.a, s.why.b]")
    assert a < 38.44 < b
    for i, v in enumerate(("20", "21")):
        p.locator(".wh-another input").nth(i).fill(v)
    p.locator(".wh-again").click()
    p.wait_for_selector(".wh-none[data-none='none']", timeout=30000)
    answered(p)
    assert S(p, "[s.why.a, s.why.b]") == [20, 21]
    # the signal itself over the stretch: there is a picture of it all the same, and nothing else in it
    assert first(p) == "There is no jump in Roll here." and names(p) == [None] and p.locator(".sp-stretch").count() == 1 and p.locator(".sp-own").count() == 1 and p.locator(".sp-band, .wh-fold").count() == 0
    # two times that are one
    p.locator(".wh-another input").nth(1).fill("20")
    p.locator(".wh-again").click()
    assert "The two times are the same" in plain(p.locator(".wh-another [role=alert]").inner_text())
    # ... and its nearest one is offered
    p.locator(".wh-nearest").click()
    p.wait_for_selector(".wh-jump", timeout=30000)
    answered(p)
    p.locator(".wh-jumps button").nth(1).click()
    p.wait_for_function("Math.abs(Number(document.querySelector('.wh-jump')?.dataset.t) - 63.4) < 0.2", timeout=30000)
    assert p.locator(".wh-jumps button[aria-pressed=true]").count() == 1


def test_a_name_goes_to_the_plots_with_it(heavy):
    p = heavy
    ask_roll(p)
    row(p, "Wind").locator(".wc-name").click()
    p.wait_for_selector(".why", state="detached")
    p.wait_for_function("window.__sv.state().ws.tabs.some((t) => t.plots.some((q) => q.signals.some((s) => s.sig.endsWith('/Wind'))))")


def test_between_two_cursors_about_the_line_and_in_hebrew(heavy):
    p = heavy
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, on: true, dual: true, t1: 38, t2: 39.3 } }))")
    right_click_at(p, 38.44)
    assert p.locator(".menu.ctx button", has_text="Why did Roll jump here?").count() == 1
    p.locator(".menu.ctx button", has_text="Why did Roll jump here?").click()
    answered(p)
    assert S(p, "[s.why.a, s.why.b]") == [38, 39.3]
    # the way back of the gust, now in the stretch, is told in the rest of its row
    assert re.search(r"It also moved by -8\.94, first seen 0\.64\d* s after it\.", opened(p, "Wind"))
    at = "(() => [...document.querySelectorAll('.sp-rows > .sp-row')].map((x) => { const d = x.querySelector('.sp-draw').getBoundingClientRect(), b = (x.querySelector('.sp-band') ?? x.querySelector('.sp-asked')).getBoundingClientRect(); return (b.left - d.left) / d.width; }))()"
    english = p.evaluate(at)
    set_language(p, "he")
    p.wait_for_function("document.querySelector('.why h2')?.innerText.includes('קפץ כאן')")
    assert first(p).startswith("כדאי להסתכל קודם על ")
    say = plain(row(p, "Wind").locator(".sp-say").inner_text())
    assert say.startswith("זז 0.42 ש׳ לפני הקפיצה") and "יותר מאשר במקרה" in say
    # time still goes from left to right, and so do two levels; the names stand on the right
    assert p.evaluate(at) == pytest.approx(english, abs=.01)
    assert p.evaluate("(() => { const r = document.querySelector('.sp-row'), b = (q) => r.querySelector(q).getBoundingClientRect(); return b('.sp-name').left >= b('.sp-draw').right - 1 && b('.sp-draw').left >= b('.sp-say').right - 1; })()")
    assert row(p, "Wind").locator("bdi.num").evaluate("(x) => x.dir + ' ' + getComputedStyle(x).direction") == "ltr ltr"
    assert p.errors == []


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_in_a_narrow_window_the_side_panel_folds_and_comes_back(heavy, theme):
    p = heavy
    p.evaluate("(t) => window.__sv.setState({ theme: t })", theme)
    p.locator(".side input").first.fill("Moto")
    ask_roll(p)
    assert p.locator(".side").first.is_visible()
    for w, h in ((1100, 700), (900, 600)):
        p.set_viewport_size({"width": w, "height": h})
        p.wait_for_function("document.querySelector('.side').getBoundingClientRect().width === 0")
        # nothing is cut or runs out of its place
        assert p.evaluate("""() => { const m = document.querySelector('.why .page-main'); return m.scrollWidth <= m.clientWidth + 1 && [...document.querySelectorAll('.sp-row > .sp-name, .sp-row > .sp-say')].every((x) => x.scrollWidth <= x.clientWidth + 1 && x.scrollHeight <= x.clientHeight + 1); }""")
    # the curve is told from the band it goes through
    assert p.evaluate("getComputedStyle(document.querySelector('.sp-own')).stroke !== getComputedStyle(document.querySelector('.sp-band')).stroke")
    p.keyboard.press("Escape")
    p.wait_for_selector(".why", state="detached")
    assert p.locator(".side").first.is_visible() and p.locator(".side input").first.input_value() == "Moto"
    # a press on the rail while it is folded brings the panel, and never closes one that is not seen
    ask(p, "Roll", 38, 39)
    p.locator(".rail button").first.click()
    p.wait_for_selector(".why", state="detached")
    assert S(p, "s.panel") == "data" and p.locator(".side").first.is_visible()


def test_a_mode_change_one_line_for_one_record_the_rest_by_keyboard(pg):  # noqa: F811
    p = pg
    example(p, "why_mode", "copter_flight.bin")
    ask(p, "ATT.Roll [deg]", 33.9, 35)
    assert first(p) == "MODE.Mode changed in the same moment; in 8 of 10 jumps like this it was not seen to change before or with it."
    assert "worth a look" not in plain(p.locator(".wh-top h3").inner_text()).lower()
    assert len(names(p)) == 4 and {"ATT.Roll [deg]", "MODE.Mode"} < set(names(p))
    # (the other one is an entry written within two samples of a soft start: first seen, and no order)
    mode = plain(row(p, "MODE.Mode").inner_text())
    assert "With 1 of its 10 jumps, seen first at 1 more" in mode and "STABILIZE → ALT_HOLD" in mode and "MODE" not in mode.split("More")[1]
    # the others of its entry, and what it is, are in the rest of its row
    assert row(p, "MODE.Mode").locator(".wh-row").count() == 0
    row(p, "MODE.Mode").locator(".sp-more").focus()
    p.keyboard.press("Enter")
    assert row(p, "MODE.Mode").locator(".wh-joined .wh-row").evaluate_all("(xs) => xs.map((x) => x.dataset.name)") == ["MODE.ModeNum", "MODE.Rsn"]
    rest = plain(row(p, "MODE.Mode").locator(".sp-rest").inner_text())
    assert "2 more from MODE" in rest and "A mode or a state changed." in rest
    fold = p.locator(".wh-fold")
    said = plain(fold.inner_text())
    fold.focus()
    p.keyboard.press("Enter")
    assert fold.get_attribute("aria-expanded") == "true"
    # every count in the line is the number of rows it opens, and of those that say nothing
    counts = [int(n) for n in re.findall(r"\d+", said)]
    n = [p.locator(f".wh-group[data-group={g}] .wh-row").count() for g in ("before", "with", "cannotTell", "after")]
    still = int(re.search(r"\d+", plain(p.locator(".wh-still").inner_text())).group())
    assert counts == [x for x in n if x] + [still] and len(counts) >= 3
    noise = plain(p.locator(".wh-group[data-group=cannotTell]").inner_text())
    assert noise.count("Noise or a slow rise hides when these began") == 1
    # where it only shakes more than elsewhere there is no jump, and that is said: from when to when, and that no order lies in it
    ask(p, "IMU[0].AccX [m/s/s]", 139.6, 141.2, 140.4)
    p.wait_for_selector(".wh-none[data-none=shakes]", timeout=60000)
    assert re.search(r"no jump in IMU\[0\]\.AccX.* here: from about 138\S* to 143\S* s it shakes, up to 20\S* times more than elsewhere", first(p)), first(p)
    assert p.errors == []


def test_of_a_state_only_its_changes_between_the_same_values_are_laid_behind(pg):  # noqa: F811
    p = pg
    example(p, "why_mission", "gnc_end_to_end", "mission_run.csv")
    ask(p, "mode", 111, 113, 112)
    assert plain(p.locator(".wh-fact").inner_text()) == "mode went from CRUISE to MANUAL at 112 s."
    assert p.locator(".sp-behind").count() == 0 and "The 5 other changes of mode are between other values: none is drawn" in plain(p.locator(".sp-key").inner_text())
    # one jump's order is not claimed anywhere
    p.locator(".wh-fold").click()
    for n in names(p):
        if row(p, n).locator(".sp-more").count():
            opened(p, n)
    text = plain(p.locator(".why").inner_text())
    assert "first seen 2 s before it" in text and not re.search(r"moved (\S+ s )?before", text, re.I), text


def test_a_long_fall_pointed_at_on_its_way_and_what_was_seen_a_sample_earlier(pg):  # noqa: F811
    """The pump stops at 560 s and runs down for 30 s: pointed at in the middle, it is that fall. The phase changes at 560.00, and the command's ramp is first seen at 560.02."""
    p = pg
    example(p, "why_pump", "bench", "pump_run_08.parquet")
    ask(p, "RPM_cmd", 573.2, 577.2, 575.2)
    assert abs(float(p.locator(".wh-jump").get_attribute("data-t")) - 560.02) < .03
    assert "You pointed partway along it: it began 13.2 s before" in plain(p.locator(".wh-fact").inner_text())
    assert row(p, "Phase").get_attribute("data-group") == "with" and "first seen one sample earlier" in plain(row(p, "Phase").inner_text())
    # (a fall of half a minute does not press the bands into one line)
    a, b = map(float, p.locator(".sp").get_attribute("data-window").split())
    assert b - a < 10
    set_language(p, "he")
    p.wait_for_function("document.querySelector('.sp-row[data-name=Phase]')?.innerText.includes('דגימה אחת לפניה')")
    assert p.errors == []


def test_where_nothing_can_be_ordered_the_nearest_are_shown_the_command_among_them(pg):  # noqa: F811
    """The elevator is known to have moved only to 0.2 s, and the command that moved it stepped inside that."""
    p = pg
    example(p, "why_near", "nav_fault", "ref.csv")
    ask(p, "ctrl.elevator", 6.12, 6.38, 6.25)
    assert first(p) == "Whether anything came before it cannot be told."
    assert plain(p.locator(".wh-top h3").inner_text()).lower() == "moved about the same time; which came first cannot be told"
    assert len(names(p)) == 4 and p.locator(".wh-top .wh-note").count() == 0 and "ctrl.pitch_cmd [deg]" in names(p)
    said = [plain(x) for x in p.locator(".sp-row:not(.sp-mine) .wh-rel").all_inner_texts()]
    assert len(said) == 3 and all(re.fullmatch(r"between \S+ s before and \S+ s after|within \S+ s of it", x) for x in said), said
    # what cannot be told is seen: each of their bands lies over the asked jump's
    assert p.evaluate("""() => [...document.querySelectorAll('.sp-band')].every((x) => { const a = x.getBoundingClientRect(), b = x.parentElement.querySelector('.sp-asked').getBoundingClientRect(); return a.left < b.right && a.right > b.left; })""")
    # a level it came back to: in the row of the jump asked about, with the way to that one
    assert "It came back to the level it had before" in opened(p, "ctrl.elevator [deg]") and p.locator(".sp-mine .wh-back").count() == 1
    # a name that leaves no room is not cut, and nothing of its row either
    assert row(p, "ctrl.pitch_cmd [deg]").evaluate("""(row) => { const name = row.querySelector('.wc-name bdi'), cell = row.querySelector('.sp-name');
      name.textContent = 'estimator.accelerometer_bias_corrected.longitudinal_axis_filtered [m/s/s]';
      return cell.scrollWidth <= cell.clientWidth + 1 && cell.scrollHeight <= cell.clientHeight + 1 && name.getBoundingClientRect().right <= cell.getBoundingClientRect().right; }""")
    # the fold holds the others, and counts them, and those that say nothing
    fold = plain(p.locator(".wh-fold").inner_text())
    n = int(re.search(r"(\d+) cannot be told", fold).group(1))
    assert "2 change all the time" in fold and "1 did not set off here" in fold and "18 did not move" in fold and p.locator(".wh-busy").count() == 0
    p.locator(".wh-fold").click()
    assert p.locator(".wh-group[data-group=cannotTell] .wh-row").count() == n == 6
    assert p.locator(".wh-busy").count() == 2 and p.locator(".wh-moving").count() == 1
    set_language(p, "he")
    p.wait_for_function("document.querySelector('.wh-top h3')?.innerText.includes('אי אפשר לדעת מה זז קודם')")
    assert p.errors == []


def test_one_wild_sample_is_drawn_and_a_clock_is_asked_by_its_own_time(pg):  # noqa: F811
    """300,000 samples on a clock; the valve opens, and 2 s later the flow steps - a second after it one sample of the valve's own signal is far out: the picture reaches it."""
    p, n = pg, 300_000
    t = np.arange(n) / 1000.0
    rng = np.random.default_rng(5)
    valve, flow = 1.0 * (t >= 150) + rng.normal(0, .01, n), 5.0 * (t >= 152) + rng.normal(0, .05, n)
    valve[153_000] = 30.0
    with open(os.path.join(p.env["data"], "needle_clock.csv"), "w") as fh:
        fh.write("Time,Valve,Flow\n")
        np.savetxt(fh, np.column_stack([1772359200 + t, valve, flow]), delimiter=",", fmt=["%.3f", "%.5f", "%.5f"])
    open_files(p, "needle_clock.csv")
    ask(p, "Flow", 1772359200 + 149.5, 1772359200 + 152.5)
    assert "Valve" in names(p)
    a, b = map(float, p.locator(".sp").get_attribute("data-window").split())
    assert a < 1772359200 + 150 and b > 1772359200 + 153, "the sample is in the window"
    top = row(p, "Valve").evaluate("(x) => { const d = x.querySelector('.sp-draw').getBoundingClientRect(), o = x.querySelector('.sp-own').getBoundingClientRect(); return [(o.top - d.top) / d.height, [...x.querySelector('.sp-own').getAttribute('d').matchAll(/[ML]\\S+ (\\S+?)(?=[ML]|$)/g)].map((m) => Number(m[1]))]; }")
    assert top[0] < .1 and min(top[1]) == 8 and sorted(top[1])[1] > 80, "one point at the top, all the others at the foot"
    # the fields read and show the clock
    field = p.locator(".wh-another input")
    assert field.first.input_value().startswith("10:02:29.5")
    field.nth(0).fill("10:01:00")
    field.nth(1).fill("10:01:02")
    p.locator(".wh-again").click()
    p.wait_for_selector(".wh-none", timeout=30000)
    assert S(p, "[s.why.a, s.why.b]") == pytest.approx([1772359260, 1772359262], abs=.01)


def csv(p, name, head, *cols):
    path = os.path.join(p.env["data"], name)
    with open(path, "w", newline="\n") as fh:
        fh.write(head + "\n")
        np.savetxt(fh, np.column_stack(cols), delimiter=",", fmt="%.6g")
    return path


def steps(n=4000, at=20.0, seed=8, size=3.0):
    """A command, and what follows it a second later; 100 Hz."""
    t, e = np.arange(n) / 100.0, np.random.default_rng(seed).normal(0, .01, (2, n))
    return t, 1.0 * (t >= at - 1) + e[0], size * (t >= at) + e[1]


def test_a_sample_between_two_gaps_is_painted(pg):  # noqa: F811
    """The very spike that was asked about, alone between two gaps: a line of one point has no length, and was not painted at all."""
    from io import BytesIO

    from PIL import Image
    p = pg
    t = np.arange(6000) / 100.0
    y = np.random.default_rng(2).normal(0, .01, len(t))
    keep = (np.abs(t - 30) > .7) | (np.arange(len(t)) == 3000)
    y[3000] = 8.0
    csv(p, "alone.csv", "Time,S", t[keep], y[keep])
    open_files(p, "alone.csv")
    ask(p, "S", 29, 31, 30)
    # (the band of the jump is drawn in the same ink, and its edge passes there: as thin as the line, the dot was lost on it)
    x = p.locator(".sp-mine").evaluate("""(row) => { const w = document.querySelector('.sp').dataset.window.split(' ').map(Number), d = row.querySelector('.sp-draw').getBoundingClientRect();
      return { x: d.left + (30 - w[0]) / (w[1] - w[0]) * d.width, y: d.top + .08 * d.height, ink: getComputedStyle(row.querySelector('.sp-own')).stroke }; }""")
    img = np.asarray(Image.open(BytesIO(p.screenshot(clip={"x": x["x"] - 4, "y": x["y"] - 4, "width": 8, "height": 8}))).convert("RGB")).astype(int)
    ink = np.array([int(v) for v in re.findall(r"\d+", x["ink"])[:3]])
    assert (np.abs(img - ink).sum(axis=2) < 60).sum() >= 25, "its dot is at the top of the row, and is seen on the edge of the band it stands on"


def said_and_drawn(p):
    """The time the words give the jump, and the time at which the curve under them leaves its level."""
    return p.evaluate("""() => { const w = document.querySelector('.sp').dataset.window.split(' ').map(Number), d = document.querySelector('.sp-mine .sp-own').getAttribute('d');
      const pts = [...d.matchAll(/[ML](\\S+) (-?[\\d.]+)/g)].map((m) => [Number(m[1]), Number(m[2])]), k = pts.findIndex((q) => q[1] < 50);
      return [Number(document.querySelector('.wh-jump').dataset.t), w[0] + pts[k][0] / 1000 * (w[1] - w[0])]; }""")


def test_after_the_time_or_the_file_changed_the_words_and_the_curves_are_of_one_reading(pg):  # noqa: F811
    p = pg
    path = csv(p, "pair.csv", "Time,Cmd,Out", *steps())
    open_files(p, "pair.csv")
    held = []
    p.hold = False
    p.route("**/api/jumphere", lambda r: held.append(r) if p.hold else r.continue_())
    ask(p, "Out", 18.5, 21)
    said, drawn = said_and_drawn(p)
    assert said == pytest.approx(20, abs=.03) and drawn == pytest.approx(said, abs=.05)
    run = S(p, "s.runs[0].id")
    shift = """async ([id, v]) => { await fetch(`/api/runs/${id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ timeOffset: v }) });
      const runs = await (await fetch('/api/runs')).json(), s = window.__sv.state(); window.__sv.setState({ runs, dataVersion: s.dataVersion + 1 }); }"""
    # the file's time is shifted: while it is asked again the old pair stands, dimmed, and it is said
    p.hold = True
    p.evaluate(shift, [run, 5])
    p.wait_for_selector(".wh-section.again")
    assert "asking again" in plain(p.locator(".wh-asking").inner_text()) and said_and_drawn(p) == [said, drawn]
    assert float(p.locator(".sp").evaluate("(x) => getComputedStyle(x.closest('.wh-top')).opacity")) < .6
    p.hold = False
    for r in held:
        r.continue_()
    p.wait_for_selector(".wh-section[data-ready='1']:not(.again)")
    said, drawn = said_and_drawn(p)                                        # (the same jump, where it is now)
    assert said == pytest.approx(25, abs=.03) and drawn == pytest.approx(said, abs=.05) and S(p, "[s.why.a, s.why.b]") == [23.5, 26]
    # another file in its place, read again by F5
    csv(p, "pair.csv", "Time,Cmd,Out", *steps(at=20.4, seed=9))
    assert os.path.exists(path)
    p.keyboard.press("F5")
    p.wait_for_function("Math.abs(Number(document.querySelector('.wh-jump')?.dataset.t) - 25.4) < .03 && document.querySelector('.wh-section').dataset.ready === '1'", timeout=30000)
    said, drawn = said_and_drawn(p)
    assert drawn == pytest.approx(said, abs=.05)
    # the signal's own change: its values, and not its time
    p.evaluate("""async (id) => { const r = await fetch('/api/transforms', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ signals: [id], transform: { scale: 10 } }) }); if (!r.ok) throw new Error(await r.text());
      window.__sv.setState({ runs: await (await fetch('/api/runs')).json(), dataVersion: window.__sv.state().dataVersion + 1 }); }""", f"{run}/Out")
    p.wait_for_function("document.querySelector('.wh-fact')?.innerText.replace(/[\\u2066-\\u2069]/g, '').startsWith('Out jumped by 30') && /→ (29\\.9|30)/.test(document.querySelector('.sp-mine .sp-name').innerText)", timeout=30000)
    assert p.errors == []


def test_a_recording_that_goes_on_leaves_the_picture_as_it_was_asked_and_says_so(pg):  # noqa: F811
    p = pg
    path = csv(p, "goes_on.csv", "Time,Cmd,Out", *steps())
    open_files(p, "goes_on.csv")
    asked = []
    p.on("request", lambda r: asked.append(r.url) if "/api/jumphere" in r.url else None)
    ask(p, "Out", 18.5, 21)
    n = len(asked)
    assert p.locator(".wh-asof").count() == 0
    p.evaluate("window.__sv.setState({ streaming: true })")
    for k in range(3):
        before = S(p, "s.runs[0].samples")
        with open(path, "a", newline="\n") as fh:
            fh.writelines(f"{40 + 2 * k + i / 100:.2f},1,3\n" for i in range(200))
        p.wait_for_function(f"window.__sv.state().runs[0].samples > {before}", timeout=20000)
    p.wait_for_selector(".wh-asof")
    assert plain(p.locator(".wh-asof").inner_text()).startswith("As of 39.99 s: the recording goes on.") and len(asked) == n and p.locator(".wh-section.again").count() == 0
    assert said_and_drawn(p)[0] == pytest.approx(20, abs=.03)
    p.locator(".wh-asof button").focus()
    p.keyboard.press("Enter")
    p.wait_for_selector(".wh-asof", state="detached")
    assert p.evaluate("document.activeElement.matches('.page-main')")                 # (its button went away: the keys go on working on the page)
    p.wait_for_selector(".wh-section[data-ready='1']:not(.again)")
    assert len(asked) > n and p.locator(".sp-own").count() == 2
    p.evaluate("window.__sv.setState({ streaming: false })")


def test_the_plots_keys_do_nothing_under_it_space_scrolls_it_and_one_esc_closes_one_thing(heavy):
    p = heavy
    p.evaluate("""() => { const s = window.__sv.state(), q = s.ws.tabs[0].plots.find((x) => x.signals.length); window.__sv.setState({ selected: { plotId: q.id, sig: q.signals[0].sig } }); }""")
    p.set_viewport_size({"width": 1440, "height": 500})
    was = p.evaluate(AS_IT_WAS)
    ask_roll(p)
    for key in ("Delete", "p", "+", "ArrowRight", "i", "m", "l", "t", "c", "Backspace", "Control+ArrowRight", "Control+Shift+ArrowDown", "Control+PageDown"):
        p.keyboard.press(key)
    assert p.evaluate(AS_IT_WAS) == was and p.locator(".why").count() == 1 and S(p, "s.playing") is False
    top = "document.querySelector('.why .page-main').scrollTop"
    at = p.evaluate(top)
    p.keyboard.press("Home")
    p.keyboard.press(" ")
    p.wait_for_function(f"{top} > {min(at, 0)}")
    for open_it, shown in (("Control+k", ".palette-input"), ("?", ".dialog.help")):
        p.keyboard.press(open_it)
        p.wait_for_selector(shown)
        p.keyboard.press("Escape")
        p.wait_for_selector(shown, state="detached")
        assert p.locator(".why").count() == 1, open_it
    p.keyboard.press("Escape")
    p.wait_for_selector(".why", state="detached")
    # the selection of the line is as it was too: that Esc was the picture's
    assert S(p, "!!s.selected") and p.evaluate(AS_IT_WAS) == was
    # an Undo acts on the plots: they are brought to be seen
    ask(p, "Roll", 38, 39)
    p.keyboard.press("Control+z")
    p.wait_for_selector(".why", state="detached")


def test_a_row_is_scaled_by_its_own_curve_and_the_others_lie_on_its_start(pg):  # noqa: F811
    """Three steps of 3, each from a level a thousand higher: laid as they are they would press the curve asked about into a line."""
    p = pg
    t = np.arange(12000) / 100.0
    out = sum(3.0 * (t >= at) for at in (20, 60, 100)) + 1000 * np.clip((t - 30) / 10, 0, 1) + 1000 * np.clip((t - 70) / 10, 0, 1) + np.random.default_rng(3).normal(0, .01, len(t))
    csv(p, "levels.csv", "Time,Out", t, out)
    open_files(p, "levels.csv")
    ask(p, "Out", 59, 61, 60)
    assert p.locator(".sp-behind").count() >= 1 and "each laid on this one's start" in plain(p.locator(".sp-key").inner_text())
    spans = p.evaluate("""() => [...document.querySelectorAll('.sp-own, .sp-behind')].map((x) => { const ys = [...x.getAttribute('d').matchAll(/[ML]\\S+ (-?[\\d.]+)/g)].map((m) => Number(m[1])); return [ys[0], ys[ys.length - 1]]; })""")
    # (two climbs of a thousand are jumps like it too: they begin there, and are cut at the edge)
    assert all(a > 80 for a, _ in spans) and sum(b < 20 for _, b in spans) >= 3 and spans[0][1] < 20, spans


def test_a_made_signal_one_sample_and_time_out_of_order(pg):  # noqa: F811
    p = pg
    t, cmd, out = steps()
    order = np.r_[np.arange(0, 1000), np.arange(1500, 2500), np.arange(1000, 1500), np.arange(2500, 4000)]
    csv(p, "mixed.csv", "Time,Cmd,Out", t[order], cmd[order], out[order])
    csv(p, "single.csv", "Time,S", [5.0], [3.0])
    open_files(p, "mixed.csv")
    ask(p, "Out", 18.5, 21)
    assert said_and_drawn(p) == pytest.approx([20, 20], abs=.05) and "Cmd" in names(p)
    p.keyboard.press("Escape")
    p.evaluate("""async () => { const id = window.__sv.state().runs[0].id;
      const r = await fetch('/api/derived', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ op: 'sub', sources: [id + '/Out', id + '/Cmd'], name: 'Gap', params: {} }) });
      if (!r.ok) throw new Error(await r.text());
      window.__sv.setState({ runs: await (await fetch('/api/runs')).json(), dataVersion: window.__sv.state().dataVersion + 1 }); }""")
    ask(p, "Gap", 19.5, 21)
    assert "what gap is made of" in plain(p.locator(".wh-made").inner_text()).lower() and p.locator(".wh-made .wh-row").count() == 2 and said_and_drawn(p) == pytest.approx([20, 20], abs=.05)
    p.keyboard.press("Escape")
    open_files(p, "single.csv", clear=False)
    ask(p, "S", 4, 6)
    assert first(p) == "S has one sample here: too little to tell a jump." and p.locator(".sp-own").get_attribute("d").endswith("h0")
    ask(p, "S", 7, 8)
    assert first(p) == "S has no samples here."
    assert p.errors == []


def test_with_no_signal_chosen_it_is_what_it_was(heavy):
    p = heavy
    asked = []
    p.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[1]) if "/api/firstchange" in r.url or "/api/jumphere" in r.url else None)
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, on: true, dual: true, t1: 38, t2: 39.3 } }))")
    right_click_at(p, 38.44)
    p.locator(".menu.ctx button", has_text="What changed?").click()
    p.wait_for_selector(".wc-verdict", timeout=30000)
    assert p.locator(".why").count() == 0 and p.locator(".wc-score").count() > 0 and set(asked) == {"firstchange"}
