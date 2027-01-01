from eng import *
import accuracy_why_times as W
from collections import Counter
name,n=sys.argv[1],int(sys.argv[2]); make=W.FALSE[name]; bad=0; sub=Counter()
for q in range(n):
    w=make(np.random.default_rng([99,q])); r=ask(w.sig,w.a,w.b,w.pointed,w.states)
    b,pl,_,_=W.judge(w,r)
    if not b: continue
    bad+=1; k=w.pointed; out=[]
    for nm,c in (('S',r['jump']),('P',stands(r)['P'][1]['change'])):
        t,y=w.sig[nm]; dt=t[1]-t[0]
        miss=(c['lo']-k)/dt if c['lo']>k+1e-9 else (c['hi']-k)/dt if c['hi']<k-1e-9 else 0
        i=int(round(k/dt)); f=J.find(t,y,False,max(1.,(w.b-w.a)/2))
        # how much had moved by the near edge of the band, beside the course before; in noises and in % of the move
        e=c['lo'] if miss>0 else c['hi']; m=int(round(e/dt)); 
        dev=abs(y[m]-y[i])/max(1e-12,abs(c['size']))*100
        out.append(f"{nm}: miss {miss:+.1f} smp ({miss*dt/max(c['rise'],dt)*100:+.0f}% of rise {c['rise']/dt:.0f} smp) band {(c['hi']-c['lo'])/dt:.1f} smp, moved {dev:.1f}% by then, noise {f.noise/max(1e-12,abs(c['size']))*100:.2f}%, kind {c['kind']}, ups {y[i-1]:.4g} {y[i]:.4g} {y[min(len(y)-1,i+3)]:.4g}")
    if bad<=14: print(q,pl,'dt',round(float(dt),2),' | '.join(out))
    far=max(abs(float(z.split('miss ')[1].split(' smp')[0])) for z in out); sub['<=1 smp' if far<=1.01 else '1-3' if far<=3.01 else '3-10' if far<=10 else '>10']+=1
print(name,bad,'of',n,f'{100*bad/n:.2f}%',dict(sub))
