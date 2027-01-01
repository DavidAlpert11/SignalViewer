import sys;sys.dont_write_bytecode=True
W0='/home/user/SignalViewer/.claude/worktrees/agent-a390e53c084ff11fe/'
sys.path[:0]=[W0+'tools',W0+'backend']
import accuracy as A,collections
from svcore import which_rule as W, which_words as WW
k=3;names=['p0','p1','p2'];a=dict.fromkeys(names,0);b=dict.fromkeys(names,1);d=W.design(a,b)
seen=[]; o=W.investigate
def spy(D,ex,ra,rb):
    r=o(D,ex,ra,rb); m={x:g.value for x,g in zip(D.mixtures,ex(list(D.mixtures.values())))}
    seen.append((tuple((m[(n,'a')],None if m[(n,'b')] is None else round(1-m[(n,'b')],9)) for n in names),r)); return r
W.investigate=spy; A.worlds(3); W.investigate=o
def redo(g):
    mix={W.key(v):(g[names.index(n)][0] if s=='a' else None if g[names.index(n)][1] is None else 1-g[names.index(n)][1]) for (n,s),v in d.mixtures.items()}
    un=W._untried; W._untried=lambda r,off:[]
    try: r=o(d,lambda vs:[W.Got({**mix,W.key(a):0.,W.key(b):1.}[W.key(v)]) for v in vs],0.,1.)
    finally: W._untried=un
    return WW.said({"output":"y","inputs":[i.said() for i in d.inputs],"a":{},"b":{},**r})['head']
for lost in (1,2,3,None):
    P={g:r for g,r in seen if lost is None or sum(v is None for e in g for v in e)==lost}
    ct=[g for g,r in P.items() if r['state']!='done']
    sure=[g for g in ct if any(None not in e and min(e)>=.5 for e in g)]
    big=[g for g in sure if any(None not in e and min(e)>.5 for e in g)]
    both=[g for g in ct if len([e for e in g if e!=(None,None) and None in e])>=2 or 1]
    print('lost',lost,'patterns',len(P),'cannot tell',len(ct),'of them one input made >=half from both ends',len(sure),'(more than half',len(big),')')
    for g in big[:4]+big[-3:]: print('    ',g,'-> without the refusal:',redo(g),'| refused for',P[g].get('untried'))
