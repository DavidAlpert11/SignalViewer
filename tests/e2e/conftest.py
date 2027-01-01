"""Shared e2e browsers: one Playwright driver and one Chromium per kind for the whole run.

Launching Chromium took ~0.85 s per test - as long as a typical test itself. Each test still gets its own
fresh browser *context* (no cookies, storage or pages shared between tests), which is what isolation needs.
A browser that crashed is launched again for the next test, so one crash cannot fail the rest of the run.

    browser     - plain headless Chromium (the app's 2D UI)
    gl_browser  - software WebGL flags (the 3D view, the offline 3D page)
Set SV_CHROMIUM=/path/to/chrome to use an existing browser binary.
"""
import collections
import json
import os
import re
import subprocess
import sys

import pytest

# offline is an invariant: nothing a test does may reach the internet, also where it chooses an online map (three did, and the app they ran
# asked the tile server for real). Every request that leaves this computer goes to a door that is shut; the app's servers inherit it
for _k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
    os.environ[_k] = "http://127.0.0.1:9"
os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1,localhost,::1"

pw = pytest.importorskip("playwright.sync_api")

RUN = os.path.join(os.path.dirname(__file__), "..", "..", "run.py")
_SERVERS = {}              # a server's log file -> how much of it was there when the test in hand began
_BAD = []                  # answers of 500 and more the pages of the test in hand met


def start_app(port: int, env: dict, *args: str) -> subprocess.Popen:
    """run.py as every browser test starts it. What the server says goes to a file beside its home (`<home>.server-<port>.log`): the
    tail of it, with the traceback, is in the report of a test that failed."""
    log = f"{env['HOME']}.server-{port}.log"
    _SERVERS[log] = 0
    with open(log, "wb") as fh:
        return subprocess.Popen([sys.executable, RUN, "--port", str(port), "--no-open", *args], env=env, stdout=fh, stderr=subprocess.STDOUT)


def server_said() -> str:
    """what the servers said since the test in hand began"""
    out = []
    for log, mark in _SERVERS.items():
        try:
            with open(log, "rb") as fh:
                fh.seek(mark)
                new = fh.read().decode("utf-8", "replace")
        except OSError:                                   # (its folder went with its test)
            continue
        if new.strip():
            out.append(new)
    return "\n".join(out)


def _wrong() -> list:
    """the answers of 500 and more of this test: those a page met, and those only the server's log has (no page asked, or it went on)"""
    logged = [f"500 {m}" for m in re.findall(r"unexpected error in (\S+ \S+)", server_said())]
    return [*_BAD, *logged]


def _watch(page_or_context):
    def heard(r):
        if r.status >= 500 and "//127.0.0.1" in r.url:
            _BAD.append(f"{r.status} {r.request.method} {r.url}")
    page_or_context.on("response", heard)
    return page_or_context


def watched(browser):
    """every page of the browser tells of an answer of 500 or more"""
    new_context, new_page = browser.new_context, browser.new_page
    browser.new_context = lambda *a, **kw: _watch(new_context(*a, **kw))
    browser.new_page = lambda *a, **kw: _watch(new_page(*a, **kw))
    return browser


def pytest_configure(config):
    config.addinivalue_line("markers", "answers_500(part): the test makes the server (or a route of its own) answer 500 on purpose, at an address with `part` in it")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    _BAD.clear()
    for log in list(_SERVERS):
        if os.path.isfile(log):
            _SERVERS[log] = os.path.getsize(log)
        else:
            del _SERVERS[log]


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    """An answer of 500 or more fails the test that met it, also where the page went on as if nothing was."""
    outcome = yield
    allowed = [m.args[0] for m in item.iter_markers("answers_500")]
    wrong = [x for x in _wrong() if not any(part in x for part in allowed)]
    if wrong and outcome.excinfo is None:
        outcome.force_exception(AssertionError("the server answered with an error: " + "; ".join(dict.fromkeys(wrong))))


def plain(s) -> str:
    """Text read off the screen without the bidi isolates it is drawn with (frontend/src/i18n/drawn.ts): what a comparison is made with."""
    return re.sub("[\u2066-\u2069]", "", s or "")


def said(text: str):
    """`text` for `has_text=` / `get_by_text`: found whatever isolates it is drawn with."""
    return re.compile("[\u2066-\u2069]*".join(r"\s+" if c == " " else re.escape(c) for c in text))


def settings_section(pg, sec: str) -> None:
    """Settings open on one of its sections (data-sec: look, time, keys, work, sweeps, auto, reports, confluence, net, updates, map, files), the
    groups of limits in it open: since 2026-12-26 one section is shown at a time."""
    pg.evaluate("s => window.__sv.setState({ settingsOpen: true, settingsSection: s })", sec)
    pg.locator(f".dialog.settings [data-sec='{sec}']").wait_for()
    pg.evaluate("document.querySelectorAll('.settings-body details.set-sub').forEach((d) => { d.open = true; })")


def until(pg, timeout: int = 60000, **is_so) -> None:
    """Waits until every one of these is true in the page, and names the ones that are not (a wait of three things joined by && that ran out said nothing)."""
    try:
        pg.wait_for_function(" && ".join(f"({x})" for x in is_so.values()), timeout=timeout)
    except pw.TimeoutError:
        raise AssertionError(f"not after {timeout / 1000:g} s: " + ", ".join(k for k, x in is_so.items() if not pg.evaluate(f"!!({x})")) + f"; {pg.url}") from None


def empty_start(home) -> None:
    """WA-5: a file opens drawn since 2026-12-24; the tests build their own plots, so theirs opens on the empty one
    (test_open_drawn.py is about the drawn start). Call it on a test's home before its page loads."""
    p = os.path.join(str(home), ".signalviewer", "ui_settings.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    got = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            got = json.load(f)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"sv3.openView": "empty", **got}, f)


@pytest.fixture(autouse=True, scope="session")
def _no_rounds_left(tmp_path_factory):
    """SWP-1: rounds are run by a process of their own, which goes on when a test's app is closed: asked to stop."""
    yield
    sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
    from svcore import study_lock
    for study in tmp_path_factory.getbasetemp().rglob("*.svstudy.json"):
        study_lock.ask_stop(str(study), now=True)


_told = collections.Counter()


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_logreport(report):
    """A story's own seconds are what is left beside its checks': together they were counted twice (the parts of the suite are made equal by them)."""
    if type(report).__name__ == "SubtestReport":
        _told[report.nodeid] += report.duration
    elif report.when == "call":
        report.duration = max(0, report.duration - _told.pop(report.nodeid, 0))


STANDS = """() => { const s = window.__svStudy?.state?.(), p = s?.loopProgress, a = window.__svSweeps?.state?.(); if (!s?.study) return null;
  return { error: s.error, unsaved: JSON.stringify(s.study) !== s.saved, step: document.querySelector('.sw-step-btn.on')?.dataset.flow, rounds: s.study.history?.length,
    tables: a?.studies?.map((x) => x.name), closed: a?.undoOrder?.filter((k) => k.startsWith('x:')).length,      // (closed: by a press of a tab's × since the page was loaded)
    loop: p && { running: p.running, starting: p.starting, begin: p.begin, state: p.state, error: p.error, round: p.round, points: p.points?.length, now: p.now, runs: p.runs, runner: p.runner },
    toasts: [...document.querySelectorAll('.toast')].map((x) => x.innerText), dialog: document.querySelector('[role=dialog]')?.innerText, bar: document.querySelector('.rb')?.innerText }; }"""


PAGE = """() => { const s = window.__sv?.state?.(), said = (q) => [...document.querySelectorAll(q)].map((x) => x.innerText.slice(0, 300)); return { url: location.pathname, area: s?.area, busy: s?.busy,
  runs: s?.runs?.map((r) => `${r.id} ${r.format} ${r.signals?.length}`), plots: s?.ws?.tabs?.flatMap((t) => t.plots.map((p) => p.signals.map((x) => x.sig))),
  made: s?.runs?.filter((r) => r.format === 'derived').flatMap((r) => r.signals.map((x) => x.id)), jobs: said('.job'), toasts: said('.toast'), dialogs: said('.dialog'), menus: said('.menu.ctx') }; }"""


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """A test that failed says where the page stood, and the study: a wait that ran out on GitHub's machine only said that it did."""
    rep = (yield).get_result()
    pg = getattr(item, "funcargs", {}).get("pg")
    if rep.failed:
        said = server_said()
        at = said.rfind("Traceback (most recent call last)")
        if said:                                           # how it began (the first error is often the true one) and the last traceback, else the end of what was said
            rep.sections.append(("the server's words", (said[:at].rstrip()[:1500] + "\n...\n" if at > 2100 else "") + said[max(0, at - 600):][:9000] if at >= 0 else said[-3000:]))
    if call.when != "call" or not rep.failed or pg is None:
        return
    try:
        rep.sections.append(("where the page stood", json.dumps(pg.evaluate(PAGE), ensure_ascii=False)[:4000]))
        stood = pg.evaluate(STANDS)
        if stood:
            rep.sections.append(("where the study stood", json.dumps(stood, ensure_ascii=False)[:6000]))
            rep.sections.append(("what ran", json.dumps(pg.evaluate("() => fetch('/api/sweeps/running').then((r) => r.json())"), ensure_ascii=False)[:4000]))
    except Exception:          # noqa: BLE001 - the page is gone: the failure itself is what is told
        pass


PLAIN = ["--no-sandbox"]
GL = ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


@pytest.fixture(scope="session")
def _playwright():
    with pw.sync_playwright() as p:
        yield p


def slowed(browser, times, lag):
    """SV_SLOW=6: every page as on a machine so many times slower; SV_LAG=300: every answer of the server so many ms later - what fails only on GitHub's machines
    fails here."""
    if times <= 1 and not lag:
        return browser

    def slow(new):
        def made(*a, **kw):
            pg = new(*a, **kw)
            cdp = pg.context.new_cdp_session(pg)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": times})
            if lag:
                cdp.send("Network.enable")
                cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": lag, "downloadThroughput": -1, "uploadThroughput": -1})
            return pg
        return made
    new_context = browser.new_context

    def context(*a, **kw):
        ctx = new_context(*a, **kw)
        ctx.new_page = slow(ctx.new_page)
        return ctx
    browser.new_context, browser.new_page = context, slow(browser.new_page)
    return browser


class _Browsers:
    def __init__(self, p):
        self.p, self.live = p, {}

    def get(self, args):
        key = tuple(args)
        b = self.live.get(key)
        if b is None or not b.is_connected():
            exe = os.environ.get("SV_CHROMIUM")
            b = self.p.chromium.launch(args=list(args), **({"executable_path": exe} if exe else {}))
            self.live[key] = watched(slowed(b, float(os.environ.get("SV_SLOW") or 1), float(os.environ.get("SV_LAG") or 0)))
        return b

    def close(self):
        for b in self.live.values():
            try:
                b.close()
            except Exception:
                pass


@pytest.fixture(scope="session")
def _browsers(_playwright):
    bs = _Browsers(_playwright)
    yield bs
    bs.close()


@pytest.fixture()
def browser(_browsers):
    return _browsers.get(PLAIN)


@pytest.fixture()
def gl_browser(_browsers):
    return _browsers.get(GL)
