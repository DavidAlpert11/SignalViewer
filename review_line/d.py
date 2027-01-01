from h import *
import time, tracemalloc
# 1 sample beyond in 1M ; 3M
for N in (1_000_000,3_000_000):
    t=np.arange(N)*.001; y=np.sin(t/50); y[int(N*.63)]=1.5
    import h5py
    p=D+'big%d.h5'%N
    f=h5py.File(p,'w'); f['Time']=t; f['V']=y; f['u']=np.sin(t/50); f.close() 
    json.dump([{'signal':'V','hi':1.2},{'kind':'track','signal':'V','ref':'u','abs':.1},{'signal':'V','lo':-3}],open(D+'big%d.checks.json'%N,'w'))
    a=time.time(); r,pg=judge(p,json.load(open(D+'big%d.checks.json'%N))); print(N,'%.2f s'%(time.time()-a),[x['status'] for x in r],r[0].get('message'))
    for q in pg: print(strip(q['head']),q['view'],'|',strip(q['sub']))
