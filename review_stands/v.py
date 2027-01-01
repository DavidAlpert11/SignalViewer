from q import *
# the exact step shapes that are said, with what is true
def resp(z,tr,t,c): 
    wn=2*np.pi/tr;u=np.maximum(t-c,0);wd=wn*np.sqrt(1-z*z); return 10+100*(1-np.exp(-z*wn*u)*(np.cos(wd*u)+z/np.sqrt(1-z*z)*np.sin(wd*u)))
t=axis(100,60); 
for z,tr in ((.6,1.),(.4,1.),(.2,1.),(.1,.3)):
    y0=resp(z,tr,t,20.); y=y0+np.random.default_rng(1).normal(0,.5,t.size)
    for lang in("en","he"): 
        l,_,_=ask(t,{"x1":y},lang); print("zeta",z,"period",tr,"true: 10 -> 110 and stayed, peak %.0f;"%y0.max(),plain(l["head"]),"|",plain(l["brief"])[:160])
# realistic: pump speed command-less file, 3 channels, start of machine at 10 s
ff=tot=0
for j in range(40):
    r=np.random.default_rng(j); d={}
    c=r.uniform(8,50)
    for k in range(3): d[f"ch{k}"]=resp(r.uniform(.2,.7),r.uniform(.3,3),t,c)*r.uniform(.5,2)+r.normal(0,.5,t.size)
    l,it,_=ask(t,d); ff+=any(q["kind"] in("dip","spike") for q in it)
print("3 channels stepping once, zeta .2-.7, period .3-3 s, 100 Hz x 60 s: recordings with a dip/spike said",ff,"/60")
r=np.random.default_rng(0)
for gap in (.4,1,3):
  s=0;ex=""
  for j in range(40):
    r=np.random.default_rng(j); y=r.normal(0,.3,t.size); c=r.uniform(8,45); h=r.uniform(5,15); y[t>=c]+=h; y[t>=c+gap]+=h*r.uniform(.8,1.25)
    l,it,_=ask(t,{"x1":y}); g=any(q["kind"] in("dip","spike") for q in it); s+=g
    if g: ex=plain(l["head"])+" true: 0 -> %.1f -> %.1f"%(h,y[t>c+gap+1].mean())
  print("staircase, two steps up",gap,"s apart: said to come back",s,"/40",ex)
