from h import *
N=20
print(WHERE,"k faults of 1 s, 30 sigma, at random places, 50 Hz; duration s -> line says any of them %")
for dur in (60,120,300):
  for k in (2,3,4,5):
    s=0
    for j in range(N):
      r=np.random.default_rng(j); n=dur*50; t=np.arange(n)/50.; y=5+r.normal(0,1,n)
      p=np.sort(r.choice(np.arange(7,93,4),k,replace=False))*n//100
      for a in p: y[a:a+50]+=30
      l,it,_=ask(t,{"x1":y}); s+=any(q["kind"] in("dip","spike") for q in it)
    print(dur,k,100*s//N,flush=True)
