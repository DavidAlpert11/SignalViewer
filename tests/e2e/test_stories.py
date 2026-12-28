"""What a story promises (stories.py): a check begins from what was opened, whatever the one before it did - left changed, or failed."""
import pytest

pytest.importorskip("playwright.sync_api")
from stories import Story, env, pg  # noqa: E402,F401
from test_features import S, open_files, sig  # noqa: E402


class Heard:
    """pytest's subtests, kept instead of reported"""

    def __init__(self):
        self.said = []

    def test(self, msg):
        heard = self

        class One:
            def __enter__(self):
                pass

            def __exit__(self, _kind, error, _tb):
                heard.said.append((msg, error))
                return isinstance(error, Exception)
        return One()


def test_a_check_begins_from_what_was_opened(pg):                              # noqa: F811
    heard = Heard()
    story = Story(pg, heard)

    def opened():
        open_files(pg, "run_a.csv")
        sig(pg, "Speed").click()
        pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    story.opens("a file", opened)
    now = lambda: S(pg, "({ page: window.__page, lang: s.lang, panel: s.panel, tabs: s.ws.tabs.length, on: s.ws.tabs[0].plots[0].signals.length, past: s.past.length, runs: s.runs.map(r => r.name), changed: s.runs.flatMap(r => r.signals).filter(x => x.transform).length })")     # noqa: E731
    first = now()

    def upset():
        pg.evaluate("""async () => { const s = window.__sv.state(), id = s.runs[0].id + '/Speed', post = (u, b) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) });
          await post('/api/derived', { op: 'abs', sources: [id], params: {}, name: 'size' }); await post('/api/transforms', { specs: { [id]: { scale: 2 } } });
          s.commit(w => { w.tabs[0].plots[0].signals = []; return w; }); window.__sv.setState({ lang: 'he', panel: 'analysis', runs: await (await fetch('/api/runs')).json() }); }""")
        assert now() != first

    @story.check("one that leaves everything changed")
    def _():
        pg.evaluate("window.__page = 'the same page'")
        upset()

    @story.check("the next: put back, on the same page")
    def _():
        assert now() == {**first, "page": "the same page"}
        assert pg.evaluate("async () => (await (await fetch('/api/runs')).json()).flatMap(r => r.signals).every(s => !s.transform && s.name !== 'size')")

    @story.check("one that opens another file and fails")
    def _():
        open_files(pg, "run_b.csv", clear=False)
        raise AssertionError("on purpose")

    @story.check("the next: opened again")
    def _():
        assert now() == first

    @story.check("one that breaks the page")
    def _():
        pg.evaluate("setTimeout(() => { throw new Error('of the page') })")
        pg.wait_for_timeout(200)

    @story.check("the next: not told of it")
    def _():
        assert now() == first

    def will_not():
        raise RuntimeError("no such file")
    story.opens("what will not open", will_not)

    @story.check("its check")
    def _():
        raise AssertionError("never run")
    failed = {m: str(e) for m, e in heard.said if e}
    assert set(failed) == {"a file: one that opens another file and fails", "a file: one that breaks the page", "what will not open: opened", "what will not open: its check"}, failed
    assert "of the page" in failed["a file: one that breaks the page"] and failed["what will not open: its check"].startswith("not checked: what will not open")
    assert len(heard.said) == 9
