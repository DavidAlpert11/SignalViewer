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
    assert plain(p.locator(".sp-key").inner_text()).endswith("The 2 other jumps of Roll, each laid by its own time")
    # the window goes by the bands: a second or so, not the stretch that was on the plot
    a, b = map(float, p.locator(".sp").get_attribute("data-window").split())
    assert 37 < a < 38 and 38.44 < b < 39.5
    assert p.errors == []


@pytest.mark.parametrize("how", ["Escape", "button"])
def test_leaving_it_leaves_all_as_it_was(heavy, how):
    p = heavy
    p.evaluate("window.__sv.setState((s) => ({ inspectorOpen: true, cursor: { ...s.cursor, on: true, dual: false, t1: 37.25 } }))")
    p.wait_for_selector(".inspector")
    size = "(() => { const r = document.querySelector('.plot .u-over')?.getBoundingClientRect(); return r ? [r.left, r.top, r.width, r.height].map(Math.round).join() : ''; })()"
    # (the Inspector took room: the chart is made again for what is left, and its end state is a chart that fills its plot)
    p.wait_for_function("""() => { const r = (q) => document.querySelector(q)?.getBoundingClientRect(), o = r('.plot .u-over'), x = r('.plot'), i = r('.inspector');
      return window.__sv.state().busy === 0 && o && o.width > 300 && x.right <= i.left + 1 && o.right <= x.right && o.right > x.right - 40; }""")
    was, at = p.evaluate(AS_IT_WAS), p.evaluate(size)
    ask_roll(p)
    assert not p.locator(".plot").first.is_visible() and p.locator(".inspector").count() == 0
    p.locator(".wh-fold").click()
    if how == "Escape":
        p.keyboard.press("Escape")
    else:
        p.locator(".wh-leave").click()
    p.wait_for_selector(".why", state="detached")
    p.wait_for_function(f"{size} === '{at}'")                               # (the plot takes its place again, to the pixel)
    p.locator(".inspector").wait_for()
    assert p.evaluate(AS_IT_WAS) == was and p.errors == []


def test_by_keyboard_and_the_text_is_met_in_the_order_of_time(heavy):
    p = heavy
    ask_roll(p)
    # the page has the focus: what is said first is its name
    assert p.evaluate("document.activeElement.getAttribute('aria-label')") == "Why did Roll jump here?"
    met = []
    for _ in range(12):
        p.keyboard.press("Tab")
        met.append(plain(p.evaluate("(document.activeElement.getAttribute('aria-label') ?? document.activeElement.innerText).trim()")))
    want = ["Back to the plots", "Wind", "More about Wind", "Vibe_Z", "More about Vibe_Z", "Motor3", "More about Motor3"]
    assert met[:7] == want and "Show the rest" in " ".join(met) and "38.44" in met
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


def test_with_no_signal_chosen_it_is_what_it_was(heavy):
    p = heavy
    asked = []
    p.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[1]) if "/api/firstchange" in r.url or "/api/jumphere" in r.url else None)
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, on: true, dual: true, t1: 38, t2: 39.3 } }))")
    right_click_at(p, 38.44)
    p.locator(".menu.ctx button", has_text="What changed?").click()
    p.wait_for_selector(".wc-verdict", timeout=30000)
    assert p.locator(".why").count() == 0 and p.locator(".wc-score").count() > 0 and set(asked) == {"firstchange"}
