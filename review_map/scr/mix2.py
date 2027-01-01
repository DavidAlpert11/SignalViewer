from h2 import *
import contextlib,io
t=np.arange(0,600,1.0);up=np.clip(np.minimum(t/3,(600-t)/3),0,100)
def chain(rid): return (cl.post("/api/chain",json={"runId":rid,"lang":"en"}).json().get("answer") or {}).get("heights")
P=lambda *a:print(*a,file=sys.stderr)
with contextlib.redirect_stdout(io.StringIO()):
  for site,la0,lo0 in(("DeadSea",31.5,35.48),("Kinneret",32.8,35.6)):
    la=la0+t*1e-5;lo=lo0+0*t;g=gr(la,lo)
    for nm,a in (("GPS 0 before fix",np.where(t<5,0,g+up)),("cruise at 3 m above the sea",3+5*np.sin(t/50)),("3 m above the sea down to landing",3+(g-3)*np.clip(t/400,0,1)),("true home",up)):
      for n in ("truth","gnss","ins"):
        rid=op(csv("a",**{"Time":t,n+"__lat":la,n+"__lon":lo,n+"__alt":a})); P(site,nm,n,chain(rid)); cl.delete(f"/api/runs/{rid}")
