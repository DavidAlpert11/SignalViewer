import sys,os,time,json,tempfile,threading,statistics as st
sys.path.insert(0,sys.argv[1]+"/backend")
os.environ["HOME"]=tempfile.mkdtemp()
from svcore import study_lock
from svcore.launch import outside,remote
import concurrent.futures as cf
d=tempfile.mkdtemp(); p=d+"/a.svstudy.json"; open(p,"w").write("{}")
study_lock.acquire(p,token="T",by=study_lock.MANAGER); remote.live_on(p,"T",{"id":"x","study":p,"pid":os.getpid()})
slow=float(sys.argv[2]) if len(sys.argv)>2 else 0
if slow:
    r=study_lock._read
    study_lock._read=lambda f:(time.sleep(slow),r(f))[1]
def one(_):
    q=outside.start(["/bin/sleep","0.02"],d); q.communicate(); return q.returncode
for w in (4,256):
    ts=[]
    for rep in range(3):
        t=time.time()
        with cf.ThreadPoolExecutor(w) as ex: c=list(ex.map(one,range(256 if w==256 else 200)))
        ts.append(round(time.time()-t,2)); assert not any(c)
    print(sys.argv[1],"slow",slow,"threads",w,ts,flush=True)
os._exit(0)
