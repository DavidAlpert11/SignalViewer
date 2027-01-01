import sys,os,json,re
R='/home/user/signalviewer/.claude/worktrees/agent-a00215d3eb27abf38'
sys.path.insert(0,R+'/backend')
sys.dont_write_bytecode=True
import numpy as np
from signalviewer.investigation import open_files
from svcore import jumps as J, jump_here as H
A=json.load(open('/tmp/claude-0/s/942124071852/scratchpad/spread/answers.json'))
_o={}
def op(f):
    if f not in _o:
        st,recs=open_files([os.path.join(R,'examples',f)]); _o[f]=(st._source(),recs[0]._id)
    return _o[f]
def sig(f,n):
    s,r=op(f); t,y=s.signal(f'{r}/{n}'); return np.asarray(t,float),np.asarray(y,float)
def rows(k):
    r=A[str(k)]['answer']; o=[]
    for G in ('before','with','after','cannotTell'):
        for x in r[G]:
            if x.get('line'): o.append((x['name'],x['change'],G))
    o.append((r['about']['name'],r['jump'],'ASKED')); return sorted(o,key=lambda z:z[1]['t'])
def show(k,pre=6,post=6,extra=(),at=None):
    v=A[str(k)]; f=v['file']; print('=====',k,f,v['signal'],(v['answer']['short'] or {}).get('said'))
    rs=rows(k)
    for n,c,G in rs: print('  ',G,n,c['kind'],'t',round(c['t'],4),'band',round(c['lo'],4),round(c['hi'],4),'size %.4g'%c['size'],'rise %.3g'%c['rise'])
    lo=min(c['lo'] for _,c,_ in rs) if at is None else at[0]; hi=max(c['hi'] for _,c,_ in rs) if at is None else at[1]
    for n in [r[0] for r in rs]+list(extra):
        t,y=sig(f,n); a=max(0,np.searchsorted(t,lo)-pre); b=np.searchsorted(t,hi,'right')+post
        st=max(1,(b-a)//40)
        print('   ',n,'dt%.4g'%np.median(np.diff(t)),' '.join(f'{p:.6g}:{q:.5g}' for p,q in zip(t[a:b:st],y[a:b:st])))
if __name__=='__main__':
    for k in sys.argv[1:]: show(int(k))
