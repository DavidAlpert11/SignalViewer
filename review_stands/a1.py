from h import *
import time
rng=np.random.default_rng(1)
T=np.arange(0,120,0.02)
def base(r):
    c1=5*np.sin(T/7); c2=3*np.sin(T/5)
    return {"roll_cmd":c1,"roll":c1+r.normal(0,.05,T.size),"pitch_cmd":c2,"pitch":c2+r.normal(0,.05,T.size),
      "vbat":12+r.normal(0,.05,T.size),"temp":40+r.normal(0,.1,T.size)}
def show(tag, f, n=20):
    s=0; quiet=0; ex=""
    for k in range(n):
        r=np.random.default_rng(k); d=base(r); a=int(r.integers(1000,5000)); sig=f(d,a,r)
        l,it,_=ask(T,d); h=hit(it,sig,T[a],T[a]+1.0); s+=h
        if not h: ex=plain(l["head"])
    print(WHERE,tag,f"{s}/{n}",ex,flush=True)
def pulse(d,a,which=("roll_cmd","pitch_cmd"),n=10):
    for c in which: d[c]=d[c].copy(); d[c][a:a+n]+=20
def allzero(d,a,r):
    for c in d: d[c]=d[c].copy(); d[c][a:a+1]=0 if c in("vbat","temp") else -30
    return "vbat"
def blk(n):
    def f(d,a,r):
        for c in d: d[c]=d[c].copy(); d[c][a:a+n]= -999.0
        return "vbat"
    return f
def brown(d,a,r): pulse(d,a); d["vbat"][a+5:a+5+50]-=4; return "vbat"
def before(d,a,r): pulse(d,a); d["vbat"][a-4:a+30]-=4; return "vbat"
def glitch(d,a,r): pulse(d,a); d["temp"][a+15]+=30; return "temp"
def step(d,a,r):
    for c in("roll_cmd","pitch_cmd"): d[c]=d[c].copy(); d[c][a:]+=20
    d["roll"][a:]+=20; d["pitch"][a:]+=20; d["vbat"][a+5:a+55]-=4; return "vbat"
def one(d,a,r): pulse(d,a,("roll_cmd",)); d["vbat"][a+5:a+55]-=4; return "vbat"
def none(d,a,r): d["vbat"][a+5:a+55]-=4; return "vbat"
def other(d,a,r):
    d["vbat"][a+5:a+55]-=4; pulse(d,a)
    ren={"roll_cmd":"in_A","roll":"out_A","pitch_cmd":"in_B","pitch":"out_B"}
    for k in list(d): 
        if k in ren: d[ren[k]]=d.pop(k)
    return "vbat"
for g in (("control: power dip, no command pulse",none),("dropout: every column -999 for 1 sample",blk(1)),("dropout 0.5 s, every column",blk(25)),("dropout 1 s, every column",blk(50)),
  ("2 cmd pulse, power dip 0.1 s after",brown),("2 cmd pulse, power dip 0.08 s BEFORE",before),("2 cmd pulse, 1-sample sensor glitch 0.3 s after",glitch),
  ("2 cmd step (mode change), power dip",step),("1 cmd pulse, power dip",one),("same, neutral names",other)): show(*g)
