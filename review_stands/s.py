from q import *
N=40
def step(z,tr):
    def f(t,r):
        wn=2*np.pi/tr; u=np.maximum(t-r.uniform(.1,.85)*t[-1],0); wd=wn*np.sqrt(1-z*z)
        return 10+100*(1-np.exp(-z*wn*u)*(np.cos(wd*u)+z/np.sqrt(1-z*z)*np.sin(wd*u)))+r.normal(0,.5,t.size)
    return f
def two(z,tr):
    a,b=step(z,tr),step(z,tr)
    return lambda t,r: a(t,r)-.6*b(t,r)
print(WHERE,"one step response, dip/spike said; zeta, period s; at 10/25/50/100/1000 Hz x 60 s")
for z in (.1,.2,.4,.6):
  for tr in (.3,1.,3.):
    row=[];ex=""
    for fs in (10,25,50,100)+((1000,) if tr==1 else ()):
        s=0
        for j in range(N):
            r=np.random.default_rng(j); t=axis(fs,60); l,it,_=ask(t,{"x1":step(z,tr)(t,r)}); g=[q for q in it if q["kind"] in("dip","spike")]; s+=bool(g)
            if g: ex=plain(l["head"])
        row.append("%3d"%(100*s//N))
    print(z,tr,*row,ex,flush=True)
# truth of "came back" for modes
if WHERE=="br":
  bad=tot=0
  for j in range(150):
    r=np.random.default_rng(j+7000); t=axis(100,60); y=modes(t,r); l,it,rid=ask(t,{"x1":y})
    for f in st.overview(rid)["flags"]:
        if f["kind"]=="dip":
            tot+=1; a=np.median(y[(t<f["a"])&(t>f["a"]-.5)]); b=np.median(y[(t>f["b"]+.05)&(t<f["b"]+.6)]); 
            if abs(a-b)>.9: bad+=1; print("before %.2f after %.2f"%(a,b),plain(l["head"]))
  print("modes: dips",tot,"where it did not come back (over 3 sigma apart)",bad)
