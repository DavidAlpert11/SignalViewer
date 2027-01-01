from q import *
# a realistic recorder: level steps (n mode changes) with ONE one-second fault of 15 sigma: is it found
N=30; t=axis(50,120)
for k in (0,1,2,3,5):
    s=0;f=0
    for j in range(N):
        r=np.random.default_rng(j+50); y=r.normal(0,.3,t.size); cs=(np.arange(k)+r.uniform(.2,.8,k))/max(k,1)*.8+.1
        for c in cs: y[t>=c*t[-1]]+=r.uniform(5,15)*r.choice([-1,1])
        l,it,_=ask(t,{"x1":y}); f+=any(q["kind"] in("dip","spike") for q in it)
        while 1:
            a=int(r.integers(600,5300))
            if all(abs(a-c*6000)>300 for c in cs): break
        y=y.copy(); y[a:a+50]+=15*.3; l,it,_=ask(t,{"x1":y}); s+=hit(it,"x1",t[a],t[a+50])
    print(WHERE,"level changes",k,"found",100*s//N,"false",100*f//N,flush=True)
