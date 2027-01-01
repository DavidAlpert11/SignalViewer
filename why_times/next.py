import sys; sys.path.insert(0,'/home/user/signalviewer/.claude/worktrees/agent-a00215d3eb27abf38/tools'); sys.dont_write_bytecode=True
import spread_trial as S; from collections import Counter
S.SIGNALS=6; q=S.questions()
c=Counter(x['file'] for x in q['asked']); print('first six:',len(q['asked']),'so 4th-6th:',sum(max(0,v-3) for v in c.values()),'in',sum(v>3 for v in c.values()),'recordings of',len(c))
seen={}; n=Counter(); same=0; tot=0
for x in q['asked']:
    f=x['file']; n[f]+=1
    if n[f]<=3: seen.setdefault(f,[]).append(x['at'])
    else: tot+=1; same+=any(abs(x['at']-u)<max(1,x['view']/30) for u in seen[f])
print('of the 4th-6th, at a moment already asked in the same recording:',same,'of',tot)
