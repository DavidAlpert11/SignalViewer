import numpy as np,time
rng=np.random.default_rng(5);T=600.;w=1.
def cover(C): 
    C=np.sort(C);e=np.minimum(np.r_[C[1:],np.inf],np.minimum(C+w,T));return float((e-C).sum()/T)
def k_of(S,C): 
    i=np.searchsorted(C,S,'left')-1; return int(((i>=0)&(S-C[np.maximum(i,0)]<=w)).sum())
from math import comb
def binom(k,n,p): return sum(comb(n,j)*p**j*(1-p)**(n-j) for j in range(k,n+1))
def shuf(S,C,k,R=999):
    g=np.diff(np.r_[C,C[0]+T]);h=1
    for _ in range(R):
        q=np.sort((rng.uniform(0,T)+np.cumsum(rng.permutation(g)))%T); h+=k_of(S,q)>=k
    return h/(R+1)
def rot(S,C,k,R=999):
    h=1
    for _ in range(R): h+=k_of(S,np.sort((C+rng.uniform(0,T))%T))>=k
    return h/(R+1)
def poi(m): return np.sort(rng.uniform(0,T,m))
def per(p,j=.0): return np.arange(rng.uniform(0,p),T,p)+0*j
K=30
print('cover a candidate may have at most, for N of N jumps, 1 % over K candidates')
for K_ in(5,20,60): print(K_,{N:round((.01/K_)**(1/N),5) for N in(1,2,3,5,7)}, 'in changes per 10 min at 1 s:',{N:round(600*(.01/K_)**(1/N),1) for N in(1,2,3,7)})
print('nothing is related: how often ANY of 30 candidates is called related, %')
for nm,mk in(('irregular, busy (60-300 changes)',lambda:poi(rng.integers(60,300))),('irregular, few (3-20)',lambda:poi(rng.integers(3,20))),('steady cycles 5-20 s',lambda:per(rng.uniform(5,20)))):
  for N in(1,2,3,7):
    c=dict(naive=0,cover=0,shuffle=0);R=150
    for _ in range(R):
        S=poi(N) if 'cycles' not in nm else per(T/N) if N>1 else poi(1)
        Cs=[mk() for _ in range(K)];S=S[S>w] if (S>w).any() else S
        ks=[k_of(S,C) for C in Cs];n=len(S)
        c['naive']+=any(k==n for k in ks)
        pc=[binom(k,n,cover(C)) if k else 1 for k,C in zip(ks,Cs)];c['cover']+=min(pc)*K<=.01
        c['shuffle']+=any(k and p*K<=.05 and shuf(S,C,k,2999)*K<=.01+K/3000 for p,k,C in zip(pc,ks,Cs))
    print(f'{nm:36s} N={N}',{a:round(100*v/R,1) for a,v in c.items()},flush=True)
# same cycle, fixed phase
c=[0,0];R=300
for _ in range(R):
    p=rng.uniform(5,20);S=per(p);S=S[S>w];C=per(p);k=k_of(S,C)
    if k: c[0]+=binom(k,len(S),cover(C))<=.01/K; c[1]+=shuf(S,C,k,299)<=.01
print('two unrelated cycles of ONE period: related by cover',round(100*c[0]/R,1),'% ; by shuffled gaps',round(100*c[1]/R,1),'%')
print('truly before, by N, and extra changes without a jump: called related by cover, %')
for N in(1,2,3,7):
  for ex in(0,5,30):
    h=0
    for _ in range(200):
        S=poi(N);S=S[S>w];C=np.sort(np.r_[S-rng.uniform(.1,.5,len(S)),poi(ex)]);n=len(S)
        h+=n>0 and binom(k_of(S,C),n,cover(C))*K<=.01
    print(N,ex,h/2,end=' | ')
print()
