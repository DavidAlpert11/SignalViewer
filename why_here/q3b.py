import collections
exec(open('q3.py').read().split("print('cover a")[0])
def reg(x): 
    g=np.diff(x); return len(g)>=3 and np.std(g)<.25*np.mean(g)
# cycles of one period with jitter 0-10 %; bursts (all change in the same 4-8 manoeuvres of 10 s, order at random); cascade
R=400;c=collections=[0,0]
for _ in range(R):
    p=rng.uniform(5,20);J=lambda:np.sort(per(p)+0+rng.normal(0,.03*p,len(per(p))) if False else (lambda x:x+rng.normal(0,.03*p,len(x)))(per(p)))
    S=J();S=S[S>w];C=np.sort(J());k=k_of(S,C);q=k>0 and binom(k,len(S),cover(C))<=.01/K
    c[0]+=q;c[1]+=q and not(reg(S) or reg(C))
print('cycles of one period, 3 % jitter: cover',100*c[0]/R,'%; with "a steady cycle is not counted"',100*c[1]/R,'%')
for ch in(3,8,20):
  c=[0,0,0]
  for _ in range(R):
    M=np.sort(rng.uniform(20,580,rng.integers(4,9)));mk=lambda:np.sort((M[:,None]+rng.uniform(0,10,(len(M),ch))).ravel())
    S=np.sort(M+rng.uniform(0,10,len(M)));any_=[0,0]
    Cs=[mk() for _ in range(10)]
    for C in Cs:
        k=k_of(S,C)
        if k and binom(k,len(S),cover(C))<=.01/10: any_[0]=1
        # inside its own bursts: cover counted only within 10 s around the jumps
        near=np.mean([ (lambda i:i>=0 and x-C[i]<=w)(np.searchsorted(C,x)-1) for s in S for x in s+np.linspace(-10,10,81) if abs(x-s)>w])
        if k and binom(k,len(S),max(near,1/(80*len(S))))<=.01/10: any_[1]=1
    c[0]+=any_[0];c[1]+=any_[1]
  print('manoeuvres: all change in the same bursts, order at random,',ch,'changes each: any of 10 related by cover of the whole file',100*c[0]/R,'%; by cover near the jumps',100*c[1]/R,'%')
# power of the near rule, and before against after
for N in(2,3,4,7):
  h=[0,0];
  for _ in range(300):
    S=np.sort(rng.uniform(20,580,N));C=np.sort(np.r_[S-rng.uniform(.1,.5,N),poi(5)]);k=k_of(S,C)
    near=np.mean([(lambda i:i>=0 and x-C[i]<=w)(np.searchsorted(C,x)-1) for s in S for x in s+np.linspace(-10,10,81) if abs(x-s)>w+.5])
    h[0]+=binom(k,N,cover(C))<=.01/K;h[1]+=binom(k,N,max(near,cover(C)))<=.01/K
  print('truly before, N',N,'cover',round(h[0]/3),'near and whole',round(h[1]/3))
