import sys;T='pnew';sys.argv=['x','pnew'];exec(open('bring.py').read().split("res={}")[0].replace("T=sys.argv[1]","T=sys.argv[1]"))
import json
tm=json.load(open(T+'/tools/test_map.json'))
for f,n in(('loop_goal','LOOK_AGAIN_S'),('loop_state','_LOCK'),('loop_propose','MORE_ROUNDS')):
    F=f'backend/svcore/rounds/{f}.py'
    def tr(fr,ev,a):
        if fr.f_code.co_name=='readers':
            def l(fr,ev,a):
                if ev=='return':print(n,'returns at',fr.f_lineno,{k:v for k,v in fr.f_locals.items() if k in('g','name','home')},getattr(fr.f_locals.get('n'),'name',None))
                return l
            return l
    sys.settrace(tr);arch.readers(F,{n},tm);sys.settrace(None)
