import sys,inspect,types
sys.path.insert(0,sys.argv[1]+'/backend')
from svcore import loop
for k in sorted(vars(loop)):
    v=getattr(loop,k)
    if k.startswith('__') or isinstance(v,types.ModuleType) and k=='loop_shown':continue
    try:sig=str(inspect.signature(v)) if callable(v) else type(v).__name__
    except Exception:sig='?'
    print(k,sig)
