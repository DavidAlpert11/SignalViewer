# every known road over every known river, by the code's own rule (no inlets): the longest runs that are wet
import sys,math,pickle,time; sys.path.insert(0,'/tmp/claude-0/s/942124071852/scratchpad/adi-bridge/backend')
import numpy as np
from scipy.spatial import cKDTree
from app import basemap, natural, scenery
basemap._load(); L=basemap._layers; E=natural.EARTH
pl=lambda ll: basemap._to_px(np.asarray(ll,float),0,0,0,1)*E
def lines(n):
    l=L[n]; return [(l['xy'][a:b].astype(float),int(k),int(r)) for a,b,k,r in zip(l['off'][:-1],l['off'][1:],l['k'],l['r'])]
riv=[(pl(basemap._winding(xy)),basemap.river_wide(r),r) for xy,k,r in lines('ne_rivers') if r<=16]
roads=[(pl(xy),k,n) for n in ('osm_roads','ne_roads') if n in L for xy,k,r in lines(n) if k in basemap._WIDE]
print(len(riv),'rivers',len(roads),'roads',sorted({r for *_,r in riv}),'packs',basemap._pack_boxes)
def dens(p,st):
    d=np.diff(p,axis=0); n=(np.hypot(*d.T)/st).astype(int)+1
    i=np.repeat(np.arange(len(d)),n); f=(np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n))/np.repeat(n,n)
    return p[i]+d[i]*f[:,None], d[i]/np.maximum(np.hypot(*d[i].T),1e-9)[:,None]
# coarse tree of the rivers
c=[dens(p,200)[0] for p,_,_ in riv]; T=cKDTree(np.vstack(c)); 
rp=[];rw=[]
t0=time.time(); out=[]
fine={}
who=np.repeat(np.arange(len(riv)),[len(a) for a in c]); C=np.vstack(c)
for ri,(p,cls,nm) in enumerate(roads):
    if len(p)<2: continue
    q,_=dens(p,300); d,j=T.query(q,distance_upper_bound=1500)
    hot=np.isfinite(d)
    if not hot.any(): continue
    s=np.append(0,np.cumsum(np.hypot(*np.diff(p,axis=0).T)))
    # places near
    n,_=dens(p,300); dd=np.append(0,np.cumsum(np.hypot(*np.diff(q,axis=0).T)))
    idx=np.unique(np.concatenate([np.arange(int(a//16)-25,int(a//16)+26) for a in dd[hot]])); idx=idx[(idx>=0)&(idx*16<=s[-1])]
    if not len(idx): continue
    X=np.column_stack([np.interp(idx*16.,s,p[:,a]) for a in (0,1)])
    ids=set(np.concatenate([who[v] for v in T.query_ball_point(q[hot],1500)]).tolist())
    lo,hi=X.min(0)-800,X.max(0)+800
    F=[]
    for i in ids:
        r,w,_r=riv[i]; near=((np.maximum(r[:-1],r[1:])>=lo)&(np.minimum(r[:-1],r[1:])<=hi)).all(1)
        if not near.any(): continue
        # only pieces near this road
        m=np.flatnonzero(near); u=r[m]; v=r[m+1]-u; n_=(np.hypot(*v.T)/8).astype(int)+1
        ii=np.repeat(np.arange(len(m)),n_); f=(np.arange(n_.sum())-np.repeat(np.cumsum(n_)-n_,n_))/np.repeat(n_,n_)
        un=v/np.maximum(np.hypot(*v.T),1e-9)[:,None]
        F.append(np.column_stack([u[ii]+v[ii]*f[:,None],un[ii],np.full(len(ii),w)]))
    if not F: continue
    F=np.vstack(F); d,r=cKDTree(F[:,:2]).query(X)
    lat=np.arctan(np.sinh(math.pi*(1-2*X[:,1]/E))); k=np.cos(lat)
    way=np.column_stack([np.interp((idx+1)*16.,s,p[:,a])-np.interp((idx-1)*16.,s,p[:,a]) for a in (0,1)]); way/=np.maximum(np.hypot(*way.T),1e-9)[:,None]
    cross=np.abs(way[:,0]*F[r,3]-way[:,1]*F[r,2]); deep=np.where(cross>.35,F[r,4]/2-d*k,-1e4)
    on=(deep>-14)
    e=np.flatnonzero(np.diff(np.concatenate([[0],(on).astype(int),[0]]))); 
    for a,b in zip(e[::2],e[1::2]):
        if b-a>=2 and idx[b-1]-idx[a]==b-1-a and deep[a:b].max()>=3:
            m=(a+b)//2; ln=(b-1-a)*16*k[m]; straight=np.hypot(*(X[b-1]-X[a]))*k[m]
            ou=X[m]; out.append((float(ln),float(straight),math.degrees(lat[m]),ou[0]/E*360-180,ri,nm,cls,int(idx[a]),int(idx[b-1])))
out.sort(reverse=True); pickle.dump(out,open('/tmp/claude-0/s/942124071852/scratchpad/adi2/world.pkl','wb'))
print(len(out),'crossings',time.time()-t0,'s')
l=np.array([o[0] for o in out]); print('over 1400 m:',(l>1400).sum(),'over 1000:',(l>1000).sum(),'over 700:',(l>700).sum())
for o in out[:25]: print([round(v,4) if isinstance(v,float) else v for v in o])
print('near 180:',[o[:4] for o in out if abs(abs(o[3])-180)<1]); print('north of 65:',sum(abs(o[2])>65 for o in out))
