from trial2 import *
from collections import Counter
E=os.environ.get('ENG','new'); g=lambda r,n='P': 'no jump' if not r['jump'] else stands(r).get(n,('not listed',))[0]
# 1. an event that comes when 3 - 10 % of a growth is already behind it
for shape in 'le':
    c=Counter()
    for q in range(300):
        r=np.random.default_rng([64,q]); dt=float(r.choice([.01,.05,.1])); N=3000; t=np.arange(N)*dt; tau=r.uniform(8,40)*dt; T=t[1500]; z=(t-T)/tau
        y=np.round(100/(1+np.exp(-z)) if shape=='l' else np.minimum(100*np.exp(np.minimum(z,0)),100),3); k=int(np.argmax(y>r.uniform(3,10)))
        c[g(ask({'S':(t,y),'P':(t,5.*(np.arange(N)>=k))},T-max(1,2*tau)-4*tau,T+tau,T))]+=1
    print(E,'P steps when 3 - 10 % of S is behind it,',{'l':'logistic','e':'exponential'}[shape],dict(c))
# 2. a step that stays, within a louder stretch of 20 s: 4 and 5 times the noise of that stretch
for m in (4,5.5,8):
    c=Counter()
    for q in range(200):
        r=np.random.default_rng([65,q]); t=np.arange(6000)*.02; L=1+4*((t>50)&(t<70)); y=r.normal(size=6000)*L+m*5*(t>=60); x=ask({'S':(t,y)},59,61,60); c['found' if x['jump'] and abs(x['jump']['t']-60)<.3 else 'no jump']+=1
    print(E,f'a step of {m} times the noise round it, that stays, in a stretch 5 times louder:',dict(c))
s,rid=op('copter_flight.bin'); t,y=s.signal(f'{rid}/ATT.Roll [deg]'); f=J.find(t,y,False,1.)
for k in range(len(f)):
    x=f.fit(k)
    if x and any(abs(x.t-u)<.3 for u in (60.8,152.2,177.4,203,207.05)): print(E,'roll',round(x.t,3),[round(x.lo,3),round(x.hi,3)],x.kind,round(x.size,1))
