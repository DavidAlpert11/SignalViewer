from sim import *
for k in(3,5):
  for s in(.12,.2): go(f"opp {s}",k,opp,G(s),budget=9)
def one_(k,f,s):
    n=[f"p{i}" for i in range(k)];a={**{x:0 for x in n},"seed":1};b={**{x:1 for x in n},"seed":1};c=collections.Counter();e=None
    for t in range(60):
        g=f(b)-f(a); val=lambda v:f(v)+g*s*random.Random(f"{t}{W.key(v)}").gauss(0,1)
        d=W.design(a,b,seeds=("seed",),pool=(1,2,3)); r=W.investigate(d,lambda vs:[W.Got(val(v)) for v in vs],val(a),val(b))
        w=WW.said({"output":"y","inputs":[i.said() for i in d.inputs],"a":{"value":val(a)},"b":{"value":val(b)},"random":True,**r}); c[w['head']+' | '+(w['lines'] or [''])[0][:45]]+=1; e=e or w['lines']
    print(k,s,c.most_common(4),e)
one_(8,lambda v:3.*sum(v[f'p{i}'] for i in range(7)),.02)
one_(8,lambda v:3.*sum(v[f'p{i}'] for i in range(8)),.02)
one_(6,lambda v:3.*v['p0']+3*v['p1']+3*v['p2']+3*v['p3'],.02)
