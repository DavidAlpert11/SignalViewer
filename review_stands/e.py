from q import *
# edges, gaps, NaN, unequal time, int dtype; noise at 50 Hz 60 s
N=30
def go(tag,make,sigs=None):
    s=0;ex="";q=0
    for j in range(N):
        r=np.random.default_rng(j); t,d,ta,tb=make(r); l,it,_=ask(t,d); h=hit(it,"x1",ta,tb); s+=h; 
        if not h: ex=plain(l["head"]);
    print(WHERE,f"{tag:50s} {s}/{N}",ex,flush=True)
t=np.arange(3000)/50.
def at(frac,n,size=30,col=1,seed=0):
    def f(r):
        d={f"x{i+1}":5+r.normal(0,1,3000) for i in range(3)}; a=int(frac*3000); d["x1"][a:a+n]+=size; return t,d,t[a],t[a+n-1]
    return f
go("first sample",at(0,1)); go("0.5 s at 0.2 s",at(.0033,25)); go("at 3 % (1.8 s), 1 s",at(.03,50)); go("at 4.9 %, 1 s",at(.049,50)); go("at 5.5 %, 1 s",at(.055,50));go("at 94 %, 1 s",at(.94,30)); go("at 97 %, 0.5 s",at(.97,25)); go("last 1 s, to the end",at(1-50/3000,50))
go("from 0 for 3 s",at(0,150)); go("from 4 % for 10 s",at(.04,500)); go("18 % long",at(.4,540)); go("25 % long",at(.4,750)); go("45 % long",at(.3,1350))
def nanb(k):
    def f(r):
        t2,d,a,b=at(.5,k)(r); d["x1"][1500+k:1500+k+100]=np.nan; return t2,d,a,b
    return f
go("1 s off, then 2 s of NaN after it",nanb(50)); 
def nand(r):
    t2,d,a,b=at(.5,50)(r); d["x1"][r.random(3000)<.1]=np.nan; return t2,d,a,b
go("10 % random NaN, 1 s off",nand)
def nane(r):
    t2,d,a,b=at(.5,50)(r); d["x1"][1500:1550]=np.nan; d["x1"][1520]=40;return t2,d,a,b
go("every other sample NaN (slow signal), 1 s off",lambda r:(lambda x:(x[1]["x1"].__setitem__(slice(1,None,2),np.nan),x)[1])(at(.5,50)(r)))
def many(k,n):
    def f(r):
        d={"x1":5+r.normal(0,1,3000)}; p=(np.linspace(.1,.9,k)*3000).astype(int)
        for a in p: d["x1"][a:a+n]+=30
        return t,d,t[p[0]],t[p[-1]+n]
    return f
for k in (2,4,5,6,8,9,12): go(f"{k} faults of 1 s",many(k,50)); go(f"{k} glitches of 1 sample",many(k,1))
