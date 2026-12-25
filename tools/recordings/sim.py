"""Small 6-DOF-like simulations with one planted fault each (deterministic). SI, radians, NED. Used by make.py."""
import math, numpy as np
G = 9.80665; QF = .70
R = 6378137.0
def lla(n, e, lat0, lon0):
    return lat0 + np.degrees(np.asarray(n) / R), lon0 + np.degrees(np.asarray(e) / (R * math.cos(math.radians(lat0))))
def dcm(ph, th, ps):   # body -> NED
    cf, sf, ct, st, cp, sp = math.cos(ph), math.sin(ph), math.cos(th), math.sin(th), math.cos(ps), math.sin(ps)
    return ((ct*cp, sf*st*cp-cf*sp, cf*st*cp+sf*sp), (ct*sp, sf*st*sp+cf*cp, cf*st*sp-sf*cp), (-st, sf*ct, cf*ct))
clip = lambda x, a, b: a if x < a else b if x > b else x
wrap = lambda a: (a + math.pi) % (2*math.pi) - math.pi
def fixed_wing(wps, T=220.0, dt=0.005, seed=1, V=22.0, h0=60.0, target=None, fault=None, wind=(2.0, -1.5), log=4):
    """fault: ("ail_stuck", t0, t1) ("engine", t0) ("ele_rate", t0) ("course_stuck", t0, t1) ("roll_bias", t0)"""
    rng = np.random.default_rng(seed)
    m, Ix, Iy, Iz, S, b, c, rho = 13.5, 1.25, 1.65, 2.7, .95, 3.1, .31, 1.2
    n = e = 0.0; d = -h0; u, v, w = V, 0.0, 0.8; ph, th = 0.0, 0.04; ps = math.atan2(wps[0][1], wps[0][0])
    p = q = r = 0.0; ip = iq = ih = iv = 0.0; act = [0.0, -0.05, 0.0, .45]; k = 0; out = []
    gu = gv = gw = 0.0; prev = (0.0, 0.0); gone = False; fk = fault[0] if fault else ""; f0 = fault[1] if fault else 9e9; f1 = fault[2] if fault and len(fault) > 2 else 9e9
    chold = 0.0
    for i in range(int(T/dt)):
        t = i*dt
        gu += -gu*dt/2 + .35*math.sqrt(dt)*rng.standard_normal(); gv += -gv*dt/2 + .35*math.sqrt(dt)*rng.standard_normal(); gw += -gw*dt/2 + .2*math.sqrt(dt)*rng.standard_normal()
        C = dcm(ph, th, ps); wn, we, wd = wind[0]+gu, wind[1]+gv, gw
        ua = u - (C[0][0]*wn+C[1][0]*we+C[2][0]*wd); va = v - (C[0][1]*wn+C[1][1]*we+C[2][1]*wd); wa = w - (C[0][2]*wn+C[1][2]*we+C[2][2]*wd)
        Va = math.sqrt(ua*ua+va*va+wa*wa); al = math.atan2(wa, ua); be = math.asin(clip(va/max(Va, 1), -1, 1))
        vn, ve, vd = (sum(C[j][x]*y for x, y in enumerate((u, v, w))) for j in range(3))
        gs = math.hypot(vn, ve); chi = math.atan2(ve, vn); h = -d
        # guidance: L1-like course to the leg, altitude, speed
        W = wps[k]; dn, de = W[0]-n, W[1]-e; dist = math.hypot(dn, de)
        if dist < 45 and k < len(wps)-1: prev = (W[0], W[1]); k += 1; W = wps[k]; dn, de = W[0]-n, W[1]-e; dist = math.hypot(dn, de)
        leg = math.atan2(W[1]-prev[1], W[0]-prev[0]); xt = -(n-prev[0])*math.sin(leg)+(e-prev[1])*math.cos(leg)
        cc = leg - math.atan(xt/60.0) if dist > 60 else math.atan2(de, dn)
        if fk == "course_stuck" and f0 <= t < f1: cc = chold
        else: chold = cc
        hc = W[2]; Vc = W[3] if len(W) > 3 else V
        err = wrap(cc-chi); ayc = clip(1.1*err*gs/2.2, -6, 6); phc = clip(math.atan(ayc/G), -.6, .6)
        eh = clip(hc-h, -8, 8); ih = clip(ih+eh*dt*.0022, -.15, .15); hdc = clip(.45*eh, -2.5, 2.5)
        thc = clip(.045*(hdc+vd)+.03*0+ih+.05+hdc/22+.10*(1/math.cos(ph)-1), -.35, .35)
        ev = Vc-Va; iv = clip(iv+ev*dt*.02, -.3, .5); thr = clip(.42+.09*ev+iv+.05*hdc, 0, 1)
        phu = phc + (0.10 if fk == "roll_bias" and t >= f0 else 0)
        pc = clip(3.0*(phu-ph), -1.2, 1.2); qc = clip(3.0*(thc-th)+(G/max(Va,8))*math.tan(ph)*math.sin(ph), -.8, .8)
        ip = clip(ip+(pc-p)*dt*1.5, -.2, .2); iq = clip(iq-(qc-q)*dt*2.5, -.35, .35)
        dac = clip(.55*(pc-p)+ip, -.40, .40); dec = clip(-.35*(qc-q)+iq, -.40, .40); drc = clip(.6*be-.15*r+.15*(G/max(Va,8))*math.sin(ph), -.35, .35)
        if fk == "engine" and t >= f0: gone = True
        for j, (cmd, tau, rl) in enumerate(((dac, .04, 5.0), (dec, .04, 0.35 if fk == "ele_rate" and t >= f0 else 5.0), (drc, .04, 5.0), (thr, .25, 3.0))):
            if j == 0 and fk == "ail_stuck" and f0 <= t < f1: continue
            act[j] += clip((cmd-act[j])/tau, -rl, rl)*dt
        qd = .5*rho*Va*Va; da, de_, dr, tt = act
        CL = .28+5.1*al; CD = .032+.045*CL*CL; L, D = qd*S*CL, qd*S*CD; Tt = 0.0 if gone else 42*tt*(1-Va/75)
        fx = Tt-D*math.cos(al)+L*math.sin(al); fz = -D*math.sin(al)-L*math.cos(al); fy = qd*S*-.32*be
        ax, ay, az = fx/m, fy/m, fz/m       # specific force
        du = ax+C[2][0]*G+r*v-q*w; dv = ay+C[2][1]*G+p*w-r*u; dw = az+C[2][2]*G+q*u-p*v
        bh, ch = b/(2*max(Va,8)), c/(2*max(Va,8))
        ml = qd*S*b*(-.055*be-.46*p*bh+.20*da); mm = qd*S*c*(.02-.95*al-12.5*q*ch*2-1.1*de_); mn = qd*S*b*(.075*be-.11*r*bh*2-.07*dr*1)
        if i % log == 0:
            out.append((t, n, e, h, vn, ve, vd, ph, th, ps % (2*math.pi), p, q, r, ax, ay, az, al, be, -az/G, Va, chi % (2*math.pi), gs, cc % (2*math.pi), hc, Vc, ayc, G*math.tan(ph), phc, thc, pc, qc, dac, dec, drc, thr, da, de_, dr, tt, k+1, dist, W[0], W[1], W[2], Tt, xt))
        p += dt*(ml+(Iy-Iz)*q*r)/Ix; q += dt*(mm+(Iz-Ix)*p*r)/Iy; r += dt*(mn+(Ix-Iy)*p*q)/Iz
        u += du*dt; v += dv*dt; w += dw*dt
        ph += dt*(p+math.tan(th)*(q*math.sin(ph)+r*math.cos(ph))); th += dt*(q*math.cos(ph)-r*math.sin(ph)); ps += dt*(q*math.sin(ph)+r*math.cos(ph))/math.cos(th)
        n += vn*dt; e += ve*dt; d += vd*dt
        if -d < 0 or (k == len(wps)-1 and dist < 12): break
    names = "t n e h vn ve vd roll pitch yaw p q r ax ay az alpha beta nz va course gs course_c h_c v_c ay_c ay_m roll_c pitch_c p_c q_c da_c de_c dr_c thr_c da de dr thr wp dist wpn wpe wph thrust xt".split()
    return {k_: np.array(x) for k_, x in zip(names, zip(*out))}
def quad(pts, T=150.0, dt=0.004, seed=2, fault=None, log=5):
    """pts: (time, n, e, h) position setpoints. fault ("motor3", t0): motor 3 gives 45 % less thrust per command from t0."""
    rng = np.random.default_rng(seed); m, Ix, Iy, Iz, l, kq = 3.2, .045, .05, .085, .25, .018
    n = e = d = vn = ve = vd = ph = th = p = q = r = ps = 0.0; I = [0.0]*6; mot = [.4]*4; out = []; f0 = fault[1] if fault else 9e9; tmax = 16.0
    sn, se, sh = 0.0, 0.0, 0.0; g = [0.0, 0.0]
    for i in range(int(T/dt)):
        t = i*dt; P = [x for x in pts if x[0] <= t][-1]
        for j in (0, 1): g[j] += -g[j]*dt/1.5+.5*math.sqrt(dt)*rng.standard_normal()
        dn, de = P[1]-sn, P[2]-se; L = math.hypot(dn, de); s = min(6*dt, L)
        if L > 1e-9: sn += dn/L*s; se += de/L*s
        sh += clip(P[3]-sh, -2*dt, 2*dt)
        vnc = clip(1.0*(sn-n), -8, 8); vec = clip(1.0*(se-e), -8, 8); vdc = clip(-1.0*(sh+d), -3, 3)
        if L > 1e-9: vnc += dn/L*6; vec += de/L*6
        I[0] = clip(I[0]+(vnc-vn)*dt*.4, -3, 3); I[1] = clip(I[1]+(vec-ve)*dt*.4, -3, 3); I[2] = clip(I[2]+(vdc-vd)*dt*1.2, -4, 4)
        an, ae, ad = 2.2*(vnc-vn)+I[0], 2.2*(vec-ve)+I[1], 3.0*(vdc-vd)+I[2]
        thc = clip(-(an*math.cos(ps)+ae*math.sin(ps))/G, -.45, .45); phc = clip((-an*math.sin(ps)+ae*math.cos(ps))/G, -.45, .45); psc = 0.6 if t > 40 else 0.0
        F = m*(G-ad)/max(math.cos(ph)*math.cos(th), .6)
        pc, qc, rc = clip(6*(phc-ph), -3, 3), clip(6*(thc-th), -3, 3), clip(2.0*wrap(psc-ps), -1, 1)
        I[3] = clip(I[3]+(pc-p)*dt*4, -9, 9); I[4] = clip(I[4]+(qc-q)*dt*4, -9, 9); I[5] = clip(I[5]+(rc-r)*dt*2, -4, 4)
        tx, ty, tz = Ix*(18*(pc-p)+I[3]*3), Iy*(18*(qc-q)+I[4]*3), Iz*(6*(rc-r)+I[5])
        a = l*.7071; f = [F/4-tx/(4*a)+ty/(4*a)+tz/(4*kq), F/4+tx/(4*a)-ty/(4*a)+tz/(4*kq), F/4+tx/(4*a)+ty/(4*a)-tz/(4*kq), F/4-tx/(4*a)-ty/(4*a)-tz/(4*kq)]
        cmd = [clip(x/tmax, 0.05, 1) for x in f]
        for j in range(4): mot[j] += (cmd[j]-mot[j])*dt/.04
        T4 = [mot[j]*tmax*(QF if j == 2 and t >= f0 else 1) for j in range(4)]; Ft = sum(T4)
        Mx, My, Mz = a*(-T4[0]+T4[1]+T4[2]-T4[3]), a*(T4[0]-T4[1]+T4[2]-T4[3]), kq*(T4[0]+T4[1]-T4[2]-T4[3])
        C = dcm(ph, th, ps); fn, fe, fd = -C[0][2]*Ft/m, -C[1][2]*Ft/m, -C[2][2]*Ft/m
        dgn, dge = -.25*(vn-2-g[0]), -.25*(ve+1-g[1]); sfn, sfe, sfd = fn+dgn, fe+dge, fd
        if i % log == 0:
            b_ = [sum(C[j][x]*y for j, y in enumerate((sfn, sfe, sfd))) for x in range(3)]
            out.append((t, n, e, -d, vn, ve, vd, ph, th, ps % (2*math.pi), p, q, r, *b_, sn, se, sh, vnc, vec, vdc, phc, thc, psc, pc, qc, rc, *cmd, *mot))
        p += dt*(Mx+(Iy-Iz)*q*r)/Ix; q += dt*(My+(Iz-Ix)*p*r)/Iy; r += dt*(Mz-.02*r)/Iz
        vn += dt*(fn+dgn); ve += dt*(fe+dge); vd += dt*(fd+G)
        ph += dt*(p+math.tan(th)*(q*math.sin(ph)+r*math.cos(ph))); th += dt*(q*math.cos(ph)-r*math.sin(ph)); ps += dt*(q*math.sin(ph)+r*math.cos(ph))/math.cos(th)
        n += vn*dt; e += ve*dt; d += vd*dt
        if d > 0: d = 0; vd = min(vd, 0)
        if t > 30 and d > -.08: break
    names = "t n e h vn ve vd roll pitch yaw p q r ax ay az n_c e_c h_c vn_c ve_c vd_c roll_c pitch_c yaw_c p_c q_c r_c m1_c m2_c m3_c m4_c m1 m2 m3 m4".split()
    return {k_: np.array(x) for k_, x in zip(names, zip(*out))}
def rover(wps, T=200.0, dt=0.01, seed=3, fault=None, log=2):
    """bicycle; fault ("steer_stuck", t0, t1)"""
    n = e = v = 0.0; ps = math.atan2(wps[0][1], wps[0][0]); st = thr = iv = 0.0; k = 0; out = []; f0, f1 = (fault[1], fault[2]) if fault else (9e9, 9e9); rng = np.random.default_rng(seed); w = 0
    for i in range(int(T/dt)):
        t = i*dt; W = wps[k]; dn, de = W[0]-n, W[1]-e; dist = math.hypot(dn, de)
        if dist < 6:
            if k == len(wps)-1: break
            k += 1; W = wps[k]; dn, de = W[0]-n, W[1]-e; dist = math.hypot(dn, de)
        hc = math.atan2(de, dn); vc = W[2] if abs(wrap(hc-ps)) < .5 else 3.0
        sc = clip(1.6*wrap(hc-ps), -.5, .5); iv = clip(iv+(vc-v)*dt*.1, 0, .5); tc = clip(.35*(vc-v)+iv, -1, 1)
        if not f0 <= t < f1: st += clip((sc-st)/.08, -2, 2)*dt
        thr += (tc-thr)*dt/.15; w += -w*dt+.15*math.sqrt(dt)*rng.standard_normal(); a = 4*thr-.12*v+w*.2; yr = v*math.tan(st)/1.8
        if i % log == 0: out.append((t, n, e, 52+.01*n, v*math.cos(ps), v*math.sin(ps), -.01*v*math.cos(ps), 0., .01, ps % (2*math.pi), 0., 0., yr, a, v*yr, -G, v, vc, hc % (2*math.pi), yr, clip(vc*math.tan(sc)/1.8, -2, 2), sc, st, tc, thr, k+1, dist, W[0], W[1]))
        v = max(0, v+a*dt); ps += yr*dt; n += v*math.cos(ps)*dt; e += v*math.sin(ps)*dt
    names = "t n e h vn ve vd roll pitch yaw p q r ax ay az v v_c yaw_c r_m r_c steer_c steer thr_c thr wp dist wpn wpe".split()
    return {k_: np.array(x) for k_, x in zip(names, zip(*out))}
def missile(dt=0.002, seed=4, fault=("fin2", 6.0), log=5, target=(7400.0, 1100.0, 1700.0)):
    """skid-to-turn, PN on a manoeuvring target; fault: fin 2 stops at 4 deg from t0 -> pitch acceleration lost, a miss"""
    n = e = 0.0; h = 40.0; vn, ve, vh = 40.0, 0.0, 70.0; tn, te, th_ = target; tv = 190.0; tps = math.pi*.95; out = []; ay = az = 0.0; fins = [0.0]*4; Iy = 0.0; f0 = fault[1] if fault else 9e9; best = 9e9
    for i in range(int(60/dt)):
        t = i*dt; V = math.sqrt(vn*vn+ve*ve+vh*vh); boost = t < 3.2
        rn, re, rh = tn-n, te-e, th_-h; Rr = math.sqrt(rn*rn+re*re+rh*rh); tvn, tve = tv*math.cos(tps), tv*math.sin(tps)
        dvn, dve, dvh = tvn-vn, tve-ve, 0-vh; vc = -(rn*dvn+re*dve+rh*dvh)/Rr
        # LOS rate vector
        wn, we, wh = (re*dvh-rh*dve)/Rr**2, (rh*dvn-rn*dvh)/Rr**2, (rn*dve-re*dvn)/Rr**2
        gam = math.asin(vh/V); chi = math.atan2(ve, vn); N = 4.0
        ex = (vn/V, ve/V, vh/V); ey = (-math.sin(chi), math.cos(chi), 0.0); ez = (-math.sin(gam)*math.cos(chi), -math.sin(gam)*math.sin(chi), math.cos(gam))
        # a = N*Vc* (w x los)
        ln, le, lh = rn/Rr, re/Rr, rh/Rr; cn, ce, ch = we*lh-wh*le, wh*ln-wn*lh, wn*le-we*ln
        k_ = N*max(vc, 50); on = t > .8
        ayc = clip(k_*(cn*ey[0]+ce*ey[1]+ch*ey[2]), -200, 200) if on else 0.0; azc = clip(k_*(cn*ez[0]+ce*ez[1]+ch*ez[2])+G*math.cos(gam), -200, 200) if on else 0.0
        eff = V*V/90000.0*2200; dyc = clip(ayc/max(eff*1.0, 60)*.6, -.35, .35); dzc = clip(azc/max(eff, 60)*.6, -.35, .35)
        cmd = [dyc, dzc, dyc, dzc]
        for j in range(4):
            if j == 1 and t >= f0: fins[j] += clip((.07-fins[j])/.02, -6, 6)*dt
            else: fins[j] += clip((cmd[j]-fins[j])/.015, -8, 8)*dt
        ayt = (fins[0]+fins[2])/2/.6*eff; azt = (fins[1]+fins[3])/2/.6*eff
        ay += (ayt-ay)*dt/.12; az += (azt-az)*dt/.12; thr = 9500.0 if boost else 0.0; mass = 62-7*min(t, 3.2); ax = (thr-.00012*V*V*62*.55)/mass
        if i % log == 0: out.append((t, n, e, h, vn, ve, -vh, gam+az/max(eff,60)*.2, (chi+ay/max(eff,60)*.2) % (2*math.pi), ax, ay, -az, V, ayc, azc, ay, az, *[math.degrees(x) for x in cmd], *[math.degrees(x) for x in fins], tn, te, th_, Rr, vc, mass, thr, V/335))
        an, ae, ah = ax*ex[0]+ay*ey[0]+az*ez[0], ax*ex[1]+ay*ey[1]+az*ez[1], ax*ex[2]+ay*ey[2]+az*ez[2]-G
        vn += an*dt; ve += ae*dt; vh += ah*dt; n += vn*dt; e += ve*dt; h += vh*dt; best = min(best, Rr)
        if t > 5: tps += 6*G/tv*dt*.55
        tn += tvn*dt; te += tve*dt
        if h < 0 or (Rr > best+60 and t > 3): break
    names = "t n e h vn ve vd pitch yaw ax ay az v ay_c az_c ay_m az_m f1_c f2_c f3_c f4_c f1 f2 f3 f4 tn te th range vc mass thrust mach".split()
    return {k_: np.array(x) for k_, x in zip(names, zip(*out))}, best
def nav(s, seed, sig=.35, tau=40., drift=None, left=None):
    """a navigation solution: truth plus slowly varying error; drift (t0, t1, metres, bearing rad): a ramp up, then taken back in 6 s"""
    rng = np.random.default_rng(seed); t = s["t"]; dt = t[1]-t[0]; N = len(t); o = {}
    def ou(sg, ta):
        x = np.zeros(N); w = rng.standard_normal(N)*sg*math.sqrt(2*dt/ta); a = 1-dt/ta
        for i in range(1, N): x[i] = a*x[i-1]+w[i]
        return x
    en, ee, eh = ou(sig, tau), ou(sig, tau), ou(sig*1.4, tau); rv = np.zeros((2, N))
    if drift:
        t0, t1, D, br = drift; x = np.clip((t-t0)/(t1-t0), 0, 1)**2*np.where(t > t1, np.clip(1-(t-t1)/6, 0, 1), 1)*D; en += x*math.cos(br); ee += x*math.sin(br)
    if left:                                                   # (axis, t0, t1, metres): over there, slowly, and it stays
        ax, t0, t1, D = left; x = np.clip((t-t0)/(t1-t0), 0, 1)*D
        if ax == "n": en = en+x
        elif ax == "e": ee = ee+x
        else: eh = eh+x
    o["n"], o["e"], o["h"] = s["n"]+en, s["e"]+ee, s["h"]+eh
    for k, x in (("vn", en), ("ve", ee), ("vd", -eh)): o[k] = s[k]+np.gradient(x, dt)+ou(.02, 5)
    for k, g in (("roll", .3), ("pitch", .3), ("yaw", .7)):
        if k in s: o[k] = s[k]+ou(math.radians(g), 60)
    o["yaw"] = o["yaw"] % (2*math.pi)
    return o
def gnss(s, seed, hz=5, sig=.9, lag=0.12, clock=0.0, out=None):
    rng = np.random.default_rng(seed); t = np.arange(s["t"][0]+.3, s["t"][-1], 1/hz); f = lambda k: np.interp(t-lag, s["t"], s[k]); N = len(t)
    o = {k: f(k) + rng.standard_normal(N)*g for k, g in (("n", sig), ("e", sig), ("h", 1.6*sig), ("vn", .06), ("ve", .06), ("vd", .1))}; o["t"] = t+clock; o["sats"] = np.where(rng.random(N) < .05, 13, 14).astype(float)
    if out:
        g = (t >= out[0]) & (t < out[1]); o["sats"][g] = 3
        for k in ("n", "e", "h", "vn", "ve", "vd"): o[k][g] = np.nan
    return o
