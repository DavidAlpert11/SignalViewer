from h2 import *
import contextlib,io,json,glob
EX=W+"/examples"; out={}
fs=[f for e in("csv","bin","ulg","tlog","nmea","mcap","parquet","mat","h5","log","mf4") for f in glob.glob(EX+"/**/*."+e,recursive=True)]
for f in sorted(fs):
    n=os.path.relpath(f,EX); b=io.StringIO()
    try:
        with contextlib.redirect_stdout(b):
            j=cl.post("/api/files/open",json={"paths":[f]}).json()
            if not j.get("opened"): out[n]="not opened"; continue
            rid=j["opened"][0]["id"]
            from app.routes import analysis
            r=cl.post(CH,json={"run":rid,"runId":rid,"lang":"en"}) if (CH:=os.environ.get("CH","/api/chain")) else None
            a=(r.json().get("answer") or {}) if r.status_code==200 else {"err":r.text[:100]}
            out[n]=a.get("heights") or a.get("err")
            cl.delete(f"/api/runs/{rid}")
    except Exception as e: out[n]=repr(e)[:80]
json.dump(out,open(os.environ["OUT"],"w"),indent=0,default=str)
