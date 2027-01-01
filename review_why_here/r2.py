from real import *
P7,P8='bench/pump_run_07.parquet','bench/pump_run_08.parquet'
for a,b in ((29.5,30.5),(29,31),(28,33),(25,35),(20,40),(10,50)):
  for n in ('RPM','Flow [[]l/min]','Phase'): cmd(P7,a,b,n)
for a,b in ((29.5,30.5),(29,31),(25,35),(10,50)):
  for n in ('RPM','Flow [[]l/min]','Phase'): cmd(P8,a,b,n)
