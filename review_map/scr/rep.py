from h2 import *
import contextlib,io
from app import scene3d
P=lambda *a:print(*a,file=sys.stderr)
t=np.arange(0,300,1.0);k=t/300
def scene(objs,**sc): return scene3d.scene_data(store,{"title":"","lang":"en","mode":"3d","geo":{},"scene":{"objects":[{"name":o["id"],"color":c,"kindSet":True,"kind":"uav",**o} for o,c in zip(objs,("#1f6fc5","#d55e00"))],"primary":objs[0]["id"],**sc}})
with contextlib.redirect_stdout(io.StringIO()):
    u=lambda lo:(lo+180)%360-180
    for n,a,b in (("180th",(10+0*k,u(179.99+.02*k),1300+0*k),(9.99+.02*k,179.985+0*k,1500+0*k)),("plain X",(32+.02*k,34.8+0*k,200+100*k),(32.01+0*k,34.79+.02*k,400+0*k))):
        rid=op(csv("r",Time=t,A__lat=a[0],A__lon=a[1],A__alt=a[2],B__lat=b[0],B__lon=b[1],B__alt=b[2])); o=[ob(rid,"A"),ob(rid,"B")]
        P(n,[q["text"] for q in scene(o)["said"]]); r=ask([{**x,"kind":"uav"} for x in o]); P("  app",r["peak"]["over"],[[(z["id"],round(z["h"]),z["over"] and round(z["over"])) for z in c["of"]] for c in r["crossings"]])
    # submarine as the page writes it
    rid=op(csv("s",Time=t,A__lat=32.5+k*.01,A__lon=34.3+0*k,A__alt=-100*np.sin(np.pi*k)-5)); P("submarine, unnamed kind",scene([ob(rid,"A")])["said"],scene([ob(rid,"A",kind="aircraft")])["said"])
    la=31.78+k*.01; lo=35.22+0*k; g=gr(la,lo); rid=op(csv("v",Time=t,A__lat=la,A__lon=lo,A__alt=g-np.where((t>100)&(t<200),150,0))); P("unnamed car through a tunnel",[q["text"] for q in scene([ob(rid,"A",kind="aircraft")])["said"]])
    # spike
    rid=op(csv("w",Time=t,A__lat=la,A__lon=lo,A__alt=g+np.clip(t,0,60)+np.where(t==150,5000,0))); P("one wild sample",[q["text"] for q in scene([ob(rid,"A")])["said"]])
