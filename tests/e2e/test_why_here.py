"""Why did this jump here?: asked on a line at its jump, and between two cursors about the line under the pointer - What changed told which signal it is
about (WhyHere.tsx): its jump, the others by when they moved, no score. No signal chosen: What changed as it was."""
import os
import re
import shutil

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
    p.wait_for_selector(".wh-section[data-ready='1']", timeout=30000)


def test_asked_on_the_line_at_its_jump(heavy):
    p = heavy
    right_click_at(p, 38.44)
    row = p.locator(".menu.ctx button", has_text="Why did Roll jump here?")
    assert row.count() == 1
    row.click()
    answered(p)
    assert "Roll" in plain(p.locator(".wh-section h3").inner_text())
    t = float(p.locator(".wh-jump").get_attribute("data-t"))
    assert abs(t - 38.43) < .05
    assert plain(p.locator(".wh-first").inner_text()) == "Most likely worth a look: Wind moved before it, more often than chance."
    names = p.locator(".wh-top > ul > .wh-row").evaluate_all("(xs) => xs.map((x) => x.dataset.name)")
    assert names == ["Wind", "Vibe_Z", "Motor3"]
    first = plain(p.locator(".wh-top > ul > .wh-row").first.inner_text())
    assert "before" in first and "Before all 3 of its jumps, more often than chance; never without one" in first
    # the rest is folded with its count, and opens in its groups: nothing is lost
    assert p.locator(".wh-group").count() == 0 and plain(p.locator(".wh-fold").inner_text()) == "Show the rest: 2 more moved before it"
    p.locator(".wh-fold").click()
    rest = p.locator(".wh-group[data-group=before] .wh-row").evaluate_all("(xs) => xs.map((x) => x.dataset.name)")
    assert sorted(rest) == ["Battery_V", "Motor1"]
    # no score, no arrows of who leads whom; and the fixed line
    assert p.locator(".wh-section .wc-score, .wh-section .wc-chain, .wh-section .wc-why").count() == 0
    assert "something not recorded may have moved both" in plain(p.locator(".wh-unseen").inner_text())
    # the cursors stand on the stretch: another place is asked about by moving them
    span = S(p, "[s.cursor.t1, s.cursor.t2]")
    assert span[0] < t < span[1] and p.locator(".wh-again").count() == 0
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, t1: 20, t2: 21 } }))")
    p.locator(".wh-again").click()
    p.wait_for_selector(".wh-none[data-none='none']", timeout=30000)
    assert "There is no jump in Roll here." in plain(p.locator(".wh-none").inner_text()) and p.locator(".wh-row").count() == 0
    # ... and its nearest one is offered
    p.locator(".wh-nearest").click()
    p.wait_for_selector(".wh-jump", timeout=30000)


def test_between_two_cursors_about_the_line_and_in_hebrew(heavy):
    p = heavy
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, on: true, dual: true, t1: 38, t2: 39.3 } }))")
    right_click_at(p, 38.44)
    assert p.locator(".menu.ctx button", has_text="Why did Roll jump here?").count() == 1
    p.locator(".menu.ctx button", has_text="Why did Roll jump here?").click()
    answered(p)
    assert S(p, "[s.whatChanged.a, s.whatChanged.b]") == [38, 39.3]
    # the other jumps, to go to
    p.locator(".wh-jumps button").nth(1).click()
    p.wait_for_function("Math.abs(Number(document.querySelector('.wh-jump')?.dataset.t) - 63.4) < 0.2", timeout=30000)
    set_language(p, "he")
    p.wait_for_function("document.querySelector('.wh-section h3')?.innerText.includes('קפץ כאן')")
    assert "יותר מאשר במקרה" in plain(p.locator(".wh-top > ul > .wh-row").first.inner_text())
    assert plain(p.locator(".wh-first").inner_text()).startswith("כדאי להסתכל קודם על ")
    assert p.errors == []


def test_a_mode_change_one_line_for_one_record_the_rest_by_keyboard(pg):  # noqa: F811
    p = pg
    d = os.path.join(p.env["data"], "why_mode")
    os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "examples", "copter_flight.bin"), d)
    data, p.env["data"] = p.env["data"], d
    open_files(p, "copter_flight.bin")
    p.env["data"] = data
    p.evaluate("""() => { const st = window.__sv.state(), id = st.runs.flatMap((r) => r.signals).find((x) => x.name === 'ATT.Roll [deg]').id;
      window.__sv.setState({ panel: 'investigate', parted: null, whatChanged: { about: id, a: 33.9, b: 35 } }); }""")
    answered(p)
    assert plain(p.locator(".wh-first").inner_text()) == "MODE.Mode changed in the same moment; in 8 of 10 jumps like this it was not seen to change before or with it."
    assert "worth a look" not in plain(p.locator(".wh-top h4").inner_text()).lower()
    top = p.locator(".wh-top > ul > .wh-row")
    # (the other one is an entry written within two samples of a soft start: first seen, and no order)
    assert "With 1 of its 10 jumps, seen first at 1 more" in plain(top.first.inner_text())
    assert top.count() == 3 and top.first.get_attribute("data-name") == "MODE.Mode"
    more = top.first.locator(".wh-more")
    assert plain(more.inner_text()) == "2 more from MODE" and "MODE.Mode" in plain(more.get_attribute("aria-label")) and top.first.locator(".wh-row").count() == 0
    more.focus()
    p.keyboard.press("Enter")
    assert top.first.locator(".wh-row").evaluate_all("(xs) => xs.map((x) => x.dataset.name)") == ["MODE.ModeNum", "MODE.Rsn"]
    fold = p.locator(".wh-fold")
    said = plain(fold.inner_text())
    fold.focus()
    p.keyboard.press("Enter")
    assert fold.get_attribute("aria-expanded") == "true"
    # every count in the line is the number of rows it opens
    counts = [int(n) for n in re.findall(r"\d+", said)]
    rows = [p.locator(f".wh-group[data-group={g}] .wh-row").count() for g in ("before", "with", "cannotTell", "after")]
    assert counts == [n for n in rows if n] and len(counts) >= 2
    noise = plain(p.locator(".wh-group[data-group=cannotTell]").inner_text())
    assert noise.count("Noise or a slow rise hides when these began") == 1
    # where it only shakes more than elsewhere there is no jump, and that is said: from when to when, and that no order lies in it
    p.evaluate("""() => { const st = window.__sv.state(), id = st.runs.flatMap((r) => r.signals).find((x) => x.name === 'IMU[0].AccX [m/s/s]').id;
      window.__sv.setState({ whatChanged: { about: id, a: 139.6, b: 141.2, at: 140.4 } }); }""")
    p.wait_for_selector(".wh-none[data-none=shakes]", timeout=60000)
    said = plain(p.locator(".wh-none .card-title").inner_text())
    assert re.search(r"no jump in IMU\[0\]\.AccX.* here: from about 138\S* to 143\S* s it shakes, up to 20\S* times more than elsewhere", said), said
    assert p.errors == []


def test_a_long_fall_pointed_at_on_its_way_and_what_was_seen_a_sample_earlier(pg):  # noqa: F811
    """The pump stops at 560 s and runs down for 30 s: pointed at in the middle, it is that fall. The phase changes at 560.00, and the command's ramp is first seen at 560.02."""
    p = pg
    d = os.path.join(p.env["data"], "why_pump")
    os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "examples", "bench", "pump_run_08.parquet"), d)
    data, p.env["data"] = p.env["data"], d
    open_files(p, "pump_run_08.parquet")
    p.env["data"] = data
    p.evaluate("""() => { const st = window.__sv.state(), id = st.runs.flatMap((r) => r.signals).find((x) => x.name === 'RPM_cmd').id;
      window.__sv.setState({ panel: 'investigate', parted: null, whatChanged: { about: id, a: 573.2, b: 577.2, at: 575.2 } }); }""")
    answered(p)
    assert abs(float(p.locator(".wh-jump").get_attribute("data-t")) - 560.02) < .03
    assert "You pointed partway along it: it began 13.2 s before" in plain(p.locator(".wh-fact").inner_text())
    row = p.locator(".wh-top .wh-row[data-name=Phase]")
    assert row.get_attribute("data-group") == "with" and "first seen one sample earlier" in plain(row.inner_text())
    set_language(p, "he")
    p.wait_for_function("document.querySelector('.wh-top .wh-row')?.innerText.includes('דגימה אחת לפניה')")
    assert p.errors == []


def test_where_nothing_can_be_ordered_the_nearest_are_shown_the_command_among_them(pg):  # noqa: F811
    """The elevator is known to have moved only to 0.2 s, and the command that moved it stepped inside that."""
    p = pg
    d = os.path.join(p.env["data"], "why_near")
    os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "examples", "nav_fault", "ref.csv"), d)
    data, p.env["data"] = p.env["data"], d
    open_files(p, "ref.csv")
    p.env["data"] = data
    p.evaluate("""() => { const st = window.__sv.state(), id = st.runs.flatMap((r) => r.signals).find((x) => x.name.startsWith('ctrl.elevator')).id;
      window.__sv.setState({ panel: 'investigate', parted: null, whatChanged: { about: id, a: 6.12, b: 6.38, at: 6.25 } }); }""")
    answered(p)
    assert plain(p.locator(".wh-first").inner_text()) == "Whether anything moved before it cannot be told."
    assert plain(p.locator(".wh-top h4").inner_text()).lower() == "moved about the same time; which came first cannot be told"
    top = p.locator(".wh-top > ul > .wh-row")
    assert top.count() == 3 and p.locator(".wh-top .wh-note").count() == 0 and "ctrl.pitch_cmd [deg]" in top.evaluate_all("(xs) => xs.map((x) => x.dataset.name)")
    said = [plain(x) for x in p.locator(".wh-top .wh-rel").all_inner_texts()]
    assert all(re.fullmatch(r"between \S+ s before and \S+ s after|within \S+ s of it", x) for x in said), said
    # a name that leaves no room beside it: when it moved goes under it, and neither is cut
    assert top.first.evaluate("""(row) => { const name = row.querySelector('.wc-name bdi'), rel = row.querySelector('.wh-rel'), was = name.textContent, box = (e) => e.getBoundingClientRect();
      row.style.width = '420px';                                            // (as in the side panel)
      const beside = box(rel).top < box(name).bottom;
      name.textContent = 'estimator.accelerometer_bias_corrected.longitudinal_axis_filtered [m/s/s]';
      const under = box(rel).top >= box(name).bottom - 1, kept = box(rel).left >= box(row).left - 1 && box(rel).right <= box(row).right + 1 && box(name).right <= box(row).right + 1;
      name.textContent = was; row.style.width = ''; return [beside, under, kept]; }""") == [True, True, True]
    # the fold holds the others, and counts them
    n = int(re.search(r"(\d+) cannot be told", plain(p.locator(".wh-fold").inner_text())).group(1))
    p.locator(".wh-fold").click()
    assert p.locator(".wh-group[data-group=cannotTell] .wh-row").count() == n == 6
    set_language(p, "he")
    p.wait_for_function("document.querySelector('.wh-top h4')?.innerText.includes('אי אפשר לדעת מה זז קודם')")
    assert p.errors == []


def test_with_no_signal_chosen_it_is_what_it_was(heavy):
    p = heavy
    asked = []
    p.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[1]) if "/api/firstchange" in r.url or "/api/jumphere" in r.url else None)
    p.evaluate("window.__sv.setState((s) => ({ cursor: { ...s.cursor, on: true, dual: true, t1: 38, t2: 39.3 } }))")
    right_click_at(p, 38.44)
    p.locator(".menu.ctx button", has_text="What changed?").click()
    p.wait_for_selector(".wc-verdict", timeout=30000)
    assert p.locator(".wh-section").count() == 0 and p.locator(".wc-score").count() > 0 and set(asked) == {"firstchange"}
