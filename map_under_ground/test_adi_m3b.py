from test_adi_m3 import *  # noqa
from test_adi_m3 import test_sea as _a, test_needle_and_time as _b, test_two as _c, test_noise as _d
del test_sea, test_needle_and_time, test_two, test_noise
FPS2=FPS.replace('w.camera.rotateRight(0.0001)','w.camera.lookRight(0.00002)')
def test_noise_speed(pg):
    show(pg,NOISE); pg.wait_for_timeout(1500); pg.screenshot(path=S+'noise.png')
    for k in range(2):
        print('\nsaid: lines',len(pg.evaluate(VIS)),'hidden',len(pg.evaluate(HIDDEN)),'fps',round(pg.evaluate(FPS2),1))
        pg.evaluate("window.__sv.setState((s)=>{const ws=structuredClone(s.ws); ws.tabs[0].plots[0].ground='grid'; return {ws};})"); pg.wait_for_timeout(2500)
        print('plain ground: lines',len(pg.evaluate(VIS)),'hidden',len(pg.evaluate(HIDDEN)),'fps',round(pg.evaluate(FPS2),1),'said',pg.locator('.ground-under').count())
        pg.evaluate("window.__sv.setState((s)=>{const ws=structuredClone(s.ws); delete ws.tabs[0].plots[0].ground; return {ws};})"); pg.locator('.ground-under').wait_for(timeout=30000); pg.wait_for_timeout(2500)
def test_shift(pg):
    show(pg,NEEDLE); a=pg.evaluate(DASHED)
    rid=pg.evaluate("window.__sv.state().runs[0].id")
    pg.evaluate("""async (r)=>{ const s=window.__sv.state(); if (s.setRunOffset) return s.setRunOffset(r,1000); await fetch('/api/runs/'+r,{method:'PATCH',headers:{'content-type':'application/json'},body:JSON.stringify({timeOffset:1000})}); }""",rid)
    pg.reload(); pg.wait_for_timeout(1000); map_drawn(pg,'sim'); pg.locator('.ground-under').wait_for(timeout=60000)
    print('\nSHIFT',pg.evaluate("window.__sv.state().runs[0].timeOffset"),plain(pg.locator('.ground-under').inner_text()),[x['n'] for x in a],[x['n'] for x in pg.evaluate(DASHED)])
    # own time
    pg.evaluate("window.__sv.setState((s)=>({cursor:{...s.cursor,on:true,t1:3500}}))"); pg.wait_for_timeout(1000); print('at 2500 of its own, trail default', pg.evaluate(VIS))
def test_live_choice(pg):
    show(pg,NEEDLE); pg.evaluate("window.__sv.setState({streaming:true})"); pg.wait_for_timeout(500)
    pg.evaluate("window.__sv.setState((s)=>{const ws=structuredClone(s.ws); ws.tabs[0].plots[0].objects[0].altRef='agl'; return {ws};})"); pg.wait_for_timeout(5000)
    print('\nLIVE, heights now above the ground:',pg.locator('.ground-under').count(),'said; dashed',len(pg.evaluate(DASHED)))
    pg.evaluate("window.__sv.setState({streaming:false})"); pg.wait_for_timeout(5000)
    print('live ended 5 s ago:',pg.locator('.ground-under').count(),'said; dashed',len(pg.evaluate(DASHED)))
def test_report(pg):
    from app.store import Store
    from app import scene3d
    for lang in ('en','he'):
        for nm,path in (('sea',SEA),('needle',NEEDLE),('noise',NOISE)):
            st=Store(); rid=st.open_file(path).id
            sd=scene3d.scene_data(st,{'lang':lang,'scene':{'objects':[{'name':'sim','kind':'uav','color':'#1F6FC5',**{k:f'{rid}/f.{k}' for k in ('lat','lon','alt')}}]},'geo':{}})
            png=scene3d.render(sd,'png','light',1.0); open(S+f'rep_{nm}_{lang}.png','wb').write(png)
            html=scene3d.build_html(sd,'light',lang,fallback_png=png); open(S+f'rep_{nm}_{lang}.html','w').write(html)
            errs=[]; p=pg.context.new_page(); p.on('pageerror',lambda e:errs.append(str(e))); p.goto('file://'+S+f'rep_{nm}_{lang}.html'); p.wait_for_timeout(4000)
            print('\nREPORT',nm,lang,'|',p.locator('#drawn').inner_text(),'| errors',errs); p.screenshot(path=S+f'page_{nm}_{lang}.png')
            p.locator('#drawn').click(); p.wait_for_timeout(1500); p.screenshot(path=S+f'page_{nm}_{lang}_go.png'); p.close()
