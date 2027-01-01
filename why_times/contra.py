from base import *
from dice import md
import re
from svcore.units import turn
hit=[];ob=J._begins; last=[None]
def b(*a,**k): last[0]=ob(*a,**k); return last[0]
J._begins=b
seen=set(); n=0; steps=set()
for l in md.split('\n'):
    c=[x.strip() for x in l.split('|')]
    if len(c)>6 and re.match(r'\d+\+?$',c[1]) and ' > ' in c[4]: steps.add(int(c[1].rstrip('+'))+(1000 if '+' in c[1] else 0))
for k,v in A.items():
    if k=='0' or not v['answer'].get('jump'): continue
    for name,c,G in rows(k):
        s,r=op(v['file']); sid=f'{r}/{name}'; t,y=s.signal(sid); u=s.unit(sid); full=turn(u) if u else None
        g=J.find(t,y,s.discrete(sid),max(1.,(v['b']-v['a'])/2),full,bool(u) and full is None)
        q=min(range(len(g)),key=lambda q:abs((g.fit(q).t if g.fit(q) else 1e99)-c['t'])); g._fits.pop(q); last[0]=None; g.fit(q)
        if last[0]:
            n+=1; x=last[0]; 
            if x[0]>x[2]+1e-9 or x[0]<x[1]-1e-9: hit.append((int(k),name,[round(float(z),2) for z in x]))
print('rows timed by _begins',n,'best start outside its own band',len(hit)); 
for h in hit: print(h,'STEP' if h[0] in steps else '')
