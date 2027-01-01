from cause import *
print('#######')
def nt(g,a,c,tag):
    for k in range(len(g)):
        log.clear(); g._fits.pop(k,None); x=g.fit(k)
        if (x and a<=x.t<=c) or a<=g.at[k]<=c: print('  ',tag,'k',k,'first..last',g.first[k],g.last[k],'at %.5g'%g.at[k],'win',g.win[k],'upfor',g.up_for[k],'rough %.3g'%g.rough[k],None if x is None else f'{x.kind} t{x.t:.5g} [{x.lo:.5g},{x.hi:.5g}] size {x.size:.4g}',log)
nt(F('gnc_split/faults_control.csv','ctrl.q_cmd'),19.5,21,'q_cmd')
nt(F('gnc_split/faults_control.csv','ctrl.q'),19.5,21,'q')
nt(F('gnc_split/nominal_sensors.csv','imu.acc_z'),19.5,21,'acc_z')
nt(F('nav_fault/ref.csv','nav.q [deg/s]'),5.6,6.3,'nav.q')
nt(F('nav_fault/ref.csv','true.q [deg/s]'),5.6,6.3,'true.q')
t,y=sig('bridge_inspection/field_test.csv','act.motor2'); print(y[2050:2062], J._returns(y,2056,2057),J._returns(y,2056,2058))
print('B')
def od(f,a,b,c,d):
    g,h=F(f,a),F(f,b)
    xs=[x for x in map(g.fit,range(len(g))) if x and c<=x.t<=d]; ys=[x for x in map(h.fit,range(len(h))) if x and c<=x.t<=d]
    for p in xs:
        for s in ys: print('  ',a,(round(p.lo,4),round(p.hi,4)),b,(round(s.lo,4),round(s.hi,4)),H.order(p,s,g.step,h.step),'p.hi<=s.lo',p.hi<=s.lo, 'diff',p.hi-s.lo)
od('sim_vs_flight/sim_attitude_doublets.mat','RATE.PDes','ATT.DesPitch',66.4,66.6)
od('uav_flight.csv','ATT.Pitch [deg]','GPS.Alt [m]',27.3,27.8)
od('bench/pump_run_08.parquet','Phase','RPM_cmd',559.9,560.1)
od('homework/step_sim.mat','u','y',.9,1.1)
od('bridge_inspection/montecarlo/mc_01.csv','mode','6dof.alt',392,394)
od('sim_vs_flight/flight_attitude_doublets.bin','ATT.DesPitch [deg]','RATE.PDes [deg/s]',182,182.3)
r=A['132']['answer']
for G in H.GROUPS:
    for x in r[G]: print('132',G,x['name'],round(x['change']['t'],3),'line',x.get('line'),'also',[(round(z['t'],3),round(z['size'],1),z['group']) for z in x['also']])
# how many of the 40 steps hang on a gap of at most one sample
