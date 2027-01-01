from h import *
from svcore import stopped
for off in (0,50):
  for drift in (0,1):
    f=0;g=0
    for j in range(300):
        r=np.random.default_rng(j); n=6000; t=np.arange(n)/50.; c=np.cumsum(r.normal(0,.05,n)); Y=np.array([c*r.uniform(.8,1.2)+r.normal(0,.2,n)+k*off+drift*np.cumsum(r.normal(0,.004,n)) for k in range(6)])
        q=stopped.odd_one(t,Y); f+=bool(q)
        Y[2,2000:]+=r.uniform(1.5,3)*np.sign(r.normal()); q=stopped.odd_one(t,Y); g+=bool(q) and q["k"]==2
    print(WHERE,"odd_one offset",off,"own drift",drift,"quiet said",f,"/300 planted found",g,"/300",flush=True)
