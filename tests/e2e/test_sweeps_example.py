"""Rule S (owner, trying it, 2026-12-23: "the moment one starts to type even something small it all disappears ... and it
cannot be copied"): a field's example stands beside it - after one character it is still there; *Copy*; *Put it in*, one
Undo; in the Columns table it covers neither the cell under it nor the rest of the row."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import new_column  # noqa: E402
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_workspace import _field, _to_sweeps  # noqa: E402

BOX = ".ex-box[data-example=values]"
TEXT = "window.__svStudy.state().study.search.params.azimuth?.text ?? ''"
CLIP = "navigator.clipboard.readText()"


def _covers(pg, sel):
    a, b = pg.locator(BOX).bounding_box(), pg.locator(sel).first.bounding_box()
    return a["x"] < b["x"] + b["width"] - 1 and b["x"] < a["x"] + a["width"] - 1 and a["y"] < b["y"] + b["height"] - 1 and b["y"] < a["y"] + a["height"] - 1


def test_the_example_stays_is_copied_and_put_in(pg):
    pg.context.grant_permissions(["clipboard-read", "clipboard-write"])
    _to_sweeps(pg)
    # the pasted line, the one field there: its example is in sight with no cursor in it, and after a character
    line = pg.locator(".ss-line")
    ex = pg.locator(".sw-way .ex-line")
    said = ex.locator(".ex-text").first.inner_text()
    assert "Program.exe -o" in said and not line.get_attribute("placeholder")
    line.click()
    pg.keyboard.type("P")
    pg.locator(".sw-way .ex-btn[data-do=copy]").click()
    pg.wait_for_function(f"{CLIP}.then((x) => x === {json.dumps(said)})")
    assert ex.locator(".ex-text").first.inner_text() == said
    line.fill("")
    pg.locator(".sw-way .ex-btn[data-do=put]").click()
    assert line.input_value() == said
    pg.locator(".ss-back").first.click()
    # Columns: the values cell
    pg.locator(".sw-start-nothing").click()
    for n in ("azimuth", "wind"):
        new_column(pg, n)
        pg.wait_for_selector(f".pl-cols tr[data-col={n}]")
    cell = pg.locator(".pl-cols tr[data-col=azimuth] .pl-text")
    top = pg.locator(".pl-cols tr[data-col=wind]").bounding_box()["y"]
    cell.click()
    pg.wait_for_selector(f"{BOX} .ex-btn[data-do=put]")
    words = pg.locator(f"{BOX} .ex-text").first.inner_text()
    assert " to " in words and " step " in words and ":" not in words                       # as a person says it
    assert pg.locator(".pl-cols tr[data-col=wind]").bounding_box()["y"] == top             # no row moved
    assert not _covers(pg, ".pl-cols tr[data-col=wind] .pl-text") and not _covers(pg, ".pl-cols tr[data-col=azimuth] .pl-kind input")       # (the circles of the kinds, in the place of the list)
    described = cell.get_attribute("aria-describedby")
    assert pg.evaluate("i => document.getElementById(i)?.innerText", described).count(words) == 1
    pg.keyboard.type("2")                                                                    # one character: still there
    pg.wait_for_selector(f"{BOX} .ex-btn[data-do=copy]")
    assert pg.locator(f"{BOX} .ex-text").first.inner_text() == words
    pg.locator(f"{BOX} .ex-btn").click()
    pg.wait_for_function(f"{CLIP}.then((x) => x === {json.dumps(words)})")
    assert pg.evaluate("document.activeElement.classList.contains('pl-text')")              # the cursor stays
    pg.keyboard.type("0-80")                                                                 # the question's choices are not covered
    pg.wait_for_selector(".pl-cols tr[data-col=azimuth] .rl-fix")
    pg.wait_for_timeout(400)
    assert not _covers(pg, ".pl-cols tr[data-col=azimuth] .rl-fix")
    pg.keyboard.press("Control+a")
    pg.keyboard.press("Backspace")
    pg.locator(f"{BOX} .ex-btn[data-do=put]").click()
    assert cell.input_value() == words
    pg.keyboard.press("Enter")                                                               # read, kept in the short form
    pg.wait_for_function(f"/^[\\d.]+:[\\d.]+:[\\d.]+$/.test({TEXT})")
    pg.wait_for_selector(BOX, state="detached")
    pg.evaluate("document.activeElement?.blur()")
    pg.keyboard.press("Control+z")                                                           # one Undo
    pg.wait_for_function(f"({TEXT}) === ''")
    # Hebrew, a small window: in words, wholly in sight
    set_language(pg, "he")
    pg.set_viewport_size({"width": 900, "height": 600})
    pg.locator(".pl-cols tr[data-col=azimuth] .pl-text").click()
    pg.wait_for_function(f"document.querySelector('{BOX} .ex-text')?.innerText.includes(' עד ')")
    b = pg.locator(BOX).bounding_box()
    assert b["x"] >= 0 and b["y"] >= 0 and b["x"] + b["width"] <= 900 and b["y"] + b["height"] <= 600
