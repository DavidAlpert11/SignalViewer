from sim import *
import sys
cul=lambda sa,sb:(lambda r,v,q:(sb if v['p1'] else sa)*r.gauss(0,1))
skew=lambda s:lambda r,v,q:s*(r.lognormvariate(0,1)-1.65)/2.16
g3=lambda v:5.5*v['p0']+2.5*v['p1']+2*v['p2']; f73=lambda v:7.*v['p0']+3*v['p1']; h=lambda v:3.*(v['p0']+v['p1'])+4*v['p2']
P=sys.argv[1]
if P=='1':
  for n,k,f,s in(("55/25/20",6,g3,.12),("55/25/20",6,g3,.18),("55/25/20",9,g3,.12),("55/25/20",9,g3,.18),("60/40",6,c6040,.14),("60/40",6,c6040,.18),("60/40",8,c6040,.14),("60/40",10,c6040,.18),("70/30",6,f73,.18),("40/30/30",6,h,.12)): go(f"{n} {s}",k,f,G(s),budget=9)
if P=='2':
  for k in(2,3,4,5):
    for J,p in((.6,.3),(.5,.3),(.5,.2),(.3,.5)): go(f"jump {J} p{p}",k,one,jump(J,p),budget=8 if J==.6 else 4)
if P=='3':
  for k in(2,4,5): go("culprit scatter .02/.2",k,one,cul(.02,.2),budget=5)
  for k in(2,5,9): go("seeds differ skew .1",k,one,skew(.1),seedb=2,budget=4)
  for k in(2,6,24): go("t3 .15",k,one,t3(.15),budget=4)
  for k in(3,5): 
    go("innocent .02/.2",k,one,dep('p0',.02,.2),budget=4); go("opp .12",k,opp,G(.12),budget=5); go("opp .2",k,opp,G(.2),budget=5)
  for k in(2,4,6): go("near gate .25",k,one,G(.25),budget=4)
  for k in(4,9): go("shift .3+.03",k,one,shift(.3,.03),budget=3)
