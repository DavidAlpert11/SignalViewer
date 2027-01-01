# the whole drive counted from its start: at 557 m and 139 m, on all three sets (a, b were for setting; only to see if it is set c alone)
import sys,os,numpy as np
S='/tmp/claude-0/s/942124071852/scratchpad/'
os.environ['SV_REAL_GROUND']=S+'adi-m3-real'
sys.path[:0]=[S+'adi-m3-never/tools',S+'adi-m3-never/backend']
import urllib.request
def no(*a,**k): raise OSError('no net')
urllib.request.urlopen=no
import measure_under_ground as M
from app import basemap,heights_seen
for which in 'abc':
  for step in (139,557):
    rng=np.random.default_rng([77,step]); ps=[p for p in M.places(which,90) if p['step']==step]; yes=n=y3=n3=0; pl=set(); e=[]
    for i,p in enumerate(ps):
        o0=M.make('A',p,np.random.default_rng(1)); 
        for r in range(6):
            la,lo=(np.array(v) for v in p['way'])
            if r%2: la,lo=la[::-1],lo[::-1]
            T=M.real(la,lo); g=basemap.ground_at(la[:1],lo[:1],fetch=False)[0]
            h=T+1.5+M._drift(rng,len(T),True)-T[0]+g
            u=heights_seen.under(np.arange(len(T),dtype=float),la,lo,h,'home',fetch=False); n+=1; yes+=u is not None
            if u: pl.add(i); e.append(round(float(g-T[0])))
    print(which,step,f'{yes} of {n} = {100*yes/n:.1f} % at {len(pl)} of {len(ps)}; our ground at the start minus the real one:',sorted(set(e)),flush=True)
