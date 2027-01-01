from q import *
N=40
def back(t,r):   # 3-4 levels, one of which is an old one: a machine between two operating points
    y=r.normal(0,.3,t.size); A,B=0.,r.uniform(5,15); c=np.sort(r.uniform(.1,.9,3)); L=[A,B,A,B]
    for i,x in enumerate(np.r_[c,1.1]): y[(t>=(c[i-1] if i else 0)*t[-1])&(t<x*t[-1])]+=L[i]
    return y
def swell(t,r): return r.normal(0,1,t.size)*(1+.8*np.sin(2*np.pi*2*t/t[-1]))
def loud(p,sz):
    def f(t,r):
        y=swell(t,r); a=int(p*t.size); 
        if sz: y[a]+=sz
        return y
    return f
for tag,f in (("levels A B A B",back),("3 duty pulses",duty(3)),("5 duty pulses",duty(5)),("5 gaussian strokes",press(5)),("glitch 25 where quiet",loud(.375,25)),("glitch 25 where loud",loud(.125,25)),("glitch 60 where loud",loud(.125,60)),("no glitch",loud(.1,0))):
    s=0;ex=""
    for j in range(N):
        r=np.random.default_rng(j+300); t=axis(50,120); l,it,_=ask(t,{"x1":f(t,r)}); g=any(q["kind"] in("dip","spike") for q in it); s+=g
        if g: ex=plain(l["head"])
    print(WHERE,tag,"said %d/%d"%(s,N),ex,flush=True)
# a stroke machine where ONE stroke is missing/doubled or a jam
def jam(t,r):
    y=press(12)(t,r); return y
