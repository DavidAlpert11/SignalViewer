# opens a file in a fresh process and asks for its line, overview and checks from many threads at once; prints any error
import sys,os,threading,contextlib,traceback,collections
root,f=sys.argv[1:3]; sys.path.insert(0,root+"/backend"); os.chdir(root)
with contextlib.redirect_stdout(sys.stderr):
    from fastapi.testclient import TestClient
    from app.main import app
    c=TestClient(app,raise_server_exceptions=True)
    r=c.post("/api/files/open",json={"paths":[root+"/"+f]}).json()["opened"][0]["id"]
errs=collections.Counter(); last=[]
urls=sys.argv[3].split(",")
go=threading.Barrier(len(urls))
def ask(u):
    go.wait()
    try:
        x=c.get(u.replace("RID",r)) ; 
        if x.status_code>=500: errs[u+" "+str(x.status_code)]+=1
    except Exception as e: errs[type(e).__name__+" "+str(e)[:160]]+=1; last.append(traceback.format_exc())
T=[threading.Thread(target=ask,args=(u,)) for u in urls]; [t.start() for t in T]; [t.join() for t in T]
print(dict(errs)); print(last[0][-1500:] if last else "")
