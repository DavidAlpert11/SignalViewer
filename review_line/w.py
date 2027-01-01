# text of heads for more cases (words), and the report on a run of windows
from h import *
t=np.arange(0,100.,.1)
import itertools
def H(tag,p,C,l='en'):
    r,pg=judge(p,C,l); print(tag,[x['status'] for x in r],'|',' || '.join(strip(q['head'])+(' ('+strip(q['sub'])+')' if q['sub'] else '') for q in pg),'| cards',[strip(otl.card(a,c,l)) for a,c in zip(r,C)])
y=np.where((t>50)&(t<51),101.4,100.)
for l in('en','he'): H('kPa',csv('w1',t,P=y),[{'signal':'P','hi':101.325,'unit':'kPa'}],l)
S=((t>10)&(t<20)|(t>50)&(t<60)).astype(int); u=0*t; y=0*t; y[(t>12)&(t<13)]=1; y[(t>52)&(t<53)]=9
H('range during',csv('w2',t,y=y,S=S),[{'signal':'y','hi':.5,'during':{'state':'S','value':1}}])
S=((t>5)&(t<30)|(t>50)&(t<80)).astype(int); u=np.where((t>10)&(t<40)|(t>55),1.,0); y=u.copy(); y[(t>12)&(t<12.5)]=1.15; y[(t>58)&(t<59)]=1.8
H('overshoot during: 15 then 80',csv('w3',t,u=u,y=y,S=S),[{'kind':'overshoot','signal':'y','ref':'u','max_pct':10,'during':{'state':'S','value':1}}])
y=u.copy(); y[(t>58)&(t<59)]=1.09
H('met, windows: 0 then 9',csv('w4',t,u=u,y=y,S=S),[{'kind':'overshoot','signal':'y','ref':'u','max_pct':10,'during':{'state':'S','value':1}}])
