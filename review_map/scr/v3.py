from h2 import *
import contextlib,io,json
P=lambda *a:print(*a,file=sys.stderr)
t=np.arange(0,300,1.0); k=t/300
with contextlib.redirect_stdout(io.StringIO()):
  la=32.0+t*1e-4;lo=34.8+0*t;g=gr(la,lo); h=g[0]+np.clip(t,0,100)
  for hd,f in (("u.alt [m]",1),("u.alt [ft]",1/.3048)):
    p=D+"/f3.csv"; open(p,"w").write(f"Time,u.lat,u.lon,{hd}\n"+"\n".join(",".join(map(str,r)) for r in zip(t,la,lo,h*f)))
    rid=op(p); i=f"{rid}/{hd}"; L=f"{rid}/u.lat";O=f"{rid}/u.lon"
    P(hd,"OUTCOMES",json.dumps(cl.post("/api/outcomes",json={"lat":L,"lon":O,"alt":i,"aims":[]}).json())[:400])
    e=cl.post("/api/objects/estimate",json={"lat":L,"lon":O,"alt":i,"kind":"uav"}).json(); P("  ESTIMATE",{z:(v[150] if isinstance(v,list) and len(v)>150 else v if not isinstance(v,(list,dict)) else "..") for z,v in e.items()})
  # mixed rules end to end: report scene, guess said
  la=32.8+t*1e-5;lo=35.6+0*t;g=gr(la,lo);up=np.clip(np.minimum(t/3,(300-t)/3),0,100)
  for nm,a in (("true home",up),("8 m low at landing",np.where(t>285,-8,up)),("above sea",g+up),("above sea 600 m under->fits nothing",up-800)):
    rid=op(csv("z",Time=t,truth__lat=la,truth__lon=lo,truth__alt=a,gnss__lat=la+1e-6,gnss__lon=lo,gnss__alt=g+up)); c=cl.post("/api/chain",json={"runId":rid,"lang":"en"}).json()["answer"]["heights"]; r=ask([ob(rid,"truth",kind="uav",altRef=c["ref"])]); P(nm,c["ref"],c.get("guess"),list(c["of"].values()),"peak over",r["peak"] and round(r["peak"]["over"]),"(true 100)")
