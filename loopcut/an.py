import ast,symtable,json,collections,sys
SRC=open('loop_main.py',encoding='utf-8').read();T=ast.parse(SRC)
P=json.load(open(sys.argv[1] if len(sys.argv)>1 else '/home/user/SignalViewer/.claude/worktrees/agent-a66306a415988f20f/docs/dev/briefs/loop_parts.json'))
def names_of(n):
    if isinstance(n,(ast.FunctionDef,ast.ClassDef)):return [n.name]
    if isinstance(n,ast.Assign):return [x.id for x in n.targets if isinstance(x,ast.Name)]
    if isinstance(n,ast.AnnAssign):return [n.target.id]
    return []
DEF={x for n in T.body for x in names_of(n)}
COMP=(ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp)
def bound(fn):
    """names bound in this scope (not in the nested ones)"""
    out=set();
    if isinstance(fn,(ast.FunctionDef,ast.Lambda)):
        a=fn.args;out|={x.arg for x in a.posonlyargs+a.args+a.kwonlyargs+[y for y in(a.vararg,a.kwarg) if y]}
    def go(n,top=False):
        for c in ast.iter_child_nodes(n):
            if isinstance(c,(ast.FunctionDef,ast.ClassDef)):out.add(c.name);continue
            if isinstance(c,ast.Lambda):continue
            if isinstance(c,ast.Name) and isinstance(c.ctx,(ast.Store,ast.Del)):out.add(c.id)
            if isinstance(c,ast.ExceptHandler) and c.name:out.add(c.name)
            if isinstance(c,(ast.Import,ast.ImportFrom)):out.update((x.asname or x.name.split('.')[0]) for x in c.names)
            if isinstance(c,COMP):
                for w in ast.walk(c):
                    if isinstance(w,ast.NamedExpr):out.add(w.target.id)
                continue
            go(c)
    if isinstance(fn,COMP):
        for g in fn.generators:
            for w in ast.walk(g.target):
                if isinstance(w,ast.Name):out.add(w.id)
    elif isinstance(fn,ast.Lambda):pass
    else:
        for b in fn.body:go(ast.Module([b],[]))
    return out
def refs(top):
    """global references to names of the file: (Name node)"""
    out=[]
    def go(n,sc):
        if isinstance(n,ast.Name):
            if n.id in DEF and not any(n.id in s for s in sc):out.append(n)
            return
        if isinstance(n,(ast.FunctionDef,ast.Lambda)):
            for d in getattr(n,'decorator_list',[]):go(d,sc)
            for d in n.args.defaults+[x for x in n.args.kw_defaults if x]:go(d,sc)
            for a in n.args.posonlyargs+n.args.args+n.args.kwonlyargs+[y for y in(n.args.vararg,n.args.kwarg) if y]:
                if a.annotation:go(a.annotation,sc)
            if getattr(n,'returns',None):go(n.returns,sc)
            s=sc+[bound(n)]
            for b in (n.body if isinstance(n.body,list) else [n.body]):go(b,s)
            return
        if isinstance(n,COMP):
            s=sc+[bound(n)]
            for i,g in enumerate(n.generators):
                go(g.iter,sc if i==0 else s);go(g.target,s)
                for x in g.ifs:go(x,s)
            for x in ([n.key,n.value] if isinstance(n,ast.DictComp) else [n.elt]):go(x,s)
            return
        for c in ast.iter_child_nodes(n):go(c,sc)
    go(top,[])
    return out
if __name__=='__main__':
    order=['state','start','goal','propose','watch','run','points','shown','until','table']
    G=collections.defaultdict(set);bad=[];x=collections.defaultdict(set)
    for n in T.body:
        for v in names_of(n):
            for r in refs(n):
                if r.id!=v:G[v].add(r.id)
                if P[r.id]!=P[v]:
                    x[(P[v],P[r.id])].add(f'{v}->{r.id}')
                    if order.index(P[r.id])>order.index(P[v]):bad.append((v,r.id,P[v],P[r.id]))
                    elif isinstance(r.ctx,ast.Store):bad.append(('store',v,r.id))
    print('against the order',bad)
    for k,v in sorted(x.items()):print(k,len(v),sorted(v)[:5])
    # shadowed
    allids={n.id for n in ast.walk(T) if isinstance(n,ast.Name)}|{a.arg for a in ast.walk(T) if isinstance(a,ast.arg)}
    print('ids equal to part-like words',sorted(allids&set('state goal start propose watch run points shown until table aim ask begin going last'.split())))
    loc={n.id for n in ast.walk(T) if isinstance(n,ast.Name) and n.id in DEF}
