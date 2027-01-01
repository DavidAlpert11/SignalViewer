# its time comes while the folder answers with an error (EIO/ELOOP/EHOSTDOWN...), not "no such file": folder is a link to itself
import sys,os,time,tempfile,threading,json
v=sys.argv[1]; sys.path.insert(0,v+"/backend"); sys.path.insert(0,v+"/backend/tests")
os.environ["HOME"]=tempfile.mkdtemp(); os.environ["SV_NO_NOTICES"]="1"
from svcore import study_lock,loop,study as S
from svcore.launch import begin,manager,jobs
from pathlib import Path
import test_begin_later as T
real=Path(tempfile.mkdtemp())/"real"; real.mkdir(); link=real.parent/"drive"; os.symlink(real,link)
p=T.make(link,"1:1:3"); key=os.path.abspath(p)
begin.LOOK_S=.05
b={"at":time.time()+.5,"asked":time.time()}
loop._MANAGING[key]={}; loop._ENTRY[key]=manager.entry(key,begin=b); loop._BEGINS[key]=None
def off(): os.unlink(link); os.symlink("drive",link)
def on(): os.unlink(link); os.symlink(real,link)
s=S.load(p)
with loop.runner(s):
    off(); t=time.time(); threading.Timer(3,on).start()
    how=loop._wait_to_begin(key,b)
    print(v,"answered",how,"after %.1f s; drive away: %s"%(time.time()-t, not os.path.exists(link)))
    try: S.load(key); print("study readable")
    except Exception as e: print("then studies.load ->",type(e).__name__,e, "(=> _unread: how=error, nothing run)")
    time.sleep(3)
os._exit(0)
