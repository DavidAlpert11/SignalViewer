# random study: several batches; ask a round while the search goes, many times
from base import *
import random
inputs=("kt","kp","mass")
def study(sleep):
    d=pathlib.Path(tempfile.mkdtemp(prefix='st',dir=SC)); p=T._study(d,noise=.1)
    j=json.load(open(p)); j['launcher']['local_workers']=8
    json.dump(j,open(p,'w')); return d,p
d,p=study(0); (d/'how.json').write_text(json.dumps({'sleep':.3}))
s=S.load(p); W.start(s,W.plan(s,R)); got=[];n=0; time.sleep(.25)
while W.status(s)['running']:
    try:
        loop.start_background(S.load(p),'next',None,manual={'sets':[{'kt':5+n,'kp':5,'mass':2}]}); got.append('ROUND STARTED at '+str(W.status(s)['done']))
    except Exception as e: got.append(type(e).__name__+': '+str(e)[:70])
    n+=1; time.sleep(.01)
import collections; print(collections.Counter(got)); st=W.status(s); print(st['error'],(st['record'] or {}).get('state')); 
time.sleep(5); print('rounds',len(S.load(p).history),'busy',loop.busy(s))
