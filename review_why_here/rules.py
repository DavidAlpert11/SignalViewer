# the six cases with no "red without it": what rule carries each, and is it at work?
import sys; sys.argv=['x']
from w import *; import accuracy_why as A, fresh
from svcore import jumps as J
def run(n,N=25):
    f=0;wn=0
    for i in range(N):
        w=A.cases()[n](np.random.default_rng([99,i]));r=fresh.ask2(w);x=A.judge(w,r,'A/S');f+=bool(x[0]);wn+=x[2] is not False
    return f'false {f}, right {wn} of {N}'
WO={'a common cause not recorded':(H,'order',lambda *a:('after','')),'ramps of 1 s, P noise 15 %, 0.1 s before':(H,'order',lambda p,s,*_:('before' if p.t<s.t else 'after','')),'ramps of 1 s, P noise 15 %, 0.1 s after':(H,'order',lambda p,s,*_:('before' if p.t<s.t else 'after','')),
'a state at 2 Hz':(H,'order',lambda p,s,*_:('before' if p.t<s.t else 'after','')),'two that come together':None,'P 3 s before, a stretch of 1 s':None,'P 3 s before, a stretch of 5 s':None,'1 s after the recording begins':(J,'FEW',0),'1 s after the recording begins ':(J,'FEW',40)}
for n,o in WO.items():
    m=n.strip();a=run(m);b='-'
    if o: old=getattr(o[0],o[1]);setattr(*o);b=run(m);setattr(o[0],o[1],old)
    print(m,'|',a,'| without:',b,flush=True)
