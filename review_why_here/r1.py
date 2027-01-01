from real import *
import signalviewer as sv
o=sv.load(E_+'bench/pump_run_07.parquet')
for n in o.signals:
    t,y=o.signal(n); i=np.searchsorted(t,[28.5,29,29.5,29.9,30,30.1,30.3,31,32,34,38]); print(n,[round(float(np.mean(y[k:k+5])),2) for k in i])
t,y=o.signal('MotorTemp [°C]'); i=np.searchsorted(t,[555,559,559.96,560,560.04,560.1,561,565]); print('temp',y[i])
P7='bench/pump_run_07.parquet'
for n in ('RPM','Flow [[]l/min]','Current [[]A]','Phase'): cmd(P7,29.5,32,n)
cmd(P7,29.5,45,'RPM')
cmd(P7,559,561,'Pressure [[]bar]'); cmd(P7,559,561,'MotorTemp*'); cmd(P7,411.5,413,'Pressure [[]bar]')
cmd('bench/pump_run_08.parquet',29,31,'Flow [[]l/min]'); cmd('bench/pump_run_08.parquet',411.5,413,'Pressure [[]bar]')
