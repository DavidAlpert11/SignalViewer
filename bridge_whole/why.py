import json,sys; sys.path.insert(0,'/tmp/claude-0/s/942124071852/scratchpad/adi-bridge/backend')
import numpy as np
from app import scenery as sc
S='/tmp/claude-0/s/942124071852/scratchpad/adi2/'
for n in('33','26'):
    d=json.load(open(S+'dbg'+n+'.json')); print(n,d['G'],'asks of it',d['seqs'],'of',d['seq'],'\n',d['sh'])
    q=d['body']; 
    if not q: continue
    print({k:v for k,v in q.items() if k not in('lat','lon','alt')},len(q['lat']))
    _,w=sc._stand(q['x'],q['y']); la,lo,z=sc._places(q['lat'],q['lon'],q['alt'])
    for e in np.unique(w.span,axis=0):
        b=w[(w.span==e).all(1)]; o=tuple(e[:2]); c=sc._from(b.at[:,0],b.at[:,1],*o); p=sc._from(lo,la,*o); D=sc._beside(b,p,o).min(1); dd=np.hypot(*(p[None]-c[:,None]).transpose(2,0,1)).min(1)
        from app import basemap
        print(len(b),'pieces; nearest place',D.min(),'farthest piece from the track',dd.max(),'agl min',(z-basemap.ground_at(la,lo,fetch=False)).min(), 'stands',len(sc._bridges_left(b,la,lo,z,700 if q['light'] else 2000,.5+q['apart'])))
