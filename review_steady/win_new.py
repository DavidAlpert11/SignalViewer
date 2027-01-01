import sys,os,time,tempfile,threading,subprocess,types
sys.path.insert(0,"new/backend"); os.environ["HOME"]=tempfile.mkdtemp()
from svcore import study_lock
from svcore.launch import outside,remote
d=tempfile.mkdtemp(); p=d+"/a.svstudy.json"; open(p,"w").write("{}")
f=study_lock.acquire(p,token="T",by=study_lock.MANAGER); remote.LOST_LOOK_S=3600
remote.live_on(p,"T",{"id":"x","study":p,"pid":os.getpid()}); time.sleep(.3)
remote.sys=types.SimpleNamespace(platform="win32"); real=subprocess.run
listed=threading.Event()
def run(a,*x,**k):
    if a[0]!="taskkill": return real(a,*x,**k)
    kids=real(["ps","--ppid",str(os.getpid()),"-o","pid="],capture_output=True,text=True).stdout.split(); time.sleep(.2); [os.system("kill -9 "+k+" 2>/dev/null") for k in kids]; os._exit(1)          # its list is taken (no children yet); it ends them, then the parent
subprocess.run=run
pop=subprocess.Popen
def P(a,*x,**k):
    if a[0]=="sh": os.unlink(f); threading.Thread(target=outside.BEFORE[0]).start(); time.sleep(.06)
    return pop(a,*x,**k)
subprocess.Popen=P
os_name=outside.os; outside.os=types.SimpleNamespace(name="nt",getpid=os.getpid)   # begun: no STOP on Windows
outside.quiet=lambda s=False:{}; outside.behind=lambda pid=0:None
outside.begun(lambda: subprocess.Popen(["sh","-c",f"sleep .5; echo x > {sys.argv[1]}"],start_new_session=True)); time.sleep(3)
