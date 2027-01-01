from ui import *
t=np.arange(0,100,.1); c=np.mod(350+t*.3,360); e=np.where(abs(t-33)<1,12.,2.)
yaw=mk('yaw',[{'kind':'track','signal':'yaw','ref':'yaw_cmd','abs':5}],{'Time':t,'yaw_cmd [deg]':c,'yaw [deg]':np.mod(c+e,360)})
A=App('new','h1')
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ['SV_CHROMIUM'])
    try:
        g=page(b,A); openf(g,D+'data/aa/aa.csv'); g.locator('.empty-answer .btn.primary').click(); drawn(g)
        def pk():
            g.wait_for_timeout(2500); a=g.locator('canvas[data-answer]')
            if not a.count(): return 'no marks'
            q=json.loads(a.first.get_attribute('data-answer')); p=[s for s in q['shapes'] if s['type']=='peak']; B=q['box']; X=q['x'];Y=q['y']
            return [(round(X[0]+(p['x']-B['left'])/B['width']*(X[1]-X[0]),3), round(Y[1]-(p['y1']-B['top'])/B['height']*(Y[1]-Y[0]),3)) for p in p],[(s['type'],s.get('side'),s.get('y')) for s in q['shapes'] if s['type'] in('over','level')]
        for k,f in (('neg',"q.scale=-2;q.offset=1"),('zero',"q.scale=0"),('right',"q.scale=2;q.offset=1;q.axis='right'")):
            g.evaluate("(()=>{const s=window.__sv.state();s.commit(w=>{const q=w.tabs[0].plots[0].signals.at(-1);%s;return w})})()"%f); print(k,pk()); g.screenshot(path=D+'v_%s.png'%k); g.evaluate("window.__sv.state().undo()"); g.wait_for_timeout(500)
        print(g.errs)
        for r in A.api('/api/runs'): A.api('/api/runs/'+r['id'],method='DELETE')
        for n,p in (('yaw',yaw),('barx',D+'data/bar/bar.csv')):
            g.context.close(); f=A.home+'/.signalviewer/autosave.json'; os.path.exists(f) and os.remove(f)
            g=page(b,A); openf(g,p); g.locator('.empty-answer .btn.primary').click(); print(n,pk()); g.screenshot(path=D+'v_%s.png'%n); print(g.errs, [x for x in g.locator('.plot-head .chip').all_inner_texts()])
            for r in A.api('/api/runs'): A.api('/api/runs/'+r['id'],method='DELETE')
    finally: b.close(); A.stop()
