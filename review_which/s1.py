from sim import *
for k in (2,4,9):
  for s in (.05,.1,.2):
    go(f"one gauss {s}",k,one,{"p1"},G(s),budget=3)
  go("ends .02/.2",k,one,{"p1"},ends(.02,.2,k),budget=3)
  go("ends .02/.4",k,one,{"p1"},ends(.02,.4,k),budget=3)
  go("lognormal .1",k,one,{"p1"},skew(.1),budget=3)
  go("lognormal .2",k,one,{"p1"},skew(.2),budget=3)
  go("expo .1",k,one,{"p1"},expo(.1),budget=3)
  go("shift .2 + .02",k,one,{"p1"},shift(.2,.02),budget=3)
  go("shift .1 + .05",k,one,{"p1"},shift(.1,.05),budget=3)
