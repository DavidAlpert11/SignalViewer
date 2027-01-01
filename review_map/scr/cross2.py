from crosslib import *
n=len(t);k=t/120; U=lambda lo:(lo+180)%360-180
run("180: A 179.996->-179.99, B N-S at 179.990: never meet",{"A":(10+0*k,U(179.996+.014*k),1300+50*k),"B":(9.99+.02*k,179.990+0*k,1500+0*k)})
run("180: B N-S at -179.95",{"A":(10+0*k,U(179.99+.02*k),1300+50*k),"B":(9.99+.02*k,-179.95+0*k,1500+0*k)})
# pole: why
for la in (84,85.5,87,89):
    print(la,basemap.ground_and_step(np.array([la*1.0]),np.array([10.0]),fetch=False),basemap.ground_spread(np.array([la*1.0]),np.array([10.0])))
run("lat 84",{"A":(84+.01*k,10+.1*k,1300+0*k),"B":(84.01-.01*k,10+.1*k,1500+0*k)})
rng=np.random.default_rng(3); L=32.0;O=34.8
for s in range(8): ts={"A":(L+np.cumsum(rng.normal(0,2e-4,n)),O+np.cumsum(rng.normal(0,2e-4,n)),400+np.cumsum(rng.normal(0,1,n))),"B":(L+np.cumsum(rng.normal(0,2e-4,n)),O+np.cumsum(rng.normal(0,2e-4,n)),600+np.cumsum(rng.normal(0,1,n)))}
from svcore import aloft
R=6378137*np.pi/180; c=np.cos(np.radians(32))
q=lambda a,r=14:((np.round(a[1],r)-O)*R*c,(np.round(a[0],r)-L)*R,a[2])
print("direct",len(aloft.crossings(q(ts["A"]),q(ts["B"]))),"csv-rounded",len(aloft.crossings(q(ts["A"],8),q(ts["B"],8))),"brute",len(brute(ts["A"],ts["B"])))
with contextlib.redirect_stdout(io.StringIO()):
    rid=op(csv("y",Time=t,**{f"{m}__{a}":ts[m][i] for m in "AB" for i,a in enumerate(("lat","lon","alt"))}))
from app.routes.export import acmi_objects
from app.store import store
o=[acmi_objects([ob(rid,m)],store,points=20000)[0] for m in "AB"]
print([len(x["t"]) for x in o],[np.abs(x["lat"]-ts[m][0]).max() for x,m in zip(o,"AB")],[int(np.isfinite(x['lat']).sum()) for x in o])
