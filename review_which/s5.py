from sim import *
import numpy as np
cul=lambda sa,sb:(lambda r,v,q:(sb if v['p1'] else sa)*r.gauss(0,1))
two=lambda v:10.*v['p0']*v['p1']; add=lambda v:7.*v['p0']+3*v['p1']
W.POOLED=4
for n,f,w in(("two together",two,{"p0","p1"}),("7+3",add,{"p0","p1"})):
  for s in(.05,.1,.2): go(f"POOLED=4 {n} {s}",4,f,w,G(s),T=20000,budget=3)
W.POOLED=6
o=W._again
def ag(d,got,batch,seeds,eff,sigma,gap):
    w=o(d,got,batch,seeds,eff,sigma,gap)
    if w is not None: return w
    fl=W.floor_of(sigma/gap,True)*gap
    for x in d.inputs:
        if x.chance: continue
        e=[W._effects(d,got,x,k,*seeds[k]) for k in seeds]
        for i in (0,1):
            v=[y[i] for y in e if y[i] is not None]
            if len(v)<2 or abs(eff[x.id][i] or 0)<fl: continue
            own=float(np.std(v,ddof=1))
            if abs(eff[x.id][i])<4*own/len(v)**.5*1.25: return own
    return None
W._again=ag
for k in(2,4):
  go("own-scatter test .02/.2",k,one,{"p1"},cul(.02,.2),T=20000,budget=8)
  go("own-scatter gauss .05",k,one,{"p1"},G(.05),T=3000,budget=4)
