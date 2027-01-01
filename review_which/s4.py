from sim import *
cul=lambda sa,sb:(lambda r,v,q:(sb if v['p1'] else sa)*r.gauss(0,1))
for k in (6,14): go("scatter by culprit .02/.2",k,one,{"p1"},cul(.02,.2),T=20000,budget=9)
# would pooled rule help small k?
W.POOLED=2
for k in (3,4,5): go("POOLED=2: .02/.2",k,one,{"p1"},cul(.02,.2),T=20000,budget=5)
W.POOLED=6; 
# fix try: judge by the noisier end
o=W.scatter
W.scatter=lambda a,b:(max(float(W.np.std(a,ddof=1)),float(W.np.std(b,ddof=1))) if min(len(a),len(b))>1 else None)
for k in (2,4): 
    go("max of ends: .02/.2",k,one,{"p1"},cul(.02,.2),T=20000,budget=6); go("max of ends: gauss .05",k,one,{"p1"},G(.05),T=3000,budget=4)
