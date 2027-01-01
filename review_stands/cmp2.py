import pickle,collections,math
a=pickle.load(open("cmp_main.pkl","rb"));b=pickle.load(open("cmp_br.pkl","rb"))
def flat(x):
    if isinstance(x,dict): return [("k",tuple(sorted(x)))]+[z for k in sorted(x) for z in flat(x[k])]
    if isinstance(x,(list,tuple)): return [("n",len(x))]+[z for v in x for z in flat(v)]
    return [x if isinstance(x,(str,tuple,type(None))) else float(x)]
def same(x,y):
    x,y=flat(x),flat(y)
    return len(x)==len(y) and all(p==q or (isinstance(p,float) and isinstance(q,float) and (math.isclose(p,q,rel_tol=1e-9,abs_tol=1e-12) or p!=p and q!=q)) for p,q in zip(x,y))
n=collections.Counter();d=collections.defaultdict(list);say=collections.Counter()
for k in a:
    n[k[0]]+=1; say[k[0]]+=bool(a[k])
    if not same(a[k],b[k]): d[k[0]].append(k[1])
for k in n:
    print(k,n[k],"non-empty",say[k],"differ",len(d[k]))
    for j in d[k][:4]: print("   ",j,"main",str(a[k,j])[:230],"\n        br  ",str(b[k,j])[:230])
print("errors br",collections.Counter((k[0],v) for k,v in b.items() if isinstance(v,str)))
print("errors main",collections.Counter((k[0],v) for k,v in a.items() if isinstance(v,str)))
