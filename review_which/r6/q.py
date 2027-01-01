from sim2 import *
import sys
E75=lambda v:7.5*v['p0']+7.5*v['p1']-5*v['p0']*v['p1']
def en(x): return lambda v:x*v['p0']+x*v['p1']-(2*x-10)*v['p0']*v['p1']
if sys.argv[1]=='a':
    for k in(2,3,6):
        for s in(.05,.1,.15): go(f"75 each 100 both {s}",k,E75,G(s),budget=9)
else:
    for x in(7.9,7.5,7.0):
        for k in(2,5):
            for nm,z in(('.02',G(.02)),('.04',G(.04)),('.07',G(.07)),('uneven .01/.1',un('p1',.01,.1))): go(f"each {x*10:.0f}% {nm}",k,en(x),z,budget=4)
