from w import *
n='smoothed copy';T=Counter();B=Counter();T2=Counter();B2=Counter()
for i in range(300):
    r=np.random.default_rng([sum(map(ord,n))*7+1,i]);w=K[n](r);a=ask(w);b,_=judge(w,a);M=any(x.startswith('MADE') for x in b)
    q=len(w.sig['S'][0])//len(w.sig['M'][0]);z=w.sig['M'][1];rd=bool(np.allclose(z,np.round(z,1)));k=('decimated' if q>1 else 'same rate','rounded' if rd else '');T[k]+=1;B[k]+=M
    if M: x=[(g,x) for g in H.GROUPS for x in a[g] if x['name']=='M'][0];print(i,w.kind,q,rd,x[0],'rise',round(x[1]['change']['rise'],2),x[1]['change']['kind'],'rel',round(x[1]['rel'],3))
print({k:(B[k],T[k]) for k in T})
# heavy still: the smallest example
t=np.arange(0,160,.02)
for tc in (.3,1,2,5,10,20):
    wrong=0;worst=0
    for at in np.linspace(60,62,20):
        s=100*(1-np.exp(-np.maximum(t-at,0)/tc));mode=1.*(t>=at+.05)
        W_=W(at-2,at+2,at);W_.sig={'S':(t,s),'mode':(t,mode)};W_.states={'mode'};c=1.*(t>=at-.1);W_.sig['cmd']=(t,c);W_.states={'mode','cmd'}
        a=ask(W_);g={x['name']:k for k in H.GROUPS for x in a[k]};bad=g.get('cmd')=='after' or g.get('mode')=='before';wrong+=bad
        if a['jump']: worst=min(worst,a['jump']['hi']-at)
    print('exactly 0, then a lag of',tc,'s: command 0.1 s before said after / state 0.05 s after said before:',wrong,'of 20; the band ends up to',round(-worst,2),'s too early')
