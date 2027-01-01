from h import *
from svcore import stands_out as so
t=np.arange(3000)/50.
for k,n,size in ((3,50,30),(4,50,30),(4,50,12),(5,50,30),(4,150,30),(3,100,30),(2,150,30)):
  s=0;m=0
  for j in range(30):
    r=np.random.default_rng(j); y=5+r.normal(0,1,3000)
    p=np.sort(r.choice(np.arange(4,44),k,replace=False))*60
    for a in p: y[a:a+n]+=size
    e=so.events(y); s+=bool(e); m+=len(e)
  print("events()",k,"faults of",n,"samples size",size,"-> some said",s,"/30, events",m)
# where are they lost
import inspect
src=inspect.getsource(so.events).replace("    said = [","    print('   out',[(round(q[0],1),q[1],q[2],round(q[3],1),'lone',lone(q),'busy',busy(q)) for q in out],'bar',round(bar,2))\n    said = [")
exec(src, so.__dict__)
r=np.random.default_rng(1); y=5+r.normal(0,1,3000)
for a in (400,1000,1700,2500): y[a:a+50]+=30
print(so.events(y))
