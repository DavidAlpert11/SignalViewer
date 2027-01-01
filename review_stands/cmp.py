from h import *
import pickle
from svcore import alongside, autocheck, frozen, history, holes, worth_knowing as wk, overview as ov, reportparts as rp, stopped
from app import tiers
import types
def ro(a): a=np.array(a); a.setflags(write=False); return a
def gen(j):
    r=np.random.default_rng(j); n=int(r.integers(200,9000)); fs=float(r.choice([1,10,50,400])); t=np.arange(n)/fs
    if j%7==1: t=np.sort(t+r.uniform(-.3,.3,n)/fs)
    if j%11==2: t=t+1.7e9
    if j%5==3: t=t.copy(); t[n//2:]+=n/fs*.1
    k=j%9; e=r.normal(0,1,n)
    y=[e,np.cumsum(e),5*np.sin(t*r.uniform(.05,2)*fs/10)+.1*e,np.round(e*3),np.where(t>t[n//3],7.,0)+.2*e,np.where((np.arange(n)>n//2),1.5,e),np.abs(e)*180%360,1e6+e*1e-2,np.interp(t,t[[0,n//4,n//2,-1]],[0,5,5,1])+.1*e][k]
    y=np.array(y,float)
    if j%4==1: y[r.random(n)<.05]=np.nan
    if j%13==5: y[n//3:n//3+40]=np.nan
    if j%17==3: y[::7]=np.inf
    if j%8==4: y=y.astype(np.float32)
    if j%19==6: t=t.astype(np.float32)
    return ro(t),ro(y),r
out={}
class S:
    def __init__(s,t,y): s.t,s.y=t,y
    def signal(s,i): return s.t,s.y
def do(tag,j,f):
    try: v=f()
    except Exception as x: v="ERR "+type(x).__name__+str(x)[:80]
    out[(tag,j)]=v
for j in range(600):
    t,y,r=gen(j); a,b=np.sort(r.uniform(float(t[0]),float(t[-1]),2)); 
    if j%2: b=a+(b-a)*.05
    ok=np.isfinite(y); tf,yf=ro(np.asarray(t,float)[ok]),ro(np.asarray(y,float)[ok])
    do("beside",j,lambda:alongside.beside(t,y,a,b)); do("osc",j,lambda:autocheck.oscillation("x",t,y)); do("hist",j,lambda:history.summarize([("x",y)]))
    do("silent",j,lambda:holes.silent(t,y,float(t[0]),float(t[-1]))); do("frozen",j,lambda:frozen.frozen(tf,yf)); do("level",j,lambda:wk.level_change(tf,yf)); do("gaps",j,lambda:ov.gaps(t)); do("span",j,lambda:rp.span(y))
    do("scan",j,lambda:[f for f in ov.scan("x",t,y,False) if f["kind"] not in("dip","spike")])
    m=types.SimpleNamespace(store=S(t,y),rid="r"); do("tiers",j,lambda:tiers._of_signal(m,{"signals":["x"],"t0":a,"t1":b,"kind":"dip"}))
for j in range(400):
    r=np.random.default_rng(j+9999); n=int(r.integers(250,30000)); fs=float(r.choice([5,50,400])); t=ro(np.arange(n)/fs); m=int(r.integers(4,9)); c=np.cumsum(r.normal(0,.05,n))
    Y=np.array([c+r.normal(0,.2,n)+r.uniform(-1,1) for _ in range(m)]); q=int(r.integers(n//4,n-5)); 
    if j%4: Y[1,q:q+int(r.integers(5,n))]+=r.choice([.05,.1,.15,.2,.3,.5,1,3])
    if j%6==1: Y[2,-n//20:]=np.nan
    if j%5==2: Y+=np.arange(m)[:,None]*50
    if j%10==3: Y=Y.astype(np.float32)
    Y=ro(Y); do("odd",j,lambda:stopped.odd_one(t,Y if WHERE=="main" else [ro(v) for v in Y]))
pickle.dump(out,open(f"cmp_{WHERE}.pkl","wb"))
