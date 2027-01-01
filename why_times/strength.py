from worlds import *
# 7 jumps, P one sample before each (and 3 samples), 0 elsewhere: what is said
oo=H.order
def first_with(p,s,dp,ds):
    """a trial mend: two that are a sample apart are with, asked before the order is"""
    d=min(dp or ds,ds or dp); g=oo(p,s,dp,ds)
    return ('with','') if g[0] in('before','after') and max(p.hi-s.lo,s.hi-p.lo)<=2.001*d and 'gap' not in(p.why,s.why) else g
def w(m,r,nj=7):
    dt=.05; n=12000; t=np.arange(n)*dt; ks=np.sort(r.choice(np.arange(400,11600,400),nj,False))+r.integers(0,200,nj); s=np.zeros(n); p=np.zeros(n)
    for k in ks: s[k:k+60]+=7; p[k-m:k-m+60]+=10
    return {'S':(t,s+.1*r.normal(size=n)),'P':(t,p+.1*r.normal(size=n))},t[ks[3]]
for tag,o in (('today',oo),('with first',first_with)):
    H.order=o
    for m in (1,3):
        c=Counter()
        for q in range(40):
            sg,at=w(m,np.random.default_rng([3,q])); a=ask(sg,'S',at,half=.5); g=grp(a,'P'); x=next((x for G in H.GROUPS for x in a[G]),None); c[(g,x and x['count']['more'],a['short'] and a['short']['said'])]+=1
        print(tag,'P',m,'samples before each of 7:',dict(c))
    for nm in ('loop, no noise','loop, noise 1%','central difference','leap and back','phase and ramp','tail','soft, one moment, noise 3%','wander','TRUE one sample later','TRUE 2 samples','TRUE 3 samples, noise 5%','TRUE soft, half a rise before, noise 3%'):
        c=Counter()
        for q in range(200): sg,s,at,p,L=WS[nm](np.random.default_rng([17,q])); c[grp(ask(sg,s,at),p)]+=1
        print('   ',tag,nm,{k:f'{v/2:.1f}%' for k,v in c.most_common()})
