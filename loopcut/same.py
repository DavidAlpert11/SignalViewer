"""every piece of the old loop.py against the new parts: byte for byte but for `loop_<part>.`; written apart from the tool that cut"""
import ast,re,subprocess,sys,builtins,symtable,collections
W='/home/user/SignalViewer/.claude/worktrees/agent-a66306a415988f20f/backend/'
sys.path.insert(0,W)
old=open(sys.argv[1] if len(sys.argv)>1 else 'loop_main.py',encoding='utf-8').read()
PARTS='state start goal propose watch run points shown until table'.split()
PRE=re.compile(r'\bloop_('+'|'.join(PARTS)+r')\.(?=\w)')
assert not PRE.search(old)
def pieces(src):
    out={}
    for n in ast.parse(src).body:
        if isinstance(n,(ast.Import,ast.ImportFrom)):continue
        a=min([n.lineno]+[d.lineno for d in getattr(n,'decorator_list',[])])
        text='\n'.join(src.split('\n')[a-1:n.end_lineno])
        key=getattr(n,'name',None) or (ast.unparse(n.targets[0]) if isinstance(n,ast.Assign) else n.target.id if isinstance(n,ast.AnnAssign) else 'doc')
        assert key not in out or key=='doc',key
        out[key]=text
    out.pop('doc');return out
O=pieces(old);N={};home={};lines=collections.Counter();pref=0
for p in PARTS:
    src=open(W+f'svcore/rounds/loop_{p}.py',encoding='utf-8').read()
    for k,v in pieces(src).items():
        assert k not in N,k
        N[k]=v;home[k]=p
    body=src.split('\n')
    last=max(n.end_lineno for n in ast.parse(src).body if isinstance(n,(ast.Import,ast.ImportFrom)))
    lines.update(PRE.sub('',l) for l in body[last:] if l.strip());pref+=len(PRE.findall(src))
assert set(O)==set(N),(set(O)^set(N))
same=sum(O[k]==N[k] for k in O);but=[k for k in O if O[k]!=N[k] and O[k]==PRE.sub('',N[k])];bad=[k for k in O if O[k]!=PRE.sub('',N[k])]
print(f'{len(O)} pieces: {same} the same to the byte, {len(but)} the same but for the prefix of a module ({pref} prefixes), {len(bad)} differ {bad}')
t=ast.parse(old);last=max(n.end_lineno for n in t.body if isinstance(n,(ast.Import,ast.ImportFrom)))
ol=collections.Counter(l for l in old.split('\n')[last:] if l.strip())
print('lines of code and comments outside imports:',sum(ol.values()),'-> the same lines' if ol==lines else (ol-lines,lines-ol))
pos={k:i for i,k in enumerate(O)}
for p in PARTS:
    ks=[k for k in N if home[k]==p];assert [pos[k] for k in ks]==sorted(pos[k] for k in ks),p
import importlib
mods={p:importlib.import_module('svcore.rounds.loop_'+p) for p in PARTS}
from svcore import loop
missing=[];wrong=[]
def scan(tab,m):
    for s in tab.get_symbols():
        if s.is_referenced() and (s.is_global() or tab.get_type()=='module') and not hasattr(m,s.get_name()) and not hasattr(builtins,s.get_name()):missing.append((m.__name__,tab.get_name(),s.get_name()))
    for c in tab.get_children():scan(c,m)
n=0
for p,m in mods.items():
    src=open(m.__file__,encoding='utf-8').read();scan(symtable.symtable(src,m.__file__,'exec'),m)
    for q,x in re.findall(r'\bloop_('+'|'.join(PARTS)+r')\.(\w+)',src):
        n+=1
        if home.get(x)!=q or q==p:wrong.append((p,q,x))
    for a in ast.walk(ast.parse(src)):
        if isinstance(a,ast.ImportFrom) and (a.module or '').startswith('svcore.rounds.loop_'):wrong.append((p,'copied',ast.unparse(a)))
print('names not found at run time:',missing,'| prefixes checked:',n,'wrong:',wrong)
print('through the door each name is its part\'s:',all(getattr(loop,k) is getattr(mods[home[k]],k) for k in O if k.isidentifier()))
print('cannot be put through the door:',[k for k in O if k.isidentifier() and k not in loop._HOME])
