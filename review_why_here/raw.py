import sys; sys.argv=['x']
from real import *
import signalviewer as sv
def wrongs(f):
    o=sv.load(E_+f);tot=w=0;ex=[]
    for n in o.signals:
        t,y=o.signal(n);y=np.asarray(y,float);g=J.find(t,y,False)
        for k in range(min(len(g),100)):
            x=g.fit(k)
            if not x or x.kind not in('ramp','step'): continue
            tot+=1
            # exactly still for 10 samples up to and beyond the time it "surely had begun"
            i=np.searchsorted(t,x.hi+1e-9)
            if i>10 and i<len(y)-1 and np.ptp(y[i-8:i])==0 and abs(y[i-1]-x.before)<.2*abs(x.size): w+=1;ex.append((n,round(x.t,3),round(x.hi,3),'still at',round(t[i-1],3),'moves at',round(float(t[i-1+np.argmax(y[i-1:]!=y[i-1])]),3)))
    print(f,w,'of',tot,ex[:7])
for f in ('gnc_end_to_end/mission_run.csv','bench/pump_run_07.parquet','bench/pump_run_08.parquet','report_demo/mission_gust.csv','nav_fault/fault.csv','simulation/process_plant.h5','simulation/servo_step.mat','param_change/pump_kt055.csv','copter_flight.bin','investigate/heavy_payload.csv'): 
    try: wrongs(f)
    except Exception as e: print(f,repr(e)[:80])
o=sv.load(E_+'gnc_end_to_end/mission_run.csv')
for n in('6dof.att.roll','ctrl.roll_cmd','act.aileron_l','act.aileron_l_cmd'):
    t,y=o.signal(n);i=np.searchsorted(t,99.49);print(n,list(zip(np.round(t[i:i+9],1).tolist(),np.round(y[i:i+9],4).tolist())))
