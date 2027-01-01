# S a formula of two others, one of them irrelevant at the moment; through the app's store
from w import *
from fastapi.testclient import TestClient
from app.main import app; from app.store import store
from svcore.models import Run,Signal
c=TestClient(app,base_url='http://127.0.0.1');bad=Counter();ex={}
for i in range(300 if len(sys.argv)<2 else 4):
    r=np.random.default_rng(i);t=np.arange(0,60,.02);at=r.uniform(20,40);sd=sd_(r)/5;k=i%4
    A=5+10*(t>=at)+r.normal(0,sd,len(t));B=3+r.choice([-1,1])*20*(t>=at-r.uniform(0,.5))+r.normal(0,sd,len(t));on=np.ones(len(t));off=np.zeros(len(t))
    run=Run(file_path='x',csv_display_name='x',time=t)
    for n,y in dict(A=A,B=B,on=on,off=off).items(): run.signals[n]=Signal(name=n,data=y,time=t)
    run.compute_metadata();rid=store.add_pushed('x',run)[0].id
    f=[('where(on > 0.5, A, B)',['on','A','B']),('A + B*off',['A','B','off']),('max(A, B - 100)',['A','B']),('A - 0*B',['A','B'])][k]
    e=f[0]
    import re
    for j,n in enumerate(f[1]): e=re.sub(rf'\b{n}\b',f'v{j}',e)
    try: d=store.add_derived('expr',[f'{rid}/{n}' for n in f[1]],{'text':f[0],'expr':e},name='mk')
    except Exception as x: bad[(f[0],repr(x)[:90])]+=1; store.remove(rid); continue
    a=c.post('/api/jumphere',json=dict(signal=f'derived/{d.name}',a=at-.5,b=at+.8,runs=[rid])).json()
    if i==0: print(str(a)[:300])
    if not a.get('jump'): bad[(f[0],'nojump')]+=1
    else:
        sh={x['name']:x['share'] for x in a['made']['inputs']}
        ok=sh['A'] is not None and abs(sh['A']-1)<.1 and abs(sh['B'] or 0)<.02
        bad[(f[0],'ok' if ok else 'WRONG')]+=1
        if not ok: ex.setdefault(f[0],(i,sh,a['made']['rest']))
    store.remove_derived(d.name);store.remove(rid)
print(dict(bad),ex)
