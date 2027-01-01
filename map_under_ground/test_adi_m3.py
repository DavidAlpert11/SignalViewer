import os, sys, json, numpy as np, pytest
from conftest import plain, until
from test_features import camera_rests, env, map_drawn, pg, set_language  # noqa
from test_map_under_ground import HIDDEN, DASHED, THIN
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'backend'))
from app import basemap
S='/tmp/claude-0/s/942124071852/scratchpad/adi-m3-out/'; os.makedirs(S, exist_ok=True)
G=lambda a,o: np.nan_to_num(np.asarray(basemap.ground_at(a,o,fetch=False),float))
def write(name,t,la,lo,h):
    p=S+name+'.csv'
    open(p,'w').write('t,f.lat,f.lon,f.alt\n'+'\n'.join(f'{a:.3f},{b:.7f},{c:.7f},{d:.2f}' for a,b,c,d in zip(t,la,lo,h))); return p
n=6000; t=np.arange(n,dtype=float)
lo=np.r_[np.linspace(34.95,34.90,300),np.linspace(34.80,33.5,n-300)]; la=np.full(n,32.3); g=G(la,lo)
SEA=write('sea',t,la,lo,np.where(g!=0,g-100,500))
rng=np.random.default_rng(3); la=np.linspace(32.3,32.36,n); lo=np.full(n,35.1); g=G(la,lo)
h=g+rng.normal(-1,8,n); h[2000:3000]=g[2000:3000]-120; NOISE=write('noise',t,la,lo,h)
h=g+80; h[2000:3000]=g[2000:3000]-120; h[4500]=g[4500]+2500; NEEDLE=write('needle',t,la,lo,h)
OPEN="""async (f) => { await fetch('/api/files/open', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ paths: [f] }) }); }"""
def show(pg,path,two=False):
    nm=os.path.basename(path)
    pg.evaluate(OPEN,path); pg.reload()
    pg.wait_for_function(f"window.__sv?.state().runs.some((r) => r.name === '{nm}')",timeout=30000)
    pg.evaluate("""([nm,two]) => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === nm).id, ws = structuredClone(s.ws), p = ws.tabs[0].plots[0];
      const id=(k)=>`${r}/f.${k}`; const o={ id:'o', name:'sim', kind:'uav', kindSet:true, color:'#1F6FC5', lat:id('lat'), lon:id('lon'), alt:id('alt') };
      Object.assign(p,{ mode:'3d', signals:[], relHidden:true, objects: two?[o,{...o,id:'o2',name:'second',color:'#D1242F'}]:[o], primaryObject:'o' }); window.__sv.setState({ ws }); }""",[nm,two])
    map_drawn(pg,'sim'); pg.locator('.ground-under').wait_for(timeout=60000); camera_rests(pg)
VIS="""(() => { const { widget: w, Cesium: C } = window.__svGlobe, out = []; for (let i = 0; i < w.scene.primitives.length; i++) { const p = w.scene.primitives.get(i);
  if (p instanceof C.PolylineCollection) for (let k = 0; k < p.length; k++) { const L = p.get(k); if (L.material.type !== 'SvTrack' || !L.show) continue; const low = L.material.translucent === false;
    if (low && !(L.material.uniforms.dash.y > 1)) continue; out.push({ low, n: L.positions.length, top: Math.max(...L.positions.map((q) => C.Cartographic.fromCartesian(q).height)) }); } } return out; })()"""
FPS="""() => new Promise((ok) => { const { widget: w } = window.__svGlobe; let k = 0; const a = performance.now(); const off = w.scene.postRender.addEventListener(() => { k++; }); const go = () => { w.camera.rotateRight(0.0001); w.scene.requestRender(); if (performance.now() - a > 4000) { off(); ok(k / (performance.now() - a) * 1000); } else requestAnimationFrame(go); }; go(); })"""
def test_sea(pg):
    show(pg,SEA); print('\nSEA', plain(pg.locator('.ground-under').inner_text())); pg.screenshot(path=S+'sea.png')
def test_needle_and_time(pg):
    show(pg,NEEDLE); v=pg.evaluate(VIS); print('\nNEEDLE',plain(pg.locator('.ground-under').inner_text()),'lines',[(x['low'],x['n'],round(x['top'])) for x in v],'segments',sum(x['n']-1 for x in v))
    print('title', pg.locator('.ground-under').get_attribute('title'))
    pg.screenshot(path=S+'needle_light.png')
    pg.evaluate("document.documentElement.dataset.theme='dark'; window.__sv.setState({theme:'dark'})"); pg.wait_for_timeout(1500); pg.screenshot(path=S+'needle_dark.png')
    set_language(pg,'he'); pg.wait_for_timeout(1500); print('HE',pg.locator('.ground-note').inner_text()); pg.screenshot(path=S+'needle_he.png'); set_language(pg,'en')
    # time shift of the recording
    print('keys',pg.evaluate("Object.keys(window.__sv.state()).filter((k)=>/off|shift/i.test(k))"), pg.evaluate("JSON.stringify(window.__sv.state().runs[0]).slice(0,300)"))
def test_two(pg):
    show(pg,NEEDLE,True); print('\nTWO',plain(pg.locator('.ground-under').inner_text()),pg.evaluate(HIDDEN)); pg.locator('.ground-under').click(); camera_rests(pg); pg.screenshot(path=S+'two.png')
def test_noise(pg):
    show(pg,NOISE); pg.wait_for_timeout(1500); v=pg.evaluate(VIS); print('\nNOISE',plain(pg.locator('.ground-under').inner_text()),'lines',len(v),'all hidden',len(pg.evaluate(HIDDEN)),'fps',pg.evaluate(FPS))
    pg.screenshot(path=S+'noise.png')
    pg.evaluate("window.__sv.setState((s)=>{const ws=structuredClone(s.ws); ws.tabs[0].plots[0].objects[0].altRef='agl'; return {ws};})")
    pg.locator('.ground-under').wait_for(state='detached',timeout=30000); pg.wait_for_timeout(1500); print('same track, nothing said: lines',len(pg.evaluate(VIS)),'fps',pg.evaluate(FPS))
