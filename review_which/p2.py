from base import *
from fastapi.testclient import TestClient
from app.main import app
c=TestClient(app)
def line(): return [{k:e.get(k) for k in('id','action','sent','done','running','taken','paused','state','how','at_once','cores_per_run','may')} for e in (lambda v:v['running']+v['ended'])(c.get('/api/sweeps/running').json())]
def wait(s,n=40):
    t=time.time()
    while W.status(s)['running'] and time.time()-t<n: time.sleep(.1)
    st=W.status(s); return round(time.time()-t,1),(st['record'] or {}).get('state'),st['error']
# 1 stop from the list ("stop_now" of the study)
for act in ('stop_now','stop'):
    d,p=new(); (d/'how.json').write_text(json.dumps({'sleep':3})); s=S.load(p)
    W.start(s,W.plan(s,R)); time.sleep(1.5); print(act,line())
    r=c.post('/api/sweeps/loop',json={'study_path':p,'action':act}); print(r.status_code,wait(s),line())
# 2 pause from the list
d,p=new(); (d/'how.json').write_text(json.dumps({'sleep':1})); s=S.load(p)
W.start(s,W.plan(s,R)); time.sleep(.6); j=line()[0]['id']
print('pause',c.post('/api/sweeps/running/set',json={'id':j,'what':{'paused':True}}).status_code); time.sleep(3); a=line(); time.sleep(2); print(a,line()==a)
print('round meanwhile',c.post('/api/sweeps/loop',json={'study_path':p,'action':'next','manual':{'sets':[{'kt':5,'kp':5,'mass':2}]}}).json())
c.post('/api/sweeps/running/set',json={'id':j,'what':{'paused':False}}); print('set at_once',c.post('/api/sweeps/running/set',json={'id':j,'what':{'at_once':2}}).status_code, json.load(open(p))['launcher'].get('local_workers')); print(wait(s),line())
# 3 stop at once
for delay in (0,.02,.05,.1,.2):
    d,p=new(); (d/'how.json').write_text(json.dumps({'sleep':4})); s=S.load(p)
    W.start(s,W.plan(s,R)); time.sleep(delay); print('stop after',delay,W.stop(s),wait(s),[x.name for x in (d/'stat/motor').iterdir()])
