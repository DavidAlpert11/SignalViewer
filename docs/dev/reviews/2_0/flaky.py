import sys,random
sys.path.insert(0,'/home/claude/sv-why/backend')
from svcore import which_input as W
K=14; names=[f'p{i}' for i in range(K)]
a={n:0 for n in names}; b={n:1 for n in names}
f=lambda v:10.*v['p5']
for q in (.01,.02,.05):
  for size in (.3,1):
    r=random.Random(4); c=dict(changed=0,wrong=0,right=0,other=0); ex=None
    for t in range(1000):
        run=lambda v:f(v)+(size*10*r.choice((-1,1)) if r.random()<q else 0)
        d=W.design(a,b); x=W.investigate(d,lambda vs:[W.Got(run(v)) for v in vs],f(a),f(b))
        if x['state']!='done': c['changed']+=1; continue
        n=set(x['answer']['named']); k='right' if n=={'p5'} else 'wrong' if n-{'p5'} else 'other'; c[k]+=1
        if k=='wrong': ex=W.said({"output":"y","inputs":[i.said() for i in d.inputs],"a":{},"b":{},**x})
    print(f"unseeded, 1 run in {round(1/q)} off by {size} of the gap",c,ex and ex['head'],ex and ex['facts'][-1])
# noise depends on inputs: random only once p7 is B's
for sig in (.1,.3,1.):
    c=dict(silent=0,wrong=0,right=0); 
    for t in range(1000):
        def run(v):
            g=random.Random(f"{t}{W.key(v)}").gauss(0,1); return v['p5']+sig*g*(v['p7']!=v['p5'])
        A={**a,'seed':1};B={**b,'seed':1}
        d=W.design(A,B,seeds=('seed',),pool=(1,2,3)); x=W.investigate(d,lambda vs:[W.Got(run(v)) for v in vs],run(A),run(B))
        if x['state']!='done': c['silent']+=1; continue
        n=set(x['answer']['named']); c['right' if n=={'p5'} else 'wrong']+=1
    print('scatter only in mixtures',sig,c)
# extra seeds that fail
for sig in (.1,.15,.2):
    c=dict(silent=0,wrong=0,right=0)
    for t in range(1500):
        A={**a,'seed':1};B={**b,'seed':1}
        d=W.design(A,B,seeds=('seed',),pool=(1,2,3)); lost={W.key(v) for s,k,v in d.checks if (s,k) in (('a',2),('b',1))}
        run=lambda v: W.Got(None,'x') if W.key(v) in lost else W.Got(v['p5']+sig*random.Random(f"{t}{W.key(v)}").gauss(0,1))
        x=W.investigate(d,lambda vs:[run(v) for v in vs],run(A).value,run(B).value)
        if x['state']!='done': c['silent']+=1; continue
        n=set(x['answer']['named']); c['right' if n=={'p5'} else 'wrong']+=1
    print('one extra seed of A and another of B fail',sig,c)
