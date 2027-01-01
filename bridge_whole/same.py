# a recorded track: old and new around(), same tiles: houses and trees alike, bridges the same together
import sys,json,hashlib,pickle
B=sys.argv[1]; sys.path.insert(0,B+'/backend')
import numpy as np
from app import scenery as sc
S='/tmp/claude-0/s/942124071852/scratchpad/adi2/'; out={}
for F in json.load(open(S+'flights.json'))[::3]:
    br={}; rest=[]; by=0
    for xy in sc.tiles_round(*F['mid'],1500):
        t=sc.around(*xy,F['lat'],F['lon'],F['h'],F['light']); n=t[t.kind!=6]; rest.append(n.mark())
        by+=len(sc.glb(t,False,False,F['light'])[0]) if len(t) else 0
        for a,e in zip(t.at[t.kind==6],t.span[t.kind==6]): br.setdefault(tuple(e.round(7)),[]).append(tuple(a.round(7)))
    out[F['name']]=(rest,{k:sorted(v) for k,v in br.items()},by)
pickle.dump(out,open(S+sys.argv[2],'wb'))
