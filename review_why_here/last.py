from real import *
import accuracy_why as A, fresh, time, dataclasses
P8='bench/pump_run_08.parquet'
cmd(P8,29.52,30.52,'Flow [[]l/min]')
# the start world as first committed: only S and P begin at 29, the quiet ones at 0
ok=N=0;bad=0
for i in range(100):
    r=np.random.default_rng([7,i])
    def b(rng,w,sd): A._plain(rng,w,sd);w.sig={n:(t[t>29],y[t>29]) for n,(t,y) in w.sig.items()};w.want=lambda r:bool(r['looked']['cut'])
    w=A.small()(b)(r);a=fresh.ask2(w);x=A.judge(w,a,'A/S');ok+=bool(x[2]);bad+=bool(x[0]);N+=1
print('start, as first written: said that the recording begins just before:',ok,'of',N,'false',bad,'example looked',a['looked'])
# pulse whose mode is 0.2 s late etc: two jumps in the stretch, mouse
n=1_000_000;t=np.arange(n)/400.;r=np.random.default_rng(1);S={('S' if i==0 else f'x{i}'):(t,r.normal(0,1,n)+10*(t>=900-.01*i)) for i in range(60)}
for a_,b_ in ((816.7,983.3),(899.5,900.5)):
    w=W(a_,b_,900);w.sig=S;z=time.perf_counter();a=ask(w);print('stretch',a_,b_,round(time.perf_counter()-z,2),'s, load',os.getloadavg()[0],a['looked'])
