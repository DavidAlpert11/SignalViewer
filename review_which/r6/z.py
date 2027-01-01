from sim3 import *
o=lambda v:14.*v['p0']-4*v['p1']
T=lambda v:5.5*v['p0']+2.5*v['p1']+2*v['p2']
for k in(3,6):
    for s in(.05,.12,.2): go(f"140/-40 {s}",k,o,G(s),budget=12)
    for n,f in(('one',one),('60/40',c64),('55/25/20',T),('JO',JO),('J7',J7),('AND',AND)): go(f"{n} .15",k,f,G(.15),budget=10)
