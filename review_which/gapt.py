from base import *
import random
d=pathlib.Path(tempfile.mkdtemp(prefix='st',dir=SC)); p=T._study(d,noise=.1,inputs=("kt","kp","mass","seed"),rows=((1,5,2,1),(3,6,2.5,1)))
j=json.load(open(p)); j['tables'][0]['roles']['seed']='mc'; json.dump(j,open(p,'w'))
(d/'how.json').write_text(json.dumps({'sleep':.4,'noise':.1}))
s=S.load(p); pl=W.plan(s,R); print('random',bool(pl.design.seeds),pl.design.count(),pl.design.more())
ev=[]; o=recorded._go
def g(*a,**k):
    ev.append(('in',time.time())); r=o(*a,**k); ev.append(('out',time.time())); return r
recorded._go=g; t=time.time(); r=W.run(s,pl); print(r['state'],(r['answer'] or {}).get('named'),r['ran']); print([(a,round(b-t,3)) for a,b in ev], round(time.time()-t,2))
print(W.said(r,'en')); print(W.said(r,'he')['whose'])
