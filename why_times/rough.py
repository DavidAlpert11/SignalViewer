from base import *
from svcore.units import turn
n=m=0
for k in ('20','58','83','110','111','1111','1065','29','33','37','102','105'):
    if k not in A or not A[k]['answer'].get('jump'): continue
    v=A[k]
    for name,c,G in rows(k):
        s,r=op(v['file']); sid=f'{r}/{name}'; t,y=s.signal(sid); u=s.unit(sid); full=turn(u) if u else None
        g=J.find(t,y,s.discrete(sid),max(1.,(v['b']-v['a'])/2),full,bool(u) and full is None)
        q=min(range(len(g)),key=lambda q:abs((g.fit(q).t if g.fit(q) else 1e99)-c['t'])); x=g.fit(q)
        if abs(x.size)>10*g.rough[q]: print(k,name,'told at',round(x.t,3),'size %.3g'%x.size,'but was found at',round(float(g.at[q]),3),'moving %.3g'%g.rough[q])
