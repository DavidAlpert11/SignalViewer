# the estimate as the flight goes on: at each moment only what was recorded so far; nothing asked of the person
import numpy as np, json
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'energy.py')).read().split("for name,(segs,up)")[0])
rng=np.random.default_rng(3)
# circuits at 500 m with the motor, one throttled descent, then motor off, a turn, down to the landing
segs=[(40,None,0,25),(30,None,24,25),(50,None,0,25),(35,None,-22,25),(40,.05,0,25),(40,None,0,25),(30,None,20,25),(20,None,0,25),(60,0,0,25),(25,0,-20,25),(400,0,0,25)]
R=fly(segs,WIND); end=np.argmax(R[:,3]<=0); R=R[:end]; land=R[-1,1:3]; cut=(R[:,5]==0).argmax()*DT
prior=np.exp(rng.normal(np.log(1/10.),np.log(1.8)/1.64,20000))      # D/W: 1/10, 90 % within 1/18 .. 1/5.6 (a winged vehicle nobody described)
out=[]; best=0
for T in np.arange(30,len(R)*DT,5):
    n=int(T/DT); S=np.vstack([R[:n],np.repeat(R[n-1:n],0,0)])
    wind,V,td,nn,m=estimate(S,np.random.default_rng(7))             # (the same noise in each step: a recording)
    psi=np.unwrap(S[:,4]); 
    if np.ptp(psi)<.8: wind=np.zeros(2)                              # it has not turned yet: no wind known
    now=0; k=int(20/DT); g_=td[30:-30]
    if len(g_)>k: roll=-np.convolve(g_,np.ones(k)/k,'valid'); best=roll.max(); now=roll[-1]
    p=prior[prior>max(best,0)]; lo,mid,hi=np.percentile(p,[5,50,95])
    gliding=now>.05                       # it sinks steadily now: goes on as it does (thrust or none - the same path)
    if gliding: lo,mid,hi=now/1.2,now,now*1.2
    h=S[-1,3]; c=np.array([np.cos(psi[-1]),np.sin(psi[-1])]); pos=S[-1,1:3]
    at=lambda dw:pos+c*h/dw+wind*h*np.hypot(1/dw,1)/25
    pt=at(mid); real=pos+c*h/drag(25,1)+WIND*h*np.hypot(1/drag(25,1),1)/25
    out.append(dict(gliding=bool(gliding),t=float(T),h=float(h),ld=1/mid,ldlo=1/hi,ldhi=1/lo,pt=pt.tolist(),a=at(hi).tolist(),b=at(lo).tolist(),toland=float(np.hypot(*(pt-land))),err=float(np.hypot(*(pt-real))),pos=pos.tolist()))
# (the numbers behind live_sketch.png are printed below)
print('cut',cut,'end',len(R)*DT)
for o in out[::6]+[out[-1]]: print(round(o['t']),'h',round(o['h']),'L/D %.1f (%.1f - %.1f)'%(o['ld'],o['ldlo'],o['ldhi']),'sinking' if o['gliding'] else '-','point to the real landing',round(o['toland']),'| error of "if the motor stopped now"',round(o['err']))
