import sys,os,subprocess,time,urllib.request,socket,tempfile
from playwright.sync_api import sync_playwright
root=sys.argv[1]; n=int(sys.argv[2]); which=sys.argv[3].split(",")
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--use-gl=swiftshader"])
    for i in range(n):
        home=tempfile.mkdtemp(); s=socket.socket(); s.bind(("127.0.0.1",0)); port=s.getsockname()[1]; s.close()
        log=open(home+"/log","w"); pr=subprocess.Popen([sys.executable,root+"/run.py","--port",str(port),"--no-open"],env=dict(os.environ,HOME=home),stdout=log,stderr=subprocess.STDOUT)
        for _ in range(400):
            try: urllib.request.urlopen(f"http://127.0.0.1:{port}",timeout=1); break
            except Exception: time.sleep(.25)
        pg=b.new_page(); bad=[]; pg.on("response",lambda r: bad.append((r.status,r.url.split("/api")[-1][:80])) if r.status>=500 else None)
        pg.goto(f"http://127.0.0.1:{port}"); ex=which[i%len(which)]
        try: pg.locator(f".ex-card[data-example='{ex}']").click(timeout=20000); pg.wait_for_timeout(9000)
        except Exception as e: print("click",str(e)[:80])
        pg.close(); pr.terminate(); pr.wait(); print(ex,bad,flush=True)
        if bad:
            t=open(home+"/log").read(); k=t.find("Traceback"); print(t[k:k+200]); print(t[k:].split("Traceback")[1][-1800:] if k>=0 else t[-600:]); break
    b.close()
