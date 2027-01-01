import sys, os
WHERE=os.environ.get("W","br")
sys.path.insert(0, f"/tmp/claude-0/s/361628689404/scratchpad/review_stands/{WHERE}/backend")
import numpy as np
from app.store import Store
from app.run_line import line
from app.departures import kept
from svcore.models import Run, Signal
st=Store()
def push(t, sigs, name="x"):
    for r in list(st.order): st.remove(r)
    run=Run(file_path=name, csv_display_name=name, time=t)
    for n,y in sigs.items(): run.signals[n]=Signal(name=n,data=y,time=t)
    run.compute_metadata()
    return st.add_pushed(name, run)[0].id
def plain(s): return s.replace("\u2068","").replace("\u2069","").replace("\u2066","").replace("**","")
def ask(t,sigs,lang="en"):
    rid=push(t,sigs); l=line(st,rid,lang); return l, kept(st,rid,lang)["items"], rid
def hit(items, sig, ta, tb, tol=1.0, top=4):
    return any(sig in [n for x in [q,*q.get("with",[])] for n in x["signals"]] and q.get("t0") is not None and ta-tol<=q["t0"]<=tb+tol for q in items[:top])
