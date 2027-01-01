from h import *
from scipy.signal import lfilter
import collections
def q12(y,r):  # ADC steps
    s=np.ptp(y)/r.choice([300,1000,4000]); return np.round(y/s)*s
def k_step(t,r):
    D=t[-1]; y=np.zeros(t.size); 
    for c in np.sort(r.uniform(.12,.85,r.integers(1,3))): 
        tau=D*r.uniform(.002,.03); y=y+r.uniform(5,20)*r.choice([-1,1])*(1-np.exp(-np.maximum(t-c*D,0)/tau))
    return 50+y,.15
def k_thermo(t,r):
    D=t[-1]; T=21.; on=True; y=np.empty(t.size); dt=t[1]; tau=D/r.uniform(8,20); amb,hot=12.,34.; 
    for i in range(t.size):
        T+=dt/tau*((hot if on else amb)-T); on= T<22 if on else T<20; y[i]=T
    return y,.05
def k_gear(t,r):   # engine speed: climbs in each gear and falls at the change
    D=t[-1]; c=np.r_[0,np.sort(r.uniform(.08,.95,5)),1.01]*D; y=np.zeros(t.size)
    for g in range(6):
        m=(t>=c[g])&(t<c[g+1]); u=(t[m]-c[g])/D; y[m]=1500+ (2500*(1-np.exp(-u/.06)))*(1-.05*g)
    a=1-np.exp(-t[1]/(.002*D)); return lfilter([a],[1,-(1-a)],y-1500)+1500,15.
def k_stroke(t,r): # trapezoid strokes 4-9 at uneven times
    D=t[-1]; n=int(r.integers(4,10)); y=np.zeros(t.size)
    for c in (np.arange(n)+r.uniform(.2,.6,n))/n*.88+.06:
        w=.35/n; u=(t/D-c)/w; y+=np.interp(u,[0,.25,.7,1],[0,1,1,0])*80
    return y,.4
def k_count(t,r):
    y=np.cumsum(r.poisson(2.3,t.size))+0.; m=r.choice([1e12,4096.,65536.]); return (y%m)*1.0,0.
def k_day(t,r):
    D=t[-1]; k=r.uniform(2,6); w=2*np.pi*k*t/D; return 15+6*np.sin(w)+2*np.sin(2*w+1)+5*t/D+np.cumsum(r.normal(0,.01,t.size)),.12
def k_adc(t,r):
    y=lfilter([.02],[1,-.98],r.normal(0,8,t.size))+r.normal(0,.15,t.size); s=.1; return np.round((3+y)/s)*s,.15
def k_gap(t,r): 
    y=20+4*np.sin(2*np.pi*3*t/t[-1]); return y,.2
KS=dict(step=k_step,thermostat=k_thermo,gear=k_gear,stroke=k_stroke,counter=k_count,daynight=k_day,adc=k_adc,gaps=k_gap)
def rec(kind,seed):
    r=np.random.default_rng(seed); n=int(r.choice([1200,2500,6000,20000])); fs=float(r.choice([1,10,50,200])); t=np.arange(n)/fs
    f=KS[kind]; d={};sg={}
    y,s=f(t,r); d["a"]=y+r.normal(0,s,n) if s and kind!="adc" else y; sg["a"]=s or 1.
    d["b"]=5+r.normal(0,.3,n); sg["b"]=.3
    if kind=="gaps":
        g=int(r.integers(n//5,n//2)); keep=np.ones(n,bool); keep[g:g+int(n*r.uniform(.02,.08))]=False; t=t[keep]; d={k:v[keep] for k,v in d.items()}
    if kind!="counter" and r.random()<.5: d["a"]=q12(d["a"],r)
    return t,d,sg,r
if __name__=="__main__":
    cnt=collections.defaultdict(lambda:[0,0,0,0]); base=880000; ex=[]
    for i in range(104):
        kind=list(KS)[i%8]
        t,d,sg,r=rec(kind,base+i); l,it,_=ask(t,d); c=cnt[kind]; c[0]+=1
        w=[q for q in it if q["kind"] not in("missing","gap")]
        if w: c[1]+=1; ex.append(("QUIET",kind,base+i,plain(l["head"])[:150]))
        t,d,sg,r=rec(kind,base+5000+i); n=len(t); on="b" if kind=="counter" else "a"
        L=int(r.choice([1,3,max(2,n//100),n//20])); a=int(r.integers(int(.08*n),int(.92*n)-L)); z=r.uniform(12,45)*r.choice([-1,1])
        d[on]=d[on].copy(); d[on][a:a+L]+=z*sg[on]; l,it,_=ask(t,d); h=hit(it,on,t[a],t[a+L-1],max(1,2.5*(t[1]-t[0]))); c[2]+=1; c[3]+=h
        if not h: ex.append(("MISS",kind,base+5000+i,"n%d L%d z%.0f a%.2f"%(n,L,z,a/n),plain(l["head"])[:110]))
    for k,c in cnt.items(): print(WHERE,k,"false %d/%d"%(c[1],c[0]),"found %d/%d"%(c[3],c[2]))
    print(WHERE,"ALL false",sum(c[1] for c in cnt.values()),"found",sum(c[3] for c in cnt.values()),"of",sum(c[0] for c in cnt.values()))
    for e in ex: print("  ",*e)
