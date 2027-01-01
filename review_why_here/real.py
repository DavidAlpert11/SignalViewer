import sys; from w import *
from signalviewer import cli
import signalviewer.investigation as I
from app.store import store as S0
from svcore import jumps as J
sys.argv
E_=R+'/examples/'
import contextlib,io
def cmd(f,a,b,n,*x):
    o=io.StringIO();
    with contextlib.redirect_stdout(o),contextlib.redirect_stderr(o): c=cli.main(['changed',E_+f,'--from',str(a),'--to',str(b),'--about',n,*x])
    print(f'### {f} {n} {a}..{b} exit {c}');print('\n'.join(l for l in o.getvalue().splitlines() if l.strip() and 'Why did' not in l))
def scan(f):
    from signalviewer import Recording
    import signalviewer as sv
    o=sv.load(E_+f); names=o.signals
    print('##',f,len(names))
    for n in names:
        try:
            t,y=o.signal(n)
            g=J.find(t,np.asarray(y,float),False); fs=[x for x in (g.fit(k) for k in range(min(len(g),400))) if x]
            if fs: print('  ',n,f'dt={g.dt:.3g} n={len(fs)}',' '.join(f'{x.t:.5g}{x.kind[1]}{x.size:+.2g}' for x in fs[:9]))
        except Exception as e: print('  ',n,repr(e)[:80])
if __name__=='__main__':
    for f in sys.argv[1:]: scan(f)
