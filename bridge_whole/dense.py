# a live vehicle over dense towns: the room as points (before) and as closed lines: things that stand, and the time
import sys,math,time; sys.path.insert(0,'/tmp/claude-0/s/942124071852/scratchpad/adi-bridge/backend')
import numpy as np
from app import scenery as sc, basemap
M=111320.
def ring(la,lo,h,new):
    R=[(0,1),(50,8),(100/math.cos(math.pi/16) if new else 100,16)]; a,o,z=[],[],[]
    for r,n in R:
        if new: a.append(None);o.append(None);z.append(None)
        for i in range(n+1 if new and n>1 else n):
            b=2*math.pi*i/n
            if not new: a.append(None);o.append(None);z.append(None)
            a.append(la+r*math.sin(b)/M);o.append(lo+r*math.cos(b)/M/math.cos(math.radians(la)));z.append(h)
    return a,o,z
for nm,at in dict(paris=(48.86,2.35),cairo=(30.05,31.23),tokyo=(35.68,139.75),delhi=(28.65,77.23),ny=(40.75,-73.98)).items():
    for agl in (20.,100.):
        g=float(basemap.ground_at([at[0]],[at[1]],fetch=False)[0]); k=M*math.cos(math.radians(at[0]))
        tr=[at[0]]*300,[at[1]-i*4/k for i in range(300)][::-1],[g+agl]*300
        res=[]; tl=sc.tiles_round(*at,900); [sc._stand(*t) for t in tl]
        for new in(False,True):
            a,o,z=ring(*at,g+agl/2,new); q=[list(u)+v for u,v in zip(tr,(a,o,z))]
            c=0;best=9
            for _ in range(5):
                t0=time.perf_counter(); c=sum(len(sc.around(*t,*q,False,2.)) for t in tl); best=min(best,time.perf_counter()-t0)
            res.append((c,round(best/len(tl)*1000,1)))
        print(nm,agl,'things, ms a tile: before',res[0],'now',res[1])
