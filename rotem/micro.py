import os, subprocess, sys, time, socket, urllib.request, statistics, tempfile
from playwright.sync_api import sync_playwright
ROOT="/home/user/SignalViewer"
def start():
    s=socket.socket(); s.bind(("127.0.0.1",0)); port=s.getsockname()[1]; s.close()
    home=tempfile.mkdtemp(dir="/tmp/claude-0/s/361628689404/scratchpad/rotem")
    t=time.time(); c0=os.times()
    p=subprocess.Popen([sys.executable, ROOT+"/run.py","--port",str(port),"--no-open","--no-build"],env=dict(os.environ,HOME=home),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url=f"http://127.0.0.1:{port}"
    while True:
        try: urllib.request.urlopen(url,timeout=1); break
        except Exception: time.sleep(0.05)
    return p,url,time.time()-t
starts=[]
for i in range(3):
    p,url,dt=start(); starts.append(dt)
    if i<2: p.terminate(); p.wait()
print("server start s", [round(x,2) for x in starts], "load", open("/proc/loadavg").read().split()[0])
med=lambda a: round(statistics.median(a),3)
with sync_playwright() as pw:
    b=pw.chromium.launch(args=["--no-sandbox"],executable_path="/opt/pw-browsers/chromium")
    a=[];parts=[]
    for i in range(12):
        t=time.time(); ctx=b.new_context(viewport={"width":1440,"height":900}); pg=ctx.new_page(); t1=time.time(); pg.goto(url); pg.wait_for_selector(".app"); t2=time.time(); ctx.close(); t3=time.time()
        a.append(t3-t); parts.append((t1-t,t2-t1,t3-t2))
    print("A new context+page+goto+close: median", med(a), "parts ctx/goto/close", [med([p[i] for p in parts]) for i in range(3)])
    ctx=b.new_context(viewport={"width":1440,"height":900}); pg=ctx.new_page(); pg.goto(url); pg.wait_for_selector(".app")
    c=[]
    for i in range(12):
        t=time.time(); pg.evaluate("localStorage.clear()"); pg.goto("about:blank"); pg.goto(url); pg.wait_for_selector(".app"); c.append(time.time()-t)
    print("C same page, reload: median", med(c))
    pg.evaluate("() => { const s = window.__sv.state(); window.__p = Object.fromEntries(Object.entries(s).filter(([k, v]) => typeof v !== 'function')); }")
    d=[]
    for i in range(12):
        t=time.time(); pg.evaluate("async () => { localStorage.clear(); window.__sv.setState({...window.__p}); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }"); pg.wait_for_selector(".app"); d.append(time.time()-t)
    print("D same page, state put back: median", med(d))
    b.close()
p.terminate()
print("load", open("/proc/loadavg").read().split()[0])
