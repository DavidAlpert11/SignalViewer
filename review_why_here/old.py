# no signal chosen: same answers on main and the branch
import sys,os,json,io,contextlib,hashlib
R=sys.argv[1]; sys.path.insert(0,R+'/backend')
from signalviewer import cli
E_='/home/user/SignalViewer/examples/'
for f,a,b in (('investigate/heavy_payload.csv',38,39.3),('bench/pump_run_07.parquet',29.5,32),('run_013.csv',7,8),('nav_fault/fault.csv',14,15),('simulation/process_plant.h5',598,604),('copter_flight.bin',60,62)):
  for x in ([],['--json']):
    o=io.StringIO()
    with contextlib.redirect_stdout(o),contextlib.redirect_stderr(o): c=cli.main(['changed',E_+f,'--from',str(a),'--to',str(b),*x])
    print(f,x,c,len(o.getvalue()),hashlib.md5(o.getvalue().encode()).hexdigest()[:10])
