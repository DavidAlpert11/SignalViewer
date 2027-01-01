# the builder's worlds, seeds nobody has seen; his own judge both ways
import sys; from w import *; import accuracy_why as A, copy
def strict(w,r): # judge with w.at never moved (as first committed)
    return A.judge(w,r,'A/S')[0]
def ask2(w):
    f={n:w.files.get(n,'A') for n in w.sig}
    return H.why_here(Source(signal=lambda i:w.sig[i.split('/',1)[1]],signals=lambda q:{n:None for n in w.sig if f[n]==q},discrete=lambda i:i.split('/',1)[1] in w.states),H.Asked('A/S',w.a,w.b,runs=sorted(set(f.values()))))
def go(a):
    n,i=a;w=A.cases()[n](np.random.default_rng([sum(map(ord,n)),int(os.environ.get("BASE","50000"))+i]));r=ask2(w)
    w2=copy.copy(w);w2.true=dict(w.true)
    new,_,want,_=A.judge(w,r,'A/S')
    # old judge: the jump must be the one at w.at -> hide the second one from it
    w2.true['S']=[w2.at] if w2.at is not None else []
    got=A.judge(w2,r,'A/S'); return new,got[0],want,_ and got[1].get('the time within one sample')
if __name__=='__main__':
    with ProcessPoolExecutor(2) as P:
        for n in sys.argv[2].split('|') if len(sys.argv)>2 else A.cases():
            N=int(sys.argv[1]) if len(sys.argv)>1 else 2000 if n in('shared manoeuvres, 10 others of 20 changes in each','shared manoeuvres, 10 others of 3 changes in each') else 1000 if 'shared' in n or 'cycle' in n else 300
            o=list(P.map(go,[(n,i) for i in range(N)],chunksize=10));b=[x for x in o if x[0]];c=[x for x in o if x[1]];wn=[x[2] for x in o if x[2] is not None]
            print(f'{n}: new judge {len(b)}/{N} = {100*len(b)/N:.2f} %; old judge {len(c)}/{N}; want {np.mean(wn) if wn else "-"}',(b[0][0][:2] if b else ''),(c[0][1][:2] if c else ''),flush=True)
