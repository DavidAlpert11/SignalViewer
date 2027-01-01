import sys,numpy as np
W='/tmp/claude-0/s/942124071852/scratchpad/adi-m3-never'; sys.path.insert(0,W+'/backend')
from app import basemap,heights_seen
# a real kind of flight: taxi 200 s with heights 60 m low, height lost (NaN) for the next 30 min; and a flight from Israel's grid on over the sea
n=2000;t=np.arange(n,dtype=float);la=np.linspace(32.3,32.5,n);lo=np.full(n,35.1);g=basemap.ground_at(la,lo,fetch=False).astype(float)
h=np.where(t<200,g-80,np.nan);u=heights_seen.under(t,la,lo,h);print('height lost after 10 % of the time:',round(u['share'],3))
la=np.linspace(33.2,35.5,n);lo=np.full(n,35.6);g,s=basemap.ground_and_step(la,lo,fetch=False);print('steps on the way',dict(zip(*np.unique(s,return_counts=True))))
for k in (50,):
    u=heights_seen.under(t,la,lo,np.where(t<k,g-150,g+500));print('under for',k/n,'of the time; said',u and round(u['share'],3))
la=np.linspace(33.0,40.0,n);lo=np.full(n,35.4);g,s=basemap.ground_and_step(la,lo,fetch=False);print('steps',dict(zip(*np.unique(s,return_counts=True))));u=heights_seen.under(t,la,lo,np.where(t<50,g-150,g+3000));print('under for 0.025 of the time; said',u and round(u['share'],3))
