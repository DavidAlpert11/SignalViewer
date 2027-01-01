import sys,time,resource,numpy as np
W='/tmp/claude-0/s/942124071852/scratchpad/adi-m3-never'
sys.path.insert(0,W+'/backend')
resource.setrlimit(resource.RLIMIT_AS,(6<<30,6<<30))
from app import basemap, heights_seen
m=lambda:resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024
def run(n,f):
    a=time.time()
    try: u=f(); r='said' if u else 'none'
    except BaseException as e: r=type(e).__name__+' '+str(e)[:120]
    print(f'{n}: {time.time()-a:.2f} s, peak {m()} MB, {r}',flush=True)
rng=np.random.default_rng(1)
basemap.ground_at(np.array([32.]),np.array([35.]))
n=2_000_000; t=np.arange(n)/100.
la=np.linspace(31,33.2,n); lo=np.full(n,35.1); g=basemap.ground_at(la,lo).astype(float)
run('2M, 245 km',lambda:heights_seen.under(t,la,lo,g-50))
run('2M ground read alone',lambda:basemap.ground_and_step(la,lo) and None)
run('2M stands',lambda:heights_seen.under(t,la*0+32.3,lo,g*0-50))
run('2M, stands with 3 m of noise in its place',lambda:heights_seen.under(t,32.3+rng.normal(0,3/111e3,n),35.1+rng.normal(0,3/95e3,n),g*0-50))
for k in (2000,8000,20000):
    tt=np.arange(k,dtype=float); tt[1::2]=tt[1::2][::-1]
    run(f'{k} stands, times of two sources mixed',lambda:heights_seen.under(tt,np.full(k,32.3),np.full(k,35.1),np.full(k,-50.)))
    tt=rng.permutation(k).astype(float)
    run(f'{k} stands, times unsorted',lambda:heights_seen.under(tt,np.full(k,32.3),np.full(k,35.1),np.full(k,-50.)))
