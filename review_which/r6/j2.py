from sim2 import *
import sys
SH={'JO':JO,'J7':J7,
 'gain a(1+b..)':lambda v:(1+2.*x3(v,0))*(1+3*x3(v,1))-1+0*x3(v,2),   # a product of gains
 'xor-ish 6a+6b-4ab+2c':lambda v:6.*x3(v,0)+6*x3(v,1)-4*x3(v,0)*x3(v,1)+2*x3(v,2),
 'half gate a(.3+.7b)':lambda v:10.*x3(v,0)*(.3+.7*x3(v,1)),
 'opp gate 12ab-2c':lambda v:12.*x3(v,0)*x3(v,1)-2*x3(v,2),
 '3-way abc+c':lambda v:8.*x3(v,0)*x3(v,1)*(x3(v,2) if 'p2' in v else 1)+2*x3(v,1)}
if sys.argv[1]=='exact':
    for n,f in SH.items():
        for k in(2,3,6): go(n,k,f)
else:
    for n in sys.argv[2:]:
        f=SH[n]
        for k in(2,3,6):
            for nm,z in(('.03',G(.03)),('.1',G(.1)),('.15',G(.15)),('uneven b .02/.15',un('p1',.02,.15)),('uneven b .15/.02',un('p1',.15,.02))): go(f"{n} {nm}",k,f,z,budget=float(sys.argv[1]))
