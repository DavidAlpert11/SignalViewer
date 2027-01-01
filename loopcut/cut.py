import ast,collections,os,re,sys
import an
W='/home/user/SignalViewer/.claude/worktrees/agent-a66306a415988f20f/backend/svcore/'
DOC={
'state':'What every part knows of the rounds that run: whose they are, the stop that was asked, and the line they have in the list of what runs.\n\nThe state is here only. The other parts reach it as ``loop_state._STOP``, never by a copied name: what is put there reaches them all.',
'start':'Round 1, and a round of given sets: the start grid, each set in each scenario, and how many rounds or runs were asked for.',
'goal':'The goal and what was reached: the goal of the rounds, the best so far, the point of each round (``loop_progress.json``) - and whether a round\nstill runs: ``busy``, ``settle`` and ``_hear_manager`` need each other, so they are together here.',
'propose':'What runs next: each way of choosing it (the pool, near the best, the genetic one, an outside optimizer), and why each set was chosen.',
'watch':'The rounds seen from outside the loop: what runs here, a round handed to a manager process or to another computer, and the refusals.',
'run':'One round, from what is proposed to its results: what the next press sends, sending it, waiting for it, one that came to nothing sent again.',
'points':'The points read: has the best changed, does it only repeat itself, and the values by the names the user gave.',
'shown':'What the panel shows: the progress, the rounds and what was tried, and what changed in the table between them.',
'until':'Rounds one after the other until something ends them: when to stop, in a thread here or in a manager process, and the start over.',
'table':'The round about to be sent as a table: shown, edited, written to a file, tried with one run - and runs sent again with their results beside them.',
}
ORDER=list(('state','start','goal','propose','watch','run','points','shown','until','table'))
L=an.SRC.split('\n')
def off(b):  # byte col -> handled per line in bytes
    return b
body=an.T.body
first=next(i for i,n in enumerate(body) if an.names_of(n))
imports=[n for n in body[:first] if isinstance(n,(ast.Import,ast.ImportFrom)) and getattr(n,'module','')!='__future__']
parts=collections.defaultdict(list);used=collections.defaultdict(set);siblings=collections.defaultdict(set)
prev=body[first-1].end_lineno
lines=[l.encode() for l in L]
for n in body[first:]:
    vs=an.names_of(n)
    p=an.P[vs[0]] if vs else an.P['_over']          # jobs.FOUND_DEAD = _over
    if not vs:assert ast.unparse(n)=='jobs.FOUND_DEAD = _over'
    chunk=list(range(prev+1,n.end_lineno+1));prev=n.end_lineno
    new={i:lines[i-1] for i in chunk}
    for r in sorted(an.refs(n),key=lambda r:(r.lineno,r.col_offset),reverse=True):
        q=an.P[r.id]
        if q!=p:
            b=new[r.lineno];assert b[r.col_offset:].startswith(r.id.encode())
            new[r.lineno]=b[:r.col_offset]+f'loop_{q}.'.encode()+b[r.col_offset:]
            siblings[p].add(q)
    parts[p].append(b'\n'.join(new[i] for i in chunk).decode())
    used[p]|={x.id for x in ast.walk(n) if isinstance(x,ast.Name)}
assert ''.join(L[prev:]).strip()==''
os.makedirs(W+'rounds',exist_ok=True)
open(W+'rounds/__init__.py','w',newline='\n').write('"""The optimisation loop\'s rounds: the parts of `svcore/loop.py`, which is their door and says what is where."""\n')
for p in ORDER:
    std,third,own=[],[],[]
    for n in imports:
        al=[a for a in n.names if (a.asname or a.name) in used[p]]
        if not al:continue
        s=', '.join(a.name+(f' as {a.asname}' if a.asname else '') for a in al)
        t=f'from {n.module} import {s}' if isinstance(n,ast.ImportFrom) else f'import {s}'
        m=getattr(n,'module',None) or n.names[0].name
        (own if m.startswith('svcore') else third if m in('numpy','pandas') else std).append(t)
    sib=[q for q in ORDER if q in siblings[p]]
    if sib:own.append('from svcore.rounds import '+', '.join('loop_'+q for q in sib))
    head=f'"""{DOC[p]}"""\nfrom __future__ import annotations\n\n'+'\n\n'.join('\n'.join(g) for g in(std,third,own) if g)+'\n'
    c=parts[p];c[0]=c[0].lstrip('\n')
    isdef=c[0].startswith(('def','class','@','#'))
    text=head+('\n\n' if isdef else '\n')+'\n'.join(c)+'\n'
    open(W+f'rounds/loop_{p}.py','w',encoding='utf-8',newline='\n').write(text)
    print(p,text.count('\n'))
