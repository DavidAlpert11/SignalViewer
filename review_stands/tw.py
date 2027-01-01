from h import *
T=np.arange(0,200,.05)
def go(tag,f,sig,want=True):
    s=0;ex=""
    for j in range(20):
        r=np.random.default_rng(j); cmd=5*np.sin(T/7); y=cmd+r.normal(0,.05,T.size); d={"pos_cmd":cmd,"pos":y,"n":r.normal(0,1,T.size)}
        a,b=f(d,r); l,it,_=ask(T,d); h=hit(it,sig,a,b); s+=h
        if h!=want: ex=plain(l["head"])
    print(WHERE,tag,"said %d/20"%s,"" if want else "(want 0)",ex,flush=True)
m=(T>=90)&(T<91)
def c1(d,r): d["pot"]=2*d["pos"]+1+r.normal(0,.05,T.size); d["pot"][m]-=4; return 90,91
def c2(d,r): 
    d["pos_cmd"]=d["pos_cmd"]+4*m; d["pos"]=d["pos"]+4*m; d["pot"]=2*d["pos"]+1+r.normal(0,.05,T.size); return 90,91
def c3(d,r): c2(d,r); d["pot"]=np.r_[np.zeros(3)+d["pot"][0],d["pot"][:-3]]; return 90,91.2
def c4(d,r):
    c2(d,r); d["pot"][m]-=16; return 90,91      # goes the OTHER way while the known goes up
def c5(d,r): d["pot"]=2*d["pos"]+1+r.normal(0,.05,T.size); d["vb"]=12+r.normal(0,.03,T.size); [d[k].__setitem__(slice(1800,1801),np.nan) for k in d]; [d[k].__setitem__(slice(1801,1811),0) for k in d]; return 90,91
def c6(d,r):
    for k in range(6): d["ax%d"%k]=10+r.normal(0,.05,T.size)
    for k in d: d[k]=d[k].copy(); d[k][1800:1810]=-1
    return 90,91
go("copy of a commanded signal, its own fault",c1,"pot"); go("copy follows the command's pulse",c2,"pot",False); go("the same, 0.15 s late",c3,"pot",False); go("copy goes the other way in the pulse",c4,"pot")
go("dropout to 0 after a NaN",c5,"vb"); go("dropout, 9 columns",c6,"ax3")
