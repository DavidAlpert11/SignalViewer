from base import *
def F(f,n,w=1.0): t,y=sig(f,n); return J.find(t,y,False,w)
log=[]
ob,ol,ow=J._begins,J._still,J._widened
def b(*a,**k):
    r=ob(*a,**k); log.append(('_begins',None if r is None else tuple(round(float(x),3) for x in r))); return r
def s(*a,**k):
    r=ol(*a,**k); log.append(('_still',None if r is None else (r[0],round(r[1],3)))); return r
def w(*a,**k):
    r=ow(*a,**k); log.append(('_widened',tuple(round(float(x),3) for x in r))); return r
J._begins,J._still,J._widened=b,s,w
def near(g,a,b,tag=''):
    for k in range(len(g)):
        if a<=g.at[k]<=b:
            log.clear(); x=g.fit(k)
            print(f'  {tag} k{k} win{g.win[k]} at{g.at[k]:.4g}', 'None' if x is None else f'{x.kind} t{x.t:.5g} [{x.lo:.5g},{x.hi:.5g}] size {x.size:.4g} noise {g.noise:.2g}', log)
print('A'); 
for f,ns,a,c in (('gnc_split/faults_control.csv',['ctrl.q_cmd','ctrl.pitch_cmd'],19.5,21),('gnc_split/nominal_sensors.csv',['imu.acc_x','imu.gyro_y','imu.acc_z'],19,21),('bridge_inspection/field_test.csv',['mix.roll','act.motor2','ctrl.pitch_cmd'],205,206.3)):
    for n in ns: near(F(f,n),a,c,n)
print('C')
t,y=sig('bridge_inspection/sim_run.csv','ins.vel.d'); t,z=sig('bridge_inspection/sim_run.csv','6dof.vel.d')
near(J.find(t,y),7,14,'29 ins.vel.d'); near(J.find(t,z),7,14,'29 6dof'); 
e=y-z; i=(t>5)&(t<13); print('   error ins-6dof 5..13 s:',np.round(e[i][::8],3))
# the slow part of the error taken away
k=np.ones(21)/21; slow=np.convolve(np.pad(e,10,'edge'),k,'valid'); near(J.find(t,y-slow),7,14,'29 slow error removed')
t,q=sig('nav_fault/ref.csv','nav.q [deg/s]'); near(J.find(t,q),5.5,6.6,'110 nav.q')
q2=q.copy(); m=(t>5)&(t<=6.0); q2[m]=0; near(J.find(t,q2),5.5,6.6,'110 level before')
rng=np.random.default_rng(1); near(J.find(t,q+rng.normal(0,.03,len(q))),5.5,6.6,'110 + noise .03')
near(F('gnc_end_to_end/mission_run.csv','ins.vel.n'),138,142,'54 vel.n')
near(F('gnc_split/nominal_guidance.csv','gdn.speed'),17,22,'76 gdn.speed')
print('D')
for f,n,a,c in (('gnc_split/faults_nav.csv','ins.att.roll',138,142),('gnc_split/faults_nav.csv','ins.att.yaw',138,142),('nav_fault/ref.csv','true.qw',1.5,3),('nav_fault/ref.csv','nav.pitch [deg]',1.5,3),('nav_fault/ref.csv','ctrl.limited',1.5,3),('nav_fault/fault.csv','true.qx',33,37),('nav_fault/fault.csv','true.pitch [deg]',33,37),('bridge_inspection/field_test.csv','truth.alt',0,3),('bridge_inspection/field_test.csv','truth.vel.d',0,3)): near(F(f,n),a,c,n)
