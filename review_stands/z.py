from q import *
t=axis(50,60); r=np.random.default_rng(1); y=np.round(20+3*np.sin(t/10)+r.normal(0,.4,t.size)); y[1500:1550]+=40
l,it,rid=ask(t,{"x1":y}); print("integers 16-24, +40 for 1 s:",plain(l["lead"])[:60],"discrete",st._source().discrete(rid+"/x1"), len(np.unique(y)))
y=np.clip(8*np.sin(2*np.pi*t/7.5)+r.normal(0,.3,t.size),-5,5); 
for s in (4.5,20,100):
    z=y.copy(); z[1500:1550]+=s; l,it,rid=ask(t,{"x1":z}); print("saturating wave +-5, fault +%g for 1 s:"%s,plain(l["head"]))
import time
n=2_000_000; t=np.arange(n)/1000.; y=np.random.default_rng(2).normal(0,1,n); y[1_200_000:1_200_400]+=9; a=time.time(); l,it,_=ask(t,{"x1":y,"x2":np.cumsum(np.random.default_rng(3).normal(0,1,n))}); print("2M samples",plain(l["head"]),round(time.time()-a,1),"s")
