import sys,os,numpy as np
S='/tmp/claude-0/s/942124071852/scratchpad/'; os.environ['SV_REAL_GROUND']=S+'adi-m3-real'
sys.path[:0]=[S+'adi-m3-never/tools',S+'adi-m3-never/backend']
import measure_under_ground as M
from app import basemap,heights_seen
from app.ground_doubt import on_lake
for row,step in (('F',139),('F',557),('B',139),('J',139),('J',557)):
    y=n=0
    for o in M.tracks('c',90,3,row,step):
        u=M.said_of(o); n+=1; y+=u is not None and (row!='F' or bool(o['h'][u['i']]<o['T'][u['i']]))
    print(row,step,y,'of',n,flush=True)
for nm,a0,a1 in (('Dead Sea north',31.27,31.8),('the south (ponds)',31.0,31.27)):
    LA,LO=[v.ravel() for v in np.meshgrid(np.arange(a0,a1,.002),np.arange(35.3,35.65,.002),indexing='ij')]; g=basemap.ground_at(LA,LO,fetch=False); i=on_lake(LA,LO); km=.222*.222*.853
    print(nm,'lake km2',round(i.sum()*km),'; its ground over -405:',round((i&(g>-405)).sum()*km),'; over -380:',round((i&(g>-380)).sum()*km))
n=600; t=np.arange(n,dtype=float)   # a drive 150 m under the ground on land the lake's outline covers
LA,LO=[v.ravel() for v in np.meshgrid(np.arange(31.0,31.8,.002),np.arange(35.3,35.65,.002),indexing='ij')]; g=basemap.ground_at(LA,LO,fetch=False); i=np.flatnonzero(on_lake(LA,LO)&(g>-380)); print('such land, e.g.',[(round(LA[k],3),round(LO[k],3),round(float(g[k]))) for k in i[::max(1,len(i)//6)]])
