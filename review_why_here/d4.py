# the real-data slip: simulated at 10 Hz, exactly 0 until a command, then a lag; command and response in the SAME sample
from w import *
T=Counter()
for i in range(300):
    r=np.random.default_rng(i);dt=float(r.choice([.1,.05,.02]));t=np.arange(0,60,dt);k=int(r.integers(400*.1/dt*.5,500*.1/dt));at=t[k];tc=r.uniform(.3,5)
    y=10*(1-np.exp(-np.maximum(t-at+dt,0)/tc));c=8.*(t>=at-1e-9);w=W(at-1,at+1,at);w.sig={'S':(t,y),'Cmd':(t,c)};a=ask(w)
    g={x['name']:q for q in H.GROUPS for x in a[q]}.get('Cmd','none');T[('tc<1' if tc<1 else 'tc 1-5',g)]+=1
print(dict(T))
