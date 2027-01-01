// AU1-AU3: every name rule of the *Found in this file* line, on names alone
import { describe, expect, it } from "vitest";
import type { RunInfo } from "./api";
import { copySets, drawAs, findIn, gncLayers, platformOf, quaternionGroups, truthNavPairs } from "./found";
import { CLASS_WORDS, detectObjects } from "./objectDetect";
import { NAMING_HEADER, namingHeader } from "./naming";

let k = 0;
const run = (names: string[], opts: { labels?: string[]; name?: string } = {}): RunInfo => {
  const id = `f${++k}`;
  return { id, name: opts.name ?? `${id}.csv`, format: "csv", signals: names.map((x) => ({ id: `${id}/${x}`, name: x,
    ...(opts.labels?.includes(x) ? { labels: { 0: "A", 1: "B" } } : {}) })) } as unknown as RunInfo;
};
const ids = (r: RunInfo) => findIn(r, [r]).map((f) => f.id);
const obj = (p: string) => [`${p}.lat`, `${p}.lon`, `${p}.alt`, `${p}.att.roll`, `${p}.att.pitch`, `${p}.att.yaw`];

describe("truth and navigation of one platform (AU2)", () => {
  it("6dof / ins, physics / nav: the owner's words are a truth and a navigation system", () => {
    for (const [a, b] of [["6dof", "ins"], ["physics", "nav"], ["truth", "ekf"], ["sim", "navigation"], ["groundtruth", "kf"]]) {
      const r = run(["time", ...obj(a), ...obj(b)]);
      const pairs = truthNavPairs(detectObjects(r).candidates);
      expect(pairs.map((p) => [p.truth.name, p.nav.name])).toEqual([[a, b]]);
      expect(ids(r)).toContain("truthnav");
    }
  });
  it("pairs by platform: uav1.truth with uav1.nav, never with uav2.nav", () => {
    expect(platformOf("uav1.truth")).toBe("uav1");
    expect(platformOf("6dof")).toBe("");
    const r = run([...obj("uav1.truth"), ...obj("uav1.nav"), ...obj("uav2.truth"), ...obj("uav2.nav")]);
    const pairs = truthNavPairs(detectObjects(r).candidates).map((p) => `${p.truth.prefix}>${p.nav.prefix}`);
    expect(pairs.sort()).toEqual(["uav1.truth>uav1.nav", "uav2.truth>uav2.nav"]);
  });
  it("no truth, or a receiver only: nothing to compare", () => {
    expect(ids(run([...obj("nav"), "gps.lat", "gps.lon"]))).not.toContain("truthnav");
    expect(ids(run([...obj("a"), ...obj("b")]))).not.toContain("truthnav");
  });
});

describe("sensors in several copies (AU3)", () => {
  it("IMU[0] / IMU[1] with the same fields", () => {
    const s = copySets(run(["IMU[0].AccX", "IMU[0].AccY", "IMU[0].TimeUS", "IMU[1].AccX", "IMU[1].AccY", "IMU[1].TimeUS"]).signals);
    expect(s).toHaveLength(1);
    expect(s[0].copies).toEqual(["IMU[0]", "IMU[1]"]);
    expect(s[0].fields.map((f) => f.field)).toEqual(["AccX", "AccY"]);          // not the time
    expect(s[0].fields[0].ids.map((x) => x.split("/")[1])).toEqual(["IMU[0].AccX", "IMU[1].AccX"]);
  });
  it("imu1 / imu2 when most fields are shared; XKF1 / XKF2 (different messages) are not copies", () => {
    expect(copySets(run(["imu1.ax", "imu1.ay", "imu1.az", "imu2.ax", "imu2.ay", "imu2.az"]).signals)[0].base).toBe("imu");
    expect(copySets(run(["XKF1.Roll", "XKF1.Pitch", "XKF1.TimeUS", "XKF2.AX", "XKF2.AY", "XKF2.TimeUS"]).signals)).toEqual([]);
  });
  it("a number on the field itself (RCOU.C1, motor1) is not a copy; one copy alone is none", () => {
    expect(copySets(run(["RCOU.C1", "RCOU.C2", "RCOU.C3"]).signals)).toEqual([]);
    expect(copySets(run(["imu[0].ax", "imu[0].ay"]).signals)).toEqual([]);
  });
});

describe("findIn (AU1)", () => {
  it("each find from its names: pairs, objects, modes, copies, actuators, byte columns", () => {
    const r = run(["time", "ctrl.roll_cmd", "ctrl.roll", "mode", ...obj("uav"), "imu[0].ax", "imu[1].ax", "act.throttle", "byte_0", "byte_1"], { labels: ["mode"] });
    const f = findIn(r, [r]);
    // a loop that holds an attitude is a vehicle's: what it has of a run is checked, however little (owner, 2026-12-25)
    expect(f.map((x) => x.id)).toEqual(["gnc", "pairs", "objects", "states", "copies", "effort", "bytes"]);
    expect(f.find((x) => x.id === "pairs")!.why).toEqual(["ctrl.roll_cmd → ctrl.roll"]);
    expect(f.find((x) => x.id === "states")!.why).toEqual(["mode"]);
  });
  it("End to end needs the evidence of a vehicle: a stage of guidance or navigation, a loop that holds an attitude (FI 6)", () => {
    const pump = run(["Phase", "RPM", "Flow [l/min]", "Pressure [bar]", "Current [A]", "MotorTemp [°C]", "Vibration [g]"], { labels: ["Phase"] });
    expect(ids(pump)).not.toContain("gnc");
    const heavy = run(["Mode", "Alt", "DesRoll", "Roll", "Pitch", "Motor1", "Motor2", "Motor3", "Motor4", "Vibe_Z", "Wind"]);
    expect(ids(heavy)).toContain("gnc");                  // its attitude loop and its motors: the parts it has are checked
    expect(ids(run(["speed_ref", "speed", "current"]))).not.toContain("gnc");
    // ArduPilot: the altitude loop (CTUN.DAlt / CTUN.Alt) is guidance, beside the attitude loops and the outputs
    const ardu = run(["ATT.DesRoll", "ATT.Roll", "CTUN.DAlt [m]", "CTUN.Alt [m]", "RCOU.C1", "RCOU.C2"]);
    expect(findIn(ardu, [ardu]).find((x) => x.id === "gnc")?.why).toEqual(expect.arrayContaining(["guidance", "control"]));
  });
  it("an object already on a map is not offered again", () => {
    const r = run(obj("uav"));
    expect(findIn(r, [r], () => true).map((x) => x.id)).not.toContain("objects");
  });
  it("three files with the same names: an envelope; two: none", () => {
    const a = run(["t", "x"]), b = run(["t", "x"]), c = run(["t", "x"]);
    expect(findIn(a, [a, b, c]).map((x) => x.id)).toContain("envelope");
    expect(findIn(a, [a, b]).map((x) => x.id)).not.toContain("envelope");
  });
  it("a file with plain names finds nothing", () => {
    expect(findIn(run(["time", "temperature", "pressure"]), [])).toEqual([]);
  });
  it("Name your signals' header (the example recording's) lights up every one-file find", () => {
    const r = run(NAMING_HEADER.split(","), { labels: ["mode"] });
    // N7: + the navigation check; N9: + end to end (control, actuators, navigation)
    expect(ids(r)).toEqual(["gnc", "pairs", "objects", "truthnav", "navcheck", "states", "copies", "effort"]);
    expect(findIn(r, [r]).find((x) => x.id === "pairs")!.n).toBe(3);
  });
});

describe("MT4: a recording built part by part", () => {
  it("posx / posy / posz with an origin are objects too, and truth vs navigation still pairs", () => {
    const r = run(namingHeader(["objects", "truthnav"], "xyz").split(","));
    expect(ids(r)).toEqual(["gnc", "objects", "truthnav"]);
    expect(detectObjects(r).candidates.map((c) => [c.prefix, c.pos, !!c.frameGuess])).toEqual([["6dof", "ned", true], ["ins", "ned", true]]);
  });
  it("only what was ticked", () => {
    expect(namingHeader(["pairs"])).toBe("time,ctrl.roll_cmd,ctrl.roll,ctrl.alt_cmd,ctrl.alt,ctrl.speed_cmd,ctrl.speed");
    expect(ids(run(namingHeader(["bytes"]).split(",")))).toEqual(["bytes"]);
  });
});

describe("MT4: the header is Python's columns() (svcore/example_data/make_automations_example.py)", () => {
  it("the same columns in the same order", () => {
    expect(NAMING_HEADER).toBe("time,mode,6dof.lat,6dof.lon,6dof.alt,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.lat,ins.lon,ins.alt,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,ctrl.roll_cmd,ctrl.roll,ctrl.alt_cmd,ctrl.alt,ctrl.speed_cmd,ctrl.speed,imu[0].ax,imu[0].ay,imu[0].az,imu[1].ax,imu[1].ay,imu[1].az,act.servo_elevator,act.throttle");
    expect(namingHeader(["objects", "truthnav", "bytes", "states"], "xyz")).toBe("time,mode,6dof.posx,6dof.posy,6dof.posz,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.posx,ins.posy,ins.posz,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,origin.lat,origin.lon,origin.alt,byte_0,byte_1,byte_2,byte_3,byte_4,byte_5,byte_6,byte_7");
  });
});

describe("N3: angles from a quaternion", () => {
  it("a whole quaternion with no angles of its own - in any of its spellings", () => {
    const r = run(["time", "ahrs.qw", "ahrs.qx", "ahrs.qy", "ahrs.qz", "vehicle_attitude.q[0]", "vehicle_attitude.q[1]", "vehicle_attitude.q[2]",
      "vehicle_attitude.q[3]", "nav.att.q0", "nav.att.q1", "nav.att.q2", "nav.att.q3", "nav.att.roll", "part.qw", "part.qx"]);
    expect(quaternionGroups(r).map((g) => g.prefix)).toEqual(["ahrs", "vehicle_attitude"]);     // nav has angles, part is not whole
    expect(ids(r)).toContain("angles");
    expect(ids(run(namingHeader(["angles"]).split(",")))).toEqual(["angles"]);
  });
});

describe("N9: end to end", () => {
  it("the layers a recording has, and the end-to-end recording lights them all", async () => {
    const { gncLayers, guidanceSignals } = await import("./found");
    const { END_TO_END } = await import("./naming");
    const r = run(namingHeader(END_TO_END).split(","), { labels: ["mode"] });
    expect(gncLayers(r)).toEqual(["sixdof", "sensors", "navigation", "guidance", "control", "actuators", "mixer"]);
    expect(guidanceSignals(r).map((id) => id.split("/")[1])).toEqual(["gdn.wp", "gdn.dist_wp", "gdn.course_cmd", "gdn.course", "wp.lat", "wp.lon",
      "gdn.acc_y_cmd", "gdn.acc_y", "gdn.alt_cmd", "gdn.alt", "gdn.speed_cmd", "gdn.speed", "gdn.spd_weight"]);
    // N16: the same header as the Python builder's (test_naming_recording reads this string)
    expect(namingHeader(END_TO_END)).toBe("time,mode,gdn.wp,gdn.dist_wp,gdn.course_cmd,gdn.course,wp.lat,wp.lon,target.lat,target.lon,target.alt,6dof.lat,6dof.lon,6dof.alt,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.lat,ins.lon,ins.alt,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,imu.acc_x,imu.acc_y,imu.acc_z,imu.gyro_x,imu.gyro_y,imu.gyro_z,6dof.alpha,6dof.beta,6dof.nz,6dof.p,6dof.q,6dof.r,6dof.mass,6dof.thrust,6dof.Ixx,6dof.Iyy,6dof.Izz,6dof.cg_x,gps.lat,gps.lon,gps.alt,baro.alt,mag.heading,airspeed.ias,gdn.acc_y_cmd,gdn.acc_y,gdn.alt_cmd,gdn.alt,gdn.speed_cmd,gdn.speed,gdn.spd_weight,ctrl.roll_cmd,ctrl.roll,ctrl.pitch_cmd,ctrl.pitch,ctrl.p_cmd,ctrl.p,ctrl.q_cmd,ctrl.q,act.aileron_l_cmd,act.aileron_l,act.aileron_r_cmd,act.aileron_r,act.vtail_l_cmd,act.vtail_l,act.vtail_r_cmd,act.vtail_r,mix.roll,mix.pitch,mix.yaw,mix.thrust,act.motor");
    expect(ids(r)).toContain("navcheck");
  });
});

it("every truth word is the truth of its navigation solution, on its own platform too", () => {
  for (const w of CLASS_WORDS.truth) for (const at of ["", "uav1_"]) {
    const names = [`${at}${w}`, `${at}nav`].flatMap((g) => ["lat", "lon", "alt"].map((k) => `${g}.${k}`));
    const r = { id: "r", name: "a.csv", signals: names.map((n) => ({ id: `r/${n}`, name: n })) } as never;
    expect(truthNavPairs(detectObjects(r).candidates).map((p) => [p.truth.prefix, p.nav.prefix]), w).toEqual([[at + w, at + "nav"]]);
    expect(platformOf(at + w), w).toBe(at ? "uav1" : "");
  }
});

describe("every word of a truth (svcore/object_names.json) is one here too, as in backend/tests/test_reference.py", () => {
  it.each(CLASS_WORDS.truth.flatMap((w) => [[w, "."], [w, "_"]]))("%s%slat: the navigation is compared with it, the 6-DOF stage is there", (w, sep) => {
    const r = run([...["lat", "lon", "alt"].map((x) => `${w}${sep}${x}`), "ins.lat", "ins.lon", "ins.alt", "baro.alt", "ctrl.roll_cmd", "ctrl.roll"]);
    expect(truthNavPairs(detectObjects(r).candidates).map((p) => [p.truth.name, p.nav.name])).toEqual([[w, "ins"]]);
    expect(gncLayers(r)).toContain("sixdof");
    expect(ids(r)).toEqual(expect.arrayContaining(["gnc", "truthnav"]));
  });
});

describe("each object's heights are its own (a truth counted from its start beside a receiver above the sea)", () => {
  const obj = (lat: string) => ({ id: lat, name: lat, kind: "uav", color: "#000", lat, lon: "r/lon", alt: "r/alt" }) as import("./store").MapObject;
  const high = { ref: "home" as const, under: 0, guess: true, of: { "r/truth.lat": "home" as const, "r/gnss.lat": "msl" as const } };
  it("home where it was read so, and said to be a guess; the sea's stay; one not named goes with the recording", () => {
    const [truth, gnss, wp] = ["r/truth.lat", "r/gnss.lat", "r/wp.lat"].map(obj);
    [truth, gnss, wp].forEach((o) => drawAs(o, high));
    expect([truth.altRef, truth.altGuess]).toEqual(["home", true]);
    expect([gnss.altRef, gnss.altGuess]).toEqual([undefined, undefined]);
    expect([wp.altRef, wp.altGuess]).toEqual(["home", true]);
  });
  it("read because it fits nothing else: no guess; on the ground: no height", () => {
    const a = obj("a"), b = obj("b");
    drawAs(a, { ref: "home", under: 600 }); drawAs(b, { ref: "ground", under: 600 });
    expect([a.altRef, a.altGuess, b.alt]).toEqual(["home", undefined, null]);
  });
});
