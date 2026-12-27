# position(t) + yaw only: what can be said of motor, drag, lift, and the glide's end? Point-mass aircraft, known truth.
import numpy as np
g=9.80665; DT=.2
K1,K2=0.045/25**2, 0.035*25**2         # D/W = K1 V^2 + K2 n^2/V^2  -> L/D 12.5 at 25 m/s
drag=lambda V,n:K1*V**2+K2*n**2/V**2
def fly(segs,wind,updraft=0,h0=500):
    # each segment: (seconds, thrust/W or None = hold height, bank deg, wanted airspeed)
    x=y=0.;h=h0;psi=0.;V=25.;gam=0.;R=[];t=0
    for T,thr,bank,Vw in segs:
        for _ in range(int(T/DT)):
            b=np.radians(bank); n=np.cos(gam)/np.cos(b); D=drag(V,n)
            if thr is None: tw=D+np.clip(.05*(Vw-V),-.05,.1); gt=0
            else: tw=thr; gt=np.arcsin(np.clip(tw-D-.05*(Vw-V),-.5,.5))      # speed held by the pitch
            gam+=(gt-gam)*DT/1.5; V+=g*(tw-D-np.sin(gam))*DT
            up=updraft if thr==0 else 0
            R.append((t,x,y,h,psi,tw,D,n,V)); psi+=g*np.tan(b)/V*DT
            x+=(V*np.cos(gam)*np.cos(psi)+wind[0])*DT; y+=(V*np.cos(gam)*np.sin(psi)+wind[1])*DT; h+=(V*np.sin(gam)+up)*DT; t+=DT
    return np.array(R)
def smooth(p,win=4.):
    k=int(win/2/DT); s=np.arange(-k,k+1)*DT; P=np.linalg.pinv(np.vander(s,4,increasing=True))
    f=lambda c:np.convolve(p,c[::-1],'same'); return f(P[1]),2*f(P[2])
def estimate(R,rng,noise=.5,yawn=1.):
    N=len(R); w=np.zeros((N,3)); a=np.exp(-DT/10.)                       # GPS error: slow, `noise` m, plus 5 cm of jitter
    e=rng.normal(size=(N,3))*noise*np.sqrt(1-a*a)
    for i in range(1,N): w[i]=a*w[i-1]+e[i]
    p=R[:,1:4]+w+rng.normal(0,.05,(N,3)); psi=R[:,4]+np.radians(rng.normal(0,yawn,N))
    d=[smooth(p[:,i]) for i in range(3)]; v=np.stack([x[0] for x in d],1); acc=np.stack([x[1] for x in d],1)
    m=slice(20,-20); s,c=np.sin(psi[m]),np.cos(psi[m])
    wind=np.linalg.lstsq(np.stack([-s,c],1),-v[m,0]*s+v[m,1]*c,rcond=None)[0]
    air=v-np.array([*wind,0]); V=np.linalg.norm(air,axis=1); td=((air*acc).sum(1)/g+v[:,2])/V       # (T-D)/W
    f=acc+np.array([0,0,g]); al=(f*air).sum(1)/V; n=np.sqrt(np.maximum((f**2).sum(1)-al**2,0))/g
    return wind,V,td,n,m
WIND=np.array([5.,-3.])
turns=[(40,None,0,25),(25,None,25,25),(40,None,0,25),(25,None,25,25)]
cases={'motor cut twice':(turns+[(40,0,0,25),(60,.14,0,25),(30,0,0,21),(60,.14,0,24)]+turns,0),
 'never cut (one part-throttle descent)':(turns+[(40,.04,0,25),(60,.14,0,25)]+turns,0),
 'motor cut in a 1.5 m/s updraft':(turns+[(40,0,0,25),(30,0,0,25)]+turns,1.5)}
for name,(segs,up) in cases.items():
  W=[];LD=[];NE=[];PT=[];lev=[];tr=None
  for seed in range(20):
    R=fly(segs,WIND,up); wind,V,td,n,m=estimate(R,np.random.default_rng(seed)); tw=R[:,5]; idx=np.arange(len(R))
    inn=(idx>20)&(idx<len(R)-20); desc=inn&(np.convolve(tw!=np.roll(tw,1),np.ones(41),'same')<41)
    k=int(10/DT); mean=np.convolve(td,np.ones(k)/k,'same'); safe=(idx>50)&(idx<len(R)-50); low=np.where(safe)[0][np.argmin(mean[safe])]      # the 10 s that lose energy fastest
    ld=1/-mean[low]; W.append(np.linalg.norm(wind-WIND)); LD.append(ld); NE.append(np.median(abs(n-R[:,7])[m]))
    cr=inn&(idx*DT<130); lev.append(np.median(td[cr&safe]) if 0 else np.median(td[(idx>50)&(idx<600)]))
    # the end of a glide from 500 m, straight north at 25 m/s: predicted with its L/D and wind, against the truth
    pred=np.array([500*ld,0])+wind*500/(25/np.hypot(ld,1)); t=1/drag(25,1); true=np.array([500*t,0])+WIND*500/(25/np.hypot(t,1)); PT.append(np.linalg.norm(pred-true)); 
  q=lambda x:'%.2f (%.2f - %.2f)'%(np.median(x),*np.percentile(x,[5,95]))
  print(name,'\n  wind error m/s',q(W),'| (T-D)/W in level cruise',q(lev),'true thrust/W',round(drag(25,1),3),'\n  L/D from the fastest-sinking 10 s',q(LD),'true',round(1/drag(25,1),1),'\n  load factor (lift/weight) error',q(NE),'\n  glide end error m',q(PT),'of',round(500/drag(25,1)))
