"""Steps in the Conditions list, for the tests that need one. (Not taken from test_conditions: backend/tests has a file of that name too, and the one met first
in a run is the one Python knows.)"""


def _panel(pg):
    pg.click("nav.rail button[aria-label='Investigate']")
    pg.wait_for_selector(".investigate")


def _new(pg, name, text):
    pg.click(".cond-new")
    pg.fill(".cond-name-in", name)
    pg.fill(".cond-editor [aria-label='When']", text)
    pg.wait_for_function("/stretch/.test(document.querySelector('.cond-preview').textContent)")
