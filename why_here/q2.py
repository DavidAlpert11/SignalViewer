from base import *
def g(t,r,s=.1): return r.normal(0,s,len(t))
def T_(f,ph=0.): return np.arange(ph,60,1/f)
st=lambda t,t0,z=10.:z*(t>=t0)
def show(nm,mk,a=29.8,b=30.8,S='S',P='P',disc=(),N=60,note=''):
    c=collections.Counter();e=collections.Counter();kinds=collections.Counter();ev0=collections.Counter()
    for i in range(N):
        r=np.random.default_rng(i);sig=mk(r)
        for j in range(4): 
            t=T_(50,.003*j);sig[f'q{j}']=(t,g(t,r))
        o,ea,ev,by,_=ask(sig,a,b,S,disc);_,_,e0,_,_=ask(sig,a,b,None,disc)
        x=by.get(S,{});y=by.get(P,{})
        kinds['S '+(f"{x.get('kind')}" if x.get('status')=='changed' else str(x.get('skip') or x.get('status')))]+=1
        c[{None:'P absent',1:'P first'}.get(rank(o,P,S),'P later')]+=1
        if x.get('status')=='changed'==y.get('status'): e['P before S' if y['t']<x['t'] else 'same time' if y['t']==x['t'] else 'P AFTER S']+=1
        ev0[e0]+=1
    pc=lambda c:{k:round(100*v/N) for k,v in c.most_common(4)}
    print(f'{nm:52s}',pc(kinds),pc(c),'times:',pc(e),'| asks about:',pc(ev0),note,flush=True)
def m(**k): return lambda r:{n:f(r) for n,f in k.items()}
sig=lambda f,fn,s=.1,ph=0.:(lambda r:(T_(f,ph),fn(T_(f,ph))+g(T_(f,ph),r,s)))
show('plain: P 0.3 s before S',m(S=sig(100,lambda t:st(t,30)),P=sig(100,lambda t:st(t,29.7))))
show('common cause unrecorded: P +0.1, S +0.4',m(S=sig(100,lambda t:st(t,30)),P=sig(100,lambda t:st(t,29.7))))
show('truly P first by 0.05 s, P at 5 Hz, S at 100 Hz',lambda r:{'S':sig(100,lambda t:st(t,30))(r),'P':sig(5,lambda t:st(t,29.95),.1,r.uniform(0,.2))(r)})
show('truly S first by 0.05 s, S at 5 Hz, P at 100 Hz',lambda r:{'S':sig(5,lambda t:st(t,30),.1,r.uniform(0,.2))(r),'P':sig(100,lambda t:st(t,30.05))(r)})
ramp=lambda t,t0,z,d:z*np.clip((t-t0)/d,0,1)
show('ramps 1 s: P first by 0.1 s, P noise 15 %, S 0.5 %',m(S=sig(100,lambda t:ramp(t,30,10,1.),.05),P=sig(100,lambda t:ramp(t,29.9,10,1.),1.5)),b=31.5)
show('slow drift from 20 s that ends in a jump at 30 (P 29.7)',m(S=sig(100,lambda t:.3*np.clip(t-20,0,10)+st(t,30)),P=sig(100,lambda t:st(t,29.7))))
show('drift begins 28.9, jump at 30, P at 29.7',m(S=sig(100,lambda t:3*np.clip(t-28.9,0,1.1)+st(t,30)),P=sig(100,lambda t:st(t,29.7))))
show('S jumped at 28 and back at 30 (P 29.7)',m(S=sig(100,lambda t:st(t,28)-st(t,30)),P=sig(100,lambda t:st(t,29.7))))
show('S jumps at 30 and back at 30.02 (2 samples)',m(S=sig(100,lambda t:st(t,30)-st(t,30.02)),P=sig(100,lambda t:st(t,29.7))))
show('mode state 0->1 at 29.7 at 2 Hz logged, S 30',lambda r:{'S':sig(100,lambda t:st(t,30))(r),'P':(T_(2,r.uniform(0,.5)),st(T_(2,0),29.7,1.))},disc=('P',))
show('P toggles all the time (each 0.9 s)',m(S=sig(100,lambda t:st(t,30)),P=sig(100,lambda t:10*((t//.9)%2))))
show('angle: S passes north 359->1, no jump',m(S=sig(100,lambda t:(355+.17*t*1.)%360),P=sig(100,lambda t:st(t,29.0))),a=29.2,b=30.2)
def gap(r):
    o={'S':sig(100,lambda t:st(t,30))(r),'P':sig(100,lambda t:st(t,30.3))(r)}
    return {n:(t[(t<29.5)|(t>31)],y[(t<29.5)|(t>31)]) for n,(t,y) in o.items()}
show('gap 29.5-31 in both; truly S first by 0.3',gap,b=31.5)
show('clock of P 0.5 s early: truly S first by 0.2',m(S=sig(100,lambda t:st(t,30)),P=lambda r:(T_(100)-.5,st(T_(100),30.2)+g(T_(100),r))))
def der(r):
    t,y=sig(100,lambda t:st(t,30))(r);return {'S':(t,y),'P':(t,np.convolve(np.r_[np.full(25,y[0]),y,np.full(25,y[-1])],np.ones(51)/51,'valid'))}
show('P = S smoothed (centred, 0.5 s): made FROM S',der)
show('two that always come together 29.7 / 29.7',lambda r:{'S':sig(100,lambda t:st(t,30))(r),'P':sig(100,lambda t:st(t,29.7))(r),'Q':sig(100,lambda t:st(t,29.7),.05)(r)})
show('P 3 s before S (slow process)',m(S=sig(100,lambda t:st(t,30)),P=sig(100,lambda t:st(t,27))))
show('P 3 s before, stretch 5 s',m(S=sig(100,lambda t:st(t,30)),P=sig(100,lambda t:st(t,27))),a=29,b=34)
show('no jump in S at all',m(S=sig(100,lambda t:0*t),P=sig(100,lambda t:st(t,29.7))))
show('S jumps 5 s into the recording: at 30, starts 29',lambda r:{n:(t[t>29],y[t>29]) for n,(t,y) in {'S':sig(100,lambda t:st(t,30))(r),'P':sig(100,lambda t:st(t,29.7))(r)}.items()})
