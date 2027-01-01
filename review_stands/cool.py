from h import *
from app.departures import departures, listed
import pandas as pd, json
def mk(nn,kind,seed=0):
    r=np.random.default_rng(seed); n=nn; t=np.arange(n)*.1; D=t[-1]; c=int(.62*n)
    lvl=8+r.normal(0,.05,n); 
    if kind=="step": lvl[c:]-=4.9
    if kind=="fast": lvl-=4.9*np.clip((np.arange(n)-c)/600,0,1)     # a minute
    if kind=="slow": lvl-=4.9*np.clip((np.arange(n)-c)/(n*.05),0,1)
    after=np.maximum(np.arange(n)-c,0)/n
    brg=62+3*np.sin(2*np.pi*t/3600)+r.normal(0,.3,n)+48*(1-np.exp(-after/.08))
    return t,{"coolant_level_l":np.round(lvl,2),"bearing_temp_degC":np.round(brg,2),"speed_rpm":1480+r.normal(0,4,n),"oil_pressure_bar":3.2+r.normal(0,.03,n),"motor_current_A":41+.8*np.sin(2*np.pi*t/3600)+r.normal(0,.4,n)}
for kind in ("step","fast","slow"):
    t,d=mk(300000,kind); f=f"cool_{kind}.csv"
    if not os.path.exists(f): pd.DataFrame({"time":t,**d}).to_csv(f,index=False,float_format="%.3f")
    for r in list(st.order): st.remove(r)
    rid=st.open_file(os.path.abspath(f)).id
    print("true: level 8 -> 3.1 at %.0f s; bearing passes 100 C at %.0f s, max %.0f"%(t[int(.62*len(t))],t[np.argmax(d["bearing_temp_degC"]>100)],d["bearing_temp_degC"].max()))
    for lang in("en","he"):
        l=line(st,rid,lang); print(WHERE,kind,lang,"HEAD",plain(l["head"]),"| BRIEF",plain(l["brief"]),"| short",plain(l["short"]),"| n",l["n"],"notes",[(x["kind"],plain(x["text"])) for x in l["notes"]])
    if kind=="step": print("LOOKED",plain(l["looked"])); print([ (x.get("code"),x.get("level")) for x in __import__("svcore.autocheck",fromlist=["x"]).__dict__.get("nothing",[])])
