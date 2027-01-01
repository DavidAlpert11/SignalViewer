from sim import *
def show(f,k,noise,want,T=4000,seedb=1):
    names=[f"p{i}" for i in range(k)]; a={**{n:0 for n in names},"seed":1}; b={**{n:1 for n in names},"seed":seedb}
    for t in range(T):
        def val(v): return f(v)+10*noise(random.Random(f"{t}{W.key(v)}"),v,random.Random(f"s{t}_{v['seed']}"))
        d=W.design(a,b,seeds=("seed",),pool=(1,2,3,4)); r=W.investigate(d,lambda vs:[W.Got(val(v)) for v in vs],val(a),val(b))
        if r['state']=='done' and want(r['answer']):
            x={"output":"y","inputs":[i.said() for i in d.inputs],"a":{"value":val(a)},"b":{"value":val(b)},"random":True,**r}
            for l in('en','he'): w=W.said(x,l); print(t,w['head'],'|',w['lines'],'|',w['facts'],[(s['label'],s['text']) for s in w['shares']][:3])
            return
cul=lambda sa,sb:(lambda r,v,q:(sb if v['p1'] else sa)*r.gauss(0,1))
show(one,2,cul(.02,.2),lambda a:'p0' in a['named'])
show(one,4,cul(.02,.2),lambda a:len(set(a['named'])-{'p1'})>0)
show(one,2,skew(.1),lambda a:'chance' in a['named'],seedb=2)
show(one,9,G(.2),lambda a:a['verdict']=='none')
show(lambda v:10.*v['p1']*(1+.5*v['p0']),9,G(.1),lambda a:a['named']==['p1'])
