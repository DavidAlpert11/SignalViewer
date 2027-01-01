from trial2 import *
log=[]
def wrap(n):
    o=getattr(J,n)
    def w(*a,**k):
        r=o(*a,**k); log.append((n,None if r is None else tuple(round(float(z),3) for z in r) if isinstance(r,tuple) else r)); return r
    setattr(J,n,w)
if os.environ.get('ENG','new')=='new':
    for n in ('_still','_forms','_begins','_widened','_kink'): wrap(n)
def one(f,n,lo,hi,w=1.):
    s,rid=op(f); t,y=s.signal(f'{rid}/{n}'); g=J.find(t,y,False,w)
    for k in range(len(g)):
        log.clear(); g._fits.pop(k,None); x=g.fit(k)
        if x and lo<=x.t<=hi: print(os.environ.get('ENG'),f,n,x.kind,f't{x.t:.5g} [{x.lo:.5g},{x.hi:.5g}] size {x.size:.4g} rise {x.rise:.3g}',log)
one('bridge_inspection/montecarlo/mc_12.csv','ins.lat',138,143); one('uav_flight_windy.csv','ATT.Pitch [deg]',570,584); one('run_014.csv','Throttle [%]',1,8); one('uav_flight_windy.csv','GroundSpeed [m/s]',20,50); one('uav_flight.csv','Battery [V]',26,28.5); one('gps_nmea/city_drive.nmea','GSA.hdop',60,90)
s,r=op('uav_flight.csv'); t,y=s.signal(f'{r}/Battery [V]'); m=(t>25.9)&(t<29.5); print([(round(float(a),1),float(b)) for a,b in zip(t[m],y[m])][::1])
# a growth with no moment (logistic, exponential): is the band later than where much of it is behind it?
from collections import Counter
c=Counter(); n=200
for shape in ('logistic','exponential then level'):
  for sd in (0,.005,.02):
    late=none=0; mv=[]
    for q in range(n):
        g=np.random.default_rng([63,q]); dt=float(g.choice([.01,.05,.1])); N=3000; t=np.arange(N)*dt; tau=g.uniform(8,40)*dt; T=t[1500]; z=(t-T)/tau
        y=100/(1+np.exp(-z)) if shape[0]=='l' else np.minimum(100*np.exp(np.minimum(z,0)),100)
        y=np.round(y+100*sd*g.normal(size=N),3); f=J.find(t,y,False,1.); xs=[x for x in map(f.fit,range(len(f))) if x and x.size>50]
        if not xs: none+=1; continue
        x=max(xs,key=lambda x:x.size); clean=100/(1+np.exp(-(x.lo-T)/tau)) if shape[0]=='l' else min(100*np.exp(min((x.lo-T)/tau,0)),100); mv.append(clean); late+=clean>max(5,300*sd)
    print(os.environ.get('ENG'),shape,'noise',sd,'of',n,'no jump of it',none,'| by the band\'s early edge more than 5 % is behind it:',late,'| median % behind',round(float(np.median(mv)),2) if mv else None)
# what the sentence says when a true earlier step is hidden
r_=np.random.default_rng([62,3]); c=Counter()
for q in range(150):
    g=np.random.default_rng([62,q]); t=np.arange(6000)*.02; k=3000; S=10*np.clip((t-60)/.3,0,1)+.5*g.normal(size=6000)
    P=10*(t>=59.1)+8*np.clip((t-60-g.uniform(-.1,.1))/.4,0,1)+.4*g.normal(size=6000); x=ask({'S':(t,S),'P':(t,P)},59.6,60.6,60.1); c[(x['short'] or {}).get('said')]+=1
print(os.environ.get('ENG'),'P stepped by 10, 0.9 s before: the first sentence',dict(c))
