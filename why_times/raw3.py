from base import *
def p(f,n,a,b,mx=34):
    t,y=sig(f,n); i,j=np.searchsorted(t,[a-1e-9,b+1e-9]); st=max(1,-(-(j-i)//mx)); print(f'  {n:16s}',' '.join(f'{u:.6g}:{v:.6g}' for u,v in zip(t[i:j:st],y[i:j:st])))
print('30');[p('bridge_inspection/sim_run.csv',n,12.5,14) for n in ('6dof.vel.n','6dof.vel.d','gdn.speed_cmd','gdn.speed','mode')]
print('158');[p('uav_flight.csv',n,26.5,28) for n in ('GPS.Alt [m]','Battery [V]' if 'Battery [V]' in A else 'ATT.Pitch [deg]')]
print('1159');[p('uav_flight_windy.csv',n,38.8,40.4) for n in ('GPS.Alt [m]','ATT.Pitch [deg]')]
print('1025');[p('bridge_inspection/montecarlo/mc_12.csv',n,139,142.4) for n in ('wp.lat','ins.lat','6dof.lat')] if 0 else [p('bridge_inspection/montecarlo/mc_12.csv',n,139,142.4) for n in ('wp.lat','ins.lat')]
t,y=sig('bridge_inspection/montecarlo/mc_12.csv','ins.lat'); m=(t>=138.6)&(t<=142); print('   lat-32.4 in 1e-6 deg',[(round(float(a),1),round(float((b-32.4)*1e6),2)) for a,b in zip(t[m],y[m])])
t,y=sig('bridge_inspection/sim_run.csv','6dof.lat'); m=(t>=139.6)&(t<=141.2); print('   6dof.lat sim_run',[(round(float(a),1),round(float((b-32.4)*1e6),2)) for a,b in zip(t[m],y[m])])
print('85');[p('gps_nmea/city_drive.nmea',n,40,110) for n in ('GSA.hdop','GGA.hdop','GGA.fix')]
print('1126');p('run_014.csv','Throttle [%]',1,9); p('run_014.csv','Throttle [%]',2.8,5.4,40)
print('1161');p('uav_flight_windy.csv','GroundSpeed [m/s]',20,64,40)
print('160');p('uav_flight_windy.csv','ATT.Pitch [deg]',572,590,40)
print('1140');[p('simulation/cruise_sim.csv',n,8.5,10.6,44) for n in ('speed [m/s]','speed_cmd [m/s]')]
print('76');p('gnc_split/nominal_guidance.csv','gdn.speed',18,21.4)
print('copter roll')
for x in (34.372,60.732,152.212,177.412,202.972,207.092,44.412,80.972): p('copter_flight.bin','ATT.Roll [deg]',x-.24,x+.2); p('copter_flight.bin','ATT.DesRoll [deg]',x-.24,x+.2)
