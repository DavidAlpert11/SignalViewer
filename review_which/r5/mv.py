import ast
def parts(f):
    t=ast.parse(open(f).read()); o={}
    for n in t.body:
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)): o[n.name]=ast.dump(n)
        elif isinstance(n,ast.Assign): o[ast.unparse(n.targets[0])]=ast.dump(n)
    return o
b=parts('before.py'); a={**parts('after_in.py'),**parts('after_rule.py')}
print('lost',set(b)-set(a),'new',set(a)-set(b),'changed',[k for k in b if k in a and a[k]!=b[k]])
