from eng import *
from collections import Counter
E=os.environ.get('ENG','new'); g=lambda r,n='P': ('no jump:'+r['none'],None) if not r['jump'] else stands(r).get(n,('not listed',None))
def ev(t,y):   # an event log: only its changes, from the first value
    k=np.r_[0,np.flatnonzero(np.diff(y))+1]; return t[k],y[k]
# 1. the phase as an event-log entry, and the ramp it starts in that very sample (height 0); and the ramp noisy
for sd in (0,.01):
    c=Counter();d=Counter()
    for q in range(200):
        r=np.random.default_rng([61,q]); dt=float(r.choice([.02,.05,.1])); n=2000; t=np.arange(n)*dt; k=int(r.integers(700,1300)); ph=(np.arange(n)>=k-400).astype(float)+(np.arange(n)>=k)+(np.arange(n)>=k+300)
        y=100*np.clip((t-t[k])/r.uniform(10*dt,60*dt),0,1)+100*sd*r.normal(size=n); a,b=t[k]-.5,t[k]+1
        c[g(ask({'S':(t,np.round(y,3)),'P':ev(t,ph)},a,b,t[k]+2*dt,('P',)))[0]]+=1
        d[g(ask({'S':(t,np.round(y,3)),'P':(t,ph)},a,b,t[k]+2*dt,('P',)))[0]]+=1
    print(E,'phase as an entry, ramp noise',sd,dict(c),'| sampled phase',dict(d))
# 2. a true predecessor, that moves again about the jump (cannot be told): one jump; three jumps
for nj in (1,3):
  for gap in (.3,1.0) if nj==1 else (.5,):
    c=Counter(); also=Counter()
    for q in range(150):
        r=np.random.default_rng([62,q]); dt=.02; n=6000; t=np.arange(n)*dt; ks=[3000] if nj==1 else [1500,3000,4500]; s=np.zeros(n); p=np.zeros(n)
        for k in ks:
            s+=10*np.clip((t-t[k])/.3,0,1)*(1 if nj==1 else 1)
            p+=10*(t>=t[k]-gap*.9)                                  # the step that came first
            p+=8*np.clip((t-t[k]-r.uniform(-.1,.1))/.4,0,1)          # and a slower move about the jump
        s+=.5*r.normal(size=n); p+=.4*r.normal(size=n)
        x=ask({'S':(t,s),'P':(t,p)},t[3000]-.4,t[3000]+.6,t[3000]+.1); z=g(x); c[z[0]]+=1
        if z[1]: also[(z[0],'more' if z[1]['count']['more'] else '', 'earlier step said in also' if any(a['group']=='before' for a in z[1]['also']) else '','line' if z[1].get('line') else 'NO LINE')]+=1
    print(E,'true step',gap*.9,'s before + a slower move about the jump, jumps',nj,dict(c),dict(also))
# 3. last digit: values set in coarse steps that are truly set; a command in .5 / .25 / whole
for q_ in (1,.5,.25,.1,2,10):
    n=4000;t=np.arange(n)*.05; y=np.zeros(n)+20*q_
    for i,k in enumerate((500,1000,1500,2000,2500,3000)): y[k:]+=q_*(1 if i%2==0 else -1)
    s=2.*(np.arange(n)>=2003); r_=ask({'S':(t,s),'P':(t,y)},t[2003]-.5,t[2003]+1,t[2003],('S',)); print(E,'a set point that goes up and down by one step of',q_,':',g(r_)[0],(r_['short'] or {}).get('said'), end=' ; ')
    y5=np.zeros(n)+20*q_
    for i,k in enumerate((500,1000,1500,2000,2500,3000)): y5[k:]+=q_
    r_=ask({'S':(t,s),'P':(t,y5)},t[2003]-.5,t[2003]+1,t[2003],('S',)); print('always up:',g(r_)[0]); 
    r_=ask({'S':(t,y),'P':(t,s)},t[2000]-.5,t[2000]+1,t[2000]); print('     asked about that set point itself:',g(r_)[0])
