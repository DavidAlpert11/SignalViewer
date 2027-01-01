"""LEAP C: the answer drawn on the signal. A recording whose checks file is not met: one press in Checks opens the signal with what was
found on it, at the places the check itself worked out (the server's numbers against the drawn ones, and the pixels), one Undo back."""
import json
import os
import shutil
import subprocess
import sys

import pytest

from conftest import plain
from test_features import ROOT, S, env, open_files, pg, set_language, settled  # noqa: F401


def opened(pg, folder, name, checks="checks.json"):  # noqa: F811
    """An example with its checks file, in a folder of its own."""
    d = os.path.join(pg.env["data"], "of_" + name)
    os.makedirs(d, exist_ok=True)
    for f in (name, checks):
        shutil.copy(os.path.join(ROOT, "examples", folder, f), d)
    data, pg.env["data"] = pg.env["data"], d
    open_files(pg, name, clear=False)
    pg.env["data"] = data


@pytest.fixture()
def failed(pg):  # noqa: F811
    opened(pg, "homework", "step_measured.csv")
    pg.evaluate("window.__sv.setState({ panel: 'log' })")
    pg.locator(".chk-show").first.wait_for(timeout=30000)
    return pg


def drawn(pg):  # noqa: F811
    pg.wait_for_selector("canvas[data-answer]", state="attached", timeout=30000)
    pg.wait_for_function("window.__sv.state().busy === 0 && !document.querySelector('.plot-loading')")
    return json.loads(pg.locator("canvas[data-answer]").get_attribute("data-answer"))


def test_a_press_in_checks_draws_what_the_check_found_and_undo_takes_it_back(failed):
    p = failed
    before = S(p, "JSON.stringify(s.ws)")
    p.locator(".chk-show", has_text="Settles").click()
    got = drawn(p)
    rid = S(p, "s.runs[0].id")
    said = p.evaluate("(r) => fetch(`/api/runs/${r}/checks-file?lang=en`).then((x) => x.json())", rid)
    seen = {r["kind"]: r["seen"] for r in said["results"] if r.get("seen")}
    (x0, x1), (y0, y1), b = got["x"], got["y"], got["box"]
    px = lambda t: b["left"] + (t - x0) / (x1 - x0) * b["width"]                                    # noqa: E731
    py = lambda v: b["top"] + (y1 - v) / (y1 - y0) * b["height"]                                    # noqa: E731
    at = {s["type"]: s for s in got["shapes"]}
    over, sett = seen["overshoot"], seen["settle"]
    near = lambda v: pytest.approx(v, abs=0.6)                                                      # noqa: E731
    assert (at["level"]["y"], at["peak"]["x"], at["peak"]["y0"], at["peak"]["y1"]) == (near(py(over["limit"])), near(px(over["peak"][0])), near(py(over["target"])), near(py(over["peak"][1])))
    assert (at["over"]["x0"], at["over"]["x1"]) == (near(px(over["beyond"][0])), near(px(over["beyond"][1])))
    assert (at["span"]["x0"], at["span"]["x1"], at["span"]["tick"]) == (near(px(sett["from"])), near(px(sett["settled"])), near(px(sett["due"])))
    assert (at["band"]["y0"], at["band"]["y1"]) == (near(py(sett["target"] + sett["band"])), near(py(sett["target"] - sett["band"])))
    assert [x["text"] for x in got["labels"] if x["big"]] == ["Overshoots by 20.2 %", "Settles after 1.73 s"]
    # the picture itself: the peak's dot, and the part beyond the limit reddish under the line
    rgb = p.evaluate("""([x, y]) => { const c = document.querySelector('canvas[data-answer]'), r = window.devicePixelRatio; return [...c.getContext('2d').getImageData(x * r, y * r, 1, 1).data]; }""", [at["peak"]["x"], at["peak"]["y1"]])
    assert p.locator(".plot-head .plot-title, .plot-head .plot-meta, .plot-head .mode-btn").count() == 0       # the head: the signals' names
    assert p.locator(".plot-head .chip").count() == 2
    assert rgb[0] > 150 and rgb[1] < 110 and rgb[2] < 120, rgb
    assert plain(p.locator(".answer-bar h2").inner_text()) == "It overshoots by 20.2 %, and settles 0.23 s too late"
    assert "The other 2 are met: rises in 0.31 s" in p.locator(".answer-bar .ra-lead").inner_text()
    p.keyboard.press("Control+z")
    p.wait_for_function("!document.querySelector('.answer-bar')")
    assert S(p, "JSON.stringify(s.ws)") == before


def test_it_comes_back_with_the_work_and_in_hebrew_and_the_marks_go_alone(failed):
    p = failed
    p.locator(".chk-show").first.click()
    drawn(p)
    set_language(p, "he")
    p.wait_for_function("document.querySelector('.answer-bar h2')?.innerText.includes('חריגת יתר')")
    p.wait_for_function("document.querySelector('canvas[data-answer]')?.dataset.answer.includes('מתייצב')")
    p.locator(".answer-bar .ra-close").click()
    p.wait_for_function("!document.querySelector('.answer-bar') && !document.querySelector('canvas[data-answer]')")
    assert S(p, "s.ws.tabs[0].plots[0].signals.length") == 2


def test_a_file_that_did_not_meet_its_requirements_says_so_over_the_empty_plot(pg):  # noqa: F811
    opened(pg, "homework", "step_measured.csv")
    pg.wait_for_selector(".empty-answer")
    assert plain(pg.locator(".empty-answer-said").inner_text()) == "It overshoots by 20.2 %, and settles 0.23 s too late"
    assert S(pg, "s.ws.tabs[0].plots[0].signals.length") == 0 and S(pg, "s.held.length") == 1           # it opened empty, and nothing more was worked out
    assert pg.locator(".empty-answer .btn.primary").count() == 1 and pg.locator(".tpl-chips .strong").count() == 0
    pg.click(".empty-answer .btn.primary")
    assert len(drawn(pg)["shapes"]) == 5
    pg.keyboard.press("Control+z")
    pg.wait_for_selector(".empty-answer")


def test_beside_what_failed_nothing_else_speaks_and_what_passed_opens_green(failed):
    p = failed
    p.wait_for_selector(".checks[data-checks-ready='1']")
    assert p.locator(".checks section[data-found] .chk-looked").is_visible() is False and p.locator(".chk-else > summary").is_visible()
    assert p.locator(".checks section[aria-label='Limits']").count() == 0
    assert [plain(x) for x in p.locator(".chk-said").all_inner_texts()][0] == "overshoot 20.2 % (at most 10)"
    p.locator(".chk-show", has_text="Overshoot").click()
    drawn(p)
    p.wait_for_function("document.querySelectorAll('.card.bad .chk-said').length === 0")                # the plot says it: its card its name alone


def test_a_limit_a_command_and_what_was_met(pg):  # noqa: F811
    opened(pg, "simulation", "process_plant.h5", "process_plant.checks.json")
    pg.evaluate("window.__sv.setState({ panel: 'log' })")
    show = pg.locator(".chk-show")
    show.first.wait_for(timeout=30000)
    show.first.click()                                                       # following a command
    got = drawn(pg)
    assert {s["type"] for s in got["shapes"]} == {"corridor", "apart", "peak"} and got["labels"][0]["text"] == "7.2 away"
    assert pg.locator(".answer-bar").get_attribute("data-met") == "0"
    show.last.click()                                                        # a limit that was kept
    pg.wait_for_function("document.querySelector('.answer-bar')?.dataset.met === '1'")
    got = drawn(pg)
    assert all(s["ok"] for s in got["shapes"]) and "met" in pg.locator(".answer-bar h2").inner_text()
    assert S(pg, "s.ws.tabs.length") == 1                                     # in place of the one before


def test_the_marks_move_with_their_line(failed):
    """A scale, an offset or a shift in time given to the line in the Inspector: the marks were left where it had been."""
    p = failed
    p.locator(".chk-show").first.click()

    def at():
        got = drawn(p)
        s, b = next(x for x in got["shapes"] if x["type"] == "peak"), got["box"]
        (x0, x1), (y0, y1) = got["x"], got["y"]
        return x0 + (s["x"] - b["left"]) / b["width"] * (x1 - x0), y1 - (s["y1"] - b["top"]) / b["height"] * (y1 - y0)
    t, v = at()
    p.evaluate("window.__sv.state().commit((w) => { Object.assign(w.tabs[0].plots[0].signals.at(-1), { scale: 2, offset: 1, tOffset: 0.5 }); return w; })")
    p.wait_for_function("(y) => { const a = JSON.parse(document.querySelector('canvas[data-answer]')?.dataset.answer ?? 'null'); return a && a.y[1] > y; }", arg=2 * v + 1, timeout=20000)
    settled(p)
    assert at() == (pytest.approx(t + 0.5, abs=0.02), pytest.approx(2 * v + 1, abs=0.02))


def test_a_signal_judged_in_another_unit_is_named_in_it(pg):  # noqa: F811
    d = os.path.join(pg.env["data"], "of_kpa")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "bar.csv"), "w") as fh:
        fh.write("Time,P [bar]\n" + "\n".join(f"{k / 10},{1.06 if k == 50 else 1}" for k in range(100)))
    with open(os.path.join(d, "checks.json"), "w") as fh:
        json.dump({"checks": [{"signal": "P", "hi": 104, "unit": "kPa"}]}, fh)
    data, pg.env["data"] = pg.env["data"], d
    open_files(pg, "bar.csv", clear=False)
    pg.env["data"] = data
    pg.click(".empty-answer .btn.primary")
    assert drawn(pg)["y"][1] > 104
    assert "P [kPa]" in plain(pg.locator(".plot-head .chip .nm").inner_text())
    pg.evaluate("window.__sv.state().commit((w) => { Object.assign(w.tabs[0].plots[0].signals[0], { scale: 1, offset: 0 }); return w; })")
    pg.wait_for_function("document.querySelector('.plot-head .chip .nm')?.textContent.includes('[bar]')")      # the unit is that of what is drawn


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_reports_page_draws_the_same_picture(browser, tmp_path, lang):
    """The page a report is, made by the command line: the app's own drawing in it, with no app and no network."""
    page = tmp_path / "r.html"
    args = [sys.executable, "-m", "signalviewer.cli", "report", os.path.join(ROOT, "examples", "homework", "step_measured.csv"), "--auto", "--lang", lang, "--out", str(page)]
    done = subprocess.run(args, cwd=os.path.join(ROOT, "backend"), env=dict(os.environ, HOME=str(tmp_path), USERPROFILE=str(tmp_path)), capture_output=True, text=True, timeout=300)
    assert page.exists(), done.stdout + done.stderr
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    try:
        p = ctx.new_page()
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(page.as_uri())
        p.wait_for_selector("canvas[data-answer]", state="attached", timeout=30000)
        got = json.loads(p.locator("canvas[data-answer]").first.get_attribute("data-answer"))
        assert {x["type"] for x in got["shapes"]} == {"level", "over", "peak", "band", "span"} and errors == []
        big = [plain(x["text"]) for x in got["labels"] if x["big"]]
        assert big == (["Overshoots by 20.2 %", "Settles after 1.73 s"] if lang == "en" else ["חריגת יתר של 20.2%", "מתייצב אחרי 1.73 שניות"])
        p.locator("canvas[data-answer]").first.scroll_into_view_if_needed()
        if os.environ.get("SV_SHOTS"):
            p.screenshot(path=os.path.join(os.environ["SV_SHOTS"], f"report_{lang}.png"))
    finally:
        ctx.close()
