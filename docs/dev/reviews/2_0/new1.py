from lib import *
body='''
import json
c=os.path.join(here,"cache_%s.json"%per)
if os.path.exists(c): res=json.load(open(c))
else:
    res={"miss":10*v["kt"]+v["kp"]}; json.dump(res,open(c,"w"))
'''
Q=[dict(kt=1,kp=5,q=1),dict(kt=3,kp=6,q=2)]
p=study('next',body,Q); why(p)
d=json.load(open(p)); print('numbers_used',d.get('numbers_used'))
loop.run_round(S.load(p),manual={"sets":[dict(kt=7,kp=1,q=1),dict(kt=8,kp=1,q=1),dict(kt=9,kp=1,q=1)]})
s=S.load(p); print([ (S.run_index(x),x.values) for x in s.history[-1].proposals])
import pandas as pd
print(pd.read_csv(os.path.dirname(p)+'/next/round_2/collected_T1.csv')[['kt','kp','miss']])
