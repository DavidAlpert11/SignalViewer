from sim import *
import sys
P=sys.argv[1]
JO=lambda v:2.*v['p0']+2*v['p1']+4*v['p0']*v['p1']+2*v['p2']
JO2=lambda v:7.*v['p0']*v['p1']+3*v['p2']
if P=='joint':
  for k in(3,5,7):
    for s in(.03,.08,.14): go(f"2a+2b+4ab+2c {s}",k,JO,G(s),budget=3); go(f"7ab+3c {s}",k,JO2,G(s),budget=3)
if P=='grow':
  def grow(f,s): return lambda r,v,q:(s*abs(f(v))/10+.003)*r.gauss(0,1)
  for k in(2,4,7,12):
    for s in(.1,.25):
      go(f"noise grows, one {s}",k,one,grow(one,s),budget=4); go(f"noise grows, 60/40 {s}",k,c6040,grow(c6040,s),budget=4)
  go("noise grows, opp .1",4,opp,grow(opp,.1),budget=4)
if P=='sat':
  def rnd(f,s,q_): # rounded to steps of q_ of the gap
      return lambda r,v,q:(round((f(v)/10+s*r.gauss(0,1))/q_)*q_-f(v)/10)
  def sat(f,s,top): return lambda r,v,q:(min(f(v)/10+s*r.gauss(0,1),top)-f(v)/10)
  for k in(2,4,7):
    for s,q_ in((.1,.5),(.1,.25),(.15,.34)): go(f"rounded to {q_}, noise {s}",k,one,rnd(one,s,q_),budget=4)
    go("60/40 rounded to .2, noise .08",k,c6040,rnd(c6040,.08,.2),budget=4)
    go("limited at B, noise .2",k,one,sat(one,.2,1.),budget=4)
  S=lambda v:min(10.,8.*v['p0']+8*v['p1']); go("saturates 8+8 at 10",4,S,G(.08),budget=3)
if P=='miss':
  MISS[0]=.1
  for k in(2,3,5,7,14):
    for s in(.05,.12): go(f"missing, one {s}",k,one,G(s),budget=3); go(f"missing, 60/40 {s}",k,c6040,G(s),budget=3)
  go("missing, AND .08",4,AND,G(.08),budget=3); MISS[0]=.3; go("missing 3 of 10",5,one,G(.08),budget=3)
