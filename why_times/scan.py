from base import *
from dice import md
import re
# the 40 with a step: gap between the bands at the step, in samples of the coarser of the two; B = those that touch
S=[]
for l in md.split('\n'):
    c=[x.strip() for x in l.split('|')]
    if len(c)>6 and re.match(r'\d+\+?$',c[1]) and ' > ' in c[4]: S.append((int(c[1].rstrip('+'))+(1000 if '+' in c[1] else 0),'wrong' in c[5],c[4]))
print(len(S),sum(w for _,w,_ in S))
for k,w,d in S:
    v=A[str(k)]; C={n.split(' [')[0]:(c,n) for n,c,_ in rows(k)}
    def dt(n): t,_=sig(v['file'],n); return float(np.median(np.diff(t)))
    gs=[g.split('+') for g in re.sub(r'\s','',d).split('>')]; out=[]
    for a,b in zip(gs,gs[1:]):
        hi=max((C[x][0]['hi'] for x in a)); lo=min(C[x][0]['lo'] for x in b); h=max(dt(C[x][1]) for x in a+b); t=max(C[x][0]['t'] for x in a); u=min(C[x][0]['t'] for x in b)
        out.append(f'gap {(lo-hi)/h:.1f} best {(u-t)/h:.1f}')
    print(k,'WRONG' if w else 'right',d,out)
