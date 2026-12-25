"""NC2-B: Undo of a deleted made signal gave its chip back over an empty plot; the signal was gone for good."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, settled  # noqa: E402,F401


def _list(pg):
    return S(pg, "(s.runs.find(r => r.format === 'derived')?.signals ?? []).map(x => x.name)")


def test_a_deleted_made_signal_comes_back_with_undo(pg):
    open_files(pg, "run_a.csv")
    rid = S(pg, "s.runs[0].id")
    pg.evaluate("""async (id) => { const post = (b) => fetch('/api/derived', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }).then(r => r.json());
      await post({ op: 'sub', sources: [id + '/Speed', id + '/RPM'], params: {}, name: 'Slip' }); await post({ op: 'abs', sources: ['derived/Slip'], params: {}, name: 'Slip size' });
      const r = await post({ op: 'abs', sources: [id + '/Speed'], params: {}, name: 'Last' });
      window.__sv.setState({ runs: r.runs });
      window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].signals = ['derived/Slip', 'derived/Slip size'].map((sig) => ({ sig, color: '#aa3377', width: 1.5, scale: 1, offset: 0 })); return ws; }); }""", rid)
    pg.locator(".sig", has_text="Slip").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Delete").first.click()
    pg.locator(".dialog .btn.danger, .dialog .btn.primary").last.click()                # what is made from it goes too: asked
    pg.wait_for_function("!(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).some(s => s.name.startsWith('Slip'))")
    assert S(pg, "s.ws.tabs[0].plots[0].signals.length") == 0
    pg.locator(".plot .u-over, .plot").first.hover()
    for _ in range(2):
        pg.keyboard.press("Control+z")
        pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 3")
        assert _list(pg) == ["Slip", "Slip size", "Last"] and S(pg, "s.ws.tabs[0].plots[0].signals.map(x => x.sig)") == ["derived/Slip", "derived/Slip size"]
        assert pg.locator(".chip", has_text="Slip").count() == 2
        pg.keyboard.press("Control+y")
        pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 1")
        assert _list(pg) == ["Last"] and pg.locator(".chip", has_text="Slip").count() == 0
