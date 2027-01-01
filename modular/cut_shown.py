"""TRIAL: the last section of loop.py ('what the panel shows') becomes svcore/loop_shown.py; loop.py stays the door"""
import ast,re,sys
P='backend/svcore/loop.py';src=open(P,encoding='utf-8').read();rows=src.split('\n')
START=next(i for i,r in enumerate(rows) if r.startswith('# ---') and 'what the panel shows' in r)   # 0-based
head_end=next(i for i,r in enumerate(rows) if r.startswith('PROGRESS ='))
t=ast.parse(src)
def tops(nodes):
    out=set()
    for n in nodes:
        if isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef)):out.add(n.name)
        elif isinstance(n,(ast.Assign,ast.AnnAssign)):
            for x in (n.targets if isinstance(n,ast.Assign) else [n.target]):
                if isinstance(x,ast.Name):out.add(x.id)
    return out
low=[n for n in t.body if n.lineno<=START and not isinstance(n,(ast.Import,ast.ImportFrom))]
high=[n for n in t.body if n.lineno>START]
LOW,HIGH=tops(low),tops(high)
def locals_of(fn):
    out={a.arg for a in ast.walk(fn.args) if isinstance(a,ast.arg)}
    for m in ast.walk(fn):
        if isinstance(m,ast.Name) and isinstance(m.ctx,(ast.Store,ast.Del)):out.add(m.id)
        if isinstance(m,(ast.FunctionDef,ast.AsyncFunctionDef)) and m is not fn:out.add(m.name)
    return out
def edits(nodes,names,prefix):
    ed=[]
    def walk(n,loc):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda)):loc=loc|locals_of(n)
        if isinstance(n,(ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp)):
            loc=loc|{m.id for g in n.generators for m in ast.walk(g.target) if isinstance(m,ast.Name)}
        if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load) and n.id in names and n.id not in loc:ed.append((n.lineno-1,n.col_offset,n.id))
        for c in ast.iter_child_nodes(n):walk(c,loc)
    for n in nodes:walk(n,set())
    return ed
def apply(rows,ed,prefix):
    for ln,col,name in sorted(set(ed),reverse=True):
        b=rows[ln].encode('utf-8');assert b[col:col+len(name)]==name.encode(),(ln,rows[ln][:80],name)
        rows[ln]=(b[:col]+prefix.encode()+b[col:]).decode('utf-8')
e_high=edits(high,LOW,'loop.');e_low=edits(low,HIGH,'loop_shown.')
apply(rows,e_high,'loop.');apply(rows,e_low,'loop_shown.')
imports='\n'.join(rows[next(i for i,r in enumerate(rows) if r.startswith('from __future__')):head_end])
shown='"""What the panel shows of a study\'s rounds (TRIAL: cut out of svcore/loop.py, which stays the door)."""\n'+imports+'\nfrom svcore import loop\n\n\n'+'\n'.join(rows[START:])
door='\n\nfrom svcore import loop_shown  # noqa: E402  the panel\'s part; its names stay loop\'s\nfrom svcore.loop_shown import ('+', '.join(sorted(HIGH))+')  # noqa: E402,F401\n'
open(P,'w',encoding='utf-8').write('\n'.join(rows[:START]).rstrip('\n')+door)
open('backend/svcore/loop_shown.py','w',encoding='utf-8').write(shown)
print('moved names',len(HIGH),'refs rewritten in the part',len(set(e_high)),'in loop.py',len(set(e_low)),sorted({x[2] for x in e_low}))
