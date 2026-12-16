import { describe, expect, it, vi } from "vitest";
vi.mock("./store", () => ({ actions: {}, useApp: { getState: () => ({ runs: [], lang: "en" }) } }));
vi.mock("./api", () => ({ api: {} }));
import { acrossRecordings, gridNote, quickLabels, twoLabel } from "./quickOps";
import type { RunInfo } from "./api";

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
