from base import *
from svcore.launch import told
import inspect
e={"id":"x-beside","study":"/x/motor.svstudy.json","name":"motor","action":"why","how":"died","sent":8,"done":3,"ended_at":time.time(),"began":time.time()-60}
for l in ('en','he'): print(told.words(e,l))
import glob
n=0
for f in glob.glob('/home/user/sv-1651/**/*.svstudy.json',recursive=True):
    try: s=S.load(f); n+=1; assert W.answers(s)==[] and W.status(s) is None
    except Exception as x: print('FAIL',f,x)
print('old studies open',n)
