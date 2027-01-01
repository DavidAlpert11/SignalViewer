import collections
exec(open('q3.py').read().split("print('cover a")[0])
def last(C,x): i=np.searchsorted(C,x)-1; return i>=0 and x-C[i]<=w
def near(S,C,h): 
    v=[last(C,x) for s in S for x in s+np.linspace(-h,h,81) if x<s-.05 or x>s+w+.6]
    return np.mean(v) if v else 1
R=300
for h in(3,5,10):
  o=[]
  for ch in(3,8,20):
    bad=0
    for _ in range(R):
      M=np.sort(rng.uniform(20,580,rng.integers(4,9)));S=np.sort(M+rng.uniform(0,10,len(M)))
      for C in [np.sort((M[:,None]+rng.uniform(0,10,(len(M),ch))).ravel()) for _ in range(10)]:
        k=k_of(S,C)
        if k and binom(k,len(S),max(near(S,C,h),cover(C)))<=.01/10 : bad+=1;break
    o.append(round(100*bad/R,1))
  pw=[]
  for N in(2,3,7):
    g=0
    for _ in range(R):
      S=np.sort(rng.uniform(20,580,N));C=np.sort(np.r_[S-rng.uniform(.1,.5,N),poi(5)]);g+=binom(k_of(S,C),N,max(near(S,C,h),cover(C)))<=.01/30
    pw.append(round(100*g/R))
  print('+-',h,'s: false in shared manoeuvres (3, 8, 20 changes each):',o,'% ; found when true, N 2,3,7:',pw,'%')
print('one jump: some of K unrelated ones changed in the second before, %, each m changes in 10 min')
for K_ in(5,20,60): print(K_,{m:round(100*(1-(1-m*w/T)**K_)) for m in(1,3,10,60)})
