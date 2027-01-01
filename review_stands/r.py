from h import *
# examples: what commands-rule silences
import glob
from app import departures as D
root="/tmp/claude-0/s/361628689404/scratchpad/review_stands/br/examples"
fs=[f for f in glob.glob(root+"/**/*",recursive=True) if f.endswith((".csv",".bin",".ulg",".tlog",".parquet"))and os.path.getsize(f)<3e7][:140]
import time; t0=time.time(); n=0; hitc=[]
for f in fs:
    if time.time()-t0>95: break
    try:
        for r in list(st.order): st.remove(r)
        rid=st.open_file(f).id; n+=1
        a=[(q["kind"],q["signals"]) for q in D.departures(st,rid)["items"]]
        D.ANSWER=-1.0; b=[(q["kind"],q["signals"]) for q in D.departures(st,rid)["items"]]; D.ANSWER=2.0
        if a!=b: hitc.append((f[len(root):],[x for x in b if x not in a][:6]))
    except Exception as e: print("skip",f[-40:],type(e).__name__)
print(n,"files; the rule changes",len(hitc)); [print(x) for x in hitc]
