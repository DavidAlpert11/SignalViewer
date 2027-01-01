import sys,os,collections,numpy as np
S='/tmp/claude-0/s/942124071852/scratchpad/'
os.environ['SV_REAL_GROUND']=S+'adi-m3-real'
sys.path[:0]=[S+'adi-m3-never/tools',S+'adi-m3-never/backend']
import urllib.request
def no(*a,**k): raise OSError('no net')
urllib.request.urlopen=no
import measure_under_ground as M
from app import basemap,heights_seen
W=sys.argv[1]
# 1. the tool's own rows, by place and by how steep it is
for step in (139,557):
    for row in 'ABCDE':
        by=collections.Counter(); rough=collections.defaultdict(lambda:[0,0]); n=0
        for o in M.tracks(W,90,3,row,step):
            n+=1; u=M.said_of(o) is not None; key=(round(o['lat'][0],4),round(o['lon'][0],4)); by[key]+=u
            r=np.ptp(o['T']); k='flat' if r<60 else 'hilly' if r<300 else 'steep'; rough[k][0]+=u; rough[k][1]+=1
        print(W,step,row,sum(by.values()),'of',n,'at',sum(v>0 for v in by.values()),'places of',len(by),{k:f'{a}/{b}={100*a/b:.1f}%' for k,(a,b) in rough.items()},flush=True)
# 2. what the tool has not: short ways (most hops of a drone), drives counted from the start, a level of a start on a hill
rng0=np.random.default_rng(991)
for step in (139,557):
    ps=[p for p in M.places(W,90)+M.valleys(W,30) if p['step']==step]
    for name,lens,ref in (('drive 100-1000 m, above sea',(100,1000),'msl'),('drive 100-1000 m, above its start',(100,1000),'home'),('whole drive, above its start',None,'home'),('flight 100-1000 m at 20-60 m, start',(100,1000),'fly'),('a stand, above sea',(0,5),'msl')):
        yes=n=0; pl=set(); pmax=0
        for i,p in enumerate(ps):
            la,lo=(np.array(v) for v in p['way']); d=np.r_[0,np.cumsum(np.hypot(np.diff(la)*M.M,np.diff(lo)*M.M*np.cos(np.radians(la[0]))))]
            for r in range(6):
                L=d[-1] if lens is None else rng0.uniform(*lens); a=rng0.uniform(0,d[-1]-L); s=np.linspace(a,a+L,400)
                A,O=np.interp(s,d,la),np.interp(s,d,lo); 
                try: T=M.real(A,O)
                except OSError: continue
                h=T+1.5
                if ref=='fly':
                    x=np.linspace(0,1,400); h=T+1.5+rng0.uniform(20,60)*np.clip(np.minimum(x,1-x)/.15,0,1)
                h=h+M._drift(rng0,400,ref!='msl')
                if ref!='msl': h=h-T[0]+basemap.ground_at(A[:1],O[:1],fetch=False)[0]
                u=heights_seen.under(np.arange(400.),A,O,h,'msl' if ref=='msl' else 'home',fetch=False); n+=1; yes+=u is not None
                if u: pl.add(i)
        print(W,step,name,f'{yes} of {n} = {100*yes/n:.1f} % at {len(pl)} of {len(ps)} places',flush=True)
