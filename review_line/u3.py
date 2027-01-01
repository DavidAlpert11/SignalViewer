from ui import *
A=App('new','h1'); neg=mk('neg',[{'signal':'Acc Z','lo':-12.25,'hi':3},{'kind':'track','signal':'Acc Z','ref':'Acc_cmd','abs':2}],{'Time':np.arange(0,100,.05),'Acc Z [m/s²]':-10-2.4*np.exp(-(np.arange(0,100,.05)-40)**2),'Acc_cmd [m/s²]':np.full(2000,-10.)})
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ['SV_CHROMIUM'])
    try:
        g=page(b,A); openf(g,D+'data/aa/aa.csv'); g.locator('.empty-answer .btn.primary').click(); drawn(g)
        def pk():
            g.wait_for_timeout(3000); q=json.loads(g.locator('canvas[data-answer]').first.get_attribute('data-answer')); p=[s for s in q['shapes'] if s['type']=='peak'][0]; B=q['box']; X=q['x'];Y=q['y']
            return round(X[0]+(p['x']-B['left'])/B['width']*(X[1]-X[0]),3), round(Y[1]-(p['y1']-B['top'])/B['height']*(Y[1]-Y[0]),3)
        g.evaluate("(()=>{const s=window.__sv.state();s.commit(w=>{const q=w.tabs[0].plots[0].signals.at(-1);q.scale=2;q.offset=1;q.tOffset=3;return w})})()"); print('scaled (want 15.8, 3.741):',pk()); g.screenshot(path=D+'t_scale.png')
        for r in A.api('/api/runs'): A.api('/api/runs/'+r['id'],method='DELETE')
        g.context.close(); os.path.exists(A.home+'/.signalviewer/autosave.json') and os.remove(A.home+'/.signalviewer/autosave.json')
        A.api('/api/settings',{'lang':'he'}) if 0 else None
        g=page(b,A); g.click(".topbar [aria-label='Settings']"); g.locator(".dialog.settings [role='radio']",has_text='עברית').click(); g.wait_for_timeout(1500); g.keyboard.press('Escape'); g.wait_for_timeout(500)
        openf(g,neg); g.wait_for_selector('.empty-answer'); g.locator('.empty-answer .btn.primary').click(); drawn(g); g.evaluate("window.__sv.setState({panel:'log'})"); g.wait_for_timeout(3000); g.screenshot(path=D+'t_he.png'); print(g.errs)
        # broken file: what Checks says
        for r in A.api('/api/runs'): A.api('/api/runs/'+r['id'],method='DELETE')
    finally: b.close(); A.stop()
