import sys,json,math; sys.path.insert(0,'/tmp/claude-0/s/942124071852/scratchpad/adi-bridge/backend')
import numpy as np
from app import scenery as sc, basemap
basemap._load(); rng=np.random.default_rng(99); out=[]; M=111320.
P=[(38.640684,-90.200215),(29.93580,-90.06730),(41.5411,-96.0612),(47.1595,-111.8328),(42.88,-97.2673),(29.9368,31.2591)]
for bi,at in enumerate(P):
    found={}
    for xy in sc.tiles_round(*at,700):
        t=sc.stand(*xy)
        for i in np.flatnonzero(t.kind==6): found.setdefault(tuple(t.span[i]),[]).append(xy)
    e=max(found,key=lambda e:(len(set(found[e]))>1,len(found[e])))
    k=M*math.cos(math.radians(at[0])); mid=((e[1]+e[3])/2,(e[0]+e[2])/2); d=np.array([(e[2]-e[0])*k,(e[3]-e[1])*M]); L=np.hypot(*d); d/=L
    print(at,len(found[e]),set(found[e]),round(L))
    for j in range(int(sys.argv[1])):
        # random: along, across or askew; low or high or coming down; steps; a mark now and then
        turn=rng.choice([0,0,math.pi/2,rng.uniform(0,6.28)]); u=np.array([d[0]*math.cos(turn)-d[1]*math.sin(turn),d[0]*math.sin(turn)+d[1]*math.cos(turn)])*rng.choice([-1,1]); n=np.array([-u[1],u[0]])
        aside=rng.choice([35,45,60,80,120,160,190,230])*rng.choice([-1,1]); step=rng.choice([8,20,35]); s=np.arange(-L/2-700,L/2+1700,step)
        p=s[:,None]*u+aside*n+(rng.choice([0,40])*np.sin(s/120))[:,None]*n
        la=mid[0]+p[:,1]/M; lo=mid[1]+p[:,0]/k; g=basemap.ground_at(la,lo,fetch=False).astype(float)
        mode=rng.integers(4); agl=[np.full(len(s),8.),np.full(len(s),60.),np.full(len(s),220.),np.clip(np.interp(s,[-L/2-300,L/2],[150,5]),5,150)][mode]
        marks=[] if rng.random()<.5 else [{'at':int(rng.integers(len(s)//3,len(s))),'lat':float(mid[0]+d[1]*L*q/M),'lon':float(mid[1]+d[0]*L*q/k),'off':int(rng.integers(5,20))} for q in rng.choice([-.5,0,.5],1)]
        out.append(dict(name=f'{bi}:{j} turn {turn:.1f} aside {aside} step {step} mode {mode} marks {len(marks)}',mid=mid,lat=la.tolist(),lon=lo.tolist(),h=(g+agl).tolist(),g=g.tolist(),marks=marks,light=bool(rng.random()<.5),late=int(rng.choice([1,3,6])),fail=float(rng.choice([0,0,.15])),span=e))
json.dump(out,open('/tmp/claude-0/s/942124071852/scratchpad/adi2/flights3.json','w')); print(len(out))
