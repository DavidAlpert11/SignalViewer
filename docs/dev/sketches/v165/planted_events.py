import numpy as np, pandas as pd
r=np.random.default_rng(3); t=np.arange(0,60,.01); n=lambda s:s*r.normal(size=len(t)); a=lambda s:(t>=s)
def go(name,noise):
    d={'Time':t,
     'vibration_starts_30.0':n(.1*noise)+a(30.0)*.6*np.sin(2*np.pi*8*t)*1.0,           # only shakes more
     'small_shake_30.0':n(.1)+a(30.0)*.25*np.sin(2*np.pi*8*t),
     'climbing_changes_never':2*t+n(.1*noise),                      # a trend that goes on
     'climbing_faster_30.2':2*t+np.maximum(t-30.2,0)*3+n(.1*noise),
     'swinging_changes_never':5*np.sin(.35*t)+n(.1*noise),           # slow regular motion, period 18 s
     'step_30.5':n(.1*noise)+a(30.5)*2.0,
     'frozen_from_30.3':np.where(a(30.3),5.0,5+n(.1*noise)+.5*np.sin(3*t))}
    x=pd.DataFrame(d)
    slow=(np.arange(len(t))%100)==0
    x['slow_1Hz_step_30.1']=np.where(slow,n(.1*noise)+a(30.1)*2.0,np.nan)
    x.to_csv(name,index=False)
go('wc.csv',1)
# two runs: cause -> effect
def run(name,seed,on,noise,late=0):
    r=np.random.default_rng(seed); n=lambda s:s*noise*r.normal(size=len(t)); a=lambda s:(t>=s)
    d={'Time':t,'cause_20.0':np.sin(.5*t)+n(.05)+on*a(20)*.5,
     'effect_20.4':np.sin(.7*t)+n(.05)+on*np.maximum(1-np.exp(-(t-20.4)/1.0),0)*a(20.4),
     'never':np.cos(.6*t)+n(.05),'vib_20.2':n(.1)+on*a(20.2)*.12*np.sin(50*t)}
    x=pd.DataFrame(d); s=(np.arange(len(t))%100)==0
    x['cause_1Hz_19.5']=np.where(s,n(.05)+on*a(19.5)*1.0,np.nan)
    x.to_csv(name,index=False)
run('A.csv',1,0,1);run('B.csv',2,1,1);run('A0.csv',1,0,0);run('B0.csv',2,1,0)
