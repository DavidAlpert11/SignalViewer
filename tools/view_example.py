"""See an example as the user gets it (EX): open it by its id in the built UI and save a picture of every tab.

    python tools/view_example.py bench --out /tmp/bench            # tab_1.png, tab_2.png ... and state.json
    python tools/view_example.py ballistics --lang he --theme light --steps 2 --out /tmp/b

--steps N presses the guide line's button N times (a picture after each: step_1.png ...). Uses the last build of the
UI (`cd frontend && npm run build` first; nothing is rebuilt here) and a home folder of its own (no autosave).
Chromium: the Playwright one, or SV_CHROMIUM=/path/to/chrome."""
import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GL = ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("example", help="the example's id (backend/app/routes/fs.py EXAMPLE_SETS)")
    ap.add_argument("--out", required=True, help="the folder for the pictures")
    ap.add_argument("--lang", default="en", choices=["en", "he"])
    ap.add_argument("--theme", default="dark", choices=["dark", "light"])
    ap.add_argument("--steps", type=int, default=0, help="press the guide line's button this many times")
    ap.add_argument("--wait", type=float, default=4.0, help="seconds to let each view draw")
    ap.add_argument("--size", default="1440x900")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    os.makedirs(a.out, exist_ok=True)
    home = tempfile.mkdtemp(prefix="sv_view_")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "run.py"), "--port", str(port), "--no-open", "--no-build"],
                            env=dict(os.environ, HOME=home, USERPROFILE=home), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(url, timeout=1)
                break
            except Exception:
                time.sleep(0.25)
        w, h = (int(x) for x in a.size.split("x"))
        with sync_playwright() as p:
            exe = os.environ.get("SV_CHROMIUM")
            b = p.chromium.launch(args=GL, **({"executable_path": exe} if exe else {}))
            pg = b.new_context(viewport={"width": w, "height": h}, locale="en-US").new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(url)
            pg.wait_for_selector(".app")
            pg.evaluate(f"window.__sv.setState({{ lang: '{a.lang}', theme: '{a.theme}' }})")
            pg.wait_for_timeout(800)
            pg.evaluate(f"window.__sv.openExample('{a.example}')")
            pg.wait_for_function("window.__sv.state().runs.length > 0 || window.__sv.state().area === 'sweeps'", timeout=60000)
            pg.wait_for_timeout(int(a.wait * 1000))
            shots = []
            if pg.evaluate("window.__sv.state().area") == "sweeps":
                pg.screenshot(path=os.path.join(a.out, "sweeps.png"))
                shots.append("sweeps.png")
            else:
                for k, tab in enumerate(pg.evaluate("window.__sv.state().ws.tabs.map((t) => t.id)")):
                    pg.evaluate(f"window.__sv.setState({{ ws: {{ ...window.__sv.state().ws, activeTab: {json.dumps(tab)} }} }})")
                    pg.wait_for_timeout(int(a.wait * 1000))
                    pg.screenshot(path=os.path.join(a.out, f"tab_{k + 1}.png"))
                    shots.append(f"tab_{k + 1}.png")
            for k in range(a.steps):
                btn = pg.locator(".demo-guide .demo-next")
                if not btn.count():
                    break
                btn.first.click()
                pg.wait_for_timeout(int(a.wait * 1000))
                pg.screenshot(path=os.path.join(a.out, f"step_{k + 1}.png"))
                shots.append(f"step_{k + 1}.png")
            st = pg.evaluate("""(() => { const s = window.__sv.state();
              return { area: s.area, panel: s.panel, runs: s.runs.map((r) => r.name),
                tabs: s.ws.tabs.map((t) => ({ name: t.name, plots: t.plots.map((p) => ({ title: p.title, mode: p.mode, signals: (p.signals || []).length, objects: (p.objects || []).length })) })),
                report: (s.ws.report?.doc?.text || '').slice(0, 200),
                guide: document.querySelector('.demo-guide')?.textContent || null }; })()""")
            st["pageErrors"] = errors
            with open(os.path.join(a.out, "state.json"), "w", encoding="utf-8") as f:
                json.dump(st, f, indent=1, ensure_ascii=False)
            print(json.dumps(st, indent=1, ensure_ascii=False))
            print("pictures:", ", ".join(os.path.join(a.out, s) for s in shots))
            b.close()
    finally:
        proc.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
