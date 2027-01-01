from base import *
import subprocess
d,p=new(); r=W.run(S.load(p),W.plan(S.load(p),R)); a=json.load(open(p)); print(sorted(a), r['answer']['named'])
OLD='/home/user/sv-1651/backend'
code='''
import sys,os,json
sys.dont_write_bytecode=True
sys.path.insert(0,%r)
from svcore import study as S, loop
s=S.load(%r); b=json.load(open(%r)); print("1651 loaded",len(s.history))
S.save(s); c=json.load(open(%r)); print("round trip same:",{k for k in set(b)|set(c) if b.get(k)!=c.get(k)})
loop.run_round(S.load(%r),manual={"sets":[{"kt":7,"kp":1,"mass":2}]})
c=json.load(open(%r)); print("after a 1651 round: why kept",c.get("why_different")==b.get("why_different"),c.get("numbers_used"),[S.run_index(q) for r in S.load(%r).history for q in r.proposals])
'''%((OLD,)+(p,)*6)
q=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,env={**os.environ,'PYTHONPATH':''},cwd=OLD); print(q.stdout,q.stderr[-900:])
# back here
s=S.load(p); print('here again',len(s.history),[x['id'] for x in W.answers(s)],W.stale(s,W.answers(s)[0])); r=W.run(s,W.plan(s,R)); print(r['state'],S.load(p).extra['numbers_used'])
# broken shapes
for bad in ({}, [], [1], [{'id':'x','a':{},'b':{}}], [{'id':'x','a':{'of':{}},'b':{'of':{}},'state':'done','inputs':[]}], [{'id':'x','a':{'set':{}},'b':{'set':{}},'state':'done','inputs':[],'answer':{}}]):
    j=json.load(open(p)); j['why_different']=bad; json.dump(j,open(p,'w'))
    try: s=S.load(p); print(str(bad)[:60],[ (W.looked(s,x)['said']['en']['head']) for x in W.answers(s)])
    except Exception as e: print(str(bad)[:80],'CRASH',type(e).__name__,e)
