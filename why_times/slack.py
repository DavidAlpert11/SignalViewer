# trial: two bands (none an entry) that touch or leave less than a sample between them are no order
from eng import *
import accuracy_why_times as W
from collections import Counter
oo=H.order
def o(p,s,dp,ds):
    g=oo(p,s,dp,ds); d=min(dp or ds,ds or dp)
    if g[0]=='before' and s.lo-p.hi<.99*d and p.lo<p.hi and s.lo<s.hi or g[0]=='after' and p.lo-s.hi<.99*d and p.lo<p.hi and s.lo<s.hi: return ('cannotTell','noise')
    return g
names=["one step of one loop, noise 0%","one step of one loop, noise 1%","one step of one loop, noise 3%","a copy with a slow error"]
fn=["smooth, half to a whole rise before, no noise","smooth, half to a whole rise before, noise 3 %","steps 2 samples apart","steps 3 samples apart, noise 5 %"]
n=int(sys.argv[1]); which=sys.argv[2]
for nm in (names if which=='f' else fn):
    mk=W.FALSE[nm] if which=='f' else W.FOUND[nm][0]; c=Counter()
    for q in range(n):
        w=mk(np.random.default_rng([98,q])); 
        for tag,f in (('as built',oo),('a sample between',o)):
            H.order=f; b,pl,fo,_=W.judge(w,ask(w.sig,w.a,w.b,w.pointed,w.states)); c[tag]+=bool(b) if which=='f' else bool(fo)
    print(nm,{k:f'{100*v/n:.2f}%' for k,v in c.items()},n,flush=True)
