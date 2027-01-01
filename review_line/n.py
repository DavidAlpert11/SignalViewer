from h import *
t=np.arange(0,100.,.1)
W_=lambda a:np.mod(a,360)
def H(tag,p,C,l='en'):
    r,pg=judge(p,C,l); print(tag,[x['status'] for x in r],[x.get('value') for x in r],'|',' || '.join(strip(q['head']) for q in pg))
    return pg
c=W_(350+t*.3)
H('yaw met',csv('n1',t,**{'yaw_cmd [deg]':c,'yaw [deg]':W_(c+2)}),[{'kind':'track','signal':'yaw','ref':'yaw_cmd','abs':5}])
e=np.where(abs(t-33)<1,12.,2.); pg=H('yaw fails by 12 at north',csv('n2',t,**{'yaw_cmd [deg]':c,'yaw [deg]':W_(c+e)}),[{'kind':'track','signal':'yaw','ref':'yaw_cmd','abs':5}]); print(pg[0]['marks'][0]['parts'])
H('yaw truly opposite',csv('n3',t,**{'yaw_cmd [deg]':c,'yaw [deg]':W_(c+180)}),[{'kind':'track','signal':'yaw','ref':'yaw_cmd','abs':5}])
H('-180..180 rad',csv('n4',t,**{'yaw_cmd [rad]':np.angle(np.exp(1j*(3+t*.01))),'yaw [rad]':np.angle(np.exp(1j*(3.05+t*.01)))}),[{'kind':'track','signal':'yaw','ref':'yaw_cmd','abs':.1}])
H('no angle: temperature 0..400',csv('n5',t,**{'T_cmd [deg]':0*t+5,'T [deg]':np.where(t>50,364.,5)}),[{'kind':'track','signal':'T','ref':'T_cmd','abs':5}])
H('motor angle turned a whole turn',csv('n6',t,**{'Motor_cmd [deg]':0*t+5,'Motor angle [deg]':np.where(t>50,364.,5)}),[{'kind':'track','signal':'Motor angle','ref':'Motor_cmd','abs':5}])
H('yaw rate, 360 off',csv('n7',t,**{'yaw_rate_cmd [deg/s]':0*t,'yaw_rate [deg/s]':np.where(t>50,359.,0)}),[{'kind':'track','signal':'yaw_rate','ref':'yaw_rate_cmd','abs':5}])
u=0*t+1.099; y=u.copy(); y[500]=u[500]+.02204
H('pct edge: words alike?',csv('n8',t,u=u,y=y),[{'kind':'track','signal':'y','ref':'u','pct':2}])
u=0*t+101.; y=u.copy(); y[500]+=2.0204
H('pct edge 2',csv('n9',t,u=u,y=y),[{'kind':'track','signal':'y','ref':'u','pct':2}]); H('he',D+'n9.csv',[{'kind':'track','signal':'y','ref':'u','pct':2}],'he')
