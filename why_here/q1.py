from base import *
def world(rng,noise,n,loud,near=0,T=60):
    ts=rng.uniform(20,50); d=rng.uniform(.05,.8); sig={}
    def step(t,t0,size,sd,rise=0.): return size*np.clip((t-t0)/rise,0,1)*(1) + rng.normal(0,sd,len(t)) if rise else size*(t>=t0)+rng.normal(0,sd,len(t))
    J=lambda t0,snr=None:(lambda t:(t,step(t,t0,10*rng.choice([-1,1]),10*(noise if snr is None else snr))))(tm(rng,T))
    sig['S']=J(ts); sig['P']=J(ts-d)
    if loud: sig['L']=(lambda t:(t,step(t,ts+(rng.uniform(-.9,.5)),1000,10*max(noise,.001))))(tm(rng,T))
    for i in range(near): sig[f'F{i}']=J(ts+rng.uniform(.05,.5))
    for i in range(n-len(sig)):
        t=tm(rng,T);k=rng.integers(4)
        y=rng.normal(0,1,len(t)) if k==0 else 5*np.sin(2*np.pi*t/rng.uniform(3,30)+rng.uniform(0,6))+rng.normal(0,.3,len(t)) if k==1 else .1*t+rng.normal(0,.3,len(t)) if k==2 else np.cumsum(rng.normal(0,.05,len(t)))
        sig[f'B{i}']=(t,y)
    return sig,ts,d
if __name__=='__main__':
    for loud in(1,0):
      for noise in(0,.02,.05,.1,.15,.2):
        res={k:collections.Counter() for k in('page','with event','command')};pick=collections.Counter();N=0;t0=time.time();sfound=0
        rng=np.random.default_rng(int(noise*1000)+loud)
        while N<120 and time.time()-t0<40:
            n=int(rng.choice([5,10,20,40,60]));sig,ts,d=world(rng,noise,n,loud,near=int(rng.integers(0,3)) if n>5 else 0)
            a,b=ts-.2,ts+.8;N+=1
            o,e,ev,by,r=ask(sig,a,b);o2,_,_,_,_=ask(sig,a,b,'S')
            f=lambda k:'absent' if k is None else 'first' if k==1 else 'second' if k==2 else 'later'
            res['page'][f(rank(o,'P','S'))]+=1;res['with event'][f(rank(o2,'P','S'))]+=1;res['command'][f(rank(e,'P','S'))]+=1
            pick['S' if ev=='S' else 'L' if ev=='L' else 'other']+=1;sfound+=by['S']['status']=='changed'
        print('loud' if loud else 'alone',noise,'N',N,'S changed',sfound,'asked about',dict(pick),{k:{x:round(100*v[x]/N) for x in('first','second','later','absent')} for k,v in res.items()},flush=True)
