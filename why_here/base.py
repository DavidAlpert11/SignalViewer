import sys,time,collections,os
sys.dont_write_bytecode=True
for k in('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'): os.environ[k]='1'
sys.path.insert(0,'/home/user/SignalViewer/backend')
import numpy as np
from svcore.investigate import Source
from svcore.investigate_runs import what_changed, ChangedRequest
def src(sig,disc=()):
    return Source(signal=lambda i:sig[i.split('/',1)[1]],signals=lambda r:{n:None for n in sig} if r=='r' else None,discrete=lambda i:i.split('/',1)[1] in disc,runs=['r'],
                  span=lambda r:(min(t[0] for t,_ in sig.values()),max(t[-1] for t,_ in sig.values())))
def ask(sig,a,b,event=None,disc=()):
    r=what_changed(src(sig,disc),ChangedRequest(a=a,b=b,runs=['r'],recording=['r'],event=event and 'r/'+event))
    order=[i[2:] for c in r['clusters'] for i in c['ids']]          # as the page lists them
    by={x['name']:x for x in r['items']}
    early=[x['name'] for x in r['items'] if x['status']=='changed' and not x.get('skip')]        # as the command lists them
    return order,early,(r['event'] or '')[2:],by,r
def rank(order,p,s):
    o=[x for x in order if x!=s]; return o.index(p)+1 if p in o else None
RATES=(10,25,50,100,400)
def tm(rng,T=60,rate=None):
    f=rate or RATES[rng.integers(5)]; return np.arange(rng.uniform(0,1/f),T,1/f)
