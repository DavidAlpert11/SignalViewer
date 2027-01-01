import re,subprocess,json,collections
W='/home/user/SignalViewer/.claude/worktrees/agent-a66306a415988f20f/'
fs=subprocess.run(['git','-C',W,'ls-files','backend/app','backend/svcore','backend/signalviewer'],capture_output=True,text=True).stdout.split()
P=json.load(open(W+'docs/dev/briefs/loop_parts.json'))
want=set(open('/tmp/claude-0/s/361628689404/scratchpad/loopcut/want.txt').read().split())
u=set()
for f in fs:
    if not f.endswith('.py') or f in('backend/svcore/loop.py',) or '/rounds/' in f:continue
    s=open(W+f).read()
    if re.search(r'^\s*(from svcore import\b.*\bloop\b|from svcore\.loop import)',s,re.M) or 'svcore.loop' in s:
        u|=set(re.findall(r'\bloop\.([A-Za-z_]\w*)',s))|{x for m in re.findall(r'from svcore\.loop import (.*)',s) for x in re.split(r'[,\s]+',m)}
        u|={x for x in re.findall(r'\bloop, "(\w+)"',s)}
by=collections.defaultdict(list);rest=[]
for x in sorted(u):
    if x in P:by[P[x]].append(x)
    else:rest.append((x,x in want))
for k in('state','start','goal','propose','watch','run','points','shown','until','table'):print(k,len(by[k]),', '.join(by[k]))
print(rest)
