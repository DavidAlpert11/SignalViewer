from ui import *
t=np.arange(0,100,.05); u=np.where(t<10,0,1.); y=np.where(t<10,0,1-np.exp(-(t-10)/3)*np.cos(t-10))
C=[{'kind':'overshoot','signal':'y','ref':'u','max_pct':10},{'kind':'settle','signal':'y','ref':'u','band_pct':2,'by':5,'t0':10},{'signal':'y','hi':3},{'kind':'track','signal':'y','ref':'u','abs':.3}]
a=mk('aa',C,{'Time':t,'u':u,'y':y}); b2=mk('bb',C,{'Time':t,'u':u,'y':y*.9+.1*u})
shutil.copy(b2,D+'data/aa/bb.csv'); b2=D+'data/aa/bb.csv'
A=App('new','h1'); O=App('old','h2')
def opensess(g,p):
    g.keyboard.press('Control+Shift+O'); g.wait_for_function("document.querySelector('.crumbs input')?.value"); g.fill('.crumbs input',os.path.dirname(p)); g.press('.crumbs input','Enter'); g.wait_for_timeout(700)
    g.locator('.dialog .dialog-body .fs-row',has_text=os.path.basename(p)).click(); g.click('.dialog-foot .btn.primary'); g.wait_for_timeout(500)
    if g.locator('.dialog .btn.primary').count(): g.locator('.dialog .btn.primary').first.click()
    g.wait_for_timeout(3500)
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ['SV_CHROMIUM'])
    try:
        g=page(b,A); openf(g,a,b2); g.wait_for_timeout(3000)
        print('two files, empty plot:',[strip(x) for x in g.locator('.plot-empty').all_inner_texts()]); g.screenshot(path=D+'t_two.png')
        g.evaluate("window.__sv.setState({panel:'log'})"); g.wait_for_timeout(3000)
        ws0=S(g,'JSON.stringify(s.ws)'); g.locator('.chk-show').first.click(); q=drawn(g); print('bar',strip(g.locator('.answer-bar').inner_text()))
        x0=[s for s in q['shapes'] if s['type']=='peak'][0]['x']; xr=q['x']
        g.locator('.ol-next').click(); g.wait_for_timeout(1200); print('next',strip(g.locator('.answer-bar').inner_text()), S(g,'s.ws.tabs.length'))
        g.locator('.ol-prev').click(); g.wait_for_timeout(1200)
        g.keyboard.press('Control+z');g.keyboard.press('Control+z');g.keyboard.press('Control+z'); g.wait_for_timeout(800); print('undo x3 = before:',S(g,'JSON.stringify(s.ws)')==ws0)
        g.locator('.chk-show').first.click(); drawn(g)
        # save through the page's own state
        g.keyboard.press('Control+s'); g.wait_for_timeout(1200); 
        if g.locator('.crumbs input').count():
            g.fill('.crumbs input',D+'data'); g.press('.crumbs input','Enter'); g.wait_for_timeout(700)
            n=g.locator('.dialog-foot input[type=text], .dialog input.fname, .dialog-foot input').first; n.fill('new.svsession'); g.click('.dialog-foot .btn.primary'); g.wait_for_timeout(1000)
        print('saved',os.path.exists(D+'data/new.svsession'), S(g,'JSON.stringify(s.ws.tabs[0].plots[0].answer)'))
        # move the recording in time with Checks shut
        print(S(g,'JSON.stringify([s.linkEdits,s.ranges])'));rid=S(g,"s.ws.tabs[0].plots[0].signals[0].sig.split('/')[0]")
        g.evaluate("window.__sv.setState({panel:'data'})")
        # scale + axis changes through the state (what the Inspector does)
        def pk(): 
            g.wait_for_timeout(3500); q=json.loads(g.locator('canvas[data-answer]').first.get_attribute('data-answer')); p=[s for s in q['shapes'] if s['type']=='peak'][0]; B=q['box']; X=q['x'];Y=q['y']
            return round(X[0]+(p['x']-B['left'])/B['width']*(X[1]-X[0]),3), round(Y[1]-(p['y1']-B['top'])/B['height']*(Y[1]-Y[0]),3)
        print('peak t,y',pk(),'true',t[np.argmax(y)],y.max())
        g.evaluate("(()=>{const s=window.__sv.state();s.commit(w=>{const q=w.tabs[0].plots[0].signals.at(-1);q.scale=2;q.offset=1;q.tOffset=3;return w})})()"); print('scale 2 offset 1 tOffset 3:',pk(),S(g,'JSON.stringify(s.ws.tabs[0].plots[0].signals.at(-1))')); g.screenshot(path=D+'t_scale.png')
        g.evaluate("(()=>{window.__sv.state().undo()})()"); print('undone',pk())
        g.evaluate("(()=>{const s=window.__sv.state();s.commit(w=>{const q=w.tabs[0].plots[0].signals.at(-1);q.axis='right';return w})})()"); print('right axis',pk()); g.screenshot(path=D+'t_right.png'); g.evaluate("(()=>{window.__sv.state().undo()})()")
        # sync offset by the UI's own route: patchRun + refresh
        A.api('/api/runs/'+rid,{'timeOffset':20},'PATCH'); g.evaluate("(async()=>{const r=await (await fetch('/api/runs')).json(); window.__sv.setState({runs:r.runs??r,dataVersion:window.__sv.state().dataVersion+1})})()"); g.wait_for_timeout(2500)
        g.evaluate("(()=>{const s=window.__sv.state();s.commit(w=>{w.tabs[0].plots[0].xlim=[0,119];return w})})()"); print('run moved 20 s:',pk()); g.screenshot(path=D+'t_moved.png'); print('active run',S(g,'s.activeRun'),rid)
        print('errs',g.errs); g.context.close()
        # old opens new's session
        o=page(b,O); opensess(o,D+'data/new.svsession'); print('OLD:',S(o,'JSON.stringify(s.ws.tabs.map(t=>t.plots.map(p=>[p.signals.map(x=>x.sig),p.xlim,p.answer])))'),o.errs,o.locator('.toast').all_inner_texts()); o.screenshot(path=D+'t_old.png')
        # re-save from old by API with its state, open in new
        st=json.load(open(D+'data/new.svsession')); print('keys',list(st)[:12])
        O.api('/api/session/save',{'path':D+'data/old.svsession','state':{'ws':json.loads(S(o,'JSON.stringify(s.ws)')),'runs':st.get('runs') or st['state']['runs'],'derived':[]}})
        o.context.close()
        for r in A.api('/api/runs'): A.api('/api/runs/'+r['id'],method='DELETE')
        g=page(b,A); opensess(g,D+'data/old.svsession'); g.wait_for_timeout(2000); print('NEW after old: canvas',g.locator('canvas[data-answer]').count(),[strip(x) for x in g.locator('.answer-bar').all_inner_texts()],g.errs); g.screenshot(path=D+'t_back.png')
    finally: b.close(); A.stop(); O.stop()
