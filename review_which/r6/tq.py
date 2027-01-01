from sim import *
HG=lambda v:10.*x3(v,0)*(.3+.7*x3(v,1))
GN=lambda v:6.5*v['p1']*(.3+.7*v['p0'])+3.5*x3(v,2)
for k in(3,6):
    go('half gate .15',k,HG,G(.15),budget=20); go('65(.3+.7) + 35 .12',k,GN,G(.12),budget=20)
