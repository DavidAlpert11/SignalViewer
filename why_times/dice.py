from base import *
import random,re
md=open(R+'/docs/dev/reviews/2_0/spread_trial.md').read().split('### With rows beside the asked one')[1].split('### The asked signal alone')[0]
B=[]
for l in md.split('\n'):
    c=[x.strip() for x in l.split('|')]
    if len(c)>6 and re.match(r'\d+\+?$',c[1]):
        k=int(c[1].rstrip('+'))+(1000 if '+' in c[1] else 0)
        if ' > ' not in c[4]: B.append(k)
print(len(B)); random.seed(20270101); D=sorted(random.sample(B,14)); print(D)
def line(f,n,a,b,mx=22):
    t,y=sig(f,n); i,j=np.searchsorted(t,[a-1e-9,b+1e-9]); i=max(0,i-5);j=min(len(t),j+4); st=max(1,-(-(j-i)//mx))
    print(f'     {n:18s}',' '.join(f'{u:.6g}:{v:.5g}' for u,v in zip(t[i:j:st],y[i:j:st])))
if __name__=='__main__':
  for k in D:
    v=A[str(k)]; s=v['answer']['short']; rs=rows(k); print('==',k,v['file'],v['signal'],'|',s['said'],s['name'])
    lo=min(c['lo'] for _,c,_ in rs);hi=max(c['hi'] for _,c,_ in rs)
    for n,c,G in rs: print('  ',G,n,round(c['t'],3),[round(c['lo'],3),round(c['hi'],3)]); line(v['file'],n,lo,hi)
