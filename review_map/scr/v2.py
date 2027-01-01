from h2 import *
import contextlib,io
from svcore import units
from app.heightprofile import heights_read
P=lambda *a:print(*a,file=sys.stderr)
for n in ("u.alt","u.alt [ft]","u.alt_ft","u.altFt","u.alt_feet","gps.alt_cm","gps.alt_mm","gps.alt_in","u.altitude","alt_msl","alt_m","alt_min","alt_MSL_m","baro_alt_c","GPS.Alt [m]","alt_g","alt_s","alt_n","alt_rel","alt_ref","alt_est","alt_sp","u.alt_k","alt_h","alt_nm","alt_agl_ft","alt_gps","alt_deg","alt (ft)","alt [meters]","alt [m MSL]","alt [-]","alt []","alt [FL]","alt [m (AMSL)]"):
    u=units.unit_of(n); P(f"{n:16s}",u,units.conversion(u,"m") if u else "metres")
t=np.arange(0,600,1.0);up=np.clip(np.minimum(t/3,(600-t)/3),0,100);rng=np.random.default_rng(1)
def R(n,la,lo,a,kind="uav"): r=heights_read(t,la,lo,a,kind); P(f"{n:55s}",r["ref"],r.get("guess"))
la=32.8+t*1e-5;lo=35.6+0*t
R("home, level, dips 4 m below the start for 30%",la,lo,np.where(t>420,-4,up))
R("home, dips 8 m below for 1%",la,lo,np.where(t>593,-8,up)); R("home, lands 8 m below (baro drift) for 3%",la,lo,np.where(t>580,-8,up)); R("home, lands 8 m below 20%",la,lo,np.where(t>480,-8,up))
# from a slope: real terrain falls to the lake, flown over true ground
la2=32.83+0*t; lo2=35.64+.0*t-t*1e-4; g=gr(la2,lo2); P("slope ground",g[0],g.min()); R("home from g0, lands on the lower ground",la2,lo2,np.maximum(up*2-np.clip(t-100,0,None)*.0,0)+np.where(t>550,g-g[0],0))
for s in (3,6,10): 
    w=s*np.sin(t/40); R(f"home, known ground wrong by {s} m (stands 20% of it)",la,lo,np.where((t<60)|(t>540),w-w[0],up+w-w[0]))
R("max rise 12 m",la,lo,up*.12)
for dt in (1,2,5):
    T=t*dt; r=heights_read(T,la,lo,np.where(t<5,0,300+up),"uav"); P("zeros then 300 in the air, a sample each",dt,"s",r["ref"],r.get("guess"))
with contextlib.redirect_stdout(io.StringIO()):
  la=32.0+t*1e-5;lo=34.8+0*t;g=gr(la,lo); end=np.clip(t/3,0,100)
  for h,f in (("u.alt",1),("u.alt [ft]",1/.3048),("u.alt_ft",1/.3048)):
    p=D+"/f2.csv"; open(p,"w").write(f"Time,u.lat,u.lon,{h}\n"+"\n".join(",".join(map(str,r)) for r in zip(t,la,lo,(g+end)*f)))
    rid=op(p); i=f"{rid}/{h}"; L=f"{rid}/u.lat";O=f"{rid}/u.lon"
    a=ask([{"id":"u","lat":L,"lon":O,"alt":i,"kind":"uav"}])["peak"]
    o=cl.post("/api/outcomes",json={"lat":L,"lon":O,"alt":i,"aims":[]}).json(); pr=cl.post("/api/profile",json={"lat":L,"lon":O,"alt":i}).json()
    es=cl.post("/api/objects/estimate",json={"lat":L,"lon":O,"alt":i}); fd=cl.post("/api/flightdata",json={"lat":L,"lon":O,"alt":i})
    P(h,"peak",round(a["over"],1),"end",o.get("end"),"profile max",max(pr["alt"]),"estimate",es.status_code,str(es.json())[:260])
