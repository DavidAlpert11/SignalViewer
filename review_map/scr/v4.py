from h2 import *
import contextlib,io,json
t=np.arange(0,300,1.0)
la=32.0+t*1e-4;lo=34.8+0*t;h=gr(la,lo)[0]+np.clip(t,0,100)
for hd,f in (("[m]",1),("[ft]",1/.3048)):
  with contextlib.redirect_stdout(io.StringIO()):
    p=D+"/f4.csv"; open(p,"w").write(f"Time,u.lat,u.lon,u.alt {hd},wp.lat,wp.lon,wp.alt {hd}\n"+"\n".join(",".join(map(str,r)) for r in zip(t,la,lo,h*f,0*t+la[200],lo,0*t+h[200]*f)))
    rid=op(p); i=lambda n:f"{rid}/{n}"
    r=cl.post("/api/outcomes",json={"lat":i("u.lat"),"lon":i("u.lon"),"alt":i("u.alt "+hd),"aims":[{"id":"w","role":"waypoint","lat":i("wp.lat"),"lon":i("wp.lon"),"alt":i("wp.alt "+hd)}]}).json()
  print(">>",hd,[(q["state"],q["pass"]) for q in r["points"]])
