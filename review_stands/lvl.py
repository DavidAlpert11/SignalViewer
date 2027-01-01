from h import *
from q import axis
# gradual vs level: coolant loss with the bearing over 100: which speeds of loss are noted; and copy with lag of small size
t=axis(1,30000)
for sec in (0,10,60,300,1500,6000):
    c=0
    for j in range(8):
        r=np.random.default_rng(j); y=8+r.normal(0,.05,t.size)-4.9*np.clip((t-18600)/max(sec,1),0,1); l,it,_=ask(t,{"lvl":y}); c+=bool(l["notes"]) 
    print(WHERE,"level falls over",sec,"s of 30000: noted",c,"/8, finding",bool(it),flush=True)
