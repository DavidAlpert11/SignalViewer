"""UP3 / UP3b / UP4 (docs/dev/RUN_UP_MR.md SPEC UP): the first-start question, Settings ▸ Updates, Help / Ctrl+K *Check for
updates*, the notice at start (Update now / Later / Skip this version / required), the failed-update message, and the
version always in sight in the top row.

One server per test, each with its own empty home. The test-only env of contracts_up_mr.md §1 makes a source checkout act
as an installed copy: SV_UPDATES_KIND (the kind), SV_UPDATES_DIR (the folder), SV_UPDATES_SETTLE=0 (no wait for a file to
keep its size), SV_UPDATES_NO_APPLY=1 (apply checks everything but neither starts the helper nor closes the app),
SV_UPDATES_URL (a local latest.json instead of GitHub's). Nothing reaches the internet.

The other e2e files start run.py from the checkout with none of this: the kind is "source", which has no question and no
check (state.noUpdates) - test_a_source_checkout_never_asks keeps that true."""
import hashlib
import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request

import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_features import frames  # noqa: E402
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
KIND = "windows-x64-installer"
NEW = "99.0.0"                                   # newer than any real version
SETUP = f"SignalViewer-Setup-{NEW}.exe"


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start(tmp_path, browser, home_files=None, lang="en-US", setup=None, **extra_env):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    for rel, text in (home_files or {}).items():
        p = home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    port = _free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SV_UPDATES", "SV_NO_UPDATES", "SV_OFFLINE"))}
    env.update(HOME=str(home), USERPROFILE=str(home), **extra_env)
    proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "run.py"), "--port", str(port), "--no-open"],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ctx = None
    try:
        url = f"http://127.0.0.1:{port}"
        for _ in range(120):
            try:
                urllib.request.urlopen(url, timeout=1)
                break
            except Exception:
                time.sleep(0.25)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale=lang)
        if setup:
            setup(ctx)                                 # init scripts / routes before the page loads
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        t0 = time.perf_counter()
        pg.goto(url)
        pg.wait_for_selector(".app")
        pg.t0 = t0                                     # UP4: the start is not slower (measured from the goto)
        pg.home = str(home)
        yield pg
        assert not errors, errors
    finally:
        if ctx:
            ctx.close()
        proc.terminate()
        proc.wait(10)


def _folder(tmp_path, *names):
    d = tmp_path / "updates"
    d.mkdir(exist_ok=True)
    for n in names:
        (d / n).write_bytes(b"MZ" + b"\0" * 4096)       # the installer checks itself when it runs: any bytes count here
    return str(d)


def _env(folder, **more):
    # SV_UPDATES_DELAY=0: the background check at start runs at once (5 s after the server started in a real start)
    return {**{"SV_UPDATES_KIND": KIND, "SV_UPDATES_DIR": folder, "SV_UPDATES_SETTLE": "0", "SV_UPDATES_NO_APPLY": "1",
               "SV_UPDATES_DELAY": "0"}, **more}


def _state(pg):
    return pg.evaluate("fetch('/api/updates/state').then(r => r.json())")


@pytest.fixture()
def installed(tmp_path, browser):
    """An installed copy with a newer Setup in its updates folder, never asked yet."""
    yield from _start(tmp_path, browser, **_env(_folder(tmp_path, SETUP)))


@pytest.fixture()
def answered(tmp_path, browser):
    """An installed copy whose user answered the question (in a folder) - the check runs at start."""
    folder = _folder(tmp_path, SETUP)
    yield from _start(tmp_path, browser, home_files={".signalviewer/ui_settings.json": json.dumps(
        {"updatesMode": "folder", "updatesFolder": folder, "updatesAsked": True})}, **_env(folder))


# ---------------------------------------------------------------- UP3: the first-start question

def test_the_question_default_prefilled_and_not_asked_twice(installed):
    pg = installed
    dlg = pg.locator(".dialog.upg-ask")
    dlg.wait_for(timeout=25000)
    assert "How should Signal Viewer look for new versions?" in dlg.inner_text()
    # the default is *In a folder*, the folder pre-filled from SV_UPDATES_DIR
    assert dlg.locator(".upg-mode-folder input").is_checked()
    assert dlg.locator(".upg-folder-input").input_value().endswith("updates")
    # closing without answering = the default
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.upg-ask", state="detached")
    pg.wait_for_function("fetch('/api/updates/state').then(r => r.json()).then(s => s.asked)")
    s = _state(pg)
    assert s["settings"]["mode"] == "folder" and s["settings"]["folder"].endswith("updates")
    # ... and the first check found the newer Setup
    pg.locator(f".upg-notice[data-version='{NEW}']").wait_for(timeout=25000)
    # not asked again at the next start
    pg.reload()
    pg.wait_for_selector(".app")
    pg.wait_for_function("window.__sv.state().upgState !== null", timeout=15000)
    pg.wait_for_timeout(1500)                                              # guards "nothing happens": not asked again
    assert pg.locator(".dialog.upg-ask").count() == 0


def test_each_choice_is_saved(installed):
    pg = installed
    dlg = pg.locator(".dialog.upg-ask")
    dlg.wait_for(timeout=25000)
    dlg.locator(".upg-mode-off input").check()
    dlg.locator(".upg-ask-ok").click()
    pg.wait_for_function("fetch('/api/updates/state').then(r => r.json()).then(s => s.asked && s.settings.mode === 'off')")
    pg.wait_for_timeout(1500)                                              # guards "nothing happens"
    assert pg.locator(".upg-notice").count() == 0                       # Do not check: nothing looked for
    # Settings ▸ Updates (through the version in the top row): the same choices, saved at once
    pg.locator(".topbar .app-version").click()
    sec = pg.locator(".dialog.settings .upg-how")
    sec.wait_for()
    assert sec.locator(".upg-mode-off input").is_checked()
    sec.locator(".upg-mode-folder-online input").check()
    pg.wait_for_function("fetch('/api/updates/state').then(r => r.json()).then(s => s.settings.mode === 'folder+online')")
    sec.locator(".upg-mode-folder input").check()
    sec.locator(".upg-folder-input").fill("/somewhere/else")
    sec.locator(".upg-folder-input").press("Enter")
    pg.wait_for_function("fetch('/api/updates/state').then(r => r.json()).then(s => s.settings.mode === 'folder' && s.settings.folder === '/somewhere/else')")
    # the version and the kind of installation
    assert pg.locator(".upg-version-value").inner_text().strip() == _state(pg)["version"]
    assert "Windows, installed" in pg.locator(".upg-kind").inner_text()


def test_a_folder_problem_is_said_calmly_in_settings_only(tmp_path, browser):
    gone = str(tmp_path / "no-such-folder")
    files = {".signalviewer/ui_settings.json": json.dumps({"updatesMode": "folder", "updatesFolder": gone, "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(gone)):
        pg.wait_for_function("window.__sv.state().upgState !== null", timeout=15000)
        pg.wait_for_timeout(12000)                                     # guards "nothing pops up": over the start's check and its one re-read
        assert pg.locator(".upg-notice").count() == 0 and pg.locator(".toast").count() == 0   # nothing pops up at start
        pg.locator(".topbar .app-version").click()
        pg.locator(".dialog.settings .upg-check-now").click()
        pg.wait_for_selector(".dialog.settings .upg-check-result", timeout=15000)
        pg.keyboard.press("Escape")
        pg.locator(".topbar .app-version").click()                     # opened again: the state read afresh
        assert "does not exist" in pg.locator(".dialog.settings .upg-folder-problem").inner_text(timeout=10000)
        assert pg.locator(".dialog.settings .upg-last-check").inner_text().startswith("Last checked:")


def test_no_updates_env_asks_nothing(tmp_path, browser):
    for pg in _start(tmp_path, browser, **_env(_folder(tmp_path, SETUP), SV_NO_UPDATES="1")):
        pg.wait_for_function("window.__sv.state().upgState !== null", timeout=15000)
        pg.wait_for_timeout(2500)                                      # guards "nothing happens": a check would have started by now
        assert pg.locator(".dialog.upg-ask").count() == 0 and pg.locator(".upg-notice").count() == 0
        assert _state(pg)["noUpdates"] is True
        pg.locator(".topbar .app-version").click()
        assert "SV_NO_UPDATES" in pg.locator(".dialog.settings .upg-no-updates").inner_text()
        assert pg.locator(".dialog.settings .upg-check-now").count() == 0


def test_offline_shows_online_disabled_with_the_reason(tmp_path, browser):
    for pg in _start(tmp_path, browser, **_env(_folder(tmp_path), SV_OFFLINE="1")):
        dlg = pg.locator(".dialog.upg-ask")
        dlg.wait_for(timeout=25000)
        assert dlg.locator(".upg-mode-folder-online input").is_disabled()
        assert "SV_OFFLINE" in dlg.locator(".upg-online-off").inner_text()
        assert not dlg.locator(".upg-mode-folder input").is_disabled()


def test_a_source_checkout_never_asks(tmp_path, browser):
    """What every other e2e file relies on: run.py from the checkout has no question and no check."""
    for pg in _start(tmp_path, browser):
        pg.wait_for_function("window.__sv.state().upgState !== null", timeout=15000)
        s = _state(pg)
        assert s["kind"] == "source" and s["noUpdates"] is True and s["noUpdatesReason"] == "source"
        pg.wait_for_timeout(2500)                                      # guards "nothing happens": a check would have started by now
        assert pg.locator(".dialog.upg-ask").count() == 0 and pg.locator(".upg-notice").count() == 0


# ---------------------------------------------------------------- UP3b: the version in the window

# UPp: what the top row holds the moment it is first put on the page (before the updates state can have come)
FIRST_PAINT = """
window.__firstTop = null;
new MutationObserver((_, obs) => {
  const top = document.querySelector('.topbar');
  if (!top) return;
  const chip = top.querySelector('button.app-version');
  const area = top.querySelector('.areas .area-btn, .area-name');
  window.__firstTop = { chip: chip ? chip.textContent : null };
  obs.disconnect();
}).observe(document, { childList: true, subtree: true });
"""


@pytest.mark.parametrize("lang", ["en-US", "he-IL"])
def test_the_version_is_on_screen_and_is_the_servers(tmp_path, browser, lang):
    held, let_go = [], []

    def hold(route):
        if let_go:
            route.continue_()
        else:
            held.append(route)                         # the state held back until the row is measured

    def setup(ctx):
        ctx.add_init_script(FIRST_PAINT)
        ctx.route("**/api/updates/state", hold)
    area_x = "document.querySelector('.topbar .areas .area-btn, .topbar .area-name').getBoundingClientRect().left"
    for pg in _start(tmp_path, browser, lang=lang, setup=setup):
        chip = pg.locator(".topbar button.app-version")
        chip.wait_for(timeout=25000)
        diag = pg.evaluate("fetch('/api/diagnostics').then(r => r.json())")
        # UPp: there at the first render with the server's version (written into the page) ...
        first = pg.evaluate("window.__firstTop")
        assert first and first["chip"] == f"v{diag['version']}", first
        # ... and the area buttons do not move when the updates state comes
        x0 = pg.evaluate(f"document.fonts.ready.then(() => {area_x})")
        assert pg.evaluate("window.__sv.state().upgState") is None and held
        let_go.append(True)
        for r in held:
            r.continue_()
        pg.wait_for_function("window.__sv.state().upgState !== null", timeout=15000)
        frames(pg)
        assert abs(pg.evaluate(area_x) - x0) < 0.5
        s = _state(pg)
        assert chip.inner_text().strip() == f"v{s['version']}" == f"v{diag['version']}"
        assert pg.title() == f"Signal Viewer {s['version']}"
        box = chip.bounding_box()
        assert box and box["width"] > 20 and box["height"] > 10                 # readable, not squeezed away
        size = lambda sel: float(pg.evaluate(f"parseFloat(getComputedStyle(document.querySelector('{sel}')).fontSize)"))  # noqa: E731
        assert size(".topbar .app-version") >= size(".topbar .area-btn, .topbar .area-name")   # not smaller than beside it
        # a narrow window: still whole and on top (not the first thing clipped)
        for w in (1024, 820):
            pg.set_viewport_size({"width": w, "height": 700})
            frames(pg)
            whole = chip.evaluate("e => { const r = e.getBoundingClientRect(); const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); "
                                  "return r.left >= 0 && r.right <= innerWidth && e.scrollWidth <= e.clientWidth + 1 && !!hit && e.contains(hit); }")
            assert whole, (lang, w)
        pg.set_viewport_size({"width": 1440, "height": 900})
        # readable in both themes: its text colour differs from its background
        for theme in ("light", "dark"):
            pg.evaluate(f"window.__sv.setState({{ theme: '{theme}' }})")
            pg.wait_for_function(f"document.documentElement.dataset.theme === '{theme}'")
            fg, bg = chip.evaluate("e => { const c = getComputedStyle(e); return [c.color, c.backgroundColor]; }")
            assert fg != bg, (theme, fg, bg)
        chip.click()
        pg.locator(".dialog.settings [data-sec='updates']").wait_for()
        pg.wait_for_function("(() => { const h = document.querySelector(\".dialog.settings [data-sec='updates']\"); "
                             "const b = document.querySelector('.settings-body').getBoundingClientRect(); const r = h.getBoundingClientRect(); "
                             "return r.top >= b.top - 1 && r.top < b.bottom; })()")             # scrolled to Updates


# ---------------------------------------------------------------- UP4: the notice at start

def test_the_notice_later_skip_and_check_now(answered):
    pg = answered
    notice = pg.locator(f".upg-notice[data-version='{NEW}']")
    notice.wait_for(timeout=25000)
    assert f"Version {NEW} is available" in notice.inner_text()
    assert notice.locator(".upg-now").count() == notice.locator(".upg-later").count() == notice.locator(".upg-skip").count() == 1
    notice.locator(".upg-later").click()
    pg.wait_for_selector(".upg-notice", state="detached")
    # Settings ▸ Updates ▸ Check now finds it again and says so in the section
    pg.locator(".topbar .app-version").click()
    pg.locator(".dialog.settings .upg-check-now").click()
    pg.wait_for_selector(f".dialog.settings .upg-check-result:has-text('{NEW}')", timeout=15000)
    notice.wait_for()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.settings", state="detached")
    # Skip this version: saved; a manual check still offers it (Help ▸ Check for updates)
    notice.locator(".upg-skip").click()
    pg.wait_for_selector(".upg-notice", state="detached")
    pg.wait_for_function(f"fetch('/api/updates/state').then(r => r.json()).then(s => s.skipped === '{NEW}')")
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx:not(.sub) button", has_text="Updates").click()
    pg.locator(".menu.ctx.sub button", has_text="Check for updates").click()
    notice.wait_for(timeout=25000)
    assert "skipped" in notice.inner_text()
    # ... and not at the next start
    pg.reload()
    pg.wait_for_selector(".app")
    pg.wait_for_function("window.__sv.state().upgState !== null", timeout=15000)
    pg.wait_for_timeout(4000)                                              # guards "nothing happens": skipped is not offered again
    assert pg.locator(".upg-notice").count() == 0


def test_the_offer_shows_after_a_real_start_delay(tmp_path, browser):
    """A real start: the background check waits 5 s after the server started and the file 2 s to settle - the page's
    check answers "pending" at once and is asked again until the offer comes (UPi)."""
    folder = _folder(tmp_path, SETUP)
    files = {".signalviewer/ui_settings.json": json.dumps({"updatesMode": "folder", "updatesFolder": folder, "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(folder, SV_UPDATES_DELAY="5", SV_UPDATES_SETTLE="2")):
        pg.locator(f".upg-notice[data-version='{NEW}']").wait_for(timeout=30000)
        assert pg.locator(".toast").count() == 0


def test_check_for_updates_in_ctrl_k(answered):
    pg = answered
    pg.locator(".upg-notice").wait_for(timeout=25000)
    pg.locator(".upg-later").click()
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "Check for updates")
    pg.locator(".pal-item[data-cmd='upg-check']").click()
    pg.locator(f".upg-notice[data-version='{NEW}']").wait_for(timeout=25000)


def test_update_now_fetches_then_asks_about_unsaved_work(answered):
    pg = answered
    notice = pg.locator(f".upg-notice[data-version='{NEW}']")
    notice.wait_for(timeout=25000)
    pg.evaluate("window.__sv.setState({ wsRev: window.__sv.state().savedRev + 1, askBeforeClose: true })")   # unsaved work
    notice.locator(".upg-now").click()
    # the copy (its progress through the jobs API), then the existing Save / Don't save / Cancel - Cancel cancels the update
    dlg = pg.locator(".unsaved-dialog")
    dlg.wait_for(timeout=20000)
    dlg.locator(".btn", has_text="Cancel").click()
    pg.wait_for_selector(".unsaved-dialog", state="detached")
    pg.wait_for_selector(".upg-notice.upg-step-offer .upg-note")
    assert os.path.isfile(os.path.join(pg.home, ".signalviewer", "updates", NEW, SETUP))      # fetched to the local computer
    # again, Don't save: apply checks everything (SV_UPDATES_NO_APPLY: nothing started, the app stays)
    notice.locator(".upg-now").click()
    dlg.wait_for(timeout=20000)
    dlg.locator(".btn", has_text="Don't save").click()
    pg.wait_for_selector(".upg-notice .upg-done[data-dry-run='1']", timeout=20000)


def test_an_install_for_all_users_says_windows_will_ask_at_the_offer(tmp_path, browser):
    """UPl: an install for all users (Program Files) updates itself - the notice says beforehand that Windows will ask
    for an administrator's approval, and Update now stays (SV_UPDATES_NEEDS_ADMIN pretends the folder is not writable)."""
    folder = _folder(tmp_path, SETUP)
    files = {".signalviewer/ui_settings.json": json.dumps({"updatesMode": "folder", "updatesFolder": folder, "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(folder, SV_UPDATES_NEEDS_ADMIN="1")):
        notice = pg.locator(f".upg-notice[data-version='{NEW}']")
        notice.wait_for(timeout=25000)
        assert "administrator's approval" in notice.locator(".upg-admin").inner_text()
        assert notice.locator(".upg-now").count() == 1 and notice.locator(".upg-later").count() == 1


def test_a_one_file_copy_fetches_the_setup_and_names_it(tmp_path, browser):
    """UPl: build.bat onefile (one exe, nothing to swap) checks too: Update now copies the Setup to this computer and
    the notice names it with Copy and Open folder - no unsaved-work question, nothing closes."""
    folder = _folder(tmp_path, SETUP)
    files = {".signalviewer/ui_settings.json": json.dumps({"updatesMode": "folder", "updatesFolder": folder, "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(folder, SV_UPDATES_KIND="windows-x64-onefile")):
        opened = []
        pg.route("**/api/updates/reveal", lambda route: (opened.append(route.request.post_data_json),
                                                         route.fulfill(json={"folder": "x"})))
        notice = pg.locator(f".upg-notice[data-version='{NEW}']")
        notice.wait_for(timeout=25000)
        pg.evaluate("window.__sv.setState({ wsRev: window.__sv.state().savedRev + 1, askBeforeClose: true })")
        notice.locator(".upg-now").click()
        notice.locator(".upg-manual-path").wait_for(timeout=20000)
        assert pg.locator(".unsaved-dialog").count() == 0
        path = notice.locator(".upg-manual-path .upg-path").inner_text().strip()
        assert path == os.path.join(pg.home, ".signalviewer", "updates", NEW, SETUP) and os.path.isfile(path)
        assert "run this Setup" in notice.locator(".upg-manual").inner_text()
        notice.locator(".upg-manual-path .upg-path-open").click()
        for _ in range(40):
            if opened:
                break
            pg.wait_for_timeout(100)
        assert opened == [{"path": path}]


def test_a_failed_update_offers_try_again(tmp_path, browser):
    """UPl: a failed update's file is kept for one Try again - the notice offers it, and it runs the update again
    (SV_UPDATES_NO_APPLY: checked and ready, nothing started)."""
    msg = {"ok": False, "version": NEW, "from": "1.57.0", "kind": KIND, "message": "Setup ended with code 5.",
           "log": "/home/x/.signalviewer/logs/update.log", "at": 1}
    files = {".signalviewer/updates/last-update.json": json.dumps(msg),
             f".signalviewer/updates/{NEW}/{SETUP}": "MZ" + "\0" * 4096,
             ".signalviewer/ui_settings.json": json.dumps({"updatesMode": "off", "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(_folder(tmp_path))):
        box = pg.locator(".upg-notice.upg-message.bad")
        box.wait_for(timeout=25000)
        assert box.locator(".upg-log-path .upg-path-open").count() == 1          # Open folder beside the log's path
        box.locator(".upg-msg-retry").click()
        pg.wait_for_selector(".upg-notice .upg-done[data-dry-run='1']", timeout=20000)
        pg.wait_for_function("fetch('/api/updates/state').then(r => r.json()).then(s => s.message === null)")


def test_a_pending_update_is_said_calmly_and_can_be_cancelled(tmp_path, browser):
    """UPl: the folder was in use - the message is calm (the update waits for the next start), and Settings ▸ Updates
    shows the waiting update with Cancel."""
    msg = {"ok": False, "pending": True, "version": NEW, "from": "1.57.0", "kind": "windows-x64-portable",
           "message": "The update will be installed the next time Signal Viewer starts and nobody else is using this folder.",
           "log": "/home/x/.signalviewer/logs/update.log", "at": 1}
    pend = {"version": NEW, "kind": "windows-x64-portable", "appDir": "/x/SignalViewer", "tries": 1, "error": "in use", "at": 1}
    files = {".signalviewer/updates/last-update.json": json.dumps(msg), ".signalviewer/updates/pending.json": json.dumps(pend),
             ".signalviewer/ui_settings.json": json.dumps({"updatesMode": "off", "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(_folder(tmp_path), SV_UPDATES_KIND="windows-x64-portable")):
        box = pg.locator(".upg-notice.upg-message.pending")
        box.wait_for(timeout=25000)
        assert "nobody else is using this folder" in box.inner_text() and box.locator(".upg-log-path").count() == 0
        box.locator(".upg-dismiss").click()
        pg.locator(".topbar .app-version").click()
        row = pg.locator(".dialog.settings .upg-pending-row")
        row.wait_for(timeout=10000)
        assert NEW in row.inner_text() and "try 1 of 3" in row.inner_text()
        row.locator(".upg-pending-cancel").click()
        pg.wait_for_selector(".dialog.settings .upg-pending-row", state="detached", timeout=10000)
        assert not os.path.exists(os.path.join(pg.home, ".signalviewer", "updates", "pending.json"))


def test_a_required_online_version_has_no_later_and_no_skip(tmp_path, browser):
    pkg = tmp_path / "rel"
    pkg.mkdir()
    data = b"MZ" + b"\1" * 8192
    (pkg / SETUP).write_bytes(data)
    (pkg / "latest.json").write_text(json.dumps({"version": NEW, "required": True, "notes": "https://example.invalid/notes",
        "packages": {KIND: {"file": SETUP, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}}}), encoding="utf-8")

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(pkg), **k)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/latest.json"
        for pg in _start(tmp_path, browser, home_files={".signalviewer/ui_settings.json": json.dumps(
                {"updatesMode": "folder+online", "updatesFolder": "", "updatesAsked": True})},
                **_env(_folder(tmp_path), SV_UPDATES_URL=url)):
            notice = pg.locator(f".upg-notice.required[data-version='{NEW}']")
            notice.wait_for(timeout=25000)
            assert "required" in notice.inner_text()
            assert notice.locator(".upg-later").count() == 0 and notice.locator(".upg-skip").count() == 0
            assert notice.locator(".upg-whats-new").count() == 1
            notice.locator(".upg-now").click()                               # downloaded, size and sha256 checked
            pg.wait_for_selector(".upg-notice .upg-done[data-dry-run='1']", timeout=20000)
    finally:
        srv.shutdown()


def test_a_failed_update_says_so_at_the_next_start(tmp_path, browser):
    msg = {"ok": False, "version": NEW, "from": "1.57.0", "kind": KIND, "message": "The new version could not be installed - the disk is full.",
           "log": "/home/x/.signalviewer/logs/update.log", "at": 1}
    files = {".signalviewer/updates/last-update.json": json.dumps(msg),
             ".signalviewer/ui_settings.json": json.dumps({"updatesMode": "off", "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(_folder(tmp_path))):
        box = pg.locator(".upg-notice.upg-message.bad")
        box.wait_for(timeout=25000)
        text = box.inner_text()
        assert "disk is full" in text and "1.57.0" in text and "update.log" in text
        box.locator(".upg-dismiss").click()
        pg.wait_for_selector(".upg-notice", state="detached")
        pg.wait_for_function("fetch('/api/updates/state').then(r => r.json()).then(s => s.message === null)")


def test_the_start_is_not_slower(tmp_path, browser):
    """UP4: the check runs after the first render - an installed copy that looks in its folder at start (and waits for
    the file to settle) shows the welcome screen as fast as one that never checks (SV_NO_UPDATES). Best of three each,
    from goto to the examples on the welcome screen (they come from the server); printed for the log."""
    folder = _folder(tmp_path, SETUP)
    asked = {".signalviewer/ui_settings.json": json.dumps({"updatesMode": "folder", "updatesFolder": folder, "updatesAsked": True})}

    def best(label, env, files):
        times = []
        for i in range(3):
            d = tmp_path / f"{label}-{i}"
            d.mkdir()
            for pg in _start(d, browser, home_files=files, **env):
                pg.locator(".examples-line").first.wait_for(timeout=20000)
                times.append(time.perf_counter() - pg.t0)
        return min(times)
    for left in (2, 1, 0):                                                  # (a machine that other tests share: both measured again before it is said)
        base = best(f"off{left}", _env(folder, SV_NO_UPDATES="1"), {})
        checking = best(f"on{left}", _env(folder, SV_UPDATES_SETTLE="2"), asked)
        if checking < base + 0.3:
            break
    print(f"UP4: goto -> the welcome's examples: {base:.3f} s without updates, {checking:.3f} s with the check ({os.cpu_count()} CPUs)")
    assert checking < base + 0.3, (base, checking)


def test_check_now_says_latest_and_a_damaged_file_is_said(tmp_path, browser):
    """The walk (WB): a folder holding only this version - Check now says *You have the latest version* (it said "not
    reachable"); a newer file that never opens as a whole package is said in Settings, not silently ignored."""
    folder = _folder(tmp_path, "SignalViewer-1.0.0-Windows-x64-portable.zip")
    files = {".signalviewer/ui_settings.json": json.dumps({"updatesMode": "folder", "updatesFolder": folder, "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(folder, SV_UPDATES_KIND="windows-x64-portable")):
        pg.wait_for_function("window.__sv.state().upgState !== null", timeout=15000)
        pg.locator(".topbar .app-version").click()
        pg.locator(".dialog.settings .upg-check-now").click()
        pg.wait_for_selector(".dialog.settings .upg-check-result:has-text('You have the latest version')", timeout=15000)
        with open(os.path.join(folder, f"SignalViewer-{NEW}-Windows-x64-portable.zip"), "wb") as f:
            f.write(b"PK\3\4damaged" * 100)
        pg.locator(".dialog.settings .upg-check-now").click()
        pg.wait_for_selector(".dialog.settings .upg-check-result:has-text('Settings ▸ Updates says why')", timeout=15000)
        pg.keyboard.press("Escape")
        pg.locator(".topbar .app-version").click()                     # opened again: the state read afresh
        assert "not complete" in pg.locator(".dialog.settings .upg-folder-problem").inner_text(timeout=10000)
        assert pg.locator(".upg-notice").count() == 0


def test_a_pip_install_shows_only_what_applies_and_the_next_check(tmp_path, browser):
    """WB2: a pip install has no updates folder - Settings ▸ Updates offers online or not at all, with no folder box,
    folder problem or package signature; and the section says when the next check is."""
    folder = _folder(tmp_path)
    files = {".signalviewer/ui_settings.json": json.dumps({"updatesMode": "folder", "updatesFolder": folder, "updatesAsked": True})}
    for pg in _start(tmp_path, browser, home_files=files, **_env(folder, SV_UPDATES_KIND="pip",
                                                                     SV_UPDATES_URL="http://127.0.0.1:9/latest.json")):
        pg.wait_for_function("window.__sv.state().upgState !== null", timeout=15000)
        pg.locator(".topbar .app-version").click()
        sec = pg.locator(".dialog.settings")
        sec.locator(".upg-pip-hint").wait_for(timeout=10000)
        assert sec.locator(".upg-folder-input, .upg-folder-pick, .upg-folder-hint, .upg-folder-problem, .upg-signature").count() == 0
        assert sec.locator(".upg-mode-off input").is_checked()                 # the folder choice is no check for pip
        sec.locator(".upg-mode-folder-online").click()
        pg.wait_for_function("fetch('/api/updates/state').then(r => r.json()).then(s => s.settings.mode === 'folder+online')")
        sec.locator(".upg-check-now").click()
        sec.locator(".upg-check-result").wait_for(timeout=15000)
        pg.keyboard.press("Escape")
        pg.locator(".topbar .app-version").click()
        assert pg.locator(".dialog.settings .upg-next-check").inner_text(timeout=10000).startswith("Next check:")
