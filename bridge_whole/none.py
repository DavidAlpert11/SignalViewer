import sys,json; sys.path.insert(0,'/tmp/claude-0/s/942124071852/scratchpad/adi-bridge/backend')
import numpy as np
from app import scenery as sc
for F in json.load(open('/tmp/claude-0/s/942124071852/scratchpad/adi2/flights.json')):
    n=F['name'].split()[0]
    if n not in('3:3','2:3','2:6','4:3','5:7','1:4'): continue
    x0=sc.tiles_round(*F['mid'],900); r=[]
    for L in(True,False):
        for xy in x0:
            t=sc.around(*xy,F['lat'],F['lon'],F['h'],L)
            if (t.span==F['span']).all(1)[t.kind==6].any(): r.append((L,xy))
    b=sc._stand(*x0[0])[1]; print(F['name'],'light',F['light'],'stands at the end (light,tile):',r, 'h max',b.h.max() if len(b) else None)
