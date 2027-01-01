from base import *
from svcore.launch import told
flag=SC+'/ended_flag'; 
if os.path.exists(flag): os.unlink(flag)
jobs.set_told(command=f"touch {flag}")
print([ (e['action'],e.get('how')) for e in jobs.entries()]); time.sleep(3); print('user command at study end ran:',os.path.exists(flag))
