import pandas as pd, numpy as np
R="/home/user/SignalViewer/examples/"
INK="#0f1822"; MUT="#5a6979"; OLD="#a9b4c0"; NOW="#1f6fc4"; LINE="#dde3ea"; BAD="#b3262e"; OK="#177245"; AMB="#945d0b"
CSS="""@font-face{font-family:P;font-weight:400;src:url(f/s400.woff2)}@font-face{font-family:P;font-weight:500;src:url(f/s500.woff2)}@font-face{font-family:P;font-weight:600;src:url(f/s600.woff2)}@font-face{font-family:M;src:url(f/m400.woff2)}
*{box-sizing:border-box}body{margin:0;width:1440px;height:900px;overflow:hidden;background:#eef1f5;color:#1f2a36;font:400 14px/1.45 P,sans-serif}
.top{height:44px;display:flex;align-items:center;gap:18px;padding:0 16px;background:#fbfcfd;border-bottom:1px solid #dde3ea}.top b{font-weight:600;color:#0f1822}
.areas{display:flex;gap:18px;margin-left:14px}.areas span{color:#5a6979;padding:11px 0;border-bottom:2px solid transparent}.areas .on{color:#0f1822;font-weight:500;border-color:#0f1822}
.sp{flex:1}.srch{width:300px;color:#5a6979;background:#eef1f5;border-radius:7px;padding:5px 12px;display:flex;justify-content:space-between}
.rail{position:absolute;left:0;top:44px;bottom:0;width:64px;background:#fbfcfd;border-right:1px solid #dde3ea;text-align:center;font-size:12px;color:#5a6979}.rail div{padding:13px 0}.rail .on{color:#0f1822;font-weight:600}
.main{position:absolute;left:64px;top:44px;right:0;bottom:0;padding:22px 32px}
.kick{color:#5a6979;font-size:13px}h1{font:600 26px/1.25 P;color:#0f1822;margin:3px 0 5px;letter-spacing:-.01em}.sub{max-width:900px;font-size:15px}
.act{position:absolute;right:32px;top:30px;display:flex;gap:14px;align-items:center}.pri{background:#0f1822;color:#fff;border-radius:8px;padding:9px 16px;font-weight:500}.lnk{text-decoration:underline;text-underline-offset:3px;color:#0f1822}
.card{background:#fff;border:1px solid #dde3ea;border-radius:10px;margin-top:14px;padding:10px 0 4px}
.foot{margin-top:12px;color:#5a6979;font-size:13px;display:flex;gap:28px}.foot b{color:#1f2a36;font-weight:500}
svg text{font-family:P;font-size:12.5px;fill:#5a6979}svg .n{font-family:M;font-size:11.5px}svg .h{font-weight:600;font-size:14px;fill:#0f1822}svg .i{fill:#1f2a36}
.note{position:absolute;right:14px;bottom:8px;font-size:11px;color:#8a98aa}"""
def page(fn,rail,kick,h,sub,act,body,foot,area="Recordings"):
    r="".join(f"<div class='{'on' if x==rail else ''}'>{x}</div>" for x in("Data","Compare","Investigate","Checks"))
    a="".join(f"<span class='{'on' if x==area else ''}'>{x}</span>" for x in("Recordings","Sweeps","Report"))
    open(fn,"w").write(f"<!doctype html><meta charset=utf-8><style>{CSS}</style><div class=top><b>Signal Viewer</b><div class=areas>{a}</div><div class=sp></div><div class=srch><span>Search</span><span>Ctrl+K</span></div><span>File</span><span>Settings</span><span>Help</span></div><div class=rail>{r}</div><div class=main><div class=kick>{kick}</div><h1>{h}</h1><div class=sub>{sub}</div><div class=act>{act}</div>{body}<div class=foot>{foot}</div></div><div class=note>sketch, real data from examples/</div>")
def path(t,y,X,Y,w=1.6,c=NOW,op=1,n=600):
    t=np.asarray(t,float);y=np.asarray(y,float)
    if len(t)>2*n:
        pts=[]
        for k in np.array_split(np.arange(len(t)),n):
            i,j=sorted((k[y[k].argmin()],k[y[k].argmax()])); pts+=[(t[i],y[i]),(t[j],y[j])]
    else: pts=list(zip(t,y))
    return f"<path fill=none stroke='{c}' stroke-width={w} stroke-opacity={op} stroke-linejoin=round d='M"+"L".join(f"{X(a):.1f} {Y(b):.1f}" for a,b in pts)+"'/>"
sc=lambda a,b,p,q:(lambda v:p+(v-a)/(b-a)*(q-p))
T=lambda x,y,s,c="",a="start",f="":f"<text x={x} y={y} class='{c}' text-anchor={a} {'style=fill:'+f if f else ''}>{s}</text>"
L=lambda x,y,u,v,c=LINE,w=1,d="":f"<line x1={x} y1={y} x2={u} y2={v} stroke='{c}' stroke-width={w} stroke-dasharray='{d}'/>"

# 1 gone
o=pd.read_csv(R+"investigate/heavy_payload.csv");n=pd.read_csv(R+"investigate/heavy_payload_new_props.csv")
for d in(o,n): d["E"]=(d.Roll-d.DesRoll).abs()
s="<svg width=1312 height=560>"; on=[38.02,63.04,91.03]; x0=230;cw=345
rows=[("Wind","came before it last time",0,13,20,130),("Motor3","stopped at 2000 last time",1400,2080,190,130),("Roll","distance from its command",0,18,360,160)]
for r,(nm,cap,a,b,y0,h) in enumerate(rows):
    col={"Roll":"E"}.get(nm,nm); Y=sc(a,b,y0+h,y0)
    s+=T(24,y0+h/2-6,nm,"h")+T(24,y0+h/2+13,cap)
    for k,g in enumerate(on):
        X=sc(-1,2,x0+k*(cw+14),x0+k*(cw+14)+cw)
        s+=L(X(-1),y0+h,X(2),y0+h)
        for d,c,w in((o,OLD,2.4),(n,NOW,1.8)):
            q=(d.Time>g-1)&(d.Time<g+2); s+=path(d.Time[q]-g,d[col][q],X,Y,w,c)
            m=d[col][q].max(); txt=f"{m:.1f}" if col!="Motor3" else f"{m:.0f}"
            if d is o: s+=T(X(1.35),Y(m)+(14 if col!='E' else 14),txt,"n","start","#6d7a88")
            else: s+=T(X(1.35),Y(m)-(2 if col=='Wind' else 6 if col=="E" else -34),txt,"n","start",NOW)
        if nm=="Motor3": s+=L(X(-1),Y(2000),X(2),Y(2000),"#c3ccd7",1,"4 3")
        if r==0: s+=T(X(-1),y0-4,f"{('First','Second','Third')[k]} gust, {g:.0f} s","i")
        if r==2: 
            for v in(0,1): s+=T(X(v),y0+h+17,f"+{v} s" if v else "gust","n","middle")
s+="</svg>"
page("1_gone.html","Checks","heavy_payload_new_props.csv, after heavy_payload.csv","Gone. Roll held its command in all 3 gusts",
 "Last run it left the command 3 times, by up to 16.3. This run: at most 1.3, its usual scatter. It was put to the test: the same gusts came, a little stronger (11.3 against 10.5).",
 "<span class=lnk>Put in the report</span><span class=pri>Keep as a check</span>",f"<div class=card>{s}</div>",
 f"<span><b style='color:{NOW}'>this run</b> &nbsp; <b style='color:#6d7a88'>last run</b></span><span><b>Still there:</b> nothing</span><span><b>New:</b> nothing</span><span><b>Also different:</b> Motor1, Motor2 and Motor4 run 230 lower</span>")

# 2 spread
s="<svg width=1312 height=600>"; rows=[("Wind",38.02,"First. 0.42 s before Roll","3 of 3 jumps, and never without one"),("Vibe_Z",38.16,"0.14 s after Wind","3 of 3, and never without one"),("Motor3",38.26,"Stops at 2000 and stays there","3 of 3, and never without one"),("Roll",38.44,"Leaves its command, by 16.1","the jump you asked about")]
X=sc(37.6,39.6,210,960); px=py=None; h=112
for i,(nm,t0,cap,rec) in enumerate(rows):
    y0=22+i*140; q=(o.Time>37.6)&(o.Time<39.6); v=o[nm][q]; lo,hi=v.min(),v.max(); Y=sc(lo-.06*(hi-lo),hi+.06*(hi-lo),y0+h,y0)
    s+=L(210,y0+h,960,y0+h)+T(24,y0+50,nm,"h")+T(24,y0+70,f"{t0:.2f} s","n")
    for g in(25.02,53.02): 
        qq=(o.Time>37.6+g)&(o.Time<39.6+g); s+=path(o.Time[qq]-g,o[nm][qq],X,Y,1.2,OLD,.75)
    if nm=="Roll": s+=path(o.Time[q],o.DesRoll[q],X,Y,1.4,MUT)
    s+=path(o.Time[q],v,X,Y,2.2,NOW if nm!="Roll" else BAD)
    x=X(t0); s+=(L(px,py,x,y0,AMB,2) if px else "")+L(x,y0,x,y0+h,AMB,2)+f"<circle cx={x} cy={y0} r=4 fill='{AMB}'/>"; px,py=x,y0+h
    s+=T(990,y0+50,cap,"h")+T(990,y0+70,rec)
for t in(38,38.5,39,39.5): s+=T(X(t),592,f"{t:g} s","n","middle")
s+="</svg>"
page("2_spread.html","Investigate","heavy_payload.csv, Roll at 38.4 s: why did it jump here?","Wind, then vibration, then Motor3 stopped at 2000. Then Roll left",
 "The same order at all 3 jumps in this recording. It came before, every time: that is not yet proof that it did it.",
 "<span class=lnk>Where else</span><span class=pri>Keep as a check</span>",f"<div class=card>{s}</div>",
 f"<span><b style='color:{NOW}'>this jump</b> &nbsp; <b style='color:#6d7a88'>the other two</b></span><span><b>Moved with it:</b> Battery_V, Motor1</span><span><b>Did not change:</b> 5 signals</span><span class=lnk>How this was worked out</span>")

# 3 answer on the plot
d=pd.read_csv(R+"homework/step_measured.csv"); s="<svg width=1312 height=600>"; X=sc(0,5,60,1290);Y=sc(-.1,1.3,560,20)
s+=f"<rect x={X(1)} y={Y(1.02)} width={X(5)-X(1)} height={Y(.98)-Y(1.02)} fill='#177245' fill-opacity=.10 />"
for v in(0,.5,1): s+=L(60,Y(v),1290,Y(v))+T(50,Y(v)+4,f"{v:g}","n","end")
for t in range(6): s+=T(X(t),582,f"{t} s" if t<5 else "5","n","middle")
s+=path(d.time,d.u,X,Y,1.4,OLD)+T(X(.62),Y(1)-8,"u, command")
s+=L(X(1),Y(1.1),X(2.35),Y(1.1),BAD,1.4,"5 4")+T(X(1)-8,Y(1.1)+4,"limit 10 %","","end",BAD)
q=(d.y>1.1)&(d.time<2.3); X_=X; pts=" ".join(f"{X(a):.1f},{Y(b):.1f}" for a,b in zip(d.time[q],d.y[q])); s+=f"<polygon points='{pts}' fill='{BAD}' fill-opacity=.18 />"
s+=path(d.time,d.y,X,Y,2.2,NOW)+T(X(4.55),Y(1)-14,"y, response","i","start",NOW)
s+=L(X(1.74),Y(1.202),X(1.74),Y(1),BAD,1.6)+T(X(1.74),Y(1.202)-12,"Overshoots by 20.2 %","h","middle",BAD)
yb=Y(.72); s+=L(X(1),yb,X(2.73),yb,BAD,1.6)+L(X(1),yb-6,X(1),yb+6,BAD,1.6)+L(X(2.73),yb-6,X(2.73),Y(.98),BAD,1.6)+L(X(2.5),yb-9,X(2.5),yb+9,INK,1.6)
s+=T(X(2.79),yb+5,"Settles after 1.73 s","h","start",BAD)+T(X(2.5),yb+26,"limit 1.5 s","","middle")+T(X(4.99),Y(.98)+16,"settled: within 2 %","","end",OK)
s+="</svg>"
page("3_answer_on_the_plot.html","Checks","step_measured.csv against checks.json","It overshoots by 20.2 %, and settles 0.23 s too late",
 "2 of 4 requirements are not met. Met: rises in 0.31 s (at most 0.4), steady error 0.005 (at most 0.02).",
 "<span class=lnk>Put in the report</span><span class=pri>Next: compare with a run</span>",f"<div class=card>{s}</div>","<span>Every sample shown</span>")

# 4 compare, after
a=pd.read_csv(R+"param_change/pump_kt050.csv");b=pd.read_csv(R+"param_change/pump_kt055.csv"); tc=a.columns[0]; print(a.columns.tolist())
get=lambda d,k:d[[c for c in d.columns if c.startswith(k)][0]]
s="<svg width=1312 height=610>"; X=sc(0,40,210,1140); px=None
rows=[("motor.torque",3.0,"3.0 s"),("shaft.speed",3.4,"2.5 to 4.2 s"),("pump.flow",4.02,"3.1 to 4.9 s"),("line.pressure",None,"after it"),("tank.level",None,"after it")]
for i,(nm,t0,cap) in enumerate(rows):
    y0=18+i*116;h=92; va,vb=get(a,nm),get(b,nm); lo,hi=min(va.min(),vb.min()),max(va.max(),vb.max()); Y=sc(lo,hi*1.03,y0+h,y0)
    s+=L(210,y0+h,1140,y0+h)+T(24,y0+42,nm,"h")+T(24,y0+61,("parts at " if i==0 else "parts ")+cap)
    s+=path(a[tc],va,X,Y,2.4,OLD)+path(b[tc],vb,X,Y,1.9,NOW)
    k=(a[tc]>26)&(a[tc]<30); r=(vb[k].mean()/va[k].mean()-1)*100
    s+=T(1156,y0+42,f"{r:+.0f} %".replace("-","−"),"h")+T(1156,y0+61,"at 26 to 30 s")
    if i==0: s+=L(X(3),y0-6,X(3),y0+h,AMB,2)
for t in range(0,41,10): s+=T(X(t),606,f"{t} s","n","middle")
s+="</svg>"
page("4_compare_after.html","Compare","pump_kt055.csv against pump_kt050.csv","One input differs: param.kt, 0.055 instead of 0.050",
 "Torque went up at once, at 3.0 s. Speed, flow, pressure and level followed.",
 "<span class=lnk>Put in the report</span><span class=pri>Set a tolerance</span>",f"<div class=card>{s}</div>",
 f"<span><b style='color:{NOW}'>B, pump_kt055</b> &nbsp; <b style='color:#6d7a88'>A, pump_kt050</b></span><span><b>The same in both:</b> cmd.current, supply.voltage, ambient.temp</span><span class=lnk>How this was worked out</span>")
