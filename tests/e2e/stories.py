"""A story (ARCH-2): one thing a person does, the data opened once, many checks along the way, each reported by itself.

    def test_two_runs_are_compared(story):
        story.opens("three runs", lambda: open_files(story.pg, "a.csv", "b.csv"))
        @story.check("a row shows its difference")
        def _():
            ...

Every check starts from what `opens` left on the screen, whatever the check before it did: the app's state is put back, and on the server
what was made or changed since. Files opened, closed or joined since, or a check that failed: the data is opened again, as a new user -
one failure neither hides the next nor causes it. So a check may be run alone:

    SV_CHECK="shows its difference" python -m pytest tests/e2e/test_story_compare.py       (a part of its name)
    SV_SHOTS=/some/folder                                                                   the pictures of story.shot()
"""
import os

import pytest

from test_features import env, new_user, pg, settled  # noqa: F401

KEEP = """() => { const s = window.__sv.state(), not = ['busy', 'jobs', 'toasts', 'dataVersion', 'recent'];
  window.__story = Object.fromEntries(Object.entries(s).filter(([k, v]) => typeof v !== 'function' && !not.includes(k))); }"""

# -> false: this page cannot be put back, its data is opened again
BACK = """async () => {
  const kept = window.__story;
  if (!kept) return false;
  const frames = (n) => new Promise((r) => { const f = (k) => (k ? requestAnimationFrame(() => f(k - 1)) : r()); f(n); });
  const send = (url, method, body) => fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: body && JSON.stringify(body) });
  const files = (runs) => JSON.stringify(runs.filter((r) => r.format !== 'derived').map((r) => [r.id, r.name, r.timeOffset ?? 0, r.signals.map((s) => s.id)]));
  const made = (runs) => runs.find((r) => r.format === 'derived')?.signals ?? [];
  const change = (s) => JSON.stringify(s.transform ?? null);
  let runs = await (await fetch('/api/runs')).json();
  if (files(runs) !== files(kept.runs)) return false;
  const had = new Map(made(kept.runs).map((s) => [s.id, s]));
  for (const s of made(runs)) if (!had.has(s.id)) await send('/api/derived/' + encodeURIComponent(s.name), 'DELETE');
  const was = new Map(kept.runs.flatMap((r) => r.signals).map((s) => [s.id, s]));
  const specs = Object.fromEntries(runs.flatMap((r) => r.signals).filter((s) => was.has(s.id) && change(s) !== change(was.get(s.id))).map((s) => [s.id, was.get(s.id).transform ?? null]));
  if (Object.keys(specs).length) await send('/api/transforms', 'POST', { specs });
  runs = await (await fetch('/api/runs')).json();
  const says = (list) => JSON.stringify(list.flatMap((r) => r.signals).map((s) => [s.id, s.op ?? null, change(s)]));
  if (says(runs) !== says(kept.runs)) return false;
  // what a panel or a dialog keeps for itself goes with it: closed, and opened anew
  window.__sv.setState({ panel: null, menu: null, whatChanged: null, parted: null, toasts: [] });
  await frames(2);
  window.__sv.setState({ ...kept, runs, toasts: [], dataVersion: window.__sv.state().dataVersion + 1 });
  await frames(2);
  return true;
}"""


class Story:
    def __init__(self, pg, subtests):                                          # noqa: F811
        self.pg, self.subtests = pg, subtests
        self.how, self.data, self.as_opened, self.failed, self.lost = [], "", False, False, None
        self.size = pg.viewport_size

    def opens(self, data, how, ready=None, more=False):
        """The data of the checks that follow, and what is on the screen when each begins. ready: what the page (js) must say by then - an
        answer put back is asked for again. more: on top of what is open, as it was opened."""
        if more and self.lost is None:
            self.how, self.data, first = [*self.how, how], data, how
        else:
            self.how, self.data, first = [*(self.how if more else []), how], data, None
        self.ready = ready
        with self.subtests.test(f"{data}: opened"):
            self.lost = "it did not open"
            if first is None or not self._back():
                self._again()
            else:
                self._run([first])
            self.lost = None

    def _wanted(self, name):
        return os.environ.get("SV_CHECK", "") in f"{self.data}: {name}"

    def _run(self, how):
        for h in how:
            h()
        self._wait()
        self.pg.evaluate(KEEP)
        self.as_opened, self.failed = True, False

    def _wait(self):
        settled(self.pg)
        if self.ready:
            self.pg.wait_for_function(self.ready, timeout=30000)

    def _again(self):
        self.pg.evaluate("localStorage.clear()")
        self.pg.goto("about:blank")                                            # the page saves its settings a moment late: after they were deleted, without this
        new_user(self.pg)
        self.pg.set_viewport_size(self.size)
        self._run(self.how)

    def _back(self):
        if self.pg.viewport_size != self.size:
            self.pg.set_viewport_size(self.size)
        if self.as_opened:
            return True
        if self.failed:
            return False
        try:
            settled(self.pg, timeout=5000)
            if not self.pg.evaluate(BACK):
                return False
            self._wait()
            return True
        except Exception:                                                      # noqa: BLE001  (a page that was left, a list that did not answer)
            return False

    def check(self, name):
        def run(fn):
            if not self._wanted(name):
                return
            with self.subtests.test(f"{self.data}: {name}"):
                assert self.lost is None, f"not checked: {self.data} - {self.lost}"
                if not self._back():
                    self._again()
                self.as_opened = False
                try:
                    fn()
                    said = [*self.pg.errors]
                    assert not said, said                                      # an error of the page is the check's it came in
                except BaseException:
                    self.failed = True                                         # the next one starts on a new page
                    self.pg.errors.clear()
                    raise
        return run

    def shot(self, name):
        if os.environ.get("SV_SHOTS"):
            self.pg.evaluate("window.__sv.setState({ toasts: [] })")
            self.pg.wait_for_timeout(1000)
            os.makedirs(os.environ["SV_SHOTS"], exist_ok=True)
            self.pg.screenshot(path=os.path.join(os.environ["SV_SHOTS"], f"{name}.png"))


@pytest.fixture()
def story(pg, subtests):                                                       # noqa: F811
    return Story(pg, subtests)
