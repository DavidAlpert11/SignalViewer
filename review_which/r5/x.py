from sim import *
def ex(k,f,fail=()):
    n=[f"p{i}" for i in range(k)];a={x:0 for x in n};b={x:1 for x in n}
    d=W.design(a,b); bad=[W.key(d.mixtures[(i,s)]) for i,s in fail]
    r=W.investigate(d,lambda vs:[W.Got(None,'diverged') if W.key(v) in bad else W.Got(f(v)) for v in vs],f(a),f(b))
    x={"output":"y","inputs":[i.said() for i in d.inputs],"a":{"value":f(a)},"b":{"value":f(b)},"random":False,**r}
    for l in('en','he'): w=WW.said(x,l); print(l,w['head'],'|',w['lines'],[(s['label'],s['text']) for s in w['shares']])
    assert r['ran']<=d.count()+d.more()
print('NO SEED, 7ab+3c'); ex(3,lambda v:7.*v['p0']*v['p1']+3*v['p2'])
print('NO SEED, one culprit, both its mixtures diverge'); ex(4,one,(('p1','a'),('p1','b')))
print('NO SEED, 60/40, larger one untried'); ex(4,c6040,(('p0','a'),('p0','b')))
print('NO SEED, AND, B side of p0 fails'); ex(4,AND,(('p0','b'),))
