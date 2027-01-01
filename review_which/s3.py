from sim import *
import sys
cul=lambda sa,sb:(lambda r,v,q:(sb if v['p1'] else sa)*r.gauss(0,1))
B=8
if sys.argv[1]=='a':
 for k in (2,4,5):
  go("one gauss .15",k,one,{"p1"},G(.15),T=20000,budget=B)
  go("one gauss .2",k,one,{"p1"},G(.2),T=20000,budget=B)
  go("scatter by culprit .01/.1",k,one,{"p1"},cul(.01,.1),T=20000,budget=B)
  go("scatter by culprit .02/.2",k,one,{"p1"},cul(.02,.2),T=20000,budget=B)
  go("scatter by culprit .05/.2",k,one,{"p1"},cul(.05,.2),T=20000,budget=B)
else:
 for k in (2,4,9):
  for s in (.05,.1): go(f"seeds differ {s}",k,one,{"p1"},G(s),T=20000,seedb=2,budget=5)
  go("seeds differ, shift .05+.01",k,one,{"p1"},shift(.05,.01),T=20000,seedb=2,budget=5)
  go("seeds differ, skew .1",k,one,{"p1"},skew(.1),T=20000,seedb=2,budget=5)
 for s in (.2,.25,.3,.4): go(f"one gauss {s}",9,one,{"p1"},G(s),T=20000,budget=6)
