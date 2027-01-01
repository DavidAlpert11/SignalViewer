import sys,time,os,numpy as np,tempfile
W='/tmp/claude-0/s/942124071852/scratchpad/adi-m3-never'; sys.path.insert(0,W+'/backend')
import io,contextlib
from app import basemap,heights_seen,scene3d
from app.ground_doubt import on_lake
from app.store import Store
from app.routes.export import acmi_objects
G=lambda a,o:np.asarray(basemap.ground_at(a,o,fetch=False),float)
D=tempfile.mkdtemp(dir='/tmp/claude-0/s/942124071852/scratchpad'); K=[0]
def both(name,t,la,lo,h,true,ref=None,shift=0):
    K[0]+=1; p=f'{D}/{K[0]}.csv'; f=lambda v,n:'' if not np.isfinite(v) else f'{v:.{n}f}'
    with open(p,'w') as fh: fh.write('t,f.lat,f.lon,f.alt\n'+'\n'.join(f'{a:.3f},{f(b,7)},{f(c,7)},{f(d,2)}' for a,b,c,d in zip(t,la,lo,h)))
    st=Store()
    with contextlib.redirect_stdout(io.StringIO()): rid=st.open_file(p).id
    if shift: st.set_time_offset(rid,shift)
    sig={k:f'{rid}/f.{k}' for k in ('lat','lon','alt')}; a=time.time()
    o=acmi_objects([{**sig,'altRef':ref}],st,points=heights_seen.WHOLE)[0]
    u=heights_seen.seen([{**{k:np.asarray(o[k],float) for k in ('t','lat','lon','alt')},'id':'F','kind':'uav','ref':ref}],'F')['under'].get('F'); b=time.time()
    sd=scene3d.scene_data(st,{'scene':{'objects':[{'name':'F','kind':'uav','color':'#1F6FC5',**sig,**({'altRef':ref} if ref else {})}]},'geo':{}}); c=time.time()
    print(f"{name}: true {true}; app {u and round(u['share'],4)}, {len(u['spans']) if u else 0} spans, {b-a:.1f} s; report [{sd['under'][:22]}] low {int(sd['objects'][0]['low'].sum())} of {len(sd['objects'][0]['t'])}, {c-b:.1f} s",flush=True)
def base(n,dive=(.2,.4),d=150.):
    x=np.linspace(0,1,n); la=32.30+.06*x; lo=np.full(n,35.1); g=G(la,lo); return x*6000,la,lo,np.where((x>=dive[0])&(x<dive[1]),g-d,g+60)
t,la,lo,h=base(6000); both('plain',t,la,lo,h,.2)
q=h.copy(); q[1::2]=np.nan; both('a height in every second row',t,la,lo,q,.2)
q=h.copy(); m=np.arange(6000)%10!=0; q[m]=np.nan; both('a height in every tenth row',t,la,lo,q,.2)
a,o=la.copy(),lo.copy(); q=h.copy(); a[1::2]=o[1::2]=q[1::2]=np.nan; both('a place in every second row',t,a,o,q,.2)
# unevenly in time: 10 Hz for a tenth, then 0.1 Hz, the dive in the slow part
tt=np.r_[np.arange(0,600,.1),np.arange(600,6000,10.)]; x=tt/6000; a=32.3+.06*x; g=G(a,np.full(len(x),35.1)); both('10 Hz, then one in 10 s, the dive there',tt,a,np.full(len(x),35.1),np.where((x>.5)&(x<.7),g-150,g+60),.2)
tt=np.r_[np.arange(0,600,.1),np.arange(600,6000,30.)]; x=tt/6000; a=32.3+.06*x; g=G(a,np.full(len(x),35.1)); both('10 Hz, then one in 30 s, the dive there',tt,a,np.full(len(x),35.1),np.where((x>.5)&(x<.7),g-150,g+60),.2)
# long: thinned to 20,000. A straight level cruise (few of its points kept) and a part that is not
n=300_000; x=np.linspace(0,1,n); a=32.3+.06*x; o=np.full(n,35.1); g=G(a,o); rng=np.random.default_rng(0)
h=np.full(n,600.); k=x<.1; h[k]=g[k]-150+rng.normal(0,2,k.sum()); both('300,000: 10 % under and rough, 90 % straight and level',x*3000,a,o,h,.1)
h=np.full(n,900.)+rng.normal(0,3,n); k=(x>.3)&(x<.7); h[k]=g[k].min()-100; both('300,000: 40 % under and level, the rest rough',x*3000,a,o,h,.4)
t,la,lo,h=base(6000); both('time shift 1000',t,la,lo,h,.2,shift=1000)
both('above the start',t,la,lo,np.where((t>1200)&(t<2400),G(la,lo)-G(la,lo)[0]-150,G(la,lo)-G(la,lo)[0]+60),.2,'home'); both('above the ground',t,la,lo,np.full(6000,-100.),'none','agl')
# lakes
for n in (20_000,):
    for nm,a0,a1,o0,o1 in (('one lake',31.3,31.7,35.47,35.5),('Canada - Finland',45,65,-100,30)):
        s=time.time(); r=on_lake(np.linspace(a0,a1,n),np.linspace(o0,o1,n)); print('lakes asked',nm,f'{time.time()-s:.2f} s',round(r.mean(),3))
B=(29.4,34.2,33.4,35.9); L=basemap._visible('ne_lakes',B,0.0); print('lakes in Israel:',[(tuple(np.round(v[0].mean(0),2)),len(v[0]),np.round(np.ptp(v[0],axis=0)*111,1)) for v in L])
LA,LO=[v.ravel() for v in np.meshgrid(np.arange(31.0,31.8,.002),np.arange(35.35,35.62,.002),indexing='ij')]; g=G(LA,LO); inl=on_lake(LA,LO)
km=.222*.222*.853; print('Dead Sea: water in the grid (<= -413), km2',round((g<=-413).sum()*km),'of it outside the lake known',round(((g<=-413)&~inl).sum()*km),'; land (> -405) inside it',round(((g>-405)&inl).sum()*km),'highest inside',g[inl].max(), '; range of ground inside',np.percentile(g[inl],[0,5,50,95,100]))
# boats at today's level on every line over the water
for o_ in (35.38,35.40,35.44,35.48,35.52,35.55,35.57):
    a=np.linspace(31.0,31.8,6000); k=G(a,np.full(6000,o_))<=-413
    for e in np.split(np.flatnonzero(k),np.flatnonzero(np.diff(np.flatnonzero(k))>1)+1):
        if len(e)>60:
            u=heights_seen.under(np.arange(len(e),dtype=float),a[e],np.full(len(e),o_),np.full(len(e),-439.),fetch=False)
            if u: print(f'  a boat at -439, lon {o_}, lat {a[e[0]]:.3f}-{a[e[-1]]:.3f}: said {u["share"]:.2f} by {u["by"]:.0f} m at {u["lat"]:.3f}')
LA,LO=[v.ravel() for v in np.meshgrid(np.arange(32.68,32.92,.002),np.arange(35.48,35.68,.002),indexing='ij')]; g=G(LA,LO); inl=on_lake(LA,LO); print('Kinneret: water outside',round((((g<=-213)&~inl)).sum()*km),'km2; land over -200 inside',round(((g>-200)&inl).sum()*km),'km2, highest',g[inl].max())
# a dive across a shore
n=3000
for far in (.5,.25,.1):
    lo=np.linspace(35.60,35.72,n); la=np.full(n,32.80); inl=on_lake(la,lo); i=np.flatnonzero(inl)[-1] if inl.any() else 0; d=(lo-lo[i])*111.3*.84
    g=G(la,lo); u=heights_seen.under(np.arange(n,dtype=float),la,lo,np.where((d>-1)&(d<far),g-150,g+80)); print(f'a dive 1 km in the lake and {far} km on the shore:',u and (round(u['share'],3),'true',round(((d>-1)&(d<far)).mean(),3)))
import shutil; shutil.rmtree(D)
