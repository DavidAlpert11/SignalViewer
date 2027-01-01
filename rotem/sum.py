import re,collections,sys
t=collections.Counter();rows=[]
for l in open(sys.argv[1]):
    m=re.match(r'([0-9.]+)s (\w+)\s+(\S+)',l)
    if m: t[m[2]]+=float(m[1]); rows.append((float(m[1]),m[2],m[3]))
print({k:round(v,1) for k,v in t.items()}, 'sum', round(sum(t.values()),1))
su=sorted([r for r in rows if r[1]=='setup'],reverse=True)
print('top setups',[(r[0],r[2].split('::')[-1][:30]) for r in su[:5]])
if su: print('setup median',su[len(su)//2][0], 'n',len(su))
