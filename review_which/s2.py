from sim import *
canc=lambda v:10.*v['p0']-9.*v['p1']
canc2=lambda v:10.*v['p0']-7.*v['p1']
gate=lambda v:10.*(v['p1'] and v['p0'])
part=lambda v:10.*v['p1']*(1+.5*v['p0'])
for k in (2,4,9):
  for nm,f,w in (("cancel 10-9",canc,{"p0","p1"}),("cancel 10-7",canc2,{"p0","p1"}),("only through",gate,{"p0","p1"}),("amplifies",part,{"p0","p1"})):
    for s in (.03,.1): go(f"{nm} {s}",k,f,w,G(s),budget=2.4)
