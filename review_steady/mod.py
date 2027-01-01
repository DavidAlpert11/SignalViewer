import sys,os,tempfile; v=sys.argv[1]; sys.path.insert(0,v+"/backend"); from svcore.launch import outside,processes,basics
d=tempfile.mkdtemp(); open(d+"/run.sh","w").write("#!/bin/bash\nmodule load matlab && echo RUN DONE\n"); os.chmod(d+"/run.sh",0o755)
outside.BEFORE.append(lambda:None)
c=processes._run_process(["./run.sh"],d,d+"/submit.log",d,"r1",None); print(v,"exit",c); print(open(d+"/submit.log").read())
c=processes._run_process(["matlabb","-batch","x"],d,d+"/s2.log",d,"r2",None); print(v,"exit",c); print(open(d+"/s2.log").read(), "| last said:",repr(processes._last_said(basics.run_log(d,"r2"))))
