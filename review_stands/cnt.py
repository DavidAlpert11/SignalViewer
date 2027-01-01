from h import *
import re,collections
# counts said against counts planted, noise, random places, equal faults or of mixed size
for tag,L,mix in (("1 sample",1,0),("1 sample, sizes 15-45",1,1),("1 s",50,0),("1 s, sizes 15-45",50,1),("0.2 s",10,1)):
  for k in (3,7,12,25):
    said=collections.Counter()
    for j in range(20):
      r=np.random.default_rng(j+31*k); n=20000; t=np.arange(n)/50.; y=5+r.normal(0,1,n)
      p=np.sort(r.choice(np.arange(6,94,2),k,replace=False))*n//100+r.integers(0,150,k)
      for a in p: y[a:a+L]+=30 if not mix else r.uniform(15,45)
      l,it,_=ask(t,{"x1":y}); h=plain(l["head"]); m=re.search(r"(\d+) times",h); said[int(m[1]) if m else (1 if it else 0)]+=1
    print(WHERE,tag,"planted",k,"said (count: recordings)",dict(sorted(said.items())),flush=True)
