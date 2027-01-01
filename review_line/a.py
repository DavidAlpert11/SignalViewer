from h import *
t=np.arange(0,100.,.1)
# suspects
show('limit 101.325 passed at 101.4',csv('a1',t,P=np.where((t>50)&(t<51),101.4,100.)),[{'signal':'P','hi':101.325,'unit':'kPa'}])
show('limit 1.2345 passed at 1.2349',csv('a2',t,V=np.where((t>50)&(t<51),1.2349,1.)),[{'signal':'V','hi':1.2345}])
show('limit 230.5, met at 230.4 ; lo 229.7 at 229.6',csv('a3',t,V=np.where((t>50)&(t<51),230.4,229.9)),[{'signal':'V','hi':230.3},{'signal':'V','hi':230.45},{'signal':'V','lo':229.95}])
y=np.zeros(1000); y[300]=-5; y[700:705]=3
show('both sides',csv('a4',t,V=y),[{'signal':'V','lo':-2,'hi':2}])
u=np.where(t<10,5.,0.); y=np.where(t<10,5.,-5*(-np.exp(-(t-10)/3)*np.cos((t-10))))
show('step down, no overshoot allowed',csv('a5',t,u=u,y=y),[{'kind':'overshoot','signal':'y','ref':'u','max_pct':0}])
# track pct met: farthest is not the tightest
u=1+99*(t/100); y=u.copy(); y[990]+=1.5; y[1]+=0.0199
show('track pct met; tight at start',csv('a6',t,u=u,y=y),[{'kind':'track','signal':'y','ref':'u','pct':2}])
y=u.copy(); y[990]+=1.9; y[1]+=0.5
show('track pct failed; bigger err elsewhere inside',csv('a7',t,u=u,y=y),[{'kind':'track','signal':'y','ref':'u','pct':2}])
# windows: first failing not worst
S=((t>10)&(t<20)|(t>50)&(t<60)).astype(int); u=0*t; y=0*t; y[(t>12)&(t<13)]=1; y[(t>52)&(t<53)]=9
show('track during, later stretch worse',csv('a8',t,u=u,y=y,S=S),[{'kind':'track','signal':'y','ref':'u','abs':.5,'during':{'state':'S','value':1}}])
# exact edges
y=np.where(t<10,0,1.); y[120]=1.3
show('exactly 30',csv('a9',t,u=np.where(t<10,0,1.),y=y),[{'kind':'overshoot','signal':'y','ref':'u','max_pct':30},{'signal':'y','hi':1.3}])
y=np.where(t<10,0,1.); y[120]=1.1
show('exactly 10',csv('a10',t,u=np.where(t<10,0,1.),y=y),[{'kind':'overshoot','signal':'y','ref':'u','max_pct':10}])
y=5+np.where(t<10,0,.7); y[120]=5.77
show('exactly 10 float',csv('a11',t,u=5+np.where(t<10,0,.7),y=y),[{'kind':'overshoot','signal':'y','ref':'u','max_pct':10}])
h=np.where(t<50,350.,10.)
show('north',csv('a12',t,**{'yaw_cmd [deg]':np.where(t<50,359.,1.),'yaw [deg]':np.where(t<50.5,359.,1.)}),[{'kind':'track','signal':'yaw','ref':'yaw_cmd','abs':5}])
