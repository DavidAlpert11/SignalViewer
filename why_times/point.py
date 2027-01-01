from base import *
from collections import Counter
q=json.load(open('/tmp/claude-0/s/942124071852/scratchpad/spread/q.json'))['asked']
from svcore.units import turn
C=Counter(); ch=[]; miss=[]
for i,x in enumerate(q):
    s,r=op(x['file']); sid=f"{r}/{x['signal']}"; t,y=s.signal(sid); u=s.unit(sid); full=turn(u) if u else None
    g=J.find(t,y,s.discrete(sid),max(1.,(x['b']-x['a'])/2),full,bool(u) and full is None)
    a,b,at=x['a'],x['b'],x['at']
    old=H.the_jump(g,a,b,at)
    # target: the largest jump, whose middle is pointed at
    fs=[(k,g.fit(k)) for k in range(len(g))]; fs=[(k,f) for k,f in fs if f and not f.slow]
    if not fs: C['none fits']+=1; continue
    T=min(fs,key=lambda kf:abs(kf[1].t+kf[1].rise/2-at))[0]
    new=old
    if old is None:
        cov=[(k,f) for k,f in fs if f.lo<=b and f.t+f.rise>=a and not (k and H._goes_on(g.fit(k-1),f,g.dt))]
        new=max(cov,key=lambda kf:abs(kf[1].size))[0] if cov else None
    C[('old','hit' if old==T else 'none' if old is None else 'other')]+=1; C[('rise crosses','hit' if new==T else 'none' if new is None else 'other')]+=1
    if new!=T: miss.append((i+1,x['file'],x['signal'],new,T))
print(C); print(len(miss),miss[:12])
# the plateau, and the climb, asked at other places of the same rise: 10%..90% and just after its end
D=Counter()
for i,x in enumerate(q):
    s,r=op(x['file']); sid=f"{r}/{x['signal']}"; t,y=s.signal(sid); g=J.find(t,y,s.discrete(sid),max(1.,(x['b']-x['a'])/2)); h=(x['b']-x['a'])/2
    fs=[(k,g.fit(k)) for k in range(len(g))]; fs=[(k,f) for k,f in fs if f and not f.slow and f.rise>4*h]
    if not fs: continue
    k,f=max(fs,key=lambda kf:abs(kf[1].size))
    for p in (.25,.5,.75,1.15,1.4):
        at=f.t+p*f.rise; a,b=at-h,at+h; o=H.the_jump(g,a,b,at)
        cov=[kk for kk,e in fs if e.lo<=b and e.t+e.rise>=a]
        D[(p,'begins inside: another' if o is not None and o!=k else 'same' if (o==k or k in cov) else 'nothing')]+=1
print(sorted(D.items()))
