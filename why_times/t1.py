from base import *
import sys
def p(f,n,a,b,mx=26):
    t,y=sig(f,n); i,j=np.searchsorted(t,[a-1e-9,b+1e-9]); st=max(1,-(-(j-i)//mx))
    print(f'  {n:16s}',' '.join(f'{u:.6g}:{v:.6g}' for u,v in zip(t[i:j:st],y[i:j:st])))
print('110');[p('nav_fault/ref.csv',n,5.7,6.16) for n in ('ctrl.pitch_cmd [deg]','ctrl.limited','ctrl.elevator [deg]','nav.q [deg/s]')]
print('111');[p('nav_fault/ref.csv',n,1.9,2.2) for n in ('ctrl.pitch_cmd [deg]','ctrl.limited','nav.pitch [deg]','true.qw')]
print('107');[p('nav_fault/fault.csv',n,33,36.3) for n in ('air.speed [m/s]','true.pitch [deg]','imu.q [deg/s]','true.qx','true.qy','imu.p [deg/s]')]
print('158');[p('uav_flight.csv',n,26.9,28.3) for n in ('ATT.Pitch [deg]','GPS.Alt [m]')]
print('135');[p('sim_vs_flight/sim_attitude_doublets.mat',n,66.45,66.56) for n in ('RATE.PDes','ATT.DesPitch')]
print('137');[p('sim_vs_flight/sim_attitude_doublets.mat',n,30.45,30.58) for n in ('RATE.RDes','ATT.DesRoll','ATT.Roll')]
print('16');[p('bench/pump_run_08.parquet',n,559.9,560.1) for n in ('Phase','RPM_cmd')]
print('17');[p('bench/pump_run_08.parquet',n,29.9,30.1) for n in ('Phase','RPM_cmd')]
print('21');[p('bridge_inspection/field_test.csv',n,0,2) for n in ('truth.att.roll','truth.vel.d','gdn.speed','truth.alt')]
print('54');[p('gnc_end_to_end/mission_run.csv',n,138.6,141.4,30) for n in ('ins.vel.n','ins.att.yaw','mode','6dof.vel.n')] if 0 else [p('gnc_end_to_end/mission_run.csv',n,138.6,141.4,30) for n in ('ins.vel.n','ins.att.yaw','mode')]
print('65');[p('gnc_split/faults_nav.csv',n,139,141.4) for n in ('ins.att.roll','ins.att.yaw')]
print('22 at 10Hz');[p('bridge_inspection/sim_run.csv',n,392,394) for n in ('mode','6dof.alt','6dof.vel.d')]
print('22 mc');[p('bridge_inspection/montecarlo/mc_01.csv',n,391.6,394) for n in ('mode','6dof.alt','6dof.vel.d')]
