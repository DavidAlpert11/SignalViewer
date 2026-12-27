"""python make.py -> the recordings of the matrix, each with one planted fault (TRUTH.json). Uses sim.py."""
import json, math, os, sys, numpy as np, pandas as pd
import sim
from sim import lla, nav, gnss
H = os.path.dirname(os.path.abspath(__file__)); D = np.degrees; LAT, LON = 47.3921, 9.6512; TRUTH = {}
WPS = [(900, 0, 90), (1300, 700, 115), (700, 1300, 115), (-100, 1100, 95), (-500, 400, 95), (0, 0, 80), (900, 0, 90), (1300, 700, 100)]
def imu(s, seed, ga=.05, gg=.002, bias=(.03, -.02, .04)):
    r = np.random.default_rng(seed); N = len(s["t"])
    return [s[k]+b+r.standard_normal(N)*ga for k, b in zip(("ax", "ay", "az"), bias)], [s[k]+r.standard_normal(N)*gg for k in "pqr"]
def on(t, o, k):  # a slower stream on the common clock: a value only on the row nearest its sample
    y = np.full(len(t), np.nan); i = np.clip(np.searchsorted(t, o["t"]), 0, len(t)-1); y[i] = o[k]; return y
def modes(s):  # flight phase as text from the altitude command and the leg
    vs = np.convolve(-s["vd"], np.ones(150)/150, "same"); return np.where(np.abs(s["roll"]) > .25, "TURN", np.where(vs > .8, "CLIMB", np.where(vs < -.8, "DESCENT", "CRUISE")))
def pos(o, pre, names, lat0=LAT, lon0=LON):
    a, b = lla(o["n"], o["e"], lat0, lon0); return {pre+names[0]: a, pre+names[1]: b, pre+names[2]: o["h"]}
def full_fw(s, nv, g, st):
    """st: a naming function (stage, quantity, unit) -> column name"""
    t = s["t"]; (ax, ay, az), (gx, gy, gz) = imu(s, 5); c = {"time": t}; r = np.random.default_rng(9)
    for stage, o in (("truth", s), ("nav", nv)):
        la, lo = lla(o["n"], o["e"], LAT, LON); c[st(stage, "lat", "deg")] = la; c[st(stage, "lon", "deg")] = lo; c[st(stage, "alt", "m")] = o["h"]
        for k, q in (("vn", "vel n"), ("ve", "vel e"), ("vd", "vel d")): c[st(stage, q, "m/s")] = o[k]
        for k in ("roll", "pitch", "yaw"): c[st(stage, k, "deg")] = D(o[k])
    for k, q, u, f in (("alpha", "alpha", "deg", D), ("beta", "beta", "deg", D), ("p", "p", "deg/s", D), ("q", "q", "deg/s", D), ("r", "r", "deg/s", D), ("nz", "nz", "g", lambda x: x), ("thrust", "thrust", "N", lambda x: x), ("va", "airspeed", "m/s", lambda x: x)): c[st("truth", q, u)] = f(s[k])
    for q, x, u in (("acc x", ax, "m/s2"), ("acc y", ay, "m/s2"), ("acc z", az, "m/s2"), ("gyro x", D(gx), "deg/s"), ("gyro y", D(gy), "deg/s"), ("gyro z", D(gz), "deg/s")): c[st("imu", q, u)] = x
    G = {**g}; G["lat"], G["lon"] = lla(g["n"], g["e"], LAT, LON)
    for k, u in (("lat", "deg"), ("lon", "deg"), ("h", "m"), ("sats", "")): c[st("gps", {"h": "alt"}.get(k, k), u)] = on(t, G, k)
    c[st("baro", "alt", "m")] = s["h"]+r.standard_normal(len(t))*.3+.8; c[st("mag", "heading", "deg")] = D(s["yaw"])+r.standard_normal(len(t))*.6
    c[st("air", "airspeed", "m/s")] = s["va"]+r.standard_normal(len(t))*.25
    a, b = lla(s["wpn"], s["wpe"], LAT, LON); c[st("wp", "lat", "deg")] = a; c[st("wp", "lon", "deg")] = b; c[st("wp", "index", "")] = s["wp"]; c[st("guid", "dist wp", "m")] = s["dist"]
    for q, cm, me, u, f in (("course", "course_c", "course", "deg", D), ("alt", "h_c", None, "m", None), ("speed", "v_c", "va", "m/s", None), ("acc y", "ay_c", "ay_m", "m/s2", None)):
        f = f or (lambda x: x); c[st("guid", q+" cmd", u)] = f(s[cm]); c[st("guid", q, u)] = f(s[me] if me else nv["h"])
    for q, cm, me in (("roll", "roll_c", "roll"), ("pitch", "pitch_c", "pitch"), ("p", "p_c", "p"), ("q", "q_c", "q")): c[st("ctrl", q+" cmd", "deg" if q in ("roll", "pitch") else "deg/s")] = D(s[cm]); c[st("ctrl", q, "deg" if q in ("roll", "pitch") else "deg/s")] = D((nv if q in ("roll", "pitch") else s)[me])
    for q, cm, me, f in (("aileron", "da_c", "da", D), ("elevator", "de_c", "de", D), ("rudder", "dr_c", "dr", D), ("throttle", "thr_c", "thr", lambda x: x*100)):
        c[st("act", q+" cmd", "%" if q == "throttle" else "deg")] = f(s[cm]); c[st("act", q, "%" if q == "throttle" else "deg")] = f(s[me])
    return pd.DataFrame(c)
def dots(stage, q, u):
    P = dict(truth="phys", nav="nav", imu="imu", gps="gnss", baro="baro", mag="mag", air="pitot", wp="wp", guid="guidance", ctrl="control", act="servo")[stage]
    q = q.replace(" ", "_"); q = {"vel_n": "vel.n", "vel_e": "vel.e", "vel_d": "vel.d", "roll": "att.roll", "pitch": "att.pitch", "yaw": "att.yaw"}.get(q, q) if stage in ("truth", "nav") else q
    return P+"."+q
def turn(s, k, nth, after, dur):
    """the nth time |s[k]| goes above 0.25: (start + after, + dur)"""
    x = np.abs(s[k]) > .25; i = np.where(x[1:] & ~x[:-1])[0]; i = [j for n, j in enumerate(i) if n == 0 or s["t"][j]-s["t"][i[n-1]] > 3]; t0 = float(s["t"][i[nth-1]])+after; return t0, t0+dur
def out(name, df, truth, digits=7, head=""):
    TRUTH[name] = truth; p = os.path.join(H, name)
    with open(p, "w", encoding="utf-8", newline="") as f: f.write(head); df.to_csv(f, index=False, float_format=f"%.{digits}f")
def main():
    # 1 FULL fixed wing, dots: the navigation leaves during a GNSS outage
    s = sim.fixed_wing(WPS, T=230, seed=1); nv = nav(s, 11, drift=(120, 150, 62, .9)); g = gnss(s, 12, out=(118, 150))
    fw = full_fw(s, nv, g, dots); fw.insert(1, "mode", modes(s)); out("01_kestrel_dots.csv", fw, "GNSS lost 118-150 s; navigation drifts to 62 m at 150 s, back by 156 s. Everything else healthy.")
    # 2 the same aircraft, healthy
    def vendor(stage, q, u):   # subsystem prefix + units in brackets
        P = dict(truth="SIM", nav="INS", imu="IMU", gps="GNSS", baro="Baro", mag="Compass", air="AirData", wp="Waypoint", guid="Guidance", ctrl="FCS", act="Servo")[stage]
        return P+"/"+"".join(w[:1].upper()+w[1:] for w in q.split())+(f" [{u}]" if u else "")
    s2 = sim.fixed_wing(WPS, T=230, seed=21); out("02_healthy_brackets.csv", full_fw(s2, nav(s2, 22), gnss(s2, 23), vendor), "NOTHING wrong (false-alarm test).")
    # 3 multirotor, underscores: motor 3 loses thrust
    sim.QF = .64
    q = sim.quad([(0, 0, 0, 0), (3, 0, 0, 20), (18, 60, 0, 20), (35, 60, 60, 25), (55, 0, 60, 25), (80, -30, 20, 28), (100, 0, 0, 20), (125, 0, 0, 1), (140, 0, 0, 0)], fault=("motor3", 70)); nq = nav(q, 31, sig=.15); gq = gnss(q, 32)
    a, b = lla(q["n"], q["e"], 40.4101, -3.7012); na, nb = lla(nq["n"], nq["e"], 40.4101, -3.7012); (ax, ay, az), (gx, gy, gz) = imu(q, 33); gq["lat"], gq["lon"] = lla(gq["n"], gq["e"], 40.4101, -3.7012); sa, sb = lla(q["n_c"], q["e_c"], 40.4101, -3.7012)
    c = {"t_s": q["t"], "sim_lat_deg": a, "sim_lon_deg": b, "sim_alt_m": q["h"], "sim_vn": q["vn"], "sim_ve": q["ve"], "sim_vd": q["vd"], "sim_roll_deg": D(q["roll"]), "sim_pitch_deg": D(q["pitch"]), "sim_yaw_deg": D(q["yaw"]),
         "ekf_lat_deg": na, "ekf_lon_deg": nb, "ekf_alt_m": nq["h"], "ekf_vn": nq["vn"], "ekf_ve": nq["ve"], "ekf_vd": nq["vd"], "ekf_roll_deg": D(nq["roll"]), "ekf_pitch_deg": D(nq["pitch"]), "ekf_yaw_deg": D(nq["yaw"]),
         "gps_lat_deg": on(q["t"], gq, "lat"), "gps_lon_deg": on(q["t"], gq, "lon"), "gps_alt_m": on(q["t"], gq, "h"), "imu_acc_x": ax, "imu_acc_y": ay, "imu_acc_z": az, "imu_gyro_x": gx, "imu_gyro_y": gy, "imu_gyro_z": gz,
         "guidance_vn_sp": q["vn_c"], "guidance_vn": nq["vn"], "guidance_ve_sp": q["ve_c"], "guidance_ve": nq["ve"], "guidance_alt_sp": q["h_c"], "guidance_alt": nq["h"], "setpoint_lat_deg": sa, "setpoint_lon_deg": sb}
    for k in ("roll", "pitch", "yaw"): c[f"attctl_{k}_sp_deg"] = D(q[k+"_c"]); c[f"attctl_{k}_deg"] = D(nq[k])
    for k in "pqr": c[f"ratectl_{k}_sp"] = q[k+"_c"]; c[f"ratectl_{k}"] = q[k]
    for j in "1234": c[f"motor{j}_cmd"] = q[f"m{j}_c"]; c[f"motor{j}_out"] = q["m"+j]
    out("03_quad_underscores.csv", pd.DataFrame(c), "Motor 3 gives 64 % of its thrust from 70 s: its command rises (sits higher than the others, reaches 100 %).")
    # 4 ground vehicle, camelCase: the steering sticks 38-44 s
    RW = [(150, 0, 8), (160, 90, 8), (40, 120, 6), (-20, 60, 8), (0, 0, 5), (120, -30, 8), (180, 40, 8)]; f4 = turn(sim.rover(RW), "steer_c", 3, .3, 5); r = sim.rover(RW, fault=("steer_stuck", *f4)); nr = nav(r, 41, sig=.2); a, b = lla(r["n"], r["e"], 52.2, 21.0); na, nb = lla(nr["n"], nr["e"], 52.2, 21.0); wa, wb = lla(r["wpn"], r["wpe"], 52.2, 21.0)
    out("04_rover_camel.csv", pd.DataFrame({"timeSec": r["t"], "truthLat": a, "truthLon": b, "truthAlt": r["h"], "truthYawDeg": D(r["yaw"]), "truthVelN": r["vn"], "truthVelE": r["ve"], "truthVelD": r["vd"], "insLat": na, "insLon": nb, "insAlt": nr["h"], "insYawDeg": D(nr["yaw"]), "insVelN": nr["vn"], "insVelE": nr["ve"], "insVelD": nr["vd"],
        "wpLat": wa, "wpLon": wb, "guidanceHeadingCmdDeg": D(r["yaw_c"]), "guidanceHeadingDeg": D(nr["yaw"]), "ctrlSpeedCmd": r["v_c"], "ctrlSpeed": r["v"], "ctrlYawRateCmd": r["r_c"], "ctrlYawRate": r["r_m"], "steerAngleCmdDeg": D(r["steer_c"]), "steerAngleDeg": D(r["steer"]), "throttleCmd": r["thr_c"], "throttleOut": r["thr"], "imuAccX": r["ax"], "imuAccY": r["ay"], "imuGyroZ": r["r"]}),
        f"The steering actuator does not move {f4[0]:.1f}-{f4[1]:.1f} s (its command does); the vehicle leaves its way.")
    # 5 interceptor, units in brackets, metres NED, m-code names
    m, miss = sim.missile(fault=("fin2", 12.4)); rr = np.random.default_rng(51); N = len(m["t"]); w = np.cumsum(rr.standard_normal((3, N))*.01, axis=1)
    c = {"Time [s]": m["t"], "Physics.ned.x [m]": m["n"], "Physics.ned.y [m]": m["e"], "Physics.ned.z [m]": -m["h"], "Physics.vel.n [m/s]": m["vn"], "Physics.vel.e [m/s]": m["ve"], "Physics.vel.d [m/s]": m["vd"], "Physics.pitch [deg]": D(m["pitch"]), "Physics.yaw [deg]": D(m["yaw"]), "Physics.Mach [-]": m["mach"], "Physics.mass [kg]": m["mass"], "Physics.thrust [N]": m["thrust"],
         "Navigation.ned.x [m]": m["n"]+w[0], "Navigation.ned.y [m]": m["e"]+w[1], "Navigation.ned.z [m]": -m["h"]+w[2], "Navigation.vel.n [m/s]": m["vn"], "Navigation.vel.e [m/s]": m["ve"], "Navigation.vel.d [m/s]": m["vd"], "Target.ned.x [m]": m["tn"], "Target.ned.y [m]": m["te"], "Target.ned.z [m]": -m["th"],
         "Guidance.range [m]": m["range"], "Guidance.closing_speed [m/s]": m["vc"], "Guidance.acc_y_cmd [m/s^2]": m["ay_c"], "Guidance.acc_y [m/s^2]": m["ay_m"], "Guidance.acc_z_cmd [m/s^2]": m["az_c"], "Guidance.acc_z [m/s^2]": m["az_m"]}
    for j in "1234": c[f"Fins.fin{j}_cmd [deg]"] = m[f"f{j}_c"]; c[f"Fins.fin{j} [deg]"] = m["f"+j]
    out("05_interceptor.csv", pd.DataFrame(c), f"Fin 2 stops at 4 deg from 12.4 s; the vertical acceleration is lost; the target is missed by {miss:.0f} m (healthy: 0.3 m).")
    # 6 navigation + GNSS only
    s3 = sim.fixed_wing(WPS, T=230, seed=61); n3 = nav(s3, 62, drift=(80, 110, 38, 2.2)); g3 = gnss(s3, 63); f = pos(n3, "INS_", ("Latitude", "Longitude", "Altitude")); G = pos(g3, "GNSS_", ("Latitude", "Longitude", "Altitude"))
    df = pd.DataFrame({"Time_s": s3["t"], **f, "INS_VelN": n3["vn"], "INS_VelE": n3["ve"], "INS_VelD": n3["vd"], "INS_Roll": D(n3["roll"]), "INS_Pitch": D(n3["pitch"]), "INS_Yaw": D(n3["yaw"]), **{k: on(s3["t"], {"t": g3["t"], "x": v}, "x") for k, v in G.items()}, "GNSS_NumSat": on(s3["t"], g3, "sats")})
    out("06_nav_gnss_only.csv", df, "The INS drifts to 38 m from the GNSS at 110 s, back by 116 s. No truth, no guidance, no control.")
    # 7 control + actuators only, no position
    s4 = sim.fixed_wing(WPS, T=230, seed=71, fault=("ele_rate", 90)); cc = {"t": s4["t"]}
    for k in ("roll", "pitch", "p", "q"): cc[f"fcs.{k}_ref"] = D(s4[k+"_c"]); cc[f"fcs.{k}"] = D(s4[k])
    for k, x in (("aileron", "da"), ("elevator", "de"), ("rudder", "dr"), ("throttle", "thr")): cc[f"act.{k}_ref"] = D(s4[x+"_c"]) if x != "thr" else s4["thr_c"]; cc[f"act.{k}"] = D(s4[x]) if x != "thr" else s4["thr"]
    out("07_control_only.csv", pd.DataFrame(cc), "The elevator moves at 20 deg/s at most from 90 s (it did 280); it lags its command and pitch swings more. No position anywhere.")
    # 8 German names, control only
    s5 = sim.fixed_wing(WPS, T=230, seed=81, fault=("ail_stuck", *turn(sim.fixed_wing(WPS, T=230, seed=81), "roll_c", 3, .3, 4))); cc = {"Zeit": s5["t"]}
    for k, x in (("Rollwinkel", "roll"), ("Nickwinkel", "pitch"), ("Rollrate", "p"), ("Nickrate", "q")): cc[k+"_Soll_deg"] = D(s5[x+"_c"]); cc[k+"_Ist_deg"] = D(s5[x])
    for k, x in (("Querruder", "da"), ("Hoehenruder", "de"), ("Seitenruder", "dr")): cc[k+"_Soll_deg"] = D(s5[x+"_c"]); cc[k+"_Ist_deg"] = D(s5[x])
    out("08_regelung_deutsch.csv", pd.DataFrame(cc), "The aileron (Querruder) does not move for 4 s from " + str(round(turn(sim.fixed_wing(WPS, T=230, seed=81), "roll_c", 3, .3, 4)[0], 1)) + " s; roll leaves its command.")
    # 9 truth + guidance, no control
    s6 = sim.fixed_wing(WPS, T=230, seed=91, fault=("course_stuck", 34, 62)); a, b = lla(s6["n"], s6["e"], LAT, LON); wa, wb = lla(s6["wpn"], s6["wpe"], LAT, LON)
    out("09_truth_guidance.csv", pd.DataFrame({"time": s6["t"], "sixdof.lat": a, "sixdof.lon": b, "sixdof.alt": s6["h"], "sixdof.roll": D(s6["roll"]), "sixdof.pitch": D(s6["pitch"]), "sixdof.yaw": D(s6["yaw"]), "sixdof.vn": s6["vn"], "sixdof.ve": s6["ve"], "sixdof.vd": s6["vd"], "gdn.wp.lat": wa, "gdn.wp.lon": wb, "gdn.dist_wp": s6["dist"], "gdn.course_cmd": D(s6["course_c"]), "gdn.course": D(s6["course"]), "gdn.alt_cmd": s6["h_c"], "gdn.alt": s6["h"], "gdn.speed_cmd": s6["v_c"], "gdn.speed": s6["va"], "gdn.bearing_wp": D(np.arctan2(s6["wpe"]-s6["e"], s6["wpn"]-s6["n"])) % 360}),
        "The course command freezes 34-62 s: the vehicle flies on past waypoint 1/2. No navigation, no control, no actuators.")
    # 10 only the physics model
    s7 = sim.fixed_wing(WPS, T=230, seed=101); t = s7["t"]; bad = s7["e"]+np.where(t > 100, 0, 0)+np.cumsum(np.where((t > 100) & (t < 130), .15*s7["ve"], 0))*(t[1]-t[0]); a, b = lla(s7["n"], bad, LAT, LON)
    out("10_sixdof_only.csv", pd.DataFrame({"time": t, "model_latitude": a, "model_longitude": b, "model_altitude": s7["h"], "model_vel_n": s7["vn"], "model_vel_e": s7["ve"], "model_vel_d": s7["vd"], "model_phi": D(s7["roll"]), "model_theta": D(s7["pitch"]), "model_psi": D(s7["yaw"]), "model_p": D(s7["p"]), "model_q": D(s7["q"]), "model_r": D(s7["r"]), "model_alpha": D(s7["alpha"]), "model_beta": D(s7["beta"]), "model_nz": s7["nz"], "model_thrust": s7["thrust"], "model_mass": np.where(t < 60, 13.5, 13.5)-t*.001, "model_Ixx": 1.25+0*t, "model_Iyy": 1.65+0*t, "model_Izz": 2.7+0*t}),
        f"100-130 s the east position moves 15 % faster than the east velocity says (to {abs(np.interp(131, t, bad-s7['e'])):.0f} m). Only the physics model is recorded.")
    # 11 three navigation solutions, no truth
    s8 = sim.fixed_wing(WPS, T=230, seed=111); cc = {"time": s8["t"]}
    for i, dr in ((1, None), (2, (90, 120, 41, 4.0)), (3, None)):
        x = nav(s8, 110+i, drift=dr); P = pos(x, f"INS{i}.", ("lat", "lon", "alt")); cc |= P | {f"INS{i}.vn": x["vn"], f"INS{i}.ve": x["ve"], f"INS{i}.vd": x["vd"], f"INS{i}.roll": D(x["roll"]), f"INS{i}.pitch": D(x["pitch"]), f"INS{i}.yaw": D(x["yaw"])}
    out("11_three_solutions.csv", pd.DataFrame(cc).iloc[::2], "INS2 leaves the two others by 41 m at 120 s, back by 126 s. No truth, no GNSS.")
    # 12 cut off in mid-flight after the engine stops
    s9 = sim.fixed_wing(WPS, T=230, seed=121, fault=("engine", 78)); w9 = s9["t"] < 88; s9 = {k: v[w9] for k, v in s9.items()}; f12 = full_fw(s9, nav(s9, 122), gnss(s9, 123), dots)
    f12.columns = [x.replace("phys.", "truth.").replace("nav.", "ins.").replace("servo.", "actuators.").replace("control.", "ctrl.").replace("guidance.", "gdn.") for x in f12.columns]
    out("12_cut_off.csv", f12, f"The engine stops at 78 s (thrust 0 while the throttle is commanded); the recording ends in the air at 88 s, {s9['h'][-1]:.0f} m high.")
    # 13 stages at different rates, one clock late (HDF5 groups with their own time)
    import h5py
    s10 = sim.fixed_wing(WPS, T=130, seed=131, log=1); ii = np.arange(0, s10["t"][-1], .001); (ax, ay, az), (gx, gy, gz) = imu({k: (np.interp(ii, s10["t"], s10[k]) if k != "t" else ii) for k in ("t", "ax", "ay", "az", "p", "q", "r")}, 132); n10 = nav(s10, 133); g10 = gnss(s10, 134, clock=1.2)
    with h5py.File(os.path.join(H, "13_multirate.h5"), "w") as f:
        def grp(name, t, **k):
            z = f.create_group(name); z["time"] = t
            for a_, v in k.items(): z[a_] = v
        a, b = lla(s10["n"], s10["e"], LAT, LON); grp("truth", s10["t"][::4], lat=a[::4], lon=b[::4], alt=s10["h"][::4], roll=D(s10["roll"][::4]), pitch=D(s10["pitch"][::4]), yaw=D(s10["yaw"][::4]), vn=s10["vn"][::4], ve=s10["ve"][::4], vd=s10["vd"][::4])
        a, b = lla(n10["n"], n10["e"], LAT, LON); grp("ins", s10["t"][::2], lat=a[::2], lon=b[::2], alt=n10["h"][::2], roll=D(n10["roll"][::2]), pitch=D(n10["pitch"][::2]), yaw=D(n10["yaw"][::2]), vn=n10["vn"][::2], ve=n10["ve"][::2], vd=n10["vd"][::2])
        a, b = lla(g10["n"], g10["e"], LAT, LON); grp("gnss", g10["t"], lat=a, lon=b, alt=g10["h"], num_sats=g10["sats"])
        grp("imu", ii, acc_x=ax, acc_y=ay, acc_z=az, gyro_x=gx, gyro_y=gy, gyro_z=gz)
        grp("control", s10["t"][::4], **{x+y: D(s10[x+z][::4]) for x in ("roll", "pitch", "p", "q") for y, z in (("_cmd", "_c"), ("", ""))})
    TRUTH["13_multirate.h5"] = "The GNSS clock is 1.2 s late (its positions lag 26 m along the track). IMU 1 kHz, control 50 Hz, INS 100 Hz, GNSS 5 Hz. Everything else healthy."
    # 14 local metres, the origin only in a note
    s11 = sim.fixed_wing(WPS, T=230, seed=141); n11 = nav(s11, 142); n11["h"] = n11["h"]+np.clip((s11["t"]-60)/20, 0, 1)*9
    out("14_local_metres.csv", pd.DataFrame({"time": s11["t"], "true_pos_n_m": s11["n"], "true_pos_e_m": s11["e"], "true_pos_u_m": s11["h"], "true_roll_deg": D(s11["roll"]), "true_pitch_deg": D(s11["pitch"]), "true_yaw_deg": D(s11["yaw"]), "est_pos_n_m": n11["n"], "est_pos_e_m": n11["e"], "est_pos_u_m": n11["h"], "est_roll_deg": D(n11["roll"]), "est_pitch_deg": D(n11["pitch"]), "est_yaw_deg": D(n11["yaw"]), "roll_cmd_deg": D(s11["roll_c"]), "roll_deg": D(s11["roll"]), "pitch_cmd_deg": D(s11["pitch_c"]), "pitch_deg": D(s11["pitch"])}),
        "The estimated height is 9 m too high from 80 s to the end (ramp from 60 s).", head="# range campaign 4, local level frame, origin 47.3921 N 9.6512 E 412 m\n")
    # 15 a bench: a servo loop
    r = np.random.default_rng(151); dt = .002; T = np.arange(0, 120, dt); cmd = 20*np.sign(np.sin(2*np.pi*T/8))*(T > 2)+0; y = v = 0.; Y = []; I = []; tm = 22.0; TM = []
    for i, tt in enumerate(T):
        u = np.clip(9*(cmd[i]-y)-.55*v, -90, 90); stuck = 64.02 <= tt < 67.5; a_ = 0 if stuck else 30*u-12*v; v = 0 if stuck else v+a_*dt; y += v*dt; cur = abs(u)*.09+.4+(4.5 if stuck else 0); tm += (cur*cur*.03-(tm-22)*.02)*dt; Y.append(y); I.append(cur); TM.append(tm)
    out("15_bench_servo.csv", pd.DataFrame({"Time": T, "Position_Command_deg": cmd, "Position_Response_deg": np.array(Y)+r.standard_normal(len(T))*.03, "Motor_Current_A": np.array(I)+r.standard_normal(len(T))*.05, "Winding_Temperature_C": np.array(TM)+r.standard_normal(len(T))*.05, "Bus_Voltage_V": 28-np.array(I)*.05+r.standard_normal(len(T))*.02})[::2],
        "The shaft jams 64.0-67.5 s: the response stands still while the command steps, the current goes up about 4.5 A.", digits=4)
    # 16 Hebrew names, full chain without sensors
    s12 = sim.fixed_wing(WPS, T=230, seed=161, fault=("roll_bias", 110)); n12 = nav(s12, 162); a, b = lla(s12["n"], s12["e"], 32.05, 34.85); na, nb = lla(n12["n"], n12["e"], 32.05, 34.85)
    out("16_ivrit.csv", pd.DataFrame({"זמן": s12["t"], "אמת.קו_רוחב": a, "אמת.קו_אורך": b, "אמת.גובה": s12["h"], "ניווט.קו_רוחב": na, "ניווט.קו_אורך": nb, "ניווט.גובה": n12["h"], "בקרה.גלגול_פקודה": D(s12["roll_c"]), "בקרה.גלגול": D(s12["roll"]), "בקרה.עלרוד_פקודה": D(s12["pitch_c"]), "בקרה.עלרוד": D(s12["pitch"]), "הגאים.מאזנות_פקודה": D(s12["da_c"]), "הגאים.מאזנות": D(s12["da"])}),
        "From 110 s roll stands about 5.7 deg above its command.")
    # KINDS: recording 1 in every kind of file
    kinds(fw)
    json.dump(TRUTH, open(os.path.join(H, "TRUTH.json"), "w"), indent=1, ensure_ascii=False)
def kinds(fw):
    import h5py, scipy.io as sio, pyarrow as pa, pyarrow.parquet as pq
    K = os.path.join(H, "kinds"); os.makedirs(K, exist_ok=True); num = fw.drop(columns="mode"); names, code = np.unique(fw["mode"], return_inverse=True)
    fw.to_csv(f"{K}/k_csv.csv", index=False, float_format="%.7f"); pq.write_table(pa.Table.from_pandas(fw, preserve_index=False), f"{K}/k_parquet.parquet")
    tree = {}
    for c in num.columns:
        z = tree; *g, l = c.split(".")
        for x in g: z = z.setdefault(x, {})
        z[l] = num[c].to_numpy()
    sio.savemat(f"{K}/k_mat5.mat", tree, oned_as="column")
    for p in ("k_hdf5.h5", "k_mat73.mat"):
        with h5py.File(f"{K}/{p}", "w", userblock_size=512 if p.endswith("mat") else 0) as f:
            for c in num.columns: f[c.replace(".", "/")] = num[c].to_numpy().reshape(1, -1) if p.endswith("mat") else num[c].to_numpy()
        if p.endswith("mat"):
            with open(f"{K}/{p}", "r+b") as f: f.write(b"MATLAB 7.3 MAT-file, Platform: GLNXA64, Created on: Mon Jan  5 10:00:00 2026 HDF5 schema 1.00 .".ljust(124)+b"\x00\x02IM")
    groups = {}
    for c in num.columns[1:]: groups.setdefault(c.split(".")[0], []).append(c)
    t = num["time"].to_numpy(); T0 = 1_767_600_000
    # mcap, JSON messages, one topic per group (nested as the names)
    from mcap.writer import Writer
    with open(f"{K}/k_mcap.mcap", "wb") as f:
        w = Writer(f); w.start(); js = w.register_schema(name="json", encoding="jsonschema", data=b"{}"); ch = {g: w.register_channel(topic="/"+g, message_encoding="json", schema_id=js) for g in [*groups, "mode"]}; A = {c: num[c].to_numpy() for c in num.columns}
        for i in range(len(t)):
            ns = int((T0+t[i])*1e9)
            for g, cs in groups.items():
                m = {}
                for c in cs:
                    v = A[c][i]
                    if v != v: continue
                    z = m; *p, l = c.split(".")[1:]
                    for x in p: z = z.setdefault(x, {})
                    z[l] = round(float(v), 8)
                if m: w.add_message(channel_id=ch[g], log_time=ns, publish_time=ns, data=json.dumps(m).encode())
            if i % 10 == 0: w.add_message(channel_id=ch["mode"], log_time=ns, publish_time=ns, data=json.dumps({"data": str(fw["mode"].iloc[i])}).encode())
        w.finish()
    ulog(f"{K}/k_ulog.ulg", num, groups, t); dataflash(f"{K}/k_dataflash.bin", num, groups, t); can(f"{K}/k_can", num, groups, t, T0)
def ulog(path, num, groups, t):   # PX4's container, our own messages
    import struct
    rec = lambda k, b: struct.pack("<HB", len(b), ord(k))+b
    with open(path, "wb") as f:
        f.write(b"ULog\x01\x12\x35\x01"+struct.pack("<Q", 0)); f.write(rec("B", bytes(40)))
        for g, cs in groups.items(): f.write(rec("F", (g+":uint64_t timestamp;"+"".join(f"double {c.split('.', 1)[1].replace('.', '_')};" for c in cs)).encode()))
        for i, g in enumerate(groups): f.write(rec("A", struct.pack("<BH", 0, i)+g.encode()))
        M = {g: num[cs].to_numpy() for g, cs in groups.items()}
        for k in range(len(t)):
            for i, g in enumerate(groups):
                v = M[g][k]
                if v[0] == v[0]: f.write(rec("D", struct.pack(f"<HQ{len(v)}d", i, int(t[k]*1e6)+1000000, *v)))
def dataflash(path, num, groups, t):   # ArduPilot's container, our own messages (names of 4 letters at most, 16 fields)
    import struct
    HD = b"\xa3\x95"; ty = 130
    with open(path, "wb") as f:
        fmt = lambda typ, ln, nm, fo, lab: f.write(HD+bytes([128])+struct.pack("<BB4s16s64s", typ, ln, nm.encode(), fo.encode(), lab.encode()))
        fmt(128, 89, "FMT", "BBnNZ", "Type,Length,Name,Format,Columns"); L = []
        for g, cs in groups.items():
            for part in range(0, len(cs), 9):
                sub = cs[part:part+9]; lab = "TimeUS,"+",".join(c.split(".")[-1][:6] for c in sub)
                if len(lab) > 63: lab = "TimeUS,"+",".join(c.split(".")[-1][:5] for c in sub)
                fmt(ty, 3+8+8*len(sub), (g[:3]+(str(part//9) if part else "")).upper(), "Q"+"d"*len(sub), lab); L.append((ty, num[sub].to_numpy(), len(sub))); ty += 1
        for k in range(len(t)):
            for typ, M, n in L:
                if M[k][0] == M[k][0]: f.write(HD+bytes([typ])+struct.pack(f"<Q{n}d", int(t[k]*1e6)+1000000, *M[k]))
def can(stem, num, groups, t, T0):    # 32-bit floats, two per frame, with a DBC
    import struct
    dbc = 'VERSION ""\n\nNS_ :\n\nBS_:\n\nBU_: FCC\n\n'; val = ""; L = []; i = 256
    for g, cs in groups.items():
        for p in range(0, len(cs), 2):
            sub = cs[p:p+2]; nm = f"{g}_{p//2}" if False else g+("" if p == 0 else f"_{p//2}"); dbc += f"BO_ {i} {nm}: 8 FCC\n"
            for j, c in enumerate(sub): dbc += f' SG_ {c.split(".", 1)[1].replace(".", "_")} : {32*j}|32@1- (1,0) [0|0] "" FCC\n'; val += f'SIG_VALTYPE_ {i} {c.split(".", 1)[1].replace(".", "_")} : 1;\n'
            dbc += "\n"; L.append((i, num[sub].to_numpy())); i += 1
    open(stem+".dbc", "w").write(dbc+val)
    with open(stem+".log", "w") as f:
        for k in range(0, len(t), 2):
            for c, M in L:
                kk = k if M[k][0] == M[k][0] else k+1 if k+1 < len(t) else k; v = M[kk]
                if v[0] == v[0]: f.write(f"({T0+t[kk]:.6f}) can0 {c:03X}#{struct.pack('<%df' % len(v), *v).ljust(8, bytes(1)).hex().upper()}\n")
if __name__ == "__main__": main()
