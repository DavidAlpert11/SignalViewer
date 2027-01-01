import sys,random,time,collections,math,os,re
sys.dont_write_bytecode=True
sys.path.insert(0,os.environ.get('W0','/home/user/SignalViewer/.claude/worktrees/agent-a390e53c084ff11fe/backend'))
from svcore import which_rule as W, which_words as WW
def truth(f,names,g):
    A={n:0 for n in names};B={n:1 for n in names};fa,fb=f(A),f(B)
    return {n:((f({**A,n:1})-fa)/g,(fb-f({**B,n:0}))/g) for n in names}
P=re.compile(r'p\d+')
def false(x,r,w,tr):
    bad=[];h=w['head'];hn=P.findall(h);dep=lambda n:abs(tr[n][0]-tr[n][1])>.05;mx=lambda n:max(map(abs,tr[n]));sh=lambda n:sum(tr[n])/2
    a=r['answer']
    if r['state']!='done':
        for l in w['lines']:
            if l.startswith('What is known'):
                for n,p in re.findall(r'(p\d+): (-?\d+)%',l):
                    if abs(int(p)/100-sh(n))>.35: bad.append('known-share off')
        return bad
    v=a['verdict']
    if a.get('partly'):
        L=min(abs(sh(n)) for n in a['named'])
        return (['PARTLY names innocent'] if any(mx(n)<1e-9 for n in a['named']) else [])+(['PARTLY left out larger'] if any(abs(sh(n))>L+1e-9 for n in tr if n not in a['named']) else [])
    if any(mx(n)<1e-9 for n in hn): bad.append('innocent')
    if 'only together' in h and any(abs(tr[n][0])>=.1 for n in hn): bad.append('ONLY, though by itself>=10%'+(' (>20%)' if any(abs(tr[n][0])>.201 for n in hn) else ' (<=20%)'))
    if v in('together','either') and not any(n in tr and dep(n) for n in hn): bad.append('together/either of additive')
    if v=='either' and any(tr[n][0]<.8 for n in hn): bad.append('EITHER, enough? it makes under 80% alone')
    if v=='together' and any(not dep(n) for n in hn): bad.append('additive in a together head')
    if 'each by itself' in h and any(abs(tr[n][0])<.05 for n in hn): bad.append('each by itself, false')
    q=any(abs(tr[n][0]-tr[n][1])>=.5-1e-9 for n in hn)
    if v in('one','part','oneside') and q: bad.append('alone, though it needs another')
    if v=='several' and q: bad.append('SEVERAL-needs: '+('new sentence' if 'is not known' in h else 'old sentence'))
    if v=='several' and 'is not known' in h and sum(max(tr[n]) for n in tr if n not in hn)>.15: bad.append('made the difference, but one not named too')
    if v=='none' and any(min(t)>=.5 for t in tr.values()): bad.append('none, culprit>=50%')
    if v in('one','part','oneside') and any(sh(n)>sh(hn[0])+.1 for n in tr): bad.append('not the largest')
    for s in a['shares']:
        if s['input'] in a['named'] and s['input'] in tr and abs(s['share']-sh(s['input']))>.4: bad.append('share off>.4')
    hid=[int(p)/100 for l in w['lines'] if 'could be hidden' in l for p in re.findall(r'about (\d+)%',l)]
    for s in a['shares']:
        n=s['input']
        if n in tr and s.get('loose') and hid and s['from_a'] is not None and s['from_b'] is not None and mx(n)>hid[0]+.01: bad.append('hidden bound')
    un=any(s['share'] is None or None in(s['from_a'],s['from_b']) for s in a['shares'])
    for l in w['lines']:
        if 'it takes several at once' in l and any(min(t)>=.5 for t in tr.values()): bad.append('several at once')
        if l.startswith('Not explained by one') and abs(1-sum(map(sh,tr)))<.02 and not un: bad.append('rest as a fact')
        m=re.match(r'(p\d+): (-?\d+)% by itself',l)
        if m and (abs(tr[m[1]][0]-tr[m[1]][1])>.35 or mx(m[1])<1e-9 or abs(int(m[2])/100-sh(m[1]))>.35): bad.append('by itself, false')
        m=re.match(r'(p\d+): also by itself',l)
        if m and abs(tr[m[1]][0])<.05: bad.append('also by itself, false')
    if v in('one','part') and not hid and not any('the other way' in l for l in w['lines']) and any(sh(n)<-.3 for n in tr): bad.append('SILENT on the one against')
    return sorted(set(bad))
MISS=[0]; TOTAL=[0,0]; PT=[0]
def go(name,k,f,noise=None,budget=4,T=10**6,seedb=1,q=False,bad_at=None):
    names=[f"p{i}" for i in range(k)];rn=noise is not None
    a={n:0 for n in names};b={n:1 for n in names}
    if rn: a['seed']=1;b['seed']=seedb
    g=f(b)-f(a);tr=truth(f,names,g);n=ans=bad=ct=0;why=collections.Counter();H=collections.Counter();lk=collections.defaultdict(lambda:[0,0]);ex=None;t0=time.time();over=-10**9
    for t in range(T if rn or MISS[0] else 1):
        if time.time()-t0>budget: break
        n+=1
        val=lambda v:f(v)+(abs(g)*noise(random.Random(f"z9{t}{W.key(v)}"),v,random.Random(f"z9s{t}_{v.get('seed')}")) if rn else 0)
        lost=lambda v:(MISS[0] and v not in(a,b) and random.Random(f'zm{t}{W.key(v)}').random()<MISS[0]) or (bad_at and bad_at(v))
        d=W.design(a,b,seeds=("seed",) if rn else (),pool=(1,2,3,4) if rn else ())
        r=W.investigate(d,lambda vs:[W.Got(None,'x') if lost(v) else W.Got(val(v)) for v in vs],val(a),val(b))
        over=max(over,r['ran']-d.count()-d.more())
        x={"output":"y","inputs":[i.said() for i in d.inputs],"a":{"value":val(a)},"b":{"value":val(b)},"random":rn,**r};w=WW.said(x);WW.said(x,'he')
        z=false(x,r,w,tr);PT[0]+=bool(r['state']=='done' and r['answer'].get('partly'));H[re.sub(r'-?\d+%','N%',w['head'])]+=1
        if r['state']=='done': ans+=1;L=lk[r.get('seeds_run')];L[0]+=1;L[1]+=bool(z)
        elif z: ct+=1
        if z: bad+=r['state']=='done';why.update(z);ex=ex or (t,w['head'],w['lines'])
    TOTAL[0]+=ans;TOTAL[1]+=bad
    p_=PT[0];PT[0]=0
    print(f"{name:26s} partly={p_} k={k} n={n} ans={ans} FALSE={bad} ({100*bad/max(1,ans):.2f}%){' ***' if bad>.01*ans and bad else ''} ct-false={ct} over={over} looks={dict((a,tuple(b)) for a,b in lk.items())} {dict(why)} heads={H.most_common(3 if not q else 1)} {ex or ''}",flush=True)
G=lambda s:lambda r,v,q:s*r.gauss(0,1)
def un(n,lo,hi): return lambda r,v,q:(hi if v[n] else lo)*r.gauss(0,1)
one=lambda v:10.*v['p1']; c64=lambda v:6.*v['p0']+4*v['p1']; AND=lambda v:10.*v['p0']*v['p1']; OR=lambda v:10.*max(v['p0'],v['p1'])
x3=lambda v,i:v.get(f'p{i}',0)
JO=lambda v:2.*x3(v,0)+2*x3(v,1)+4*x3(v,0)*x3(v,1)+2*x3(v,2)
J7=lambda v:7.*x3(v,0)*x3(v,1)+3*x3(v,2)
