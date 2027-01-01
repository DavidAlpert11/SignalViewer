import sys,inspect,types,ast
back,out=sys.argv[1:]
sys.path.insert(0,back)
from svcore import loop
want=open('/tmp/claude-0/s/361628689404/scratchpad/loopcut/want.txt').read().split() if out!='main.txt' else [k for k in sorted(vars(loop)) if not k.startswith('__')]
if out=='main.txt':open('want.txt','w').write('\n'.join(want))
with open(out,'w') as h:
    for k in want:
        v=getattr(loop,k)
        try:sig=str(inspect.signature(v)) if callable(v) and not isinstance(v,types.ModuleType) else f'{type(v).__name__} {getattr(v,"__name__","")}'
        except Exception:sig='?'
        doc=inspect.getdoc(v) if isinstance(v,(types.FunctionType,type)) else ''
        val=repr(v) if isinstance(v,(int,float,str,tuple,dict,set)) else ''
        print(k,sig,repr(doc),val,file=h)
        if isinstance(v,type):
            for a,b in sorted(vars(v).items()):
                if isinstance(b,types.FunctionType):print('   ',k+'.'+a,inspect.signature(b),file=h)
