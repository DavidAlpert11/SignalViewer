import sys,os,tempfile,json
from pathlib import Path
v,kind=sys.argv[1:3]; sys.path[:0]=[v+"/backend",v+"/backend/tests"]; os.environ["HOME"]=tempfile.mkdtemp(); os.environ["SV_NO_NOTICES"]="1"; os.environ["SV_ROUNDS_IN_PROCESS"]="1"
from test_night import make
from svcore import study as S, loop
from svcore.launch import outside, results, sending
import svcore.launch as L
d=Path(tempfile.mkdtemp()); p=make(d,"1:1:3")
j=json.load(open(p)); 
prog=d/"solver"; prog.write_text("#!/no/such/interp\n" if kind=="interp" else "#!/bin/sh\n"); prog.chmod(0o755 if kind=="interp" else 0o644)
print("launcher:",json.dumps(j["launcher"])[:300]) if v=="old" and kind=="perm" else None
c=j["launcher"]["submit"]; j["launcher"]["submit"]=[str(prog),*c[2:]] if isinstance(c,list) else c
json.dump(j,open(p,"w"))
outside.BEFORE.append(lambda:None)
import threading
s=S.load(str(p))
try:
    loop.start_background(s,"next")
except Exception as e: print("start:",repr(e))
import time
for _ in range(100):
    time.sleep(.2)
    s=S.load(str(p))
    if s.history and not loop.busy(s): break
r=L.status(s,s.history[-1].round) if hasattr(L,"status") else results.status(s,s.history[-1].round)
for x in r["runs"][:1]: print(v,kind,"why:",x.get("why"),"| reason:",x.get("reason"))
os._exit(0)
