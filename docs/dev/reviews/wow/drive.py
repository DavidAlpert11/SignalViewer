"""Drive a real Signal Viewer, one step at a time (each NAME = its own user, server and browser).

  python drive.py up NAME [he] [dark] [WxH]      start (a clean home, nothing open); prints the address
  python drive.py do NAME <<'PY'                 run Python; `p` = the page (Playwright sync), `shot(name)`, `count()`, `st(expr)`
  python drive.py down NAME                      stop this user's server and browser (only its own)

shot("x") -> NAME/x.png (read it with the Read tool). count() -> visible controls / words of the whole page and by area.
st("runs.length") -> window.__sv.state().runs.length
"""
import json, os, signal, socket, subprocess, sys, tempfile, time, urllib.request
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4))
HERE = os.environ.get("SV_LAB") or os.path.join(tempfile.gettempdir(), "sv_lab")     # homes, pictures: never in the repository
COUNT = r"""(sel) => { const root = sel ? document.querySelector(sel) : document.body; if (!root) return null;
 const W = innerWidth, H = innerHeight;
 const vis = e => { if (!e.checkVisibility({opacityProperty:true, visibilityProperty:true})) return false; const r = e.getBoundingClientRect();
   return r.width > 2 && r.height > 2 && r.bottom > 0 && r.right > 0 && r.top < H && r.left < W; };
 const ctl = 'button,a[href],input:not([type=hidden]),select,textarea,[role=button],[role=tab],[role=menuitem],[role=switch],[role=checkbox],[contenteditable=true],summary';
 const cs = [...root.querySelectorAll(ctl)].filter(vis).filter(e => !e.parentElement.closest('button,a[href],[role=button],summary') );
 const names = cs.map(e => (e.innerText || e.getAttribute('aria-label') || e.title || e.placeholder || e.className || e.tagName).toString().trim().replace(/\s+/g,' ').slice(0,40));
 const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let words = 0, sizes = {}, n;
 while (n = tw.nextNode()) { const t = n.data.trim(); if (!t || !vis(n.parentElement)) continue; const k = t.split(/\s+/).filter(x => /[\p{L}\p{N}]/u.test(x)).length;
   words += k; const s = Math.round(parseFloat(getComputedStyle(n.parentElement).fontSize)); (sizes[s] ??= []).push(t.slice(0,40)); }
 const big = Object.keys(sizes).map(Number).sort((a,b)=>b-a).slice(0,3).map(s => [s, sizes[s].slice(0,4)]);
 return {controls: cs.length, words, biggest_text: big, names}; }"""
def port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
def up(name, *o):
    d = os.path.join(HERE, name); home = os.path.join(d, "home"); os.makedirs(home, exist_ok=True)
    he, dark = "he" in o, "dark" in o; size = next((x for x in o if x[0].isdigit()), "1440x900")
    a, b = port(), port(); kw = dict(stdin=subprocess.DEVNULL, start_new_session=True)
    env = dict(os.environ, HOME=home, USERPROFILE=home)
    s = subprocess.Popen([sys.executable, ROOT + "/run.py", "--port", str(a), "--no-open", "--no-build", "--new-window"], env=env, stdout=open(d + "/server.log", "w"), stderr=subprocess.STDOUT, **kw)
    c = subprocess.Popen(["/opt/pw-browsers/chromium", "--headless=new", "--no-sandbox", f"--remote-debugging-port={b}", f"--user-data-dir={d}/chrome", "--use-gl=angle", "--use-angle=swiftshader",
                          "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--no-first-run", "--lang=" + ("he" if he else "en-US"), "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
    url = f"http://127.0.0.1:{a}"
    for u in (url, f"http://127.0.0.1:{b}/json/version"):
        for _ in range(160):
            try: urllib.request.urlopen(u, timeout=1); break
            except Exception: time.sleep(.25)
        else: sys.exit("did not start: " + u)
    json.dump(dict(url=url, cdp=b, pids=[s.pid, c.pid], size=size, dark=dark, he=he), open(d + "/lab.json", "w"))
    do(name, "p.goto(URL); p.wait_for_selector('.app')\n" + ("p.evaluate(\"window.__sv.setState({lang:'he'})\")\n" if he else "") + "p.wait_for_timeout(800)\nprint(URL)")
def do(name, code):
    from playwright.sync_api import sync_playwright
    d = os.path.join(HERE, name); j = json.load(open(d + "/lab.json")); w, h = map(int, j["size"].split("x"))
    with sync_playwright() as pw:
        b = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{j['cdp']}"); ctx = b.contexts[0]; p = ctx.pages[0]
        p.set_default_timeout(8000); p.set_viewport_size({"width": w, "height": h}); p.emulate_media(color_scheme="dark" if j["dark"] else "light")
        errs = []; p.on("pageerror", lambda e: errs.append(str(e))); p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        shot = lambda n, **k: (p.screenshot(path=f"{d}/{n}.png", **k), print("shot", f"{d}/{n}.png"))[1]
        count = lambda sel=None: p.evaluate(COUNT, sel)
        st = lambda e: p.evaluate("window.__sv.state()." + e)
        try: exec(code, dict(p=p, ctx=ctx, URL=j["url"], ROOT=ROOT, D=d, shot=shot, count=count, st=st, json=json, time=time))
        finally:
            if errs: print("PAGE ERRORS:", errs[:5])
def down(name):
    for pid in json.load(open(os.path.join(HERE, name, "lab.json")))["pids"]:
        try: os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError: pass
if __name__ == "__main__":
    c, n, *r = sys.argv[1:]
    up(n, *r) if c == "up" else down(n) if c == "down" else do(n, sys.stdin.read())
