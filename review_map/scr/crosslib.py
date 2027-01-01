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
