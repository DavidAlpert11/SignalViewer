from crosslib import *
def mk(N,no,tag):
    p=D+f"/{tag}.parquet"; import pyarrow as pa,pyarrow.parquet as pq
    t=np.arange(N)*0.01; k=t/t[-1]; c={"Time":t}
    for i in range(no):
        a=rng.uniform(0,6); c[f"o{i}.lat"]=32+.05*np.sin(a+k*(3+i*.3))+.002*np.sin(40*k*6); c[f"o{i}.lon"]=34.8+.05*np.cos(1.3*a+k*(4+i*.2)); c[f"o{i}.alt"]=300+20*i+80*np.sin(k*9+i)
    pq.write_table(pa.table(c),p); return p,c
for N,no in ((50_000,20),(1_000_000,1),(1_000_000,2),(1_000_000,20)):
    p,c=mk(N,no,"q")
    with contextlib.redirect_stdout(io.StringIO()): rid=op(p)
    os_=[ob(rid,f"o{i}",kind="uav") for i in range(no)]
    T=[]
    for _ in range(2):
        t0=time.time(); r=ask(os_); T.append(round(time.time()-t0,2))
    t0=time.time()
    for i in range(no): cl.post("/api/object_track",json={"lat":f"{rid}/o{i}.lat","lon":f"{rid}/o{i}.lon","alt":f"{rid}/o{i}.alt"})
    print(N,no,"track_heights s",T,"object_track of all",round(time.time()-t0,2),"cross",len(r["crossings"])+r["left"],"peak err",r["peak"] and round(r["peak"]["h"]-c["o0.alt"].max(),3), "load",os.getloadavg()[0])
    if no==2:
        s=slice(None,None,500); A=[c[f"o0.{z}"][s] for z in("lat","lon","alt")];B=[c[f"o1.{z}"][s] for z in("lat","lon","alt")]; w=brute(A,B); print(" brute",len(w),[(round(x[1],1),round(x[2],1)) for x in w][:6],[(q["of"][0]["id"],round(q["of"][0]["h"],1),round(q["of"][1]["h"],1)) for q in r["crossings"]])
    cl.delete(f"/api/runs/{rid}")
