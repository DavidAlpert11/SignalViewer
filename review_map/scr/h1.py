from c import *
from app.heightprofile import heights_read
def g(la,lo): return float(np.asarray(basemap.ground_at(np.array([la]),np.array([lo]),fetch=False))[0])
for n,la,lo in [("Kinneret shore W",32.8,35.55),("lake",32.8,35.6),("Dead Sea",31.5,35.48),("Jordan valley",32.1,35.5),("Masada",31.3157,35.3536),("Death Valley",36.24,-116.83),("TLV",32.0,34.8),("Turpan",42.7,89.3),("Jeru",31.78,35.22),("Caspian Baku",40.3,50.0),("NL polder",52.3,5.5),("Salton",33.3,-115.8),("eq0",0.0,0.0)]:
    s=basemap.ground_and_step(np.array([la]),np.array([lo]),fetch=False)
    print(n,round(float(s[0][0]),1),float(s[1][0]))
t=np.arange(0,600,1.0)
def R(n,la,lo,a,kind=""):
    lat=la+t*1e-5; lon=lo+0*t; r=heights_read(t,lat,lon,a(t,np.asarray(basemap.ground_at(lat,lon,fetch=False),float)),kind); print(f"{n:62s}",{k:(round(v,1) if isinstance(v,float) else v) for k,v in r.items()})
up=lambda t:np.clip(np.minimum(t/3,(600-t)/3),0,100)
for site,la,lo in (("Dead Sea",31.5,35.48),("Kinneret",32.8,35.6)):
  print(site)
  R("real MSL flight taking off from the shore",la,lo,lambda t,g:g[0]+up(t))
  R("real MSL, a light aircraft in the air that starts at 2 m MSL",la,lo,lambda t,g:2+20*np.sin(t/60))
  R("real MSL, crosses 0: start 3 MSL, descends and lands",la,lo,lambda t,g:3+(g[0]-3)*np.clip(t/400,0,1))
  R("GPS alt 0 before the fix (5 s), then MSL on ground/flight",la,lo,lambda t,g:np.where(t<5,0,g[0]+up(t)))
  R("GPS alt 0 before fix, one sample",la,lo,lambda t,g:np.where(t<1,0,g[0]+up(t)))
  R("car, MSL, alt 0 before the fix",la,lo,lambda t,g:np.where(t<5,0,g),"vehicle")
  R("above start, barometer +6 m",la,lo,lambda t,g:6+up(t))
  R("above start, barometer +6 m, higher",la,lo,lambda t,g:6+3*up(t))
  R("ellipsoid (+20)",la,lo,lambda t,g:g[0]+20+up(t))
  R("AGL in the recording",la,lo,lambda t,g:up(t))
  R("home, starts 3, NaN at start",la,lo,lambda t,g:np.where(t<20,np.nan,up(t)))
  R("car named, rel. alt 0",la,lo,lambda t,g:0*t,"vehicle")
