"""Helper. from sv import app;  with app(PORT, OUT_DIR, lang='en') as pg: ...  -> a Playwright page on Sweeps (1440x900)."""
import contextlib, os, sys
sys.path.insert(0, "/home/user/SignalViewer/tests/e2e")
from playwright.sync_api import sync_playwright
@contextlib.contextmanager
def app(port, out, lang="en", w=1440, h=900):
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/opt/pw-browsers/chromium", args=["--no-sandbox"])
        pg = b.new_context(viewport={"width": w, "height": h}).new_page()
        pg.set_default_timeout(8000)
        pg.errors = []; pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.shot = lambda n: pg.screenshot(path=os.path.join(out, n + ".png"))
        pg.goto(f"http://127.0.0.1:{port}/"); pg.wait_for_function("window.__sv")
        from test_sweeps_workspace import _to_sweeps; _to_sweeps(pg)
        if lang != "en":
            from test_features import set_language; set_language(pg, lang)
        try: yield pg
        finally: b.close()
