"""A notice goes by itself - but not one a person had no time to use: not while the page was held by its own work, and not
from under the pointer on its button."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401

SAY = "() => window.__sv.state().toast({ kind: 'info', text: 'a track was made', action: { label: 'Compare', run: () => {} } })"


def test_a_notice_does_not_leave_while_the_page_is_held_or_the_pointer_is_on_its_button(pg):
    # said, and at once the page is held for longer than the notice lives (as while a 3D map is first drawn)
    pg.evaluate(f"() => {{ ({SAY})(); const t = performance.now(); while (performance.now() - t < 6000) {{}} }}")
    pg.wait_for_timeout(500)                                     # guards "nothing happens": the notice does not leave as the page wakes
    button = pg.locator(".toast button", has_text="Compare")
    assert button.count() == 1
    button.hover()
    pg.wait_for_timeout(6000)                                    # (longer than its life)
    assert button.count() == 1
    pg.mouse.move(5, 5)
    button.wait_for(state="detached")                            # ... and then it goes
