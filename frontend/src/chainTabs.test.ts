import { describe, expect, it } from "vitest";
import { chainCounts, chainTabs, proof } from "./chainTabs";
import type { ChainElement, ChainResult } from "./api";

const el = (e: Partial<ChainElement> & Pick<ChainElement, "element" | "status" | "ids">): ChainElement => ({ label: e.element, text: "", why: [], ...e });

const CH: ChainResult = {
  runId: "r", file: "f.csv", mode: "r/mode", plan: { stages: [], truth: "6dof" },
  statusWords: {}, kindWords: { attitude: "attitude", altitude: "altitude", rate: "rate", actuator: "servo", speedweight: "speed weight" },
  stageWords: { sixdof: "6-DOF", sensors: "Sensors", guidance: "Guidance", control: "Control", actuators: "Actuators", mixer: "Mixer" },
  stages: {
    sixdof: { status: "error", elements: [el({ element: "6dof", status: "error",
      ids: ["r/6dof.lat", "r/6dof.lon", "r/6dof.alt", "r/6dof.att.roll", "r/6dof.att.pitch", "r/6dof.att.yaw", "r/6dof.alpha", "r/6dof.p", "r/6dof.q"] })] },
    model: { status: "error", elements: [el({ element: "aero.Cnb", status: "error", ids: [] })] },
    sensors: { status: "error", elements: [
      el({ element: "imu", status: "ok", sensor: "imu", ids: ["r/imu.acc_x", "r/imu.acc_y", "r/imu.gyro_x"] }),
      el({ element: "mag.heading", status: "error", sensor: "mag", ids: ["r/mag.heading"], ref: ["r/6dof.att.yaw"] }),
      el({ element: "gps", status: "limit", sensor: "gps", ids: ["r/gps.lat", "r/gps.lon", "r/gps.alt"], ref: ["r/6dof.lat", "r/6dof.lon", "r/6dof.alt"] })] },
    guidance: { status: "error", elements: [
      el({ element: "gdn.alt", kind: "altitude", status: "limit", ids: ["r/gdn.alt_cmd", "r/gdn.alt"] }),
      el({ element: "waypoints", kind: "path", status: "error", ids: ["r/wp.lat"] }),
      el({ element: "gdn.spd_weight", kind: "speedweight", status: "ok", ids: ["r/gdn.spd_weight"] })] },
    control: { status: "error", elements: [el({ element: "ctrl.q", kind: "rate", status: "error", ids: ["r/ctrl.q_cmd", "r/ctrl.q"] })] },
    mixer: { status: "limit", elements: [el({ element: "type", status: "ok", ids: ["r/mix.roll", "r/mix.pitch"], text: "a V-tail mixer" }),
      el({ element: "act.motor", status: "limit", ids: ["r/act.motor"] })] },
  },
  table: [{ stage: "control", element: "ctrl.q", label: "ctrl.q", status: "error", text: "" }, { stage: "mixer", element: "act.motor", label: "act.motor", status: "limit", text: "" },
    { stage: "sensors", element: "gps", label: "gps", status: "limit", text: "" }, { stage: "model", element: "aero.Cnb", label: "aero.Cnb", status: "error", text: "" }],
};

/** GEN 8 (owner, 2026-12-25): the right points - and what a plot is called is what it draws */
describe("the plots that prove a stage's answer", () => {
  const P = ["a", "b", "c", "d"].map((x) => ({ title: x, ids: [`r/${x}`, `r/${x}_cmd`] }));
  const of = (items: object[], rows: string[] = []) => proof({ answer: { front: { list: { items }, cards: { control: { rows: rows.map((x) => ({ ids: [`r/${x}`] })) } } } } } as never, "control", P);
  const names = (x: { plots: { title: string }[] }) => x.plots.map((p) => p.title).join("");
  it("what departs in it first, the heaviest first; the others stay in the tab, behind a press", () => {
    const got = of([{ stage: "guidance", signals: ["a"] }, { stage: "control", signals: ["c_cmd", "c"] }, { stage: "control", signals: ["b"] }]);
    expect([names(got), got.fold]).toEqual(["cbad", 2]);
    expect([names(of([{ stage: "control", signals: ["d"] }])), of([{ stage: "control", signals: ["d"] }]).fold]).toEqual(["dabc", 1]);
  });
  it("nothing departs: as its table stands, two of them; one that would be left alone is drawn as well", () => {
    expect([names(of([], ["d", "a"])), of([]).fold]).toEqual(["dabc", 2]);
    expect(proof({ answer: { front: { list: { items: [] }, cards: {} } } } as never, "control", P.slice(0, 3)).fold).toBeUndefined();
  });
  it("the model's symbols stay, and the legend says what each is", () => {
    const el = { element: "x", label: "truth", status: "ok", text: "", why: [], ids: ["r/truth.alpha", "r/truth.nz", "r/truth.p"] };
    const t = chainTabs({ mode: null, stageWords: {}, kindWords: {}, table: [], stages: { sixdof: { status: "ok", elements: [el] } } } as never, (k) => ({ sym_alpha: "angle of attack", sym_nz: "load factor (g)", sym_p: "roll rate" })[k] ?? "")[0];
    expect(Object.values(t.look!).map((x) => x.label)).toEqual(["truth.alpha - angle of attack", "truth.nz - load factor (g)", "truth.p - roll rate"]);
  });
});

describe("a stage's plots", () => {
  const base = { mode: null, stageWords: { guidance: "Guidance", sixdof: "6-DOF" }, kindWords: { accel: "acceleration", attitude: "זווית" }, table: [] };
  const el = (over: object) => ({ element: "x", label: "x", status: "ok", text: "", why: [], ids: [], ...over });
  it("an acceleration command alone is no plot of what was achieved: its answer's plot stands, or the IMU's axis beside it", () => {
    const cmd = "r/gdn.acc_y_cmd", ach = el({ label: "gdn.acc_y (achieved)", kind: "accel", ids: [cmd], numbers: { axis: "path y" } });
    const of = (guidance: object[], sensors: object[] = []) => chainTabs({ ...base, stages: { guidance: { status: "ok", elements: guidance }, ...(sensors.length ? { sensors: { status: "ok", elements: sensors } } : {}) } } as never).find((t) => t.check === "guidance")?.plots.map((p) => p.ids);
    expect(of([el({ label: "gdn.acc_y", kind: "accel", ids: [cmd, "r/gdn.acc_y"] }), ach])).toEqual([["r/gdn.acc_y", cmd]]);
    expect(of([ach], [el({ sensor: "imu", ids: ["r/imu.acc_x", "r/imu.acc_y", "r/imu.gyro_y"] })])).toEqual([["r/imu.acc_y", cmd]]);
    expect(of([ach])).toBeUndefined();
  });
  it("the model's plots: its thrust too, a slash between the words as well, the group's word in the page's language", () => {
    const t = chainTabs({ ...base, stages: { sixdof: { status: "ok", elements: [el({ label: "phys", ids: ["r/phys/att/roll", "r/phys/thrust", "r/phys/lat"] })] } } } as never)[0];
    expect(t.plots).toEqual([{ title: "phys · זווית", ids: ["r/phys/att/roll"] }, { title: "phys · thrust", ids: ["r/phys/thrust"] }]);
  });
});

describe("N16: the chain's tabs", () => {
  it("a tab per stage with plots, in the order a run is checked, the status in each title, the mode a lane", () => {
    const tabs = chainTabs(CH);
    expect(tabs.map((t) => t.name)).toEqual(["✖ Sensors", "✖ Guidance", "✖ Control", "◐ Mixer", "✖ 6-DOF"]);   // the model has no time plots
    expect(tabs.every((t) => t.lanes?.[0] === "r/mode")).toBe(true);
    const own = tabs.at(-1)!;
    expect(own.plots.map((p) => p.ids)).toEqual([["r/6dof.alt"], ["r/6dof.att.roll", "r/6dof.att.pitch", "r/6dof.att.yaw"], ["r/6dof.alpha"], ["r/6dof.p", "r/6dof.q"]]);
    expect(own.plots.every((p) => !/[✔✖◐]/.test(p.title))).toBe(true);   // the stage's mark is on its tab, not on every plot
  });
  it("a sensor beside its truth (dashed), the GPS's altitude only; an IMU's accelerometers and gyros apart", () => {
    const s = chainTabs(CH)[0];
    expect(s.plots.map((p) => p.ids)).toEqual([["r/imu.acc_x", "r/imu.acc_y"], ["r/imu.gyro_x"], ["r/mag.heading", "r/6dof.att.yaw"], ["r/gps.alt", "r/6dof.alt"]]);
    expect(s.look?.["r/6dof.att.yaw"]).toEqual({ lineStyle: "dash" });
  });
  it("a loop is its response with the command dashed; the path is on the map, not a time plot", () => {
    const g = chainTabs(CH)[1];
    expect(g.plots.map((p) => [p.title, p.ids])).toEqual([["◐ gdn.alt · altitude", ["r/gdn.alt", "r/gdn.alt_cmd"]], ["✔ gdn.spd_weight · speed weight", ["r/gdn.spd_weight"]]]);
    expect(g.look?.["r/gdn.alt_cmd"]).toEqual({ lineStyle: "dash" });
  });
  it("a stage or a check that was not judged is marked so; a command with no recorded answer is not drawn as the answer", () => {
    const g = CH.stages.guidance!;
    const with_ = (e: ChainElement): ChainResult => ({ ...CH, stages: { ...CH.stages, guidance: { status: "none", elements: [...g.elements, e] } } });
    const alone = chainTabs(with_(el({ element: "gdn.acc_y (achieved)", kind: "accel", status: "ok", ids: ["r/gdn.acc_y_cmd"] })))[1];
    expect(alone.name).toBe("? Guidance");
    expect(alone.plots.some((p) => p.title.includes("achieved"))).toBe(false);
    const both = chainTabs(with_(el({ element: "gdn.acc_y (achieved)", kind: "accel", status: "ok", ids: ["r/gdn.acc_y_cmd", "r/imu.acc_y"] })))[1];
    expect(both.plots.find((p) => p.title.includes("achieved"))?.ids).toEqual(["r/imu.acc_y", "r/gdn.acc_y_cmd"]);
  });
  it("a plot's title carries what its check is and what was found", () => {
    const m = { ...CH, stages: { ...CH.stages, mixer: { status: "ok", elements: [CH.stages.mixer!.elements[0], el({ element: "round trip", kind: "roundtrip", status: "ok", text: "each axis alone", ids: ["r/mix.roll"] })] } } } as ChainResult;
    const p = chainTabs(m, (k) => (k === "roundtrip" ? "Can every axis be commanded alone" : "")).find((t) => t.check === "mixer")!.plots.at(-1)!;
    expect(p.extra?.hint).toBe("Can every axis be commanded alone\neach axis alone");
  });
  it("counts what the final table says", () => {
    expect(chainCounts(CH)).toEqual({ e: 2, l: 2, d: 0 });
  });
});
