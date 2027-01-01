from base import *
from fastapi.testclient import TestClient
from app.main import app
T.PROGRAM=T.PROGRAM.replace("miss = 10 * kt + 0.001 * kp + m + how.get(\"plus\", 0)","miss = 10.0*max(kt==3, kp==6)")
# OR of kt, kp; mass does nothing; B's and A's mass mixtures diverge, and B with kt put back
d,p=new(fails=[[1,5,2.5],[3,6,2],[1,6,2.5]])
s=S.load(p); r=W.run(s,W.plan(s,R)); print(r['state'],r.get('untried'),'kept on the study:',len(W.answers(S.load(p))))
c=TestClient(app,raise_server_exceptions=False); print('page status:',c.post('/api/sweeps/why/status',json={'study_path':p}).status_code)
import subprocess
q=subprocess.run([sys.executable,'-m','signalviewer.study','why',p],cwd=W0,capture_output=True,text=True,env=os.environ); print('command:',q.returncode,(q.stdout+q.stderr)[-160:])
from app.main import app as a
