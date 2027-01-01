# how often does a very short run do its work before it is stopped, when the study is lost at the second question
import sys,os,time,tempfile
sys.path.insert(0,"new/backend")
from svcore.launch import outside
d=tempfile.mkdtemp(); n=[0]; done=0
class Lost(Exception): pass
def ask():
    n[0]+=1
    if n[0]%2==0: raise Lost
outside.BEFORE.append(ask)
N=200
for i in range(N):
    f=f"{d}/{i}"
    try: outside.start(["/usr/bin/touch",f],d)
    except Lost: pass
    time.sleep(.01); done+=os.path.exists(f)
import subprocess
s=subprocess.run(["ps","--ppid",str(os.getpid()),"-o","stat="],capture_output=True,text=True).stdout.split()
print("touch did its work before the stop:",done,"of",N,"; left stopped:",sum(x.startswith("T") for x in s))
for q in list(outside.STARTED): q.kill()
