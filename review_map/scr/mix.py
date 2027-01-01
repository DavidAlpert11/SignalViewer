from h2 import *
import contextlib,io
from app import scene3d
t=np.arange(0,600,1.0);up=np.clip(np.minimum(t/3,(600-t)/3),0,100);la=31.5+t*1e-5;lo=35.48+0*t
def chain(rid): return (cl.post("/api/chain",json={"runId":rid,"lang":"en"}).json().get("answer") or {}).get("heights")
def scene(rid,n,**o):
    sd=scene3d.scene_data(store,{"title":"","lang":"en","mode":"3d","geo":{"units":o.pop("units","metric")},"scene":{"objects":[{"name":n,"color":"#1f6fc5","kindSet":True,**ob(rid,n),**o}],"primary":n}})
    q=sd["objects"][0]; return sd["said"] and sd["said"][0]["text"],"over ground at top",round(float(np.nanmax(q["u"]-q["g"])),1),"lowest over ground",round(float(np.nanmin(q["u"]-q["g"])),1)
B=io.StringIO(); P=lambda *a:print(*a,file=sys.stderr)
with contextlib.redirect_stdout(B):
    rid=op(csv("a",Time=t,uav__lat=la,uav__lon=lo,uav__alt=np.where(t<5,0,gr(la,lo)+up)))
    P("GPS zero before fix: chain",chain(rid)); P(" as home",scene(rid,"uav",kind="uav",altRef="home")); P(" as msl (1.65.1, main)",scene(rid,"uav",kind="uav"))
    rid=op(csv("b",Time=t,uav__lat=la,uav__lon=lo,uav__alt=3+(gr(la,lo)-3)*np.clip(t/400,0,1)))
    P("descends from 3 m above the sea and lands: chain",chain(rid)); P(" as home",scene(rid,"uav",kind="uav",altRef="home")); P(" as msl",scene(rid,"uav",kind="uav"))
    rid=op(csv("m",Time=t,truth__lat=la,truth__lon=lo,truth__alt=up,gnss__lat=la+1e-6,gnss__lon=lo,gnss__alt=gr(la,lo)+up))
    P("truth from 0, gnss above the sea",chain(rid)); P(" gnss as home",scene(rid,"gnss",kind="uav",altRef="home"))
    la2=32+t*1e-5;lo2=34.8+0*t
    rid=op(csv("f",Time=t,uav__lat=la2,uav__lon=lo2,uav__alt=gr(la2,lo2)+up)); P("imperial",scene(rid,"uav",kind="uav",units="imperial"))
    import pathlib
    p=D+"/ft.csv"; s=open(D+"/f.csv").read().split("\n"); s[0]="Time,uav.lat [deg],uav.lon [deg],uav.alt [ft]"; s=[s[0]]+[",".join(x.split(",")[:3]+[str(float(x.split(",")[3])/0.3048)]) for x in s[1:] if x]; open(p,"w").write("\n".join(s))
    rid=op(p); sg=[x["id"] for r in cl.get("/api/runs").json() if r["id"]==rid for x in r["signals"]]; P("feet signals",sg); P(ask([{"id":"u","lat":sg[0],"lon":sg[1],"alt":sg[2],"kind":"uav"}])["peak"],"truth 100 over")
