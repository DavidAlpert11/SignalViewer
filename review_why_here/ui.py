import sys,os,subprocess,time,urllib.request,json,numpy as np,pandas as pd,signal
R='/home/user/SignalViewer/.claude/worktrees/agent-a066dda13f08db476';D=os.getcwd()
if not os.path.exists('bigf.parquet'):
    N=1_000_000;t=np.arange(N)/400.;r=np.random.default_rng(1)
    pd.DataFrame({'Time':t,**{('Target' if i==0 else f'x{i}'):r.normal(0,1,N)+10*((t>=900-.01*i)) for i in range(60)}}).to_parquet('bigf.parquet')
os.makedirs('home/.signalviewer',exist_ok=True)
env=dict(os.environ,HOME=D+'/home');p=subprocess.Popen([sys.executable,R+'/run.py','--port','8931','--no-open'],env=env,stdout=open('srv.log','w'),stderr=subprocess.STDOUT)
U='http://127.0.0.1:8931'
try:
    for _ in range(160):
        try: urllib.request.urlopen(U,timeout=1);break
        except Exception: time.sleep(.25)
    def post(path,b): return json.loads(urllib.request.urlopen(urllib.request.Request(U+path,json.dumps(b).encode(),{'Content-Type':'application/json'})).read())
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path='/opt/pw-browsers/chromium',args=['--no-sandbox']);g=b.new_page(viewport={'width':1440,'height':900});er=[];g.on('pageerror',lambda e:er.append(str(e)))
        for f,sig,at,view in ((D+'/bigf.parquet','Target',900,None),(R+'/examples/bench/pump_run_08.parquet','Flow [l/min]',30.1,(29,45))):
            g.goto(U);g.wait_for_selector('.app')
            g.evaluate("async (p)=>{await fetch('/api/files/open',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({paths:[p]})});const runs=await (await fetch('/api/runs')).json();window.__sv.setState({runs})}",f)
            g.wait_for_selector('.run-head');g.wait_for_function("window.__sv && window.__sv.state().runs.length>0",timeout=60000)
            g.evaluate("""(n)=>{const s=window.__sv.state();const r=s.runs.flatMap(x=>x.signals).filter(x=>x.name===n).pop();window.__x=r.id;}""",sig)
            g.evaluate("window.__svq=window.__x"); (g.locator('.sig',has_text=sig[:4]).count() or g.locator('.run-head').last.click());g.wait_for_timeout(500);g.screenshot(path='pre.png');g.locator('.sig',has_text=sig[:4]).first.dblclick();g.wait_for_timeout(2500)
            if view: g.evaluate("""([a,b])=>{const st=window.__sv.state(),tb=st.ws.tabs.find(t=>t.id===st.ws.activeTab);window.__sv.setState({ranges:Object.fromEntries(tb.plots.flatMap(x=>[[x.id,[a,b]],[tb.id,[a,b]]]))})}""",list(view));g.wait_for_timeout(2000)
            bx=g.locator('.plot .u-over').first.bounding_box();lo,hi=view or (0,2500)
            x=bx['x']+(at-lo)/(hi-lo)*bx['width'];done=False
            for fr in (.5,.98,.95,.9,.4,.6,.8):
                g.mouse.click(x,bx['y']+bx['height']*fr,button='right');g.wait_for_timeout(500);m=g.locator('.menu.ctx button',has_text='jump here?')
                if m.count(): done=True;break
                g.keyboard.press('Escape')
            print(sig,'menu',done,'load',os.getloadavg()[0])
            if not done: g.screenshot(path='no.png');continue
            z=time.time();m.first.click();g.wait_for_selector('.wh-section');print(' panel after',round(time.time()-z,2));g.wait_for_selector(".wh-section[data-ready='1']",timeout=60000);print(' answer after',round(time.time()-z,2));g.screenshot(path=f'ui_{sig[:4]}.png')
            print(' ',g.locator('.wh-section').inner_text()[:700].replace('\n',' | '))
            if g.locator('.wh-nearest').count():
                g.locator('.wh-nearest').click();g.wait_for_timeout(3000);print('  after Ask about that jump:',g.locator('.wh-section').inner_text()[:300].replace('\n',' | '))
        print('errors',er);b.close()
finally: p.terminate()
