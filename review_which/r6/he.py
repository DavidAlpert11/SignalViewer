from sim2 import *
def ex(k,f,fail=(),want='he'):
    n=[f"p{i}" for i in range(k)];a={x:0 for x in n};b={x:1 for x in n};d=W.design(a,b);bad=[W.key(d.mixtures[t]) for t in fail]
    r=W.investigate(d,lambda vs:[W.Got(None,'x') if W.key(v) in bad else W.Got(1.*f(v)) for v in vs],1.*f(a),1.*f(b))
    w=WW.said({"output":"miss","inputs":[i.said() for i in d.inputs],"a":{"value":f(a)},"b":{"value":f(b)},**r},'he');print(re.sub('[\u2066-\u2069\u200f]','',w['head']),'|',[re.sub('[\u2066-\u2069\u200f]','',l) for l in w['lines']])
ex(3,J7,(('p0','a'),('p1','b')));ex(4,c64,(('p0','a'),('p0','b')));ex(4,OR,(('p0','b'),('p2','a'),('p2','b')));ex(3,JO);ex(4,lambda v:max(v['p0'],v['p1']*v['p2']));ex(4,lambda v:14.*v['p0']-4*v['p1'],(('p1','a'),('p1','b')))
W_=WW.WORDS['he']
for q in('several_unsure','why_few','why_crowd','lost','off','apart_more','rest_untried','either_one','tried_both'): print(q,':',W_[q])
