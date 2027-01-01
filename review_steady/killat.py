# manager SIGKILLed at random moments while it starts runs one after another: is anything left that never had its answer / sleeps?
import subprocess,sys,time,random,os,tempfile,signal
left=0
for i in range(40):
    d=tempfile.mkdtemp(); m=subprocess.Popen([sys.executable,"-c",f"""
import sys; sys.path.insert(0,'v3/backend')
from svcore.launch import outside
outside.BEFORE.append(lambda:None); print('up',flush=True)
while 1: outside.start(['true','{d}'],'{d}',tree=True).wait()"""],stdout=subprocess.PIPE,start_new_session=True)
    m.stdout.readline(); time.sleep(random.random()*.05); m.kill(); m.wait(); time.sleep(.15)
    o=subprocess.run(["ps","-eo","pid,stat,args"],capture_output=True,text=True).stdout
    left+=sum(d in l and "outside" not in l for l in o.splitlines())
print("left after 40 kills:",left)
