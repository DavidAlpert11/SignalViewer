from sim import *
def show(f,k,z,want,seedb=1):
    names=[f"p{i}" for i in range(k)]; a={**{n:0 for n in names},"seed":1}; b={**{n:1 for n in names},"seed":seedb}
    for t in range(3000):
        val=lambda v:f(v)+10*z(random.Random(f"{t}{W.key(v)}"),v,random.Random(1))
        d=W.design(a,b,seeds=("seed",),pool=(1,2,3,4)); r=W.investigate(d,lambda vs:[W.Got(val(v)) for v in vs],val(a),val(b))
        x={"output":"miss","inputs":[i.said() for i in d.inputs],"a":{"value":val(a)},"b":{"value":val(b)},"random":True,**r}
        w=WW.said(x)
        if want(r,w):
            for l in('en','he'): w=WW.said(x,l); print(w['head'],'|',w['lines'],'|',w['facts'][1:],[(s['label'],s['text']) for s in w['shares']])
            print(); return
ln=lambda s:lambda r,w:any(s in l for l in w['lines'])
show(opp,3,G(.12),ln('known to ±')); show(opp,3,G(.2),ln('seems to')); show(one,7,G(.12),ln('inputs that were')); show(one,3,G(.1),ln('which was run'))
show(one,3,G(.25),ln('still known only')); show(one,3,G(.05),ln('different seeds'),seedb=2)
show(lambda v:3.*sum(v[f'p{i}'] for i in range(7)),8,G(.02),ln('stand out'))
