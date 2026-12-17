// MR1 / MR2 (2026-12-16): THE colour rule. Lines of ONE recording take their NAME's colour (the same in every plot,
// tab and recording); lines of TWO OR MORE recordings take their RECORDING's colour and a style by name. A colour
// chosen by hand stays; FR4: the unit after a name does not count.
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { RunInfo } from "./api";
import { colorLines, keepsColour, nameColorMap, recordingLook, sameSignalKey, styledSignal } from "./store/selectors";
import { actions, initialWorkspace, LEGACY_TRACE_COLORS, newPlot, TRACE_COLORS, useApp, type Plot, type PlotSignal, type Workspace } from "./store";
import { reset, run } from "./test/fixtures";
import { lineLook } from "./desired";

const A = TRACE_COLORS[0], B = TRACE_COLORS[1];
const runs = [
  run("sim", ["ATT.Roll", "ATT.Pitch", "ATT.DesRoll"], { format: "mat", tag: "A", color: A }),
  run("flt", ["ATT.Roll [deg]", "ATT.Pitch [deg]", "ATT.DesRoll [deg]"], { format: "bin", tag: "B", color: B }),
] as RunInfo[];
const line = (sig: string, color = "#0072B2", extra: Partial<PlotSignal> = {}): PlotSignal => ({ sig, color, width: 2, scale: 1, offset: 0, ...extra });
const plot = (...signals: PlotSignal[]): Plot => ({ id: `p${Math.random()}`, title: "", signals });
const ws0 = (): Workspace => initialWorkspace();

beforeEach(() => reset(runs));

describe("MR1: one recording - by the signal's name", () => {
  it("a model's name and its log's name with a unit are the same signal", () => {
    expect(sameSignalKey("sim/ATT.Roll")).toBe(sameSignalKey("flt/ATT.Roll [deg]"));
    expect(sameSignalKey("sim/imu[1]")).toBe("imu[1]");                    // an index is not a unit
    expect(sameSignalKey("sim/ATT.Roll")).not.toBe(sameSignalKey("flt/ATT.Pitch [deg]"));
  });
  it("A's Roll and B's Roll in two plots: one colour; names take the palette in order", () => {
    const ws = ws0();
    const pa = plot(line("sim/ATT.Roll"), line("sim/ATT.Pitch")), pb = plot(line("flt/ATT.Roll [deg]"));
    colorLines(pa, runs, ws);
    colorLines(pb, runs, ws);
    expect(pa.signals.map((s) => s.color)).toEqual([TRACE_COLORS[0], TRACE_COLORS[1]]);
    expect(pb.signals[0].color).toBe(pa.signals[0].color);
    expect(ws.nameColors).toEqual({ "ATT.Roll": TRACE_COLORS[0], "ATT.Pitch": TRACE_COLORS[1] });
    expect(pa.signals.every((s) => s.autoStyle === undefined)).toBe(true);
  });
  it("a new line starts with its name's colour (newPlotSignal), through the actions too", () => {
    actions.addSignal("sim/ATT.Pitch");
    actions.addSignal("sim/ATT.Roll");
    const ws = useApp.getState().ws;
    expect(ws.nameColors?.["ATT.Pitch"]).toBe(TRACE_COLORS[0]);
    actions.addSignalToNewPlot("flt/ATT.Pitch [deg]");
    const plots = useApp.getState().ws.tabs[0].plots;
    expect(plots[plots.length - 1].signals[0].color).toBe(TRACE_COLORS[0]);
  });
  it("an old session (no map) keeps its colours: the map is built from its plots as they are", () => {
    const ws = ws0();
    ws.tabs[0].plots = [plot(line("sim/ATT.Roll", LEGACY_TRACE_COLORS[2]), line("sim/ATT.Pitch", LEGACY_TRACE_COLORS[3]))];
    expect(nameColorMap(ws, runs)).toEqual({ "ATT.Roll": LEGACY_TRACE_COLORS[2], "ATT.Pitch": LEGACY_TRACE_COLORS[3] });
    const p = ws.tabs[0].plots[0];
    colorLines(p, runs, ws);
    expect(p.signals.map((s) => s.color)).toEqual([LEGACY_TRACE_COLORS[2], LEGACY_TRACE_COLORS[3]]);
  });
  it("an old session's colour by hand is not its name's colour: the name's other lines keep theirs (BC1)", () => {
    const ws = ws0();
    ws.tabs[0].plots = [plot(line("sim/ATT.Roll", "#123456")), plot(line("sim/ATT.Roll", LEGACY_TRACE_COLORS[3]))];
    expect(nameColorMap(ws, runs)).toEqual({ "ATT.Roll": LEGACY_TRACE_COLORS[3] });
    const p = ws.tabs[0].plots[1];
    p.signals.push(line("sim/ATT.Pitch", LEGACY_TRACE_COLORS[0]));
    colorLines(p, runs, ws);
    expect(p.signals[0].color).toBe(LEGACY_TRACE_COLORS[3]);
    expect(ws.tabs[0].plots[0].signals[0].color).toBe("#123456");
  });
  it("a colour no automatic palette gives (an old session's, by hand) or colorSet stays", () => {
    expect(keepsColour(line("sim/ATT.Roll", "#123456"), runs)).toBe(true);
    expect(keepsColour(line("sim/ATT.Roll", LEGACY_TRACE_COLORS[5]), runs)).toBe(false);
    expect(keepsColour(line("sim/ATT.Roll", "#3D8BFD"), runs)).toBe(false);          // T46's old file colour
    expect(keepsColour(line("sim/ATT.Roll", TRACE_COLORS[3], { colorSet: true }), runs)).toBe(true);
    expect(keepsColour(line("sim/ATT.Roll", "#123456", { colorSet: false }), runs)).toBe(false);
    const p = plot(line("sim/ATT.Roll", "#123456"), line("sim/ATT.Pitch"));
    colorLines(p, runs, ws0());
    expect(p.signals[0].color).toBe("#123456");
  });
  it("the Inspector's colour is chosen (colorSet), and Automatic hands it back", () => {
    actions.addSignal("sim/ATT.Roll");
    const pid = useApp.getState().ws.tabs[0].plots[0].id;
    actions.updateSignal(pid, "sim/ATT.Roll", { color: "#00FF00" });
    expect(useApp.getState().ws.tabs[0].plots[0].signals[0]).toMatchObject({ color: "#00FF00", colorSet: true });
    actions.updateSignal(pid, "sim/ATT.Roll", { colorSet: false });
    expect(useApp.getState().ws.tabs[0].plots[0].signals[0].color).toBe(useApp.getState().ws.nameColors?.["ATT.Roll"]);
  });
});

describe("MR2: two or more recordings - by the recording, a style by name", () => {
  it("four lines (Roll and Pitch of A and B): the recording's colour, solid / dotted by name", () => {
    const p = plot(line("sim/ATT.Roll"), line("flt/ATT.Roll [deg]"), line("sim/ATT.Pitch"), line("flt/ATT.Pitch [deg]"));
    colorLines(p, runs, ws0());
    expect(p.signals.map((s) => s.color)).toEqual([A, B, A, B]);
    expect(p.signals.map((s) => s.autoStyle)).toEqual(["solid", "solid", "dot", "dot"]);
    expect(lineLook(p.signals[2], new Set()).style).toBe("dot");
  });
  it("never dashed by the rule: the setpoint keeps its dash; a style by hand wins", () => {
    const p = plot(line("sim/ATT.Roll"), line("flt/ATT.Roll [deg]"), line("sim/ATT.DesRoll"), line("flt/ATT.Pitch [deg]", "#0072B2", { lineStyle: "solid" }));
    colorLines(p, runs, ws0());
    expect(p.signals.map((s) => s.autoStyle)).not.toContain("dash");
    expect(lineLook(p.signals[2], new Set(["sim/ATT.DesRoll"])).style).toBe("dash");
    expect(lineLook(p.signals[3], new Set()).style).toBe("solid");
  });
  it("a plot gains and loses a second recording: recoloured at once, one Undo, the notice", () => {
    vi.useFakeTimers();
    actions.addSignal("sim/ATT.Roll");
    const sigs = () => useApp.getState().ws.tabs[0].plots[0].signals;
    actions.addSignal("flt/ATT.Roll [deg]");
    vi.advanceTimersByTime(10);
    expect(sigs().map((s) => s.color)).toEqual([A, B]);
    expect(useApp.getState().toasts.some((t) => t.key === "mrc-rule")).toBe(true);
    useApp.getState().undo();
    expect(sigs().map((s) => s.sig)).toEqual(["sim/ATT.Roll"]);
    actions.addSignal("flt/ATT.Roll [deg]");
    actions.removeSignal(useApp.getState().ws.tabs[0].plots[0].id, "flt/ATT.Roll [deg]");
    vi.advanceTimersByTime(10);
    expect(sigs()[0].color).toBe(useApp.getState().ws.nameColors?.["ATT.Roll"]);
    expect(sigs()[0].autoStyle).toBeUndefined();
    vi.useRealTimers();
  });
  it("an old session's plot coloured by file (1.57) takes the rule without the notice; one in palette colours says so (BC1)", () => {
    vi.useFakeTimers();
    const old = [run("sim", ["ATT.Roll", "ATT.Pitch"], { format: "mat", tag: "A", color: "#3D8BFD" }),
      run("flt", ["ATT.Roll [deg]"], { format: "bin", tag: "B", color: "#E5677A" })] as RunInfo[];
    for (const [colours, notice] of [[["#3D8BFD", "#E5677A"], false], [[LEGACY_TRACE_COLORS[0], LEGACY_TRACE_COLORS[1]], true]] as const) {
      useApp.setState({ toasts: [] });
      const ws = ws0();
      const p = plot(line("sim/ATT.Roll", colours[0]), line("flt/ATT.Roll [deg]", colours[1]));
      ws.tabs[0].plots = [p];
      p.signals.push(styledSignal("sim/ATT.Pitch", TRACE_COLORS[5]));            // a line added now
      expect(colorLines(p, old, ws)).toBe(notice);
      expect(p.signals.map((x) => x.color)).toEqual(["#3D8BFD", "#E5677A", "#3D8BFD"]);
      vi.advanceTimersByTime(10);
      expect(useApp.getState().toasts.some((t) => t.key === "mrc-rule")).toBe(notice);
    }
    vi.useRealTimers();
  });
  it("a new plot made with two recordings (a template's) says nothing", () => {
    vi.useFakeTimers();
    useApp.setState({ toasts: [] });
    actions.addSignalsToOneNewPlot(["sim/ATT.Roll", "flt/ATT.Roll [deg]"]);
    vi.advanceTimersByTime(10);
    expect(useApp.getState().toasts.some((t) => t.key === "mrc-rule")).toBe(false);
    vi.useRealTimers();
  });
  it("a joined recording is ONE recording: one colour, by name", () => {
    const joined = [...runs, run("g", [], { format: "group", group: { members: ["sim", "flt"], labels: ["sim", "flt"] }, tag: "A", color: A } as Partial<RunInfo>)] as RunInfo[];
    const p = plot(line("sim/ATT.Roll"), line("flt/ATT.Pitch [deg]"));
    colorLines(p, joined, ws0());
    expect(p.signals.every((s) => s.autoStyle === undefined)).toBe(true);
    expect(p.signals[0].color).not.toBe(p.signals[1].color);
  });
});

describe("MR3: many recordings", () => {
  const many = Array.from({ length: 12 }, (_, i) => run(`r${i}`, ["v"], { tag: String.fromCharCode(65 + i), color: TRACE_COLORS[i % TRACE_COLORS.length] })) as RunInfo[];
  it("a colour that repeats is drawn wider; a highlighted recording wider, the rest thin grey", () => {
    const p = newPlot();
    p.signals = many.map((r) => line(`${r.id}/v`));
    colorLines(p, many, ws0());
    const look = recordingLook(p, many, null, "#888888")!;
    expect(look.get("r10/v")?.widthMul).toBeGreaterThan(1);             // the 11th: the 1st's colour again
    expect(look.has("r0/v")).toBe(false);
    const hl = recordingLook(p, many, "r3", "#888888")!;
    expect(hl.get("r3/v")).toEqual({ widthMul: 1.6 });
    expect(hl.get("r0/v")).toEqual({ color: "#888888", widthMul: 0.5 });
    expect(recordingLook(plot(line("r0/v")), many, "r0", "#888888")).toBeNull();
  });
});
