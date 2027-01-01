from base import *
from svcore.launch import basics,manager,told
from fastapi.testclient import TestClient
from app.main import app
c=TestClient(app)
os.environ.pop('SV_ROUNDS_IN_PROCESS',None)
basics.study_cli=lambda:[sys.executable,SC+'/hold.py']
for then in ('kill','stop','stop_now'):
    d,p=new(); os.environ['GO']=str(d/'go')
    r=c.post('/api/sweeps/loop',json={'study_path':p,'action':'next','manual':{'sets':[{'kt':5,'kp':5,'mass':2}]},'begin':{'at':time.time()+3600}}); print(then,r.status_code)
    t=time.time()
    while not (manager.read_state(p) or {}).get('begin') and time.time()-t<15: time.sleep(.05)
    st=manager.read_state(p); print('state',{k:st.get(k) for k in('pid','begin','ended')},'list',len(jobs.entries()))
    if then=='kill': os.kill(st['pid'],9); time.sleep(.5)
    else:
        print(c.post('/api/sweeps/loop',json={'study_path':p,'action':then}).status_code); time.sleep(.5); (d/'go').write_text('')
    t=time.time(); 
    while loop.busy(S.load(p)) and time.time()-t<15: time.sleep(.1)
    pr=c.post('/api/sweeps/loop/progress',json={'study_path':p}).json(); print(' busy',loop.busy(S.load(p)),'error',pr.get('error'),'rounds',len(S.load(p).history),'list',[(e.get('begin'),e.get('how'),bool(e.get('ended_at'))) for e in jobs.entries()])
    if loop.busy(S.load(p)): os.kill(st['pid'],9)
