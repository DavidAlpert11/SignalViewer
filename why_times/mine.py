# my own worlds (written before the mend, other seeds), and the builder's file on seeds nobody used
from eng import *
import importlib.util
from collections import Counter
src=open('worlds.py').read().split('WS={')[1].split("\nif __name__")[0]
txt=open('worlds.py').read(); txt=txt[txt.index('def clk'):txt.index("if __name__")]
exec(txt)
def half(at,t): return at if isinstance(at,tuple) else (at,(t[-1]-t[0])/300)
n=int(sys.argv[1])
for name,f in WS.items():
    c=Counter()
    for q in range(n):
        sg,s,at,p,L=f(np.random.default_rng([4711,q])); m,h=half(at,sg[s][0]); r=ask({'S':sg[s],p:sg[p]},m-h,m+h,m); c['no jump' if not r['jump'] else stands(r).get(p,('not listed',))[0]]+=1
    print(os.environ.get('ENG'),f'{name:44s}',{k:round(100*v/n,2) for k,v in c.most_common()},flush=True)
