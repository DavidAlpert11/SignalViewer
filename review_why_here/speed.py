from w import *; import time
N=1_000_000;t=np.arange(N)/400.;r=np.random.default_rng(5)
def go(tag,mk,states=()):
    S={('S' if i==0 else f'x{i}'):(t,mk(i)) for i in range(60)}
    w=W(899.5,900.5,900);w.sig=S;w.states=set(states)
    z=time.perf_counter();a=ask(w);d=time.perf_counter()-z
    j=a['jump'];print(tag,round(d,2),'s',(j and round(j['t'],3)),a['others'] and a['others']['n'],{g:len(a[g]) for g in H.GROUPS},'busy',len(a['busy']),'load',os.getloadavg()[0],flush=True)
base=[r.normal(0,1,N) for _ in range(6)]
go('quiet, 3 jumps',lambda i:np.roll(base[i%6],i*1000)+10*(t>=300-.01*i)+10*(t>=900-.01*i)+10*(t>=1500-.01*i))
go('60 signals switching 400 times each',lambda i:np.roll(base[i%6],i*1000)*.3+10*(np.floor((t-900+.01*i)/6)%2))
go('S 1000 irregular jumps, others 200',lambda i:np.roll(base[i%6],i*1000)*.3+10*(np.searchsorted(np.sort(np.r_[900,np.random.default_rng(i).uniform(0,2500,1000 if i==0 else 200)]),t,'right')%2))
go('S 50 jumps, others 50, float32 walks',lambda i:(np.cumsum(np.roll(base[i%6],i*1000)*.01)+30*np.searchsorted(np.sort(np.r_[900,np.random.default_rng(i).uniform(0,2500,50)]),t,'right')).astype(np.float32))
