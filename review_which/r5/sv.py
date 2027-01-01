from base import *
inp=("kt","kp","mass")
import glob
if sys.argv[1]=='make':
    d=pathlib.Path(tempfile.mkdtemp(prefix='sv',dir=SC)); 
    prog=T.PROGRAM.replace('if "seed" in pairs: miss += ','if "seed" in pairs: miss += ')
    p=T._study(d,inputs=("kt","kp","mass"),noise=.6)
    j=json.load(open(p)); r=W.run(S.load(p),W.plan(S.load(p),R)); print(p)
else:
    p=sys.argv[2]; s=S.load(p); x=W.looked(s,W.answers(s)[0]); print(x['stale'],x['said']['en']['head'],x['said']['en']['lines'],x['said']['en']['facts'][1:],x['said']['he']['head'],[(q['label'],q['text']) for q in x['said']['en']['shares']]); r=W.run(s,W.plan(s,R)); print('asked again',r['state'],r['answer']['named'],len(W.answers(S.load(p))))
