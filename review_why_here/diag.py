from w import *
def rows(n,N,f):
    d=Counter();t=Counter()
    for i in range(N):
        r=np.random.default_rng([sum(map(ord,n))*7+1,i]);w=K[n](r);b,_=judge(w,ask(w));k=f(w,b);t[k[0]]+=1
        for x in k[1]: d[(k[0],x)]+=1
    for k in sorted(t,key=str): print('  ',k,t[k],{x:c for (q,x),c in d.items() if q==k})
def nlev(w,n='S'):
    t,y=w.sig[n];m=t<w.a-1; return float(np.std(y[m]))
kinds=lambda b,*a:{x.split()[0] for x in b}-{'time-band'}
print('smoothed (kind, S noise/jump)'); rows('smoothed copy',300,lambda w,b:((['filtfilt2','filtfilt1','boxcar','hann','savgol'][w.kind],round(nlev(w)/10,2)),kinds(b)))
def qs(w,b): 
    u=w.true['S'][0];t,y=w.sig['S'];J_=abs(np.mean(y[t>u+1])-np.mean(y[t<u])); sd=np.std(np.r_[y[t<u],y[t>u+1]-np.mean(y[t>u+1])+0]); return (int(J_/sd//4*4),kinds(b))
print('quantised by jump/noise'); rows('quantised',300,qs)
def hs(w,b):
    return (round(nlev(w)/10,2),kinds(b))
print('holes by noise'); rows('irregular, holes',300,hs)
print('lag chain by noise'); rows('lag chain',300,hs)
print('slow'); rows('slow process',200,lambda w,b:(('exactly still before' if w.still else 'noisy before'),kinds(b)))
for i in range(300):
    n='irregular, holes';r=np.random.default_rng([sum(map(ord,n))*7+1,i]);w=K[n](r);a=ask(w)
    if not a['jump']:
        t,y=w.sig['S'];k=np.searchsorted(t,w.at);print(i,'at',round(w.at,2),'dt',np.median(np.diff(t)).round(3),a['none'],a.get('nearest'),'around',np.round(t[k-3:k+3]-w.at,2),np.round(y[k-3:k+3],1),w.a-w.at,w.b-w.at)
