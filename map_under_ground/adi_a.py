import sys,time,tracemalloc,numpy as np
W='/tmp/claude-0/s/942124071852/scratchpad/adi-m3-never'
sys.path.insert(0,W+'/backend')
from app import basemap, heights_seen, tiles
from svcore import under as U
def no(*a,**k): raise RuntimeError("net")
tiles.tile=no
def show(n,u):
    print(n, None if u is None else {k:(round(v,3) if isinstance(v,float) else v) for k,v in u.items() if k!='rows'}, flush=True)
N=600
la,lo=np.linspace(32.30,32.36,N),np.full(N,35.10); g=basemap.ground_at(la,lo,fetch=False).astype(float); t=np.arange(N,dtype=float)
d=g-100
# sea after a short dive
print('coast', basemap.ground_at(np.full(8,32.3),np.linspace(34.5,35.0,8)))
lo2=np.r_[np.linspace(34.95,34.90,300),np.linspace(34.80,33.5,5700)]; la2=np.full(6000,32.3); g2=basemap.ground_at(la2,lo2,fetch=False).astype(float)
h2=np.where(g2!=0,g2-100,500.); t2=np.arange(6000.)
u=heights_seen.under(t2,la2,lo2,h2); show('land under 5%, then sea 95% of time',u); print(' rows share', u and u['rows'].mean(), (g2!=0).mean())
# there and back
lo3=np.r_[np.linspace(34.95,34.90,300),np.linspace(34.80,33.5,2700),np.linspace(33.5,34.8,2700),np.linspace(34.90,34.95,300)]; g3=basemap.ground_at(la2,lo3,fetch=False).astype(float)
u=heights_seen.under(t2,la2,lo3,np.where(g3!=0,g3-100,500.)); show('land under, sea and back',u); print(' rows', u and u['rows'].mean())
h=g+60; h[200:400]=g[200:400]-100
t4=t.copy(); t4[300:]+=10000; hh=h.copy(); 
show('a gap of 10000 s in the dive (rows jump)',heights_seen.under(t4,la,lo,hh))
# one,two,NaN
for k in (0,1,2,3,8): show(f'n={k}',heights_seen.under(t[:k],la[:k],lo[:k],d[:k]))
show('all nan',heights_seen.under(t,la,lo,d*np.nan)); show('lat nan',heights_seen.under(t,la*np.nan,lo,d)); show('t nan',heights_seen.under(t*np.nan,la,lo,d)); show('t const',heights_seen.under(t*0,la,lo,d)); show('backward',heights_seen.under(t[::-1],la,lo,d))
show('dup',heights_seen.under(np.repeat(t[::2],2),la,lo,h)); show('dive',heights_seen.under(t,la,lo,h)); show('home nan0',heights_seen.under(t,la,lo,np.r_[np.nan,h[1:]],'home'))
show('inf',heights_seen.under(t,la,lo,np.where(t==5,-np.inf,h)))
# places
def at(n,la0,lo0,dz,ln=.06,ref='msl'):
    a=np.linspace(la0,la0+ln,N); o=np.full(N,lo0); G,s=basemap.ground_and_step(a,o,fetch=False); print(n,'g',np.nanmin(G),np.nanmax(G),'step',set(s.tolist()),end=' '); show('',heights_seen.under(t,a,o,np.where(np.isfinite(G),G,0)+dz,ref))
at('dead sea -100',31.5,35.48,-100);at('NL',52.0,4.6,-100);at('pole',89.9,0,-100,.2);at('spole',-89.99,0,-400,.05);at('kinneret',32.78,35.58,-100)
la5=np.linspace(31.35,31.6,N); G,s=basemap.ground_and_step(la5,np.full(N,35.47)); print('dead sea level in grid',np.percentile(G,[0,25,50,75,100]))
for z in (-430,-435,-438,-439.5): show(f'boat on the Dead Sea at {z}',heights_seen.under(t,la5,np.full(N,35.47),np.full(N,float(z))))
la6=np.linspace(32.75,32.86,N); G,s=basemap.ground_and_step(la6,np.full(N,35.58)); print('kinneret grid',np.percentile(G,[0,50,100])); show('boat kinneret -213',heights_seen.under(t,la6,np.full(N,35.58),np.full(N,-213.)))
o=(np.linspace(179.9,180.1,N)+180)%360-180; a=np.full(N,66.5); G,s=basemap.ground_and_step(a,o); print('180',np.nanmin(G),np.nanmax(G),set(s.tolist())); show('180',heights_seen.under(t,a,o,G-500.))
