import sys,random,time,collections,math
sys.dont_write_bytecode=True
sys.path.insert(0,'/home/user/SignalViewer/.claude/worktrees/agent-a390e53c084ff11fe/backend')
from svcore import which_rule as W, which_words as WW
def truth(f,names,g):
    A={n:0 for n in names};B={n:1 for n in names};fa,fb=f(A),f(B)
    return {n:((f({**A,n:1})-fa)/g,(fb-f({**B,n:0}))/g) for n in names}
def false(x,tr,said):
    r=x['answer'];v=r['verdict'];nm=r['named'];bad=[]
    if any(max(map(abs,tr.get(n,(0,0))))<1e-9 for n in nm): bad.append('innocent')
    add=all(abs(a-b)<.1 for a,b in tr.values())
    if v in('together','either') and add: bad.append('"together/either" of additive')
    if v in('one','part','several','oneside') and any(abs(tr[n][0]-tr[n][1])>=.5 and min(tr[n])<.3 for n in nm if n in tr): bad.append('alone, though it needs another')
    if v=='none' and any(min(t)>=.5 for t in tr.values()): bad.append('"no single input" of a culprit>=50%')
    if v in('one','part') and add and not any(('work the other way' in l or 'works the other way' in l) for l in said['lines']) and any(sum(tr[n])/2<-.3 for n in tr) : bad.append('misses the one against')
    if v=='part' and any(sum(t)/2>sum(tr[nm[0]])/2+.1 for t in tr.values()): bad.append('not the largest')
    if any('it takes several at once' in l for l in said['lines']) and any(min(t)>=.5 for t in tr.values()): bad.append('several at once')
    for l in said['lines']:
        for n in tr:
            if l.startswith(n+' works the other way') and sum(tr[n])/2>-1e-9: bad.append('against')
    if v=='together' and r['sides'] and any(n in nm and abs(tr[n][0]-tr[n][1])<.05 and abs(tr[n][0])>.05 for n in nm): bad.append('ONLYTOG: an additive one named with them')
    if 'hidden' in r and any(s.get('loose') and max(map(abs,tr[s['input']]))>r['hidden']+.005 for s in r['shares'] if s['input'] in tr): bad.append('hidden bound')
    if any(l.startswith('Not explained by one') for l in said['lines']) and abs(1-sum(sum(t)/2 for t in tr.values()))<.02: bad.append('rest as a fact')
    return sorted(set(bad))
tot=[0,0]; MISS=[0]; OVER=[-10**9]; U=[]
def go(name,k,f,noise,T=10**6,seedb=1,budget=5,quiet=False):
    names=[f"p{i}" for i in range(k)]; a={**{n:0 for n in names},"seed":1}; b={**{n:1 for n in names},"seed":seedb}
    g=f({n:1 for n in names})-f({n:0 for n in names}); tr=truth(f,names,g); trun=1-sum(sum(t)/2 for t in tr.values())
    over=-10**9;n=ans=bad=rest=far=0; why=collections.Counter(); ver=collections.Counter(); t0=time.time(); ex=None; looks=collections.Counter(); lb=collections.Counter()
    for t in range(T):
        if time.time()-t0>budget: break
        n+=1
        def val(v): return f(v)+abs(g)*noise(random.Random(f"new7_{t}{W.key(v)}"),v,random.Random(f"new7s{t}_{v['seed']}"))
        d=W.design(a,b,seeds=("seed",),pool=(1,2,3,4)); r=W.investigate(d,lambda vs:[W.Got(None,'x') if MISS[0] and v not in(a,b) and random.Random(f'm{t}{W.key(v)}').random()<MISS[0] else W.Got(val(v)) for v in vs],val(a),val(b))
        over=max(over,r['ran']-d.count()-d.more())
        if r['state']!='done': continue
        ans+=1; x={"output":"y","inputs":[i.said() for i in d.inputs],"a":{"value":val(a)},"b":{"value":val(b)},"random":True,**r}; w=WW.said(x)
        z=false(r,tr,w); ver[r['answer']['verdict']]+=1; q=r['ran']; looks[q]+=1
        if any(s['input'] in r['answer']['named'] and s['input'] in tr and abs(s['share']-sum(tr[s['input']])/2)>.3 for s in r['answer']['shares']): far+=1
        if any(l.startswith('Not explained by one input alone') for l in w['lines']) and trun<.02: rest+=1; U.append((r['answer']['unexplained'],r['answer']['unexplained_noise']))
        if z: bad+=1; lb[q]+=1; [why.update([y]) for y in z]; ex=ex or (t,w['head'],w['lines'])
    tot[0]+=ans;tot[1]+=bad
    print(f"{name:34s} k={k:2d} n={n} ans={ans} FALSE={bad} ({100*bad/max(1,ans):.2f}%){' ***' if bad>.01*ans and bad>2 else ''} share off>.3:{far} rest:{rest} ran-over-plan:{over} byran:{dict(sorted(lb.items()))} {dict(ver)} {dict(why)} {ex or ''}",flush=True)
    return ans,bad
G=lambda s:lambda r,v,q:s*r.gauss(0,1)
def t3(s): 
    def f(r,v,q): return s*r.gauss(0,1)/math.sqrt((r.gauss(0,1)**2+r.gauss(0,1)**2+r.gauss(0,1)**2)/3)/1.732
    return f
jump=lambda J,q_,o=.005:lambda r,v,q:(J if r.random()<q_ else 0)+o*r.gauss(0,1)
dep=lambda n,lo,hi:lambda r,v,q:(hi if v[n] else lo)*r.gauss(0,1)
shift=lambda s,o:lambda r,v,q:s*q.gauss(0,1)+o*r.gauss(0,1)
jshift=lambda J,p,o:lambda r,v,q:(J if q.random()<p else 0)+o*r.gauss(0,1)
one=lambda v:10.*v['p1']
c6040=lambda v:6.*v['p0']+4*v['p1']
c4545=lambda v:4.5*v['p0']+4.5*v['p1']+v['p2'] if 'p2' in v else 4.5*v['p0']+5.5*v['p1']
opp=lambda v:14.*v['p0']-4*v['p1']
opp2=lambda v:30.*v['p0']-20*v['p1']
AND=lambda v:10.*v['p0']*v['p1']
OR=lambda v:10.*max(v['p0'],v['p1'])
