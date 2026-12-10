"""REV B1: a layout template carries the user's groups of signals - saved by signal name on the file's slot, made
again (joined by name) when the template opens on another file."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg, sig, template_strip  # noqa: E402,F401


def test_a_template_carries_the_groups_of_signals(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.evaluate("""() => window.__sv.state().commit(ws => { const r = window.__sv.state().runs[0].id;
        ws.sigGroups = [{ name: 'Drive', sigs: [r + '/Speed', r + '/RPM'] }]; return ws; })""")
    template_strip(pg); pg.locator(".tpl-strip-save").click()
    pg.wait_for_selector(".tpl-editor")
    pg.locator(".tpl-editor input").first.fill("Grouped layout")
    pg.locator(".tpl-editor .btn.primary").click()
    pg.wait_for_selector(".tpl-details h3:has-text('Grouped layout')")
    pg.keyboard.press("Escape")
    for r in S(pg, "s.runs.map(r => r.id)"):
        pg.evaluate(f"fetch('/api/runs/{r}', {{method: 'DELETE'}})")
    pg.evaluate("window.__sv.setState({ runs: [], ws: { ...window.__sv.state().ws, sigGroups: [] } })")
    open_files(pg, "run_b.csv", clear=False)
    pg.click(".stage-bar .more-tabs"); menu_item(pg, "Open a template")
    pg.locator(".tpl-item", has_text="Grouped layout").click()
    pg.wait_for_selector(".tpl-details .btn.primary:not([disabled])")
    pg.locator(".tpl-details .btn.primary").click()
    b = S(pg, "s.runs.find(r => r.name === 'run_b.csv').id")
    pg.wait_for_function(f"(window.__sv.state().ws.sigGroups || []).some(g => g.name === 'Drive' && g.sigs.join() === '{b}/Speed,{b}/RPM')",
                         timeout=20000)
