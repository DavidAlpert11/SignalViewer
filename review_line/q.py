import sys; sys.path.insert(0,'.')
from h import *
t=np.arange(0,100.,.1)
# same check, first commit vs mended: a full turn off, in degrees, no heading at all
p=csv('q1',t,**{'Joint_cmd [deg]':0*t+5,'Joint [deg]':np.where(t>50,365.,5)}); q=csv('q2',t,**{'Crank_cmd [deg]':t*20,'Crank [deg]':t*20-360*(t>50)})
json.dump([{'kind':'track','signal':'Joint','ref':'Joint_cmd','abs':5}],open(D+'q1.checks.json','w')); json.dump([{'kind':'track','signal':'Crank','ref':'Crank_cmd','abs':5}],open(D+'q2.checks.json','w'))
