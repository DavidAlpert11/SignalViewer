import { describe, expect, it, vi } from "vitest";
const state: { runs: unknown[]; lang: string; ws: object } = { runs: [], lang: "en", ws: {} };
vi.mock("./store", () => ({ actions: {}, useApp: { getState: () => state } }));
vi.mock("./api", () => ({ api: {} }));
import { acrossRecordings, gridNote, loadVectorOps, quickOpItems, twoLabel } from "./quickOps";
import { quickLabels } from "./quickLabels";
import { vectorItemKeys, setsOf } from "./vectorOps";
import type { RunInfo } from "./api";

await loadVectorOps();          // FINB: loaded on idle in the app

const run = (id: string, name: string, tag: string, sigs: string[], extra: Partial<RunInfo> = {}) => ({ id, name, path: "", format: "csv", samples: 1,
  start: 0, end: 1, tag, color: "#000", signals: sigs.map((s) => ({ id: `${id}/${s}`, name: s })), ...extra }) as unknown as RunInfo;
const RUNS = [run("a", "flight_a.csv", "A", ["Roll [deg]", "Pitch [deg]", "ATT.Yaw"]), run("b", "flight_b.csv", "B", ["Roll [deg]", "Pitch [deg]"]),
  run("c", "flight_c.csv", "C", ["Roll [deg]", "Pitch [deg]"])];

describe("MR10: quick operations", () => {
  it("names A and B in the items: the name without its unit, with the recording's tag across recordings", () => {
    const l = quickLabels(["a/Roll [deg]", "b/Roll [deg]"], RUNS);
    expect(l.get("a/Roll [deg]")).toBe("Roll·A");
    expect(twoLabel("sub", "Roll·A", "Roll·B")).toBe("Roll·A − Roll·B");
    expect(twoLabel("sub", "Roll·A", "Roll·B", true)).toBe("Roll·B − Roll·A");
    expect(twoLabel("absdiff", "Roll·A", "Roll·B")).toBe("|Roll·A − Roll·B|");
    expect(twoLabel("div", "x", "y")).toBe("x ÷ y");
    // one recording: no tags
    expect(quickLabels(["a/Roll [deg]", "a/Pitch [deg]"], RUNS).get("a/Pitch [deg]")).toBe("Pitch");
  });
  it("the same signals from several recordings line up by name, in the recordings' order", () => {
    const ac = acrossRecordings(["b/Pitch [deg]", "b/Roll [deg]", "a/Roll [deg]", "a/Pitch [deg]"], RUNS);
    expect(ac?.recs.map((r) => r.id)).toEqual(["a", "b"]);
    expect(ac?.recs[1].sigs).toEqual(["b/Roll [deg]", "b/Pitch [deg]"]);
    expect(ac?.names).toEqual(["Roll [deg]", "Pitch [deg]"]);
    expect(acrossRecordings(["a/Roll [deg]", "b/Roll [deg]", "c/Roll [deg]"], RUNS)?.recs.length).toBe(3);
    expect(acrossRecordings(["a/Roll [deg]", "a/Pitch [deg]"], RUNS)).toBeNull();                 // one recording
    expect(acrossRecordings(["a/Roll [deg]", "b/Pitch [deg]"], RUNS)).toBeNull();                 // other names
  });
  it("a joined recording counts once, under the group's tag", () => {
    const runs = [run("a", "part1.csv", "A", ["Roll"]), run("b", "part2.csv", "B", ["Roll"]),
      run("g", "flight", "A", ["Roll"], { format: "group", group: { members: ["a", "b"] } } as unknown as Partial<RunInfo>), run("c", "other.csv", "C", ["Roll"])];
    expect(acrossRecordings(["a/Roll", "b/Roll"], runs)).toBeNull();                              // one recording (joined)
    expect(quickLabels(["g/Roll", "c/Roll"], runs).get("g/Roll")).toBe("Roll·A");
  });
  it("says which time grid a result is on", () => {
    const runs = [...RUNS, run("derived", "made", "", [], { format: "derived" } as Partial<RunInfo>)];
    runs[3].signals.push({ id: "derived/d", name: "d", op: "sub", sources: ["a/Roll [deg]", "b/Roll [deg]"], quality: { interpolated: { method: "linear", sources: [1] } } } as never);
    expect(gridNote("derived/d", runs, "en")).toBe("On the time samples of Roll [deg]. The other signals are read between their samples (a straight line).");
    expect(gridNote("a/Roll [deg]", runs, "en")).toBe("");
  });
});

describe("ANC: quick operations on vectors and attitudes", () => {
  const IMU = run("i", "imu.csv", "", ["AccX", "AccY", "AccZ", "GyrX", "GyrY", "GyrZ", "XKQ.Q0", "XKQ.Q1", "XKQ.Q2", "XKQ.Q3",
    "ATT.Roll", "ATT.Pitch", "ATT.Yaw"]);
  const id = (n: string) => `i/${n}`;
  it("two triples offer Dot, Cross, Angle, Error; one triple still offers its Magnitude", () => {
    state.runs = [IMU];
    const six = ["AccX", "AccY", "AccZ", "GyrX", "GyrY", "GyrZ"].map(id);
    expect(vectorItemKeys(setsOf(six, [IMU], {}))).toEqual(["dot", "cross", "angle", "diff", "along", "across", "proj"]);
    const labels = quickOpItems(six).map((m) => m.label);
    expect(labels).toContain("Dot product Acc · Gyr");
    expect(labels).toContain("Cross product Acc × Gyr");
    expect(labels).toContain("Angle between Acc and Gyr");
    expect(labels).toContain("Error vector Acc − Gyr and its length");
    const three = quickOpItems(["AccX", "AccY", "AccZ"].map(id)).map((m) => m.label);
    expect(three).toContain("Unit vector of Acc");
    expect(three.some((l) => l.startsWith("Magnitude") || l.includes("‖"))).toBe(true);
  });
  it("a quaternion offers Euler angles, and beside Euler angles a comparison", () => {
    state.runs = [IMU];
    const q = ["XKQ.Q0", "XKQ.Q1", "XKQ.Q2", "XKQ.Q3"].map(id);
    expect(vectorItemKeys(setsOf(q, [IMU], {}))).toEqual(["toEuler", "toEulerOther", "toRotvec", "toAxisAngle", "toDcm", "qCont", "qPos", "define"]);
    expect(quickOpItems(q).map((m) => m.label)).toContain("XKQ_Q → Euler angles (3-2-1)");
    const both = [...q, ...["ATT.Roll", "ATT.Pitch", "ATT.Yaw"].map(id)];
    expect(quickOpItems(both).map((m) => m.label)).toContain("Compare attitudes XKQ_Q and ATT");
  });
  it("a definition saved in the session orders the components", () => {
    const Q = run("j", "x.csv", "", ["quat[0]", "quat[1]", "quat[2]", "quat[3]"]);
    const ids4 = ["quat[0]", "quat[1]", "quat[2]", "quat[3]"].map((n) => `j/${n}`);
    expect(setsOf(ids4, [Q], {})?.[0].unsure).toBe(true);
    const s = setsOf(ids4, [Q], { "quat[0]|quat[1]|quat[2]|quat[3]": { kind: "quat", order: ["quat[3]", "quat[0]", "quat[1]", "quat[2]"] } })![0];
    expect(s.ids[0]).toBe("j/quat[3]");
    expect(s.unsure).toBe(false);
  });
});
