from ui import *
t=np.arange(0,100,.05)
bar=mk('bar',[{'signal':'P','hi':104,'unit':'kPa'}],{'Time':t,'P [bar]':1+.06*np.exp(-(t-40)**2/9)})
broken=mk('broken',None,{'Time':t,'V':np.sin(t)},raw='[{"signal": "V", "hi": 1')
spike=mk('spike',[{'signal':'V','hi':101.325}],{'Time':t,'V':np.where(abs(t-50)<.01,101.4,100+np.sin(t))})
u=np.where(t<10,5.,0.); y=np.where(t<10,5.,5*(np.exp(-(t-10)/3)*np.cos((t-10))))
down=mk('down',[{'kind':'overshoot','signal':'y','ref':'u','max_pct':0,'name':'No overshoot'}],{'Time':t,'u':u,'y':y})
os.makedirs(D+'data/bigx',exist_ok=True); big=D+'data/big/big3000000.h5'; shutil.copy(D+'big3000000.h5',big); shutil.copy(D+'big3000000.checks.json',D+'data/big/big3000000.checks.json')
A=App('new','h1'); 
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ['SV_CHROMIUM'])
    try:
        for name,p in (('broken',broken),('bar',bar),('spike',spike),('down',down),('big',big)):
            g=page(b,A); g.reqs.clear(); a=time.time(); openf(g,p); print('##',name,'opened %.1f s'%(time.time()-a)); g.wait_for_timeout(4000)
            print('   requests:',sorted({re.sub(r'\?.*','',r) for r in g.reqs if r.startswith('api')and 'fs/' not in r}))
            print('   held',S(g,'s.held?.length'),'later',S(g,'JSON.stringify(Object.keys(s.checksOf))'),'plots',S(g,'s.ws.tabs[0].plots[0].signals.length'))
            e=g.locator('.empty-answer'); print('   empty:',[strip(x) for x in e.all_inner_texts()]); g.screenshot(path=D+'s_%s_0.png'%name)
            if e.count():
                g.locator('.empty-answer .btn.primary').click()
            else:
                g.evaluate("window.__sv.setState({panel:'log'})"); g.wait_for_timeout(5000); print('   checks:',[strip(x)[:200] for x in g.locator('.checks .card').all_inner_texts()][:5])
                if g.locator('.chk-show').count(): g.locator('.chk-show').first.click()
            if name!='broken':
                q=drawn(g); print('   ',q['x'],q['y'],[(s['type'],s) for s in q['shapes']],[strip(l['text']) for l in q['labels']]); print('   bar:',strip(g.locator('.answer-bar').inner_text()))
                g.screenshot(path=D+'s_%s_1.png'%name)
            print('   errors',g.errs)
            for r in A.api('/api/runs'): A.api('/api/runs/'+r['id'],method='DELETE')
            g.context.close(); 
            for f in ('autosave.json',):
                q=A.home+'/.signalviewer/'+f
                if os.path.exists(q): os.remove(q)
    finally: b.close(); A.stop()
