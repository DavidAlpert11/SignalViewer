from h2 import *
t=np.arange(0,600,1.0); up=np.clip(np.minimum(t/3,(600-t)/3),0,100)
def go(n,la,lo,f,kind="drone",ref=None,plain=False):
    lat=la+t*1e-5; lon=lo+0*t; g=gr(lat,lon); a=f(g)
    rid=op(csv("p",Time=t,x__lat=lat,x__lon=lon,x__alt=a)); r=ask([ob(rid,"x",kind=kind,altRef=ref)],plain=plain); p=r["peak"]
    print(f"{n:58s} aloft={r['aloft']['x']!s:5} ", p and {k:(round(v,1) if isinstance(v,float) else v) for k,v in p.items() if k in("t","h","over","step")})
    cl.delete(f"/api/runs/{rid}")
for s,la,lo in (("-415",31.5,35.48),("~33",32.0,34.8),("789",31.78,35.22),("coarse Alps",46.5,8.0)):
    print("== ground",s)
    go("MSL 100 up",la,lo,lambda g:g+up); go("ellipsoid +20",la,lo,lambda g:g+20+up); go("geoid -30",la,lo,lambda g:g-30+up)
    go("home",la,lo,lambda g:up+g-g[0],ref="home"); go("agl",la,lo,lambda g:up,ref="agl")
    go("home, baro starts at 50",la,lo,lambda g:50+up+g-g[0],ref="home")
    go("mid-flight from 100, home",la,lo,lambda g:np.clip(-(t/4),-90,0),ref="home")
    go("home NaN first 100s",la,lo,lambda g:np.where(t<100,np.nan,up+g-g[0]),ref="home")
    go("one spike 500 at 300 s",la,lo,lambda g:g+up+np.where(t==300,500,0))
    go("drone at 4 m",la,lo,lambda g:g+np.minimum(up,4)); go("unnamed +25",la,lo,lambda g:g+up/4,kind="aircraft")
    go("unnamed car, tunnel under 200 m",la,lo,lambda g:g+np.where((t>200)&(t<300),-200,0),kind="aircraft")
    go("unnamed submarine -100..0",la,lo,lambda g:-up,kind="aircraft"); go("car",la,lo,lambda g:g+up,kind="vehicle")
    go("plain, home",la,lo,lambda g:up,ref="home",plain=True); go("plain, msl",la,lo,lambda g:up,plain=True)
go("plain 0,0 home",1e-6,1e-6,lambda g:up,ref="home",plain=True)
go("submarine at sea",32.5,34.3,lambda g:-up,kind="aircraft"); go("submarine at sea, uav (AUV)",32.5,34.3,lambda g:-up,kind="uav"); go("always 50 under",32.5,34.3,lambda g:-50-up*0.5,kind="uav")
