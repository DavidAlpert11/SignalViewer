"""1.40: the splash - the window shows it at once and starts the server behind it (run.py), the page shows the same
while its code loads (frontend/index.html), and a server that cannot start is said in the window."""
import importlib.util
import json
import os
import sys
import types

from app import splash

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")


def _run_module():
    spec = importlib.util.spec_from_file_location("sv_run_for_test", os.path.join(ROOT, "run.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Events:
    def __init__(self):
        self.handlers = []

    def __iadd__(self, h):
        self.handlers.append(h)
        return self


class FakeWindow:
    def __init__(self, html):
        self.html, self.url, self.calls = html, None, []
        self.events = types.SimpleNamespace(loaded=_Events(), closing=_Events())

    def load_url(self, url):
        self.calls.append(("url", url))
        self.url = url
        for h in self.events.loaded.handlers:
            h()

    def load_html(self, html):
        self.calls.append(("html", html))

    def evaluate_js(self, js):                   # UR3: the app replaces the splash (no history entry)
        self.calls.append(("js", js))
        if js.startswith("location.replace("):
            self.url = json.loads(js[len("location.replace("):-1])
            for h in self.events.loaded.handlers:
                h()

    def get_current_url(self):
        return self.url


def test_the_page_carries_the_same_splash():
    page = open(os.path.join(ROOT, "frontend", "index.html"), encoding="utf-8").read()
    assert splash.body() in page and splash.STYLE in page


def test_the_window_shows_the_splash_then_loads_the_app(monkeypatch):
    run = _run_module()
    made = {}

    def create_window(title, html=None, **kw):
        made["w"] = FakeWindow(html)
        made["kw"] = kw
        return made["w"]

    def start(func, args, **kw):
        func(args)                               # pywebview calls it once the window shows
    monkeypatch.setitem(sys.modules, "webview", types.SimpleNamespace(create_window=create_window, start=start))
    monkeypatch.setattr(run, "window_unavailable_reason", lambda: "")
    monkeypatch.setattr(run, "ensure_ui", lambda **kw: None)
    order = []
    server = types.SimpleNamespace(should_exit=False)

    def serve(args, paths, leading):
        order.append(("serve", "splash shown" if "w" in made else "no window yet"))
        return server, types.SimpleNamespace(is_alive=lambda: False, join=lambda *a: None), "http://127.0.0.1:1"
    monkeypatch.setattr(run, "_serve", serve)
    bound = []
    monkeypatch.setattr(run, "_bind_drop", lambda w: bound.append(w))
    monkeypatch.setattr(run, "_ask_before_close", lambda w, s: None)
    monkeypatch.setattr(sys, "argv", ["run.py", "--no-build"])
    run.main()
    w = made["w"]
    assert "sv-splash" in w.html and "Signal Viewer" in w.html
    assert order == [("serve", "splash shown")]                   # the server starts behind the splash
    # UR3: location.replace - Back never returns to the splash
    assert w.calls == [("js", 'location.replace("http://127.0.0.1:1")')] and bound == [w] and server.should_exit
    assert made["kw"].get("text_select") is True                   # owner, 2026-12-08: any text the app shows can be copied


def test_the_app_falls_back_to_load_url_when_the_window_cannot_run_a_script():
    run = _run_module()
    w = FakeWindow("")

    def no_js(js):
        raise RuntimeError("not ready")
    w.evaluate_js = no_js
    run._go_to(w, "http://127.0.0.1:2")
    assert w.calls == [("url", "http://127.0.0.1:2")]


def test_the_window_and_the_page_say_the_same(monkeypatch):
    """UR4: one opening handed over without a change - the same title, line and status in the window's splash and
    the page's (frontend/index.html), in English and in Hebrew, in the user's theme."""
    import re
    page = open(os.path.join(ROOT, "frontend", "index.html"), encoding="utf-8").read()
    words = lambda h: re.findall(r"<(h1|p|div class=\"sv-splash-status\")>([^<]*)<", h)[:3]   # the splash's three   # noqa: E731
    assert words(splash.page()) == words(page) and words(page)[0][1] == "Signal Viewer"
    for lang, theme in (("he", "light"), ("en", "dark"), ("he", None)):
        mine = splash.personalise(page, lang, theme)
        assert splash.body(lang, theme) in mine and words(splash.page(lang, theme)) == words(mine)
    assert "פותח" in splash.page("he", "light") and 'class="sv-light"' in splash.page("he", "light")
    from app import prefs
    monkeypatch.setattr(prefs, "ui_settings", lambda: {"lang": "he", "theme": "light"})
    assert splash.look() == ("he", "light")
    monkeypatch.setattr(prefs, "ui_settings", lambda: {"theme": "bogus"})
    assert splash.look()[0] == "en"


def test_the_served_page_has_the_users_splash(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main, prefs
    if not os.path.isdir(main.DIST):
        import pytest
        pytest.skip("the UI is not built")
    monkeypatch.setattr(prefs, "ui_settings", lambda: {"lang": "he", "theme": "light"})
    html = TestClient(main.app).get("/").text
    assert splash.body("he", "light") in html
    from app.version import __version__
    assert f'<meta name="sv-version" content="{__version__}"' in html and f"<title>Signal Viewer {__version__}</title>" in html


def test_the_page_carries_the_version():
    """UPp: the top row's version chip reads it at the first render (no wait for /api/updates/state)."""
    page = open(os.path.join(ROOT, "frontend", "index.html"), encoding="utf-8").read()
    out = splash.stamp(page, "1.58.0")
    assert out.count('<meta name="sv-version" content="1.58.0" />') == 1 and "<title>Signal Viewer 1.58.0</title>" in out
    assert out.index("sv-version") < out.index("</head>")


def test_a_server_that_does_not_start_is_said_in_the_window(monkeypatch):
    run = _run_module()

    def boom(*a):
        raise OSError("port in use")
    monkeypatch.setattr(run, "_serve", boom)
    import logging
    w = FakeWindow("")
    run._window_boot(None, [], False, {}, logging.getLogger("t"))(w)
    assert w.calls and w.calls[0][0] == "html" and "port in use" in w.calls[0][1] and "did not start" in w.calls[0][1]
