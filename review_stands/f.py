from q import *
# planted faults: rate x length(s or samples) on backgrounds; size 12 local sigma (noise), found = in the first 4
N=int(os.environ.get("N","30"))
SIG=dict(noise=1,ar1=1,quant=.5,saturate=.3,drift=.3,warmup=.3,modes=.3,startup=.5,pump=.2,press8=.2,press40=.2,noise_amp=1.8,counter=2,duty12=.2)
def plant(y,s,a,n,r): y=y.copy(); y[a:a+n]+=r.choice([-1,1])*15*s; return y
if __name__=="__main__":
    axes=[(1,1800),(10,120),(25,120),(100,30),(100,120),(1000,30)]
    L=[("1",lambda n:1),("5",lambda n:5),("50",lambda n:50),("5%",lambda n:int(.05*n)),("15%",lambda n:int(.15*n))]
    print(WHERE,"found % for lengths",[x[0] for x in L],axes,flush=True)
    for k in SIG:
        out=[]
        for fs,dur in axes:
            c=[]
            for _,ln in L:
                s=0
                for j in range(N):
                    r=np.random.default_rng(j+500); t=axis(fs,dur); y=K[k](t,r); n=ln(t.size); a=int(r.integers(int(.08*t.size),int(.92*t.size)-n))
                    l,it,_=ask(t,{"x1":plant(y,SIG[k],a,n,r)}); s+=hit(it,"x1",t[a],t[a+n-1],max(1,2/fs))
                c.append("%3d"%(100*s//N))
            out.append("/".join(c))
        print(f"{k:10s}"," | ".join(out),flush=True)
