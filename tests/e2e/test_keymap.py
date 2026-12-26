"""KB-2 (owner, 2026-12-26): the keys a person can change - Settings ▸ Keyboard: a new key works and is said everywhere, one that is taken
is swapped, a fixed one is refused, a ready set, back to the default; kept from one start to the next."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_files, pg, sig  # noqa: E402,F401

ON = "window.__sv.state().cursor.on"


def _keys(pg):
    pg.evaluate("window.__sv.setState({ helpOpen: true })")
    pg.locator(".dialog.help .help-keys").click()                                # from the shortcuts sheet
    pg.wait_for_selector(".dialog.settings .set-keyset")
    pg.locator(".key-list").wait_for()
    # every section's name is in sight (they were in one row, the last ones cut off)
    assert pg.evaluate("(() => { const n = document.querySelector('.set-sections'), r = n.getBoundingClientRect(); return [...n.children].every((c) => { const b = c.getBoundingClientRect(); return b.left >= r.left - 1 && b.right <= r.right + 1 && b.bottom <= r.bottom + 1; }); })()")


def _press_on(pg, cmd, key):
    pg.locator(f".key-list li[data-key={cmd}] .key-now").click()
    pg.keyboard.press(key)


def test_a_key_is_changed_swapped_refused_and_given_back(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    _keys(pg)
    row = pg.locator(".key-list li[data-key=cursor]")
    _press_on(pg, "cursor", "Escape")                                            # asked, and let go: nothing changed, the dialog stays
    assert row.locator(".kbd").inner_text() == "C" and pg.locator(".dialog.settings").count() == 1
    _press_on(pg, "cursor", "Enter")
    assert "always keeps its own meaning" in row.locator(".key-ask").inner_text()
    pg.keyboard.press("m")
    assert "Swap" in row.locator(".key-ask").inner_text()
    row.locator(".key-swap").click()
    assert [pg.locator(f".key-list li[data-key={c}] .kbd").inner_text() for c in ("cursor", "solo")] == ["M", "C"]
    _press_on(pg, "cursor", "j")                                                 # a free one is taken at once
    row.locator(".kbd", has_text="J").wait_for()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.settings", state="detached")
    assert "(J" in pg.locator(".cursor-btn").first.get_attribute("title")
    on = pg.evaluate(ON)
    pg.keyboard.press("j")
    pg.wait_for_function(f"{ON} === {'false' if on else 'true'}")
    pg.keyboard.press("m")                                                       # M was C's, then given back: Show one plot has it no more
    pg.wait_for_timeout(200)
    assert pg.evaluate(ON) != on
    # kept: the next start has it
    pg.wait_for_timeout(600)
    pg.reload(); pg.wait_for_selector(".cursor-btn")
    pg.wait_for_function("document.querySelector('.cursor-btn').title.includes('(J')")
    _keys(pg)
    pg.locator(".key-back-all").click()
    pg.wait_for_function("document.querySelector('.key-list li[data-key=cursor] .kbd').textContent === 'C'")
    pg.locator(".set-keyset [data-set=matlab]").click()
    assert pg.locator(".key-list li[data-key=cursor] .kbd").inner_text() == "Ctrl+I"
    pg.locator(".set-keyset [data-set=own]").click()
    pg.keyboard.press("Escape")
    pg.wait_for_function("document.querySelector('.cursor-btn').title.includes('(C')")


def test_the_keys_in_hebrew(pg):
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.documentElement.dir === 'rtl'")
    _keys(pg)
    pg.locator(".set-keyset [data-set=left]").click()
    li = pg.locator(".key-list li[data-key=play]")
    assert li.locator(".kbd").inner_text() == "G"
    name, key = li.locator("> span").bounding_box(), li.locator(".key-now").bounding_box()
    assert key["x"] < name["x"]                                                   # the key at the row's end: the left
    pg.locator(".set-keyset [data-set=own]").click()
