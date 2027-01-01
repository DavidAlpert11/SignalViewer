from q import *
from svcore import overview as ov
N=20; t=axis(50,120)
if WHERE=="br": from svcore import stands_out as so
for size in (4.5,30):
  for n in (1,50):
    for k in (1,2,3):
      s=0
      for j in range(N):
        r=np.random.default_rng(j+50); y=r.normal(0,.3,t.size); cs=(np.arange(k)+r.uniform(.2,.8,k))/k*.8+.1
        for c in cs: y[t>=c*t[-1]]+=r.uniform(5,15)*r.choice([-1,1])
        while 1:
            a=int(r.integers(600,5300))
            if all(abs(a-c*6000)>300 for c in cs): break
        y[a:a+n]+=size; l,it,_=ask(t,{"x1":y}); s+=hit(it,"x1",t[a],t[a+n-1])
      print(WHERE,"fault %.0f sigma"%(size/.3),n,"samples; level changes",k,"found",100*s//N,flush=True)
