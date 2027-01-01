# modes: killed (manager SIGKILLed while the run stands still), full (log's disk is full as the loss is said), stop
import sys,os,time,tempfile,threading,subprocess,signal
v,how=sys.argv[1:3]; sys.path.insert(0,v+"/backend"); os.environ["HOME"]=tempfile.mkdtemp()
from svcore import study_lock
from svcore.launch import outside,remote,basics,processes
d=tempfile.mkdtemp(); p=d+"/a.svstudy.json"; open(p,"w").write("{}")
f=study_lock.acquire(p,token="T",by=study_lock.MANAGER); remote.LOST_LOOK_S=3600
remote.live_on(p,"T",{"id":"x","study":p,"pid":os.getpid()}); time.sleep(.3)
on=[]
r=study_lock._read; pop=subprocess.Popen; started=[]
def P(a,*x,**k):
    q=pop(a,*x,**k)
    if a[0]=="sleep": started.append(q); print("PID",q.pid,file=sys.stderr,flush=True)
    if how=="full" and a[0]=="sleep": os.unlink(f)
    return q
subprocess.Popen=P
if how in("killed","stop"): study_lock._read=lambda x:(time.sleep(2 if on else 0),r(x))[1]      # a slow drive: 2 s a read
if how=="killed":
    threading.Timer(1,lambda:os.kill(os.getpid(),9)).start(); outside.start(["sleep","7"],d,tree=True)
if how=="full":
    try: outside.start(["sleep","7"],d,tree=True)
    except OSError as e: print("start raised",repr(e),"- manager goes on",file=sys.stderr)
    time.sleep(1); print("child",subprocess.run(["ps","-o","stat=","-p",str(started[0].pid)],capture_output=True,text=True).stdout,file=sys.stderr); started[0].kill()
if how=="stop":
    stop=basics._STOPS[d]=threading.Event(); out=[]
    th=threading.Thread(target=lambda:out.append(processes._run_process(["sleep","5"],d,d+"/submit.log",d,"r1",None))); t=time.time(); on.append(1); th.start()
    time.sleep(1); stop.set(); n=list(basics._PROCS.get(d,{}).values()); [processes._end(q) for q in n]
    print("Stop now ended",len(n),"processes",file=sys.stderr); th.join(); print("run ended %.1f s after stop, code %s"%(time.time()-t-1,out),file=sys.stderr)
os._exit(0)
