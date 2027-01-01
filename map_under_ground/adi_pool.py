# 139 m, set c: how sure is the rate, places drawn again (each place is met 3 times or more)
import sys,os,collections,numpy as np
S='/tmp/claude-0/s/942124071852/scratchpad/'
os.environ['SV_REAL_GROUND']=S+'adi-m3-real'
sys.path[:0]=[S+'adi-m3-never/tools',S+'adi-m3-never/backend']
import measure_under_ground as M
c=collections.defaultdict(lambda:[0,0])
for step in (139,557):
  for row in 'ABCDE':
    ps=[p for p in (M.valleys('c',30) if row=='C' else M.places('c',90)) if p['step']==step]; m=len(ps)
    for j,o in enumerate(M.tracks('c',90,3,row,step)):
        k=(step,'v' if row=='C' else 'p',j%m); c[k][0]+=M.said_of(o) is not None; c[k][1]+=1
rng=np.random.default_rng(0)
for name,steps in (('139 and 557 m',(139,557)),('139 m',(139,)),('557 m',(557,))):
    gs=[np.array([v for k,v in c.items() if k[0]==s and k[1]==q]) for s in steps for q in 'pv']
    r=[sum(x[:,0].sum() for x in d)/sum(x[:,1].sum() for x in d) for d in ([g[rng.integers(0,len(g),len(g))] for g in gs] for _ in range(4000))]
    a=sum(g[:,0].sum() for g in gs); b=sum(g[:,1].sum() for g in gs)
    print(name,f'{a} of {b} = {100*a/b:.2f} %, 95 % range {100*np.percentile(r,2.5):.1f} - {100*np.percentile(r,97.5):.1f} %')
