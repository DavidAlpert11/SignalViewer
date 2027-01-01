import sys,math,pickle,time; sys.path.insert(0,'/tmp/claude-0/s/942124071852/scratchpad/adi-bridge/backend')
import numpy as np
from app import basemap, natural, scenery as sc
basemap._load()
W=natural.EARTH/2**15
out=pickle.load(open('/tmp/claude-0/s/942124071852/scratchpad/adi2/world.pkl','rb'))
rng=np.random.default_rng(int(sys.argv[1])); 
pick=out[:30]+[o for o in out if abs(o[2])>64][::4]+[out[i] for i in rng.choice(len(out),60,replace=False)]
pick=pick[int(sys.argv[1])::2]
t0=time.time(); tot=0; bad=[]; far=0; longest=(0,); over=0; inl=0
for o in pick:
    la,lo=o[2],o[3]; n=2**15
    fx,fy=basemap._to_px(np.array([[lo,la]]),15,0,0,1)[0]; cx,cy=int(fx),int(fy)
    give={};own={}
    for x in range(cx-2,cx+3):
        for y in range(cy-2,cy+3):
            if not(0<=x<n and 0<=y<n): continue
            m,w=sc._bridges(q:=sc._Tile(x,y))
            for t,d in((m,own),(w,give)):
                for e in np.unique(t.span,axis=0) if len(t) else []:
                    d.setdefault(tuple(e),{})[(x,y)]=t[(t.span==e).all(1)]
    inner=lambda e: all(cx-1<=basemap._to_px(np.array([[a,b]]),15,0,0,1)[0][0]<cx+2 and cy-1<=basemap._to_px(np.array([[a,b]]),15,0,0,1)[0][1]<cy+2 for a,b in((e[0],e[1]),(e[2],e[3])))
    for e in set(own)|set(give):
        if not inner(e): continue
        tot+=1; g=give.get(e,{}); mm=own.get(e,{})
        key=lambda t: sorted(map(tuple,np.round(t.at,8).tolist()))
        whole=sum((key(t) for t in mm.values()),[])
        over+=len(mm)>1
        if len(g)!=1 or sorted(whole)!=key(next(iter(g.values()))): bad.append((e,list(g),{k:len(v) for k,v in mm.items()},[len(v) for v in g.values()])); continue
        (x,y),t=next(iter(g.items())); b=basemap._tile_bounds(15,x,y); c=sc.corners(t).reshape(-1,2); k=math.cos(math.radians(la))*111320
        ou=max(np.hypot(np.maximum(0,np.maximum(b[1]-c[:,0],c[:,0]-b[3]))*k,np.maximum(0,np.maximum(b[0]-c[:,1],c[:,1]-b[2]))*111320))
        far=max(far,ou); longest=max(longest,(float(t.size[:,0].sum()),len(mm),float(t.h.max()),e))
print(len(pick),'places',tot,'bridges',over,'over 2+ tiles; not exactly one giver with all pieces:',len(bad),bad[:5]); print('farthest out of its tile',far,'longest',longest,time.time()-t0,'s')
