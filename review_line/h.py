import sys,re,os,json,numpy as np
W='/home/user/SignalViewer/.claude/worktrees/agent-a52a5a9bd3e92e195/backend'
sys.path.insert(0,W)
os.environ.setdefault('HOME','/tmp/claude-0/s/361628689404/scratchpad/review_line/home'); os.makedirs(os.environ['HOME'],exist_ok=True)
from app import on_the_line as otl
from app.checks import run_checks
from svcore import requirements as req
from svcore.limits import check_limits
D='/tmp/claude-0/s/361628689404/scratchpad/review_line/'
def csv(name,t,**c):
    p=D+name+'.csv'
    np.savetxt(p,np.column_stack([t,*c.values()]),delimiter=',',header=','.join(['Time',*c]),comments='',fmt='%.17g'); return p
strip=lambda s:re.sub('[\u2066-\u2069]','',s)
def judge(p,checks,lang='en'):
    r=run_checks(p,checks)['results']; return r,otl.answers(r,checks,lang)
def show(tag,p,checks,lang='en'):
    r,pg=judge(p,checks,lang); print('##',tag,[x['status'] for x in r])
    for x in r: print('   check:',x.get('message') or '', {k:x.get(k) for k in('value','limit','worst','worstT','closest','violations','timeOutside')if x.get(k) is not None})
    for q in pg:
        print('   HEAD:',strip(q['head']),'| SUB:',strip(q['sub']),'| view',q['view'])
        for m in q['marks']:
            for a in m['parts']: print('      ',m['kind'],{k:(strip(v) if isinstance(v,str) else v) for k,v in a.items()})
    return r,pg
