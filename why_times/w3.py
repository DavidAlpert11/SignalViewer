from base import *
# W3 by the yardstick of 38 (the start without noise), 518 px for the curves
def win(k):
    r=A[str(k)]['answer']; rs=rows(k); at=r['jump']['t']; h=(r['stretch'][1]-r['stretch'][0])/2
    lo=min(c['lo'] for _,c,_ in rs)-at; hi=max(max(c['hi'],c['t']+c['rise']) for _,c,_ in rs)-at; m=.3*(hi-lo); return max(hi+m,h)-min(lo-m,-h)
for k,n,tr in ((38,'CTUN.BAlt [m]',197.304),(104,'Vibe_Z',91.1),(105,'Vibe_Z',92.15),(106,'Vibe_Z',91.1),(133,'ATT.Roll [deg]',146.225),(132,'ATT.Pitch [deg]',181.425)):
    c=[c for m,c,_ in rows(k) if m==n][0]; print(k,n,'mark',round(c['t'],3),'band',round(c['lo'],3),round(c['hi'],3),'true',tr,'off px',round(abs(c['t']-tr)/win(k)*518,1),'outside' if not c['lo']<=tr<=c['hi'] else 'inside')
