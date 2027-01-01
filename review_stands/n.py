from q import *
N=15
print(WHERE,"white noise, one fault of 15 sigma, share said; n samples: fault lengths 2/5/10/15 % of recording, at 50 Hz")
for n in (300,600,900,1200,1800,2400,3000):
    c=[]
    for p in (.02,.05,.1,.15,.19):
        s=0
        for j in range(N):
            r=np.random.default_rng(j); t=np.arange(n)/50.; y=5+r.normal(0,1,n); m=int(p*n); a=int(r.integers(int(.08*n),int(.92*n)-m)); y[a:a+m]+=15
            l,it,_=ask(t,{"x1":y}); s+=hit(it,"x1",t[a],t[a+m-1])
        c.append("%3d"%(100*s//N))
    print(n,*c,flush=True)
