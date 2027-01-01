from c import *
from app.main import app
from app.store import store
from fastapi.testclient import TestClient
cl=TestClient(app); D=os.path.dirname(os.path.abspath(__file__))+"/data"; os.makedirs(D,exist_ok=True)
def csv(n,**c):
    p=f"{D}/{n}.csv"; k=list(c)
    with open(p,"w") as f:
        f.write(",".join(x.replace("__",".") for x in k)+"\n")
        for r in zip(*c.values()): f.write(",".join("" if v!=v else f"{v:.8f}" for v in r)+"\n")
    return p
def op(p):
    j=cl.post("/api/files/open",json={"paths":[p]}).json(); return j["opened"][0]["id"]
def ask(objs,ref=None,**k):
    r=cl.post("/api/track_heights",json={"objects":objs,"reference":ref or objs[0]["id"],**k}); assert r.status_code==200,r.text; return r.json()
def ob(rid,n,**k): return {"id":n,"lat":f"{rid}/{n}.lat","lon":f"{rid}/{n}.lon","alt":f"{rid}/{n}.alt",**k}
def gr(la,lo): return np.asarray(basemap.ground_at(np.atleast_1d(la)*1.0,np.atleast_1d(lo)*1.0,fetch=False),float)
