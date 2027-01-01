from h import *
import time
from scipy.signal import lfilter
N=int(os.environ.get("N","60"))
def axis(fs,dur): return np.arange(int(fs*dur))/fs
def noise(t,r): return 5+r.normal(0,1,t.size)
def ar(t,r):
    k=np.exp(-1/max(2,0.05*t.size/ (t[-1]) )) ; return lfilter([1],[1,-0.95],r.normal(0,1,t.size))
def t5(t,r): return r.standard_t(5,t.size)
def t3(t,r): return r.standard_t(3,t.size)
def lap(t,r): return r.laplace(0,1,t.size)
def quant(t,r): return np.round(20+3*np.sin(2*np.pi*t/t[-1]*1.5)+r.normal(0,.4,t.size))
def quantfine(t,r): return np.round(r.normal(0,1,t.size)*4)/4
def sat(t,r): return np.clip(8*np.sin(2*np.pi*t*8/t[-1])+r.normal(0,.3,t.size),-5,5)
def drift(t,r): return 20*t/t[-1]+r.normal(0,.3,t.size)
def warm(t,r): return 90-65*np.exp(-t/(t[-1]/5))+r.normal(0,.3,t.size)
def modes(t,r):
    y=r.normal(0,.3,t.size); 
    for c in np.sort(r.uniform(.1,.9,3)): y[t>=c*t[-1]]+=r.uniform(5,15)*r.choice([-1,1])
    return y
def modeback(t,r):   # an operating point held for a quarter to 40 % of the run, then back
    a=r.uniform(.15,.4); b=a+r.uniform(.25,.4); return r.normal(0,.3,t.size)+8*((t>a*t[-1])&(t<b*t[-1]))
def startup(t,r): 
    u=np.maximum(t-0.08*t[-1],0); return 100*(1-np.exp(-u/(t[-1]/60))*np.cos(2*np.pi*u/(t[-1]/40)))*(u>0)+r.normal(0,.5,t.size)
def pump(t,r):   # stroke
    f=r.uniform(6,20)/t[-1]*3; return np.maximum(np.sin(2*np.pi*f*t),0)**2*10+r.normal(0,.2,t.size)
def press(n):
    def f(t,r):  # n strokes, unequal times
        y=r.normal(0,.2,t.size)
        for c in (np.arange(n)+r.uniform(.3,.7,n))/n*.88+.06: y+=20*np.exp(-0.5*((t-c*t[-1])/(t[-1]*.004))**2)
        return y
    return f
def duty(n):
    def f(t,r):
        y=r.normal(0,.2,t.size)
        for c in (np.arange(n)+r.uniform(.2,.6,n))/n*.88+.06: y+=20*((t>=c*t[-1])&(t<(c+.03)*t[-1]))
        return y
    return f
def counter(t,r): return np.cumsum(r.poisson(3,t.size)).astype(float)
def rollover(t,r): return (np.arange(t.size)*7%(256*max(1,t.size//900))).astype(float)
def amp(t,r): return r.normal(0,1,t.size)*(1+.8*np.sin(2*np.pi*2*t/t[-1]))
def bursts(t,r): return r.normal(0,1,t.size)*np.exp(lfilter([.1],[1,-.995],r.normal(0,1,t.size)))
def maneuv(t,r):
    y=r.normal(0,.2,t.size)
    for c in r.uniform(.1,.9,3): y+=r.uniform(4,12)*r.choice([-1,1])*np.exp(-0.5*((t-c*t[-1])/(t[-1]*r.uniform(.005,.02)))**2)
    return y
K=dict(noise=noise,ar1=ar,t5=t5,laplace=lap,quant=quant,quantfine=quantfine,saturate=sat,drift=drift,warmup=warm,modes=modes,mode_back=modeback,startup=startup,pump=pump,press3=press(3),press8=press(8),press40=press(40),duty3=duty(3),duty12=duty(12),counter=counter,rollover=rollover,noise_amp=amp,vol=bursts,manoeuvres=maneuv)
if __name__=="__main__":
    axes=[(1,1800),(10,120),(25,120),(100,30),(100,120),(1000,30)]
    if os.environ.get("AX"): axes=[tuple(map(float,x.split("x"))) for x in os.environ["AX"].split(",")]
    print(WHERE,"false: dip/spike share (any item)", axes,flush=True)
    for k,f in K.items():
        if os.environ.get("K") and k not in os.environ["K"].split(","): continue
        row=[]; ex=""
        for fs,dur in axes:
            s=0;anyi=0
            for j in range(N):
                r=np.random.default_rng(j+7000); t=axis(fs,dur); l,it,_=ask(t,{"x1":f(t,r)})
                g=[q for q in it if q["kind"] in("dip","spike")]; s+=bool(g); anyi+=bool(it)
                if g: ex=plain(l["head"])
            row.append(f"{100*s//N:3d}({100*anyi//N:3d})")
        print(f"{k:12s}"," ".join(row),ex,flush=True)
