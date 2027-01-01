from h2 import *
import contextlib,io
rng=np.random.default_rng(3)
def brute(A,B,wrap=False):
    """own: plain double loop on great-circle-free local plane centred at each segment pair's start, longitudes unwrapped"""
    out=[]
    la0=np.nanmean(np.r_[A[0],B[0]]); k=np.cos(np.radians(la0)); R=6378137*np.pi/180
    lo0=A[1][np.isfinite(A[1])][0]
    un=lambda lo:(np.asarray(lo)-lo0+180)%360-180
    ax,ay,bx,by=un(A[1])*k*R,(A[0]-la0)*R,un(B[1])*k*R,(B[0]-la0)*R
    for i in range(len(ax)-1):
        for j in range(len(bx)-1):
            P=np.array([ax[i+1]-ax[i],ay[i+1]-ay[i]]);Q=np.array([bx[j+1]-bx[j],by[j+1]-by[j]])
            d=P[0]*Q[1]-P[1]*Q[0]
            if not np.isfinite(d) or abs(d)<1e-9: continue
            w=np.array([bx[j]-ax[i],by[j]-ay[i]]); f=(w[0]*Q[1]-w[1]*Q[0])/d; g=(w[0]*P[1]-w[1]*P[0])/d
            if 0<=f<1 and 0<=g<1:
                ha=A[2][i]+f*(A[2][i+1]-A[2][i]); hb=B[2][j]+g*(B[2][j+1]-B[2][j])
                if np.isfinite(ha+hb): out.append((A[0][i]+f*(A[0][i+1]-A[0][i]),ha,hb))
    return out
t=np.arange(0,120,1.0)
def run(n,ts,show=True,kind="uav",**k):
    c={"Time":t}
    for m,(la,lo,h) in ts.items(): c[m+"__lat"]=la;c[m+"__lon"]=lo;c[m+"__alt"]=h
    with contextlib.redirect_stdout(io.StringIO()):
        rid=op(csv("x",**c)); objs=[ob(rid,m,kind=kind,**k) for m in ts]; t0=time.time(); r=ask(objs); dt=time.time()-t0; cl.delete(f"/api/runs/{rid}")
    names=list(ts); w=[]
    for i in range(len(names)):
        for j in range(i+1,len(names)):
            w+=[(x,{names[i]:x[1],names[j]:x[2]}) for x in brute(ts[names[i]],ts[names[j]])]
    got=len(r["crossings"])+r["left"]; bad=0
    for c_ in r["crossings"]:
        hs={q["id"]:q["h"] for q in c_["of"]}
        if not any(set(hs)==set(b) and all(abs(hs[z]-b[z])<1.0 for z in hs) and abs(x[0]-c_["lat"])<2e-5 for x,b in w): bad+=1
        if c_["of"][0]["h"]<c_["of"][1]["h"]: bad+=100
    ok=got==len(w) and not bad
    if show or not ok: print("OK " if ok else "BAD",n,"want",len(w),"got",got,"shown",len(r["crossings"]),"mismatch",bad,f"{dt:.2f}s", "" if ok else (r["crossings"][:2],w[:2]))
    return ok
L=32.0;O=34.8; n=len(t);k=t/120
ln=lambda a,b,h0,h1,la=L,lo=O:(la+a[0]+(b[0]-a[0])*k,lo+a[1]+(b[1]-a[1])*k,h0+(h1-h0)*k)
good=sum(run(f"rand{s}",{"A":(L+np.cumsum(rng.normal(0,2e-4,n)),O+np.cumsum(rng.normal(0,2e-4,n)),400+np.cumsum(rng.normal(0,1,n))),"B":(L+np.cumsum(rng.normal(0,2e-4,n)),O+np.cumsum(rng.normal(0,2e-4,n)),600+np.cumsum(rng.normal(0,1,n)))},False) for s in range(30)); print("random pairs right",good,"/30")
run("X",{"A":ln((0,0),(.01,.01),300,500),"B":ln((.01,0),(0,.01),700,300)})
run("twice",{"A":ln((0,0),(0,.02),300,300),"B":(L+.003*np.cos(2*np.pi*k),O+.02*k,500+0*k)})
run("same road, opposite way",{"A":ln((0,0),(0,.02),300,300),"B":ln((0,.02),(0,0),500,500)})
run("same road same way, later",{"A":ln((0,0),(0,.02),300,300),"B":ln((0,-.01),(0,.01),500,500)})
run("hover above the line",{"A":ln((0,0),(0,.02),300,300),"B":(L+0*k,O+.01+0*k,500+0*k)})
run("hover w noise",{"A":ln((0,0),(0,.02),300,300),"B":(L+rng.normal(0,1e-5,n),O+.01+rng.normal(0,1e-5,n),500+0*k)})
run("180th, apart lat",{"A":ln((0,-.01),(.01,.01),300,300,10,180)if 0 else (10+.01*k,(179.99+.02*k+180)%360-180,1300+0*k),"B":(10.01-.01*k,(179.99+.02*k+180)%360-180,1500+0*k)})
run("180th, no crossing",{"A":(10+0*k,(179.99+.02*k+180)%360-180,1300+0*k),"B":(10.01+0*k,(179.99+.02*k+180)%360-180,1500+0*k)})
run("180th, one each side",{"A":(10+.01*k,179.98+.01*k,1300+0*k),"B":(10.01-.01*k,-179.99+.01*k,1500+0*k)})
run("180th, one crosses it, other N-S at 179.995",{"A":(10+0*k,(179.99+.02*k+180)%360-180,1300+0*k),"B":(9.99+.02*k,179.995+0*k,1500+0*k)})
run("pole 89.9",{"A":(89.9+.01*k,10+20*k,1300+0*k),"B":(89.91-.01*k,10+20*k,1500+0*k)})
run("pole crossing 2 deg spread",{"A":(88+1*k,10+20*k,1300+0*k),"B":(89-1*k,10+20*k,1500+0*k)})
run("self crossing A alone over B none",{"A":(L+.005*np.sin(4*np.pi*k),O+.005*np.sin(2*np.pi*k),300+0*k),"B":(L+.05+0*k,O+.05*k,500+0*k)})
run("figure 8 x line",{"A":(L+.005*np.sin(4*np.pi*k),O+.005*np.sin(2*np.pi*k),300+0*k),"B":ln((-.006,-.002),(.006,.003),500,500)})
ts={f"o{i}":(L+.01*np.sin(i)+(.02*np.cos(i))*k,O+.01*np.cos(i*2)+.02*np.sin(i*1.7)*k,300+20*i+0*k) for i in range(20)}; run("20 objects",ts)
run("hole",{"A":(np.where((k>.45)&(k<.55),np.nan,L+.01*k),O+.01*k,300+0*k),"B":ln((.01,0),(0,.01),700,300)})
