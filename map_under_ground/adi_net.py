import sys,numpy as np
W='/tmp/claude-0/s/942124071852/scratchpad/adi-m3-never'; sys.path.insert(0,W+'/backend')
from app import basemap,tiles,heights_seen
asked=[]
tiles.tile=lambda *a,**k: asked.append(a)
tiles.network_allowed=lambda:True
n=600;la,lo=np.linspace(46.40,46.60,n),np.full(n,8.0);t=np.arange(n,dtype=float)
import app.basemap as B
B._tr_path=lambda z,x,y:'/nonexistent'
for on in (False,True):
    basemap.set_ground_online(on)
    for name,f in (('ground alone (as before)',lambda:basemap.ground_and_step(la,lo)),('under',lambda:heights_seen.under(t,la,lo,np.zeros(n)))):
        asked.clear(); f(); basemap.wait_terrain(); print('online' if on else 'offline',name,'tiles asked',len(set(asked)))
