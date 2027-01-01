import sys,random,time,collections
sys.path.insert(0,'/home/user/SignalViewer/.claude/worktrees/agent-a408982d6585d127f/backend')
from svcore import which_input as W
def go(name,k,f,who,noise,T=1500,seedb=1,budget=9):
    """noise(rng, v, seedrng)->value; who: allowed names"""
    names=[f"p{i}" for i in range(k)]
    a={**{n:0 for n in names},"seed":1}; b={**{n:1 for n in names},"seed":seedb}
    base={n:0 for n in names}; g=f({n:1 for n in names})-f(base)
    ans=wrong=0; heads=collections.Counter(); st=collections.Counter(); t0=time.time(); right=0;hedge=0;t=0
    for t in range(T):
        if time.time()-t0>budget: break
        def val(v):
            return f(v)+abs(g)*noise(random.Random(f"{t}{W.key(v)}"),v,random.Random(f"s{t}_{v['seed']}"))
        d=W.design(a,b,seeds=("seed",),pool=(1,2,3,4))
        r=W.investigate(d,lambda vs:[W.Got(val(v)) for v in vs],val(a),val(b))
        st[r['state']]+=1
        if r['state']!='done': continue
        x=r['answer']; ans+=1; nm=set(x['named'])
        right+= nm==who
        if nm-who:
            wrong+=1; heads[(x['verdict'],tuple(sorted(nm)))]+=1
        elif nm!=who: heads[('PART '+x['verdict'],tuple(sorted(nm)))]+=1
    print(f"{name:42s} k={k:2d} n={t+1} answers={ans} right={right} WRONG={wrong} ({100*wrong/max(1,ans):.2f}%) {dict(st)} {heads.most_common(3)}",flush=True)
def G(s): return lambda r,v,q: s*r.gauss(0,1)
def ends(sa,sb,k): return lambda r,v,q: (sa+(sb-sa)*sum(v[f'p{i}'] for i in range(k))/k)*r.gauss(0,1)
def skew(s): return lambda r,v,q: s*(r.lognormvariate(0,1)-1.65)/2.16
def expo(s): return lambda r,v,q: s*(r.expovariate(1)-1)
def shift(s,o): return lambda r,v,q: s*q.gauss(0,1)+o*r.gauss(0,1)
one=lambda v:10.*v['p1']
