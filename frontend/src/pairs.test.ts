import { describe, expect, it, vi } from "vitest";
vi.mock("./store", () => ({ actions: {}, useApp: { getState: () => ({}) } }));
vi.mock("./api", () => ({ api: {} }));
import { diffRule, nameDiff, namePattern, pairNames, pairSides, pairSignals, selectionPairs, sideNames, splitSelection } from "./pairs";
import type { RunInfo } from "./api";

const run = (id: string, name: string, sigs: string[]) => ({ id, name, path: "", format: "csv", samples: 1, start: 0, end: 1,
  signals: sigs.map((s) => ({ id: `${id}/${s}`, name: s })) }) as unknown as RunInfo;
const RUNS = [run("a", "flight_a.csv", ["IMU.x", "IMU.y", "IMU.z", "IMU2.x", "IMU2.y", "IMU2.z", "Speed [m/s]"]),
  run("b", "flight_b", ["IMU.x", "IMU.y", "IMU.z", "Speed [m/s]"])];
const nameOf = (id: string) => id.slice(id.indexOf("/") + 1);

describe("TR19: pairs", () => {
  it("pairs by order: the shorter list sets how many", () => {
    expect(pairSignals(["a/IMU.x", "a/IMU.y", "a/IMU.z"], ["b/IMU.x", "b/IMU.y"], "order", nameOf))
      .toEqual({ pairs: [["a/IMU.x", "b/IMU.x"], ["a/IMU.y", "b/IMU.y"]], left: ["a/IMU.z"] });
  });
  it("pairs by names: the same name, then the same last part - in A's order whatever B's", () => {
    const p = pairSignals(["a/IMU.x", "a/IMU.y", "a/IMU.z"], ["a/IMU2.z", "a/IMU2.x", "a/IMU2.y"], "names", nameOf);
    expect(p.pairs).toEqual([["a/IMU.x", "a/IMU2.x"], ["a/IMU.y", "a/IMU2.y"], ["a/IMU.z", "a/IMU2.z"]]);
    expect(p.left).toEqual([]);
    const f = pairSignals(["a/Speed [m/s]", "a/IMU.x"], ["b/IMU.x", "b/Speed [m/s]"], "names", nameOf);
    expect(f.pairs).toEqual([["a/Speed [m/s]", "b/Speed [m/s]"], ["a/IMU.x", "b/IMU.x"]]);
  });
  it("a last part found twice is not guessed", () => {
    const p = pairSignals(["a/IMU.x", "a/GPS.x"], ["b/BARO.x"], "names", nameOf);
    expect(p.pairs).toEqual([]);
    expect(p.left.sort()).toEqual(["a/GPS.x", "a/IMU.x", "b/BARO.x"]);
  });
  it("a selection of two files or two prefixes splits by itself", () => {
    const files = splitSelection(["a/IMU.x", "a/IMU.y", "b/IMU.x", "b/IMU.y"], RUNS);
    expect(files?.A).toEqual(["a/IMU.x", "a/IMU.y"]);
    expect(files?.label).toEqual(["flight_a", "flight_b"]);
    const pre = splitSelection(["a/IMU.x", "a/IMU.y", "a/IMU.z", "a/IMU2.x", "a/IMU2.y", "a/IMU2.z"], RUNS);
    expect(pre?.label).toEqual(["IMU", "IMU2"]);
    expect(splitSelection(["a/IMU.x", "a/IMU.y", "a/IMU2.x", "a/Speed [m/s]"], RUNS)).toBeNull();
    expect(splitSelection(["a/IMU.x", "b/IMU.x"], RUNS)).toBeNull();       // two: the plain A − B
  });
  it("names: the group by its sides, each member by its pair", () => {
    expect(pairNames([["a/IMU.x", "a/IMU2.x"], ["a/IMU.y", "a/IMU2.y"]], "sub", ["IMU", "IMU2"], nameOf))
      .toEqual({ group: "IMU − IMU2", members: ["x", "y"] });
    expect(pairNames([["a/kp", "a/kd"]], "div", ["A", "B"], nameOf).members).toEqual(["kp_kd"]);
    expect(sideNames(["a/IMU.x", "a/IMU.y"], ["b/IMU.x", "b/IMU.y"], RUNS)).toEqual(["flight_a", "flight_b"]);
    expect(sideNames(["a/IMU.x"], ["a/IMU2.x"], RUNS)).toEqual(["IMU", "IMU2"]);
  });
});

/* MT6: vx, vy, vz with vx1, vy1, vz1 - one name difference pairs them all, however they were chosen */
const FLAT = [run("f", "sim.csv", ["vx", "vy", "vz", "vx1", "vy1", "vz1", "u", "v", "w", "vel_n", "vel_e", "vel_d"])];
describe("MT6: pairs by one name difference, or by the order chosen", () => {
  it("the difference of two names", () => {
    expect(nameDiff("vx", "vx1")).toEqual(["", "1"]);
    expect(nameDiff("nav.vel_n [m/s]", "nav2.vel_n [m/s]")).toEqual(["", "2"]);
    expect(namePattern(["vx", "vy", "vz"])).toBe("v*");
    expect(namePattern(["vx1", "vy1", "vz1"])).toBe("v*1");
  });
  it("one rule for every pair, never a guess per pair", () => {
    expect(diffRule(["f/vx", "f/vy", "f/vz"], ["f/vz1", "f/vx1", "f/vy1"], nameOf)).toEqual([["f/vx", "f/vx1"], ["f/vy", "f/vy1"], ["f/vz", "f/vz1"]]);
    expect(diffRule(["f/vx", "f/vy"], ["f/u", "f/vy1"], nameOf)).toBeNull();
    // in the Pairs panel, by names: vx with vx1 now (the last part alone could not)
    expect(pairSignals(["f/vx", "f/vy", "f/vz"], ["f/vx1", "f/vy1", "f/vz1"], "names", nameOf).left).toEqual([]);
  });
  it("a selection in the list's order (vx, vx1, vy, vy1 ...) splits by the difference, the first chosen on the A side", () => {
    const sp = selectionPairs(["f/vx", "f/vx1", "f/vy", "f/vy1", "f/vz", "f/vz1"], FLAT)!;
    expect([sp.how, sp.label, sp.members, sp.pairs]).toEqual(["diff", ["v*", "v*1"], ["x", "y", "z"],
      [["f/vx", "f/vx1"], ["f/vy", "f/vy1"], ["f/vz", "f/vz1"]]]);
    expect(selectionPairs(["f/vx1", "f/vy1", "f/vz1", "f/vx", "f/vy", "f/vz"], FLAT)!.pairs[0]).toEqual(["f/vx1", "f/vx"]);
  });
  it("names with nothing in common: two runs chosen with Shift - the first half with the second, in order", () => {
    const sp = selectionPairs(["f/u", "f/v", "f/w", "f/vel_n", "f/vel_e", "f/vel_d"], FLAT)!;
    expect(sp.how).toBe("order");
    expect(sp.pairs).toEqual([["f/u", "f/vel_n"], ["f/v", "f/vel_e"], ["f/w", "f/vel_d"]]);
    expect(sp.label[1]).toBe("vel_*");
  });
  it("two files keep their names (as TR19)", () => {
    expect(selectionPairs(["a/IMU.x", "a/IMU.y", "b/IMU.x", "b/IMU.y"], RUNS)).toMatchObject({ how: "names", label: ["flight_a", "flight_b"] });
    expect(pairSides([["a/IMU.x", "a/IMU2.x"]], RUNS).label).toEqual(["IMU", "IMU2"]);
    expect(selectionPairs(["f/vx", "f/vy"], FLAT)).toBeNull();                 // two: the plain A − B
  });
});
