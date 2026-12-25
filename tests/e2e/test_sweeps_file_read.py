"""A table as a supplier sends it - a title above the names, units under them, blanks that mean "as above", a mean at the bottom: what was read so is
said on Columns with its row, and a person may choose otherwise, and take it back."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _idle, _to_sweeps  # noqa: E402
from test_sweeps_ready_tables import _close_studies, _open_table, _step  # noqa: E402

BODY = "Test report 2281;;;;\n\nSample;Primer;Cure;Repeat;Peel\nNo.;;°C;;N/mm\n" + "".join(
    f"{i * 6 + c * 2 + k + 1};{p if c == k == 0 else ''};{80 + 20 * c if k == 0 else ''};{k + 1};{3 + i + c / 3 + k / 7:.2f}\n".replace(".", ",")
    for i, p in enumerate(("P-10", "P-20", "P-30")) for c in range(3) for k in range(2)).replace("P,", "P-") + "Total / mean;;;;4,5\n"


def _plain(x):
    return "".join(c for c in x if c not in "\u2066\u2067\u2068\u2069\u200e")


def test_the_reading_is_said_and_may_be_chosen(pg, tmp_path):
    (tmp_path / "lab.csv").write_text("\ufeff" + BODY, encoding="utf-8")
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "lab.csv")
    _step(pg, "roles")
    note = pg.locator("[data-testid=sw-file-read]")
    assert "The names of the columns are in row 3 of the file" in _plain(note.inner_text()) and "Row 4 of the file has the units" in _plain(note.inner_text())
    assert pg.evaluate("window.__svSweeps.doc().columns.map((c) => c.name)") == ["Sample", "Primer", "Cure", "Repeat", "Peel"]
    assert pg.locator("tr[data-col='Peel']").inner_text().startswith("Peel [N/mm]")
    pg.locator(".ec-more").click()                                               # the tools that put a table right are in front
    assert "Table tools" in [x.strip() for x in pg.locator(".menu.ctx button").all_inner_texts()]
    pg.keyboard.press("Escape")
    note.locator("[data-act=file-read]").click()
    rows = pg.locator(".frd-rows tr")
    assert rows.nth(0).inner_text().split()[1:3] == ["Test", "report"] and pg.locator(".frd-rows tr.names").get_attribute("data-row") == "3"
    lead = pg.locator(".ec-lead").inner_text()
    pg.locator(".frd-check input").uncheck()
    pg.locator("[data-act=frd-take]").click()
    pg.wait_for_selector(".frd", state="detached")
    _idle(pg)
    pg.wait_for_function("() => window.__svSweeps.doc().tables[0].recipe.read?.fill === false")
    pg.wait_for_function("(was) => document.querySelector('.ec-lead').innerText !== was", arg=lead)         # (blank is one more Primer)
    note.locator("[data-act=file-read]").click()
    pg.locator("[data-act=frd-auto]").click()
    pg.wait_for_function("(was) => document.querySelector('.ec-lead').innerText === was", arg=lead)
    assert not pg.evaluate("window.__svSweeps.doc().tables[0].recipe.read")
