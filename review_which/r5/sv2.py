# answers of a random program by the two older rules, worded by the new words
import sys,json,random,subprocess
code='''
import sys,json,random
sys.path.insert(0,sys.argv[1])
from svcore import which_input as W
out=[]
for f,k,s in((lambda v:10.*v["p1"],2,.03),(lambda v:10.*v["p1"],7,.1),(lambda v:14.*v["p0"]-4*v["p1"],3,.05),(lambda v:10.*v["p1"],7,.6),(lambda v:10.*v["p1"],3,.3)):
    n=[f"p{i}" for i in range(k)];a={**{x:0 for x in n},"seed":1};b={**{x:1 for x in n},"seed":1}
    val=lambda v:f(v)+10*s*random.Random(W.key(v)).gauss(0,1)
    d=W.design(a,b,seeds=("seed",),pool=(1,2,3)); r=W.investigate(d,lambda vs:[W.Got(val(v)) for v in vs],val(a),val(b))
    out.append({"id":"1","output":"y","inputs":[i.said() for i in d.inputs],"a":{"value":val(a),"run_index":1},"b":{"value":val(b),"run_index":2},"random":True,**r})
print(json.dumps(out))
'''
sys.path.insert(0,'/home/user/SignalViewer/.claude/worktrees/agent-a390e53c084ff11fe/backend')
from svcore import which_words as N
for o in('first','oldtree'):
    for x in json.loads(subprocess.run([sys.executable,'-c',code,o+'/backend'],capture_output=True,text=True).stdout):
        w=N.said(x); print(o,'|',w['head'],'|',w['lines'],[(s['label'],s['text']) for s in w['shares']][:3]); N.said(x,'he')
