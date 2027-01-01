import ast,sys,collections
R='/home/user/SignalViewer';f=sys.argv[1]
src=open(f'{R}/{f}',encoding='utf-8').read();t=ast.parse(src)
defs={}
for n in t.body:
    if isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef)):defs[n.name]=n
    elif isinstance(n,(ast.Assign,ast.AnnAssign)):
        for x in (n.targets if isinstance(n,ast.Assign) else [n.target]):
            if isinstance(x,ast.Name):defs[x.id]=n
G={k:{m.id for m in ast.walk(n) if isinstance(m,ast.Name) and m.id in defs and m.id!=k} for k,n in defs.items()}
size={k:(n.end_lineno-n.lineno+1) for k,n in defs.items()}
# tarjan
idx={};low={};st=[];on=set();out=[];c=[0]
sys.setrecursionlimit(10000)
def sc(v):
    idx[v]=low[v]=c[0];c[0]+=1;st.append(v);on.add(v)
    for w in G[v]:
        if w not in idx:sc(w);low[v]=min(low[v],low[w])
        elif w in on:low[v]=min(low[v],idx[w])
    if low[v]==idx[v]:
        comp=[]
        while True:
            w=st.pop();on.discard(w);comp.append(w)
            if w==v:break
        out.append(comp)
for v in G:
    if v not in idx:sc(v)
big=[x for x in out if len(x)>1]
print('defs',len(defs),'lines in defs',sum(size.values()),'SCCs>1:',[(len(x),sum(size[k] for k in x)) for x in big])
for x in big:print(sorted(x)[:60])
# depth layering: level = longest path to leaves over condensation
comp={v:i for i,x in enumerate(out) for v in x}
lvl={}
for i,x in enumerate(out): # tarjan output is reverse topological: leaves first
    lvl[i]=1+max([lvl[comp[w]] for v in x for w in G[v] if comp[w]!=i],default=-1)
bl=collections.Counter();
for v in defs:bl[lvl[comp[v]]]+=size[v]
print('lines by depth (0 = uses nothing else of the file):',sorted(bl.items()))
# reach: how many lines must be read to understand each function (transitive closure within file)
import functools
def reach(v,seen=None):
    seen=set() if seen is None else seen
    for w in G[v]:
        if w not in seen:seen.add(w);reach(w,seen)
    return seen
rs=sorted(sum(size[w] for w in reach(v)|{v}) for v in defs if isinstance(defs[v],ast.FunctionDef))
print('lines reached from one function: median',rs[len(rs)//2],'p90',rs[int(len(rs)*.9)],'max',rs[-1])
import json;json.dump({'G':{k:sorted(v) for k,v in G.items()},'size':size,'line':{k:n.lineno for k,n in defs.items()}},open('graph_'+f.split('/')[-1]+'.json','w'))
