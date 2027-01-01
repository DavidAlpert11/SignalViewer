import { describe, expect, it } from "vitest";
import { detectAll, classify, detectObjects, parseName, type Candidate } from "./objectDetect";
import { workOf } from "./test/work";

let n = 0;
/** A file with these signal names (ids "<run>/<name>", as the backend makes them). */
const run = (names: string[], name = "rec.csv") => {
  const id = `r${++n}`;
  return { id, name, signals: names.map((x) => ({ id: `${id}/${x}`, name: x })) } as unknown as Parameters<typeof detectObjects>[0];
};
const short = (c: Candidate) => ({ prefix: c.prefix, cls: c.cls, ...Object.fromEntries(Object.entries(c.picks).map(([r, p]) => [r, p!.name])) });

const FIXTURE = ["time", "phys.lat", "phys.lon", "phys.alt", "phys.att.roll", "phys.att.pitch", "phys.att.yaw",
  "phys.vel.north", "phys.vel.east", "nav.lat", "nav.lon", "nav.alt", "nav.att.roll", "nav.att.pitch",
  "nav.att.yaw", "nav.vel.north", "nav.vel.east", "gps.lat", "gps.lon", "gps.alt"];

describe("detectObjects (N5)", () => {
  it("finds the fixture's three objects, each from its own prefix only", () => {
    const d = detectObjects(run(FIXTURE));
    expect(d.candidates.map(short)).toEqual([
      { prefix: "phys", cls: "truth", lat: "phys.lat", lon: "phys.lon", alt: "phys.alt", roll: "phys.att.roll", pitch: "phys.att.pitch", yaw: "phys.att.yaw", vn: "phys.vel.north", ve: "phys.vel.east" },
      { prefix: "nav", cls: "navigation", lat: "nav.lat", lon: "nav.lon", alt: "nav.alt", roll: "nav.att.roll", pitch: "nav.att.pitch", yaw: "nav.att.yaw", vn: "nav.vel.north", ve: "nav.vel.east" },
      { prefix: "gps", cls: "receiver", lat: "gps.lat", lon: "gps.lon", alt: "gps.alt" },
    ]);
    const [phys, , gps] = d.candidates;
    expect(phys.full).toBe(true);
    expect(phys.picks.roll).toMatchObject({ rule: "subgroup", via: "att", exact: true });
    expect(phys.clsWhy).toEqual({ word: "phys" });
    expect(gps.attitude).toBe("none");
    expect([phys.picks.vn?.name, phys.picks.ve?.name, phys.picks.vd]).toEqual(["phys.vel.north", "phys.vel.east", undefined]);   // N7: its velocity
    expect(gps.picks.vn).toBeUndefined();                       // position only: still proposed (owner's decision 2)
    expect(gps.missing).toEqual(["roll", "pitch", "yaw"]);
  });

  it("proposes every navigation solution and receiver", () => {
    const d = detectObjects(run(["nav1.lat", "nav1.lon", "nav2.lat", "nav2.lon", "ekf3.lat", "ekf3.lon", "gnss_2.lat", "gnss_2.lon"]));
    expect(d.candidates.map((c) => [c.prefix, c.cls])).toEqual([["nav1", "navigation"], ["nav2", "navigation"], ["ekf3", "navigation"], ["gnss_2", "receiver"]]);
  });

  it("reads _ prefixes, aliases, unit suffixes and sub-groups", () => {
    const d = detectObjects(run(["ins2_latitude", "ins2_lng", "ins2_alt_msl", "ins2_phi", "ins2_theta", "ins2_psi",
      "truth.pos.lat_deg", "truth.pos.lon_deg", "truth.euler.heading"]));
    const ins = d.candidates.find((c) => c.prefix === "ins2")!;
    expect(short(ins)).toMatchObject({ cls: "navigation", lat: "ins2_latitude", lon: "ins2_lng", alt: "ins2_alt_msl", roll: "ins2_phi", yaw: "ins2_psi" });
    expect(ins.picks.lat).toMatchObject({ rule: "prefix", exact: false, word: "latitude" });
    const tr = d.candidates.find((c) => c.prefix === "truth")!;
    expect(tr.picks.lat).toMatchObject({ rule: "subgroup", via: "pos", unit: { unit: "deg", from: "suffix" } });
    expect(tr.picks.yaw).toMatchObject({ via: "euler", word: "heading" });
  });

  it("classifies by whole segments, the deepest one deciding", () => {
    expect(classify("sim.nav").cls).toBe("navigation");
    expect(classify("sim.truth").cls).toBe("truth");
    expect(classify("sim")).toEqual({ cls: "truth", word: "sim" });
    expect(classify("test_rig").cls).toBe("other");            // "est" is not a substring match
    expect(classify("estimate").cls).toBe("other");
    expect(classify("ref").cls).toBe("other");                 // owner's Q2: ref is not truth
    expect(classify("GPS[1]")).toEqual({ cls: "receiver", known: "GPS" });
  });

  it("makes sim.nav and sim.truth two objects and sim none", () => {
    const d = detectObjects(run(["sim.nav.pos.lat", "sim.nav.pos.lon", "sim.nav.att.roll", "sim.truth.lat", "sim.truth.lon"]));
    expect(d.candidates.map((c) => c.prefix)).toEqual(["sim.truth", "sim.nav"]);   // truth first
  });

  it("keeps a CSV with ArduPilot names one aircraft: GPS position + ATT attitude (decision 5)", () => {
    const d = detectObjects(run(["Time", "GPS.Lat [deg]", "GPS.Lng [deg]", "GPS.Alt [m]", "ATT.Roll [deg]", "ATT.Pitch [deg]", "ATT.Yaw [deg]", "GroundSpeed [m/s]"]));
    expect(d.candidates).toHaveLength(1);
    const c = d.candidates[0];
    expect(short(c)).toMatchObject({ prefix: "GPS", cls: "receiver", lat: "GPS.Lat [deg]", yaw: "ATT.Yaw [deg]" });
    expect(c.picks.yaw).toMatchObject({ rule: "known", via: "ATT" });
    expect(c.picks.lat!.unit).toEqual({ unit: "deg", from: "brackets" });
  });

  it("a copter log: POS + ATT first, the receivers and the backup AHRS beside it", () => {
    const d = detectObjects(run(["POS.Lat [deg]", "POS.Lng [deg]", "POS.Alt [m]", "ATT.Roll [deg]", "ATT.Pitch [deg]", "ATT.Yaw [deg]",
      "ATT.DesRoll [deg]", "GPS[0].Lat [deg]", "GPS[0].Lng [deg]", "GPS[0].Alt [m]", "GPS[1].Lat [deg]", "GPS[1].Lng [deg]",
      "AHR2.Roll [deg]", "AHR2.Pitch [deg]", "AHR2.Yaw [deg]", "AHR2.Lat [deg]", "AHR2.Lng [deg]", "AHR2.Alt [m]"], "copter.bin"));
    expect(d.candidates.map((c) => [c.prefix, c.cls, c.attitude])).toEqual([
      ["POS", "navigation", "angles"], ["AHR2", "navigation", "angles"], ["GPS[0]", "receiver", "none"], ["GPS[1]", "receiver", "none"]]);
    expect(d.candidates[0].picks.roll).toMatchObject({ name: "ATT.Roll [deg]", rule: "known" });   // not DesRoll
  });

  it("PX4: the global position with the attitude quaternion", () => {
    const d = detectObjects(run(["vehicle_global_position.lat", "vehicle_global_position.lon", "vehicle_global_position.alt",
      "vehicle_attitude.q[0]", "vehicle_attitude.q[1]", "vehicle_attitude.q[2]", "vehicle_attitude.q[3]",
      "vehicle_gps_position.lat", "vehicle_gps_position.lon"], "px4.ulg"));
    const g = d.candidates[0];
    expect([g.prefix, g.attitude, g.picks.qz?.name]).toEqual(["vehicle_global_position", "quaternion", "vehicle_attitude.q[3]"]);
    expect(d.candidates[1].prefix).toBe("vehicle_gps_position");
  });

  it("positions in metres: NED under a position sub-group, ECEF by its word; velocities are not positions", () => {
    const d = detectObjects(run(["tgt.pos.north", "tgt.pos.east", "tgt.pos.down", "ship.ecef.x", "ship.ecef.y", "ship.ecef.z",
      "nav.vel.north", "nav.vel.east", "nav.vel.down"]));
    expect(d.candidates.map((c) => [c.prefix, c.pos, c.picks.px?.name])).toEqual([["tgt", "ned", "tgt.pos.north"], ["ship", "ecef", "ship.ecef.x"]]);
  });

  it("a plain lat / lon file is one object named after the file", () => {
    const d = detectObjects(run(["Time", "lat", "lon"], "obj_ship.csv"));
    expect(d.candidates.map((c) => [c.prefix, c.name])).toEqual([["", "obj_ship"]]);
  });

  it("explains the near misses", () => {
    const d = detectObjects(run(["nav.lat", "nav.lon", "nav.yaw_cmd", "nav.lattitude", "nav.posLat", "nav2.latitude_deg", "nav2.lon"]));
    const nav = d.candidates.find((c) => c.prefix === "nav")!;
    expect(nav.nearMisses.map((m) => [m.name, m.why, m.role])).toEqual([
      ["nav.yaw_cmd", "suffix", "yaw"], ["nav.lattitude", "spelling", "lat"]]);                // (nav.posLat is read as it is meant: plainNames.ts)
    expect(nav.nearMisses[0].detail).toBe("_cmd");
    expect(d.candidates.find((c) => c.prefix === "nav2")).toBeTruthy();   // a unit suffix is accepted
    expect(parseName("tgt.pos.x").miss).toMatchObject({ why: "noframe" });
  });

  it("reports a prefix with half a position", () => {
    const d = detectObjects(run(["radar.lat", "radar.range"]));
    expect(d.candidates).toEqual([]);
    expect(d.incomplete).toEqual([{ runId: expect.any(String), prefix: "radar", has: ["lat"], missing: ["lon"] }]);
  });

  /** Lists of a big recording: a few positions among other names (with metres and origins: L1); an object in every two names; names that end like an axis. */
  const LISTS: Record<string, (i: number) => string> = {
    "a few positions": (i) => (i % 50 === 0 ? `obj${i}.lat` : i % 50 === 1 ? `obj${i - 1}.lon` : `sys${i % 20}.sig${i}_val`),
    "positions in metres": (i) => {
      const k = Math.floor(i / 50), j = i % 50;
      return j < 3 ? `obj${k}.ned.${"xyz"[j]}` : j < 6 ? `veh${k}.pos.${["north", "east", "up"][j - 3]}` : j < 9 ? `o${k}.origin.${["lat", "lon", "alt"][j - 6]}` : `sys${i % 20}.sig${i}_val`;
    },
    "all objects": (i) => `obj${i >> 1}.${i % 2 ? "lon" : "lat"}`,
    "ends like an axis": (i) => `unit${i % 40}.board${i % 7}.sensor${i}_${"xyz"[i % 3]}`,
  };
  const names = (of: string, count: number) => Array.from({ length: count }, (_, i) => LISTS[of](i));

  // The work is counted (test/work.ts), not timed: 100 ms was 104 on a busy machine with nothing wrong. Measured 2026-12-31: 103, 183, 203, 173 steps a
  // name. A new rule for names may raise them a little: raise the limit with it. More is a fault of the kinds this found when they were put in: each
  // prefix looked for through all of them (1454 and 2704, all objects), a name measured against every word (413), the velocity table for every name
  // (164), the whole path cut for every axis (196)
  it.each([["a few positions", 130, 100], ["positions in metres", 215, 200], ["all objects", 260, 2500], ["ends like an axis", 190, 0]])(
    "5000 names take little work: %s", (of, most, objects) => {
      const r = run(names(of, 5000));
      let d = detectObjects(run([]));
      const steps = workOf(() => { d = detectObjects(r); }) / 5000;
      expect(steps).toBeLessThan(most);
      expect(steps).toBeGreaterThan(most / 2);                      // (it counts what it should)
      expect(d.candidates).toHaveLength(objects);
      expect(detectObjects(r)).toBe(d);                             // worked out once for a list
      expect(workOf(() => { detectObjects(r); })).toBeLessThan(20);
    });

  it("twice the names, twice the work", () => {
    for (const of of ["a few positions", "all objects", "ends like an axis"]) {
      const [small, big] = [2500, 5000].map((k) => { const r = run(names(of, k)); return workOf(() => { detectObjects(r); }); });
      expect(big / small, of).toBeLessThan(2.1);
    }
  });
});

/* ---- L1-L3 (round of 2026-11-10): positions in metres, flight-log lanes, origins ------------------ */
const one = (names: string[]) => detectObjects(run(names)).candidates;
const xyz = (pre: string, a: string[]) => a.map((x) => pre + x);

describe("positions in metres by name (L1)", () => {
  it("F3: x / y / z under a NED / ENU frame word, in any form", () => {
    for (const [names, prefix, pos] of [
      [xyz("nav.ned.", ["x", "y", "z"]), "nav", "ned"], [xyz("nav.", ["x_ned", "y_ned", "z_ned"]), "nav", "ned"],
      [xyz("nav.pos_ned_", ["x", "y", "z"]), "nav", "ned"], [xyz("nav.pos.ned.", ["x", "y", "z"]), "nav", "ned"],
      [xyz("tgt.enu.", ["x", "y", "z"]), "tgt", "enu"], [xyz("tgt.", ["x_enu", "y_enu", "z_enu"]), "tgt", "enu"],
    ] as [string[], string, string][]) {
      const c = one(names);
      expect(c.map((x) => [x.prefix, x.pos]), names[0]).toEqual([[prefix, pos]]);
      expect(c[0].picks.px!.name).toBe(names[0]);
      expect(c[0].picks.pz!.name).toBe(names[2]);
    }
  });

  it("F4: ECEF glued, suffix and upper-case forms", () => {
    for (const names of [xyz("ship.ecef", ["X", "Y", "Z"]), xyz("ship.", ["X_ECEF", "Y_ECEF", "Z_ECEF"]), xyz("ship.ecef_", ["X", "Y", "Z"]),
      xyz("ship.", ["x_ecef", "y_ecef", "z_ecef"]), xyz("ship.ecef_", ["x [m]", "y [m]", "z [m]"]), xyz("ship.", ["ecef_x_m", "ecef_y_m", "ecef_z_m"])]) {
      expect(one(names).map((x) => [x.prefix, x.pos, x.picks.px?.name]), names[0]).toEqual([["ship", "ecef", names[0]]]);
    }
    // MT3 (owner, 2026-12-08, over F4's "a glued x only with a frame word"): posX / posY / posZ is a position, taken as NED
    expect(one(["nav.posX", "nav.posY", "nav.posZ"]).map((x) => [x.prefix, x.pos, x.frameGuess])).toEqual([["nav", "ned", true]]);
  });

  it("F5: the frame is decided by the whole group: north / east with up is ENU", () => {
    const c = one(xyz("boat.pos.", ["north", "east", "up"]))[0];
    expect([c.prefix, c.pos, c.picks.px?.name, c.picks.py?.name, c.picks.pz?.name]).toEqual(["boat", "enu", "boat.pos.east", "boat.pos.north", "boat.pos.up"]);
    expect(one(xyz("tgt.pos.", ["north", "east", "down"]))[0].pos).toBe("ned");
  });

  it("F6: single letters n / e / d only right under a position or frame sub-group", () => {
    const c = one(xyz("rov.pos.", ["n", "e", "d"]))[0];
    expect([c.prefix, c.pos, c.picks.px?.name]).toEqual(["rov", "ned", "rov.pos.n"]);
    expect(one(xyz("rov.ned.", ["n", "e", "d"]))[0].pos).toBe("ned");
    expect(one(xyz("nav.", ["n", "e", "d"]))).toEqual([]);                     // nav.n is not a position
  });

  it("F9: flat velocity fields right under a prefix with a position", () => {
    const c = one(["nav.lat", "nav.lon", "nav.alt", "nav.vel_n", "nav.vel_e", "nav.vel_d", "spd.vn", "spd.ve"]);
    expect(c.map((x) => [x.prefix, x.picks.vn?.name, x.picks.vd?.name])).toEqual([["nav", "nav.vel_n", "nav.vel_d"]]);
  });

  it("units: a position in cm is found but flagged, metres are fine; bare x / y / z stay a near miss", () => {
    expect(one(xyz("ship.ecef_", ["x [cm]", "y [cm]", "z [cm]"]))[0].badUnit).toBe("cm");
    expect(one(xyz("ship.ecef_", ["x [m]", "y [m]", "z [m]"]))[0].badUnit).toBeUndefined();
    expect(parseName("/odom.pose.pose.position.x").miss).toMatchObject({ why: "noframe" });   // F10, Q3
  });
});

const COPTER = ["POS.Lat [deg]", "POS.Lng [deg]", "POS.Alt [m]", "ATT.Roll [deg]", "ATT.Pitch [deg]", "ATT.Yaw [deg]",
  ...[0, 1].flatMap((k) => ["Roll [deg]", "Pitch [deg]", "Yaw [deg]", "VN [m/s]", "VE [m/s]", "VD [m/s]", "PN [m]", "PE [m]", "PD [m]"].map((f) => `XKF1[${k}].${f}`)),
  "ORGN[0].Lat [deg]", "ORGN[0].Lng [deg]", "ORGN[0].Alt [m]", "GPS[0].Lat [deg]", "GPS[0].Lng [deg]", "GPS[0].Alt [m]"];

describe("flight-log groups with local positions (L2) and their origins (L3)", () => {
  it("F1: every ArduPilot EKF3 lane, after POS, with its own angles, velocity and the EKF origin", () => {
    const c = one(COPTER);
    expect(c.map((x) => x.prefix)).toEqual(["POS", "XKF1[0]", "XKF1[1]", "GPS[0]"]);
    const lane = c[1];
    expect([lane.pos, lane.attitude, lane.cls, lane.picks.roll?.name, lane.picks.vd?.name, lane.picks.pz?.name])
      .toEqual(["ned", "angles", "navigation", "XKF1[0].Roll [deg]", "XKF1[0].VD [m/s]", "XKF1[0].PD [m]"]);
    expect(lane.picks.roll?.rule).toBe("prefix");                            // its own, not ATT's
    expect(lane.origin).toEqual({ ids: ["r", "ORGN[0].Lat [deg]", "ORGN[0].Lng [deg]", "ORGN[0].Alt [m]"].slice(1).map((n) => `${c[1].runId}/${n}`), via: "ORGN[0]", rule: "known" });
    expect(c[2].lane).toEqual({ ekf: "EKF3", n: 1 });
    expect(one(["NKF1[0].PN", "NKF1[0].PE", "NKF1[0].PD", "NKF1[0].Roll"])[0]).toMatchObject({ prefix: "NKF1[0]", pos: "ned", lane: { ekf: "EKF2", n: 0 } });
  });

  it("F2: PX4 and MAVLink local positions (x / y / z are NED there), with their origins", () => {
    const px4 = one(["vehicle_local_position.x", "vehicle_local_position.y", "vehicle_local_position.z", "vehicle_local_position.vx",
      "vehicle_local_position.vy", "vehicle_local_position.vz", "vehicle_local_position.heading", "vehicle_local_position.ref_lat",
      "vehicle_local_position.ref_lon", "vehicle_local_position.ref_alt", ...[0, 1, 2, 3].map((i) => `vehicle_attitude.q[${i}]`)]);
    expect(px4.map((x) => [x.prefix, x.pos, x.attitude, x.picks.vn?.name])).toEqual([["vehicle_local_position", "ned", "quaternion", "vehicle_local_position.vx"]]);
    expect(px4[0].origin).toMatchObject({ via: "vehicle_local_position.ref", rule: "own", moves: true });
    const mav = one(["LOCAL_POSITION_NED.x", "LOCAL_POSITION_NED.y", "LOCAL_POSITION_NED.z", "GPS_GLOBAL_ORIGIN.latitude [deg]",
      "GPS_GLOBAL_ORIGIN.longitude [deg]", "GPS_GLOBAL_ORIGIN.altitude [m]", "ATTITUDE.roll [rad]", "ATTITUDE.pitch [rad]", "ATTITUDE.yaw [rad]"]);
    expect(mav.map((x) => [x.prefix, x.pos, x.attitude, x.origin?.via])).toEqual([["LOCAL_POSITION_NED", "ned", "angles", "GPS_GLOBAL_ORIGIN"]]);
  });

  it("F7: origins and home points are never objects (nor incomplete)", () => {
    const d = detectObjects(run([...COPTER, "HOME_POSITION.latitude", "HOME_POSITION.longitude", "HOME_POSITION.altitude", "home.lat", "home.lon"]));
    expect(d.candidates.map((x) => x.prefix)).not.toContain("ORGN[0]");
    expect(d.candidates.map((x) => x.prefix)).not.toContain("HOME_POSITION");
    expect(d.incomplete.map((x) => x.prefix)).not.toContain("home");
    expect(one(["vehicle_local_position.ref_lat", "vehicle_local_position.ref_lon", "vehicle_local_position.ref_alt"])).toEqual([]);
  });

  it("origins: own, sibling above, and none", () => {
    const f = one(["time", ...xyz("tgt.ned.", ["x", "y", "z"]), ...xyz("ship.ecef_", ["x", "y", "z"]), ...xyz("boat.pos.", ["north", "east", "up"]),
      ...xyz("rov.pos.", ["n", "e", "d"]), "origin.lat", "origin.lon", "origin.alt"]);
    expect(f.map((x) => [x.prefix, x.pos, x.origin?.via, x.origin?.rule])).toEqual([
      ["tgt", "ned", "origin", "sibling"], ["ship", "ecef", undefined, undefined], ["boat", "enu", "origin", "sibling"], ["rov", "ned", "origin", "sibling"]]);
    expect(one([...xyz("sim.tgt.ned.", ["x", "y", "z"]), "sim.tgt.ref_lat", "sim.tgt.ref_lon", "sim.tgt.ref_alt"])[0].origin).toMatchObject({ via: "sim.tgt.ref", rule: "own" });
    expect(one(xyz("tgt.ned.", ["x", "y", "z"]))[0].origin).toBeUndefined();
    // beside it only with a class word (sim.nav_ref beside sim.tgt); an unrelated top-level x.origin is not its origin
    expect(one([...xyz("sim.tgt.ned.", ["x", "y", "z"]), "sim.nav_ref_lat", "sim.nav_ref_lon", "sim.nav_ref_alt"])[0].origin).toMatchObject({ via: "sim.nav_ref", rule: "sibling" });
    expect(one([...xyz("tgt.ned.", ["x", "y", "z"]), "boat.origin.lat", "boat.origin.lon", "boat.origin.alt"])[0].origin).toBeUndefined();
    expect(one([...xyz("a.tgt.ned.", ["x", "y", "z"]), "a.origin.lat", "a.origin.lon"])[0].origin).toBeUndefined();   // no altitude: not an origin
  });

  it("keeps the older flight-log behaviour", () => {
    expect(one(["XKF1[0].Roll", "XKF1[0].Pitch", "XKF1[0].Yaw"])).toEqual([]);          // angles only: no object
    const g = one(["Time", "GPS.Lat [deg]", "GPS.Lng [deg]", "ATT.Roll [deg]", "XKF1[0].Roll [deg]"]);
    expect(g.map((x) => [x.prefix, x.picks.roll?.name])).toEqual([["GPS", "ATT.Roll [deg]"]]);
  });
});

describe("the names file (REV-S3)", () => {
  it("adds an object the names do not tell and sets a found object's class", () => {
    const r = { ...run(["time", "gps_lat", "gps_lon", "gps_alt", "SIM.Lat", "SIM.Lng", "SIM.Alt"]),
      names: { file: "x.names.json", pairs: [], notPairs: [], roles: { SIM: "navigation" },
        objects: [{ name: "Truck", lat: "gps_lat", lon: "gps_lon", alt: "gps_alt", cls: "receiver" }, { name: "Gone", lat: "a", lon: "b" }] } };
    const d = detectObjects(r);
    const truck = d.candidates.find((c) => c.name === "Truck")!;
    expect(short(truck)).toEqual({ prefix: "Truck", cls: "receiver", lat: "gps_lat", lon: "gps_lon", alt: "gps_alt" });
    expect(truck.picks.lat!.rule).toBe("names");
    expect(d.candidates.find((c) => c.name === "SIM")!.cls).toBe("navigation");
    expect(d.candidates.some((c) => c.name === "Gone")).toBe(false);         // its signals are not in this file
    expect(detectObjects({ ...r, names: undefined }).candidates.some((c) => c.name === "Truck")).toBe(false);
  });
});

describe("INS-L3: plain x / y / z beside a site file (as backend/tests/test_inspection_local.py)", () => {
  const xyz = (p: string) => ["x", "y", "z"].map((a) => p + a);
  const run = (names: string[], site = true) => ({ id: "r", name: "a.csv", signals: names.map((n) => ({ id: `r/${n}`, name: n })),
    ...(site ? { siteOrigin: { at: [32, 35, 10], via: "site.json" } } : {}) }) as never;
  const names = [...xyz("truth_"), ...xyz("ins2."), ...xyz("target_"), ...xyz("uav.sim."), ...xyz("six_dof_"), ...xyz("a.six_dof."), ...xyz("veh.pos.")];
  it("are positions only where the file gives the origin", () => {
    const got = detectObjects(run(names)).candidates;
    expect(got.map((c) => [c.name, c.cls, c.aim, c.origin?.rule]).sort()).toEqual([["a.six_dof", "truth", undefined, "site"], ["ins2", "navigation", undefined, "site"], ["six_dof", "truth", undefined, "site"], ["target", "other", "target", "site"],
      ["truth", "truth", undefined, "site"], ["uav.sim", "truth", undefined, "site"], ["veh", "other", undefined, "site"]]);
    expect(detectObjects(run(names, false)).candidates).toEqual([]);
    expect(detectAll([run(names, false)]).length).toBe(7);        // the dialog offers them, to be placed by hand
  });
  it("never are when the name holds another quantity, or says nothing", () => {
    for (const p of ["vel_true_", "nav_err_", "ekf_sigma_", "truth.vel.", "nav.acc.", "sim_gyro_", "force_", "imu_", "err_", "tank_", "acc_cmd_", "truth_axis_", ""])
      expect(detectObjects(run(xyz(p))).candidates, p).toEqual([]);
  });
});

describe("a flat triple in metres (2026-12-25)", () => {
  const cand = (...names: string[]) => detectObjects({ id: "r", name: "autopilot.csv", signals: names.map((n) => ({ id: `r/${n}`, name: n })) } as never).candidates[0];
  it("pos_east_m / pos_north_m / pos_up_m is a position, as pos.east is; a velocity of the same words is not", () => {
    const c = cand("roll_deg", "pitch_deg", "heading_deg", "pos_east_m", "pos_north_m", "pos_up_m");
    expect([c.pos, c.picks.px?.id, c.picks.py?.id, c.picks.pz?.id]).toEqual(["enu", "r/pos_east_m", "r/pos_north_m", "r/pos_up_m"]);
    expect(cand("pos_north", "pos_east", "pos_down").pos).toBe("ned");
    expect(cand("vel_east", "vel_north", "vel_up")).toBeUndefined();
    expect(cand("wind_east_m", "wind_north_m", "wind_up_m")).toBeUndefined();
  });
});

describe("XY-1: pairs on a flat ground", () => {
  const run = (...names: string[]) => ({ id: "r", name: "sim.csv", signals: names.map((n) => ({ id: `r/${n}`, name: n })) as never });
  const flat = (...names: string[]) => detectObjects(run(...names)).flat.map((c) => [c.name, c.pos, c.picks.px!.name, c.picks.py!.name]);
  it("each way a pair is written: x to the right and y up, unless the names say north and east", () => {
    expect(flat("t", "car1.x", "car1.y", "car2_x_m", "car2_y_m", "x", "y [m]")).toEqual([["car1", "enu", "car1.x", "car1.y"], ["car2", "enu", "car2_x_m", "car2_y_m"], ["sim", "enu", "x", "y [m]"]]);
    expect(flat("a.north", "a.east", "b.pos_n", "b.pos_e", "c.ned.x", "c.ned.y", "d.posx", "d.posy")).toEqual([
      ["a", "ned", "a.north", "a.east"], ["b", "ned", "b.pos_n", "b.pos_e"], ["c", "ned", "c.ned.x", "c.ned.y"], ["d", "enu", "d.posx", "d.posy"]]);
  });
  it("is only offered: never among the objects that are added by themselves", () => {
    const d = detectObjects(run("car1.x", "car1.y"));
    expect(d.candidates).toEqual([]);
    expect(detectAll([run("car1.x", "car1.y")]).map((c) => c.flat)).toEqual([true]);
  });
  it("another quantity, a third axis, one axis alone, a speed: no pair", () => {
    expect(flat("acc.x", "acc.y", "imu.gyro_x", "imu.gyro_y", "wind_x", "wind_y", "a.x", "a.y", "a.z", "b.x", "c.x [m/s]", "c.y [m/s]", "e.x_err", "e.y_err")).toEqual([]);
    expect(flat("POS.x", "vel.north", "vel.east", "a.n", "a.e")).toEqual([]);
  });
  it("a length in another unit is found and flagged", () => {
    expect(detectObjects(run("a.x_cm", "a.y_cm")).flat[0].badUnit).toBe("cm");
  });
});
