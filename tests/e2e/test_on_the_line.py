"""LEAP C: the answer drawn on the signal. A recording whose checks file is not met: one press in Checks opens the signal with what was
found on it, at the places the check itself worked out (the server's numbers against the drawn ones, and the pixels), one Undo back."""
import json
import os
import shutil

import pytest

from conftest import plain
from test_features import ROOT, S, env, open_files, pg, set_language  # noqa: F401

HOME = os.path.join(ROOT, "examples", "homework")


@pytest.fixture()
def failed(pg):  # noqa: F811
    d = os.path.join(pg.env["data"], "hw")
    os.makedirs(d, exist_ok=True)
    for f in ("step_measured.csv", "checks.json"):
        shutil.copy(os.path.join(HOME, f), d)
    data, pg.env["data"] = pg.env["data"], d
    open_files(pg, "step_measured.csv", clear=False)
    pg.env["data"] = data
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
    assert rgb[0] > 150 and rgb[1] < 110 and rgb[2] < 120, rgb
    assert plain(p.locator(".answer-bar h2").inner_text()) == "It overshoots by 20.2 %, and settles 0.23 s too late"
    assert "2 of 4 requirements are not met" in p.locator(".answer-bar .ra-lead").inner_text()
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
