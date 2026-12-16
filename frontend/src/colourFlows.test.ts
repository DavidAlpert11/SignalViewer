// MRp: the colour rule on real flows - a chip dragged to another plot, a file closed, Undo / Redo across a rule
// switch (the notice once), closing the last tab, and a session saved and opened again with identical colours / styles
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { RunInfo } from "./api";
import { actions, activeTab, fileMark, TRACE_COLORS, useApp } from "./store";
import { reset, run } from "./test/fixtures";

const A = TRACE_COLORS[0], B = TRACE_COLORS[1];
const runs = [
  run("a", ["Roll", "Pitch", "Yaw"], { tag: "A", color: A }),
  run("b", ["Roll", "Pitch", "Yaw"], { tag: "B", color: B }),
] as RunInfo[];
vi.mock("./api", async (orig) => {
  const real = await orig<typeof import("./api")>();
  return { ...real, api: { ...real.api,
    restore: vi.fn(async () => ({ restored: runs, missing: [] })),
    restoreDerived: vi.fn(async () => ({ failed: [] })),
    setTransformSpecs: vi.fn(async () => ({})),
    listRuns: vi.fn(async () => runs),
  } };
});
const { applyState, currentState } = await import("./files");
const { api } = await import("./api");

const plots = () => activeTab(useApp.getState().ws).plots;
const look = (i: number) => plots()[i].signals.map((s) => [s.sig, s.color, s.autoStyle ?? null, s.colorSet ?? null, s.lineStyle ?? null]);
const notices = () => useApp.getState().toasts.filter((x) => x.key === "mrc-rule").length;
const flush = () => new Promise((r) => setTimeout(r, 0));

beforeEach(() => reset(runs));

describe("MRp: the colour rule on the flows a user meets", () => {
  it("a chip dragged into a plot of another recording: coloured by recording, a hand colour kept, one Undo", async () => {
    actions.addSignals(["a/Roll", "a/Pitch"]);
    actions.addSignalToNewPlot("b/Roll");
    const [p0, p1] = plots();
    actions.updateSignal(p0.id, "a/Pitch", { color: "#123456" });            // by hand
    const n = useApp.getState().past.length;
    actions.dropSignal(p0.id, "a/Roll", p1.id, null, false);
    expect(useApp.getState().past.length).toBe(n + 1);
    expect(look(1)).toEqual([["b/Roll", B, "solid", null, null], ["a/Roll", A, "solid", null, null]]);
    actions.dropSignal(p0.id, "a/Pitch", p1.id, null, false);
    expect(plots()[1].signals.find((s) => s.sig === "a/Pitch")?.color).toBe("#123456");
    useApp.getState().undo(); useApp.getState().undo();
    expect(look(1)).toEqual([["b/Roll", A, null, null, null]]);              // Roll's name colour again
  });

  it("the notice says a rule switch once - Undo and Redo do not say it again", async () => {
    actions.addSignal("a/Roll");
    actions.addSignal("b/Roll");                                              // the plot switches to by recording
    await flush();
    expect(notices()).toBe(1);
    useApp.setState({ toasts: [] });
    useApp.getState().undo(); useApp.getState().redo(); useApp.getState().undo();
    await flush();
    expect(notices()).toBe(0);
  });

  it("a line of a plot by recording moved into an empty plot: no notice for that plot (it never had a rule)", async () => {
    actions.addSignals(["a/Roll", "b/Roll", "b/Pitch"]);
    actions.addSignalToNewPlot("a/Yaw");
    actions.removeSignal(plots()[1].id, "a/Yaw");
    await flush();
    useApp.setState({ toasts: [] });
    actions.dropSignal(plots()[0].id, "b/Pitch", plots()[1].id, null, false);
    await flush();
    expect(notices()).toBe(0);
    expect(look(1)).toEqual([["b/Pitch", TRACE_COLORS[1], null, null, null]]);
  });

  it("closing the second recording of a plot: back to colour by signal", () => {
    actions.addSignals(["a/Roll", "a/Pitch", "b/Roll", "b/Pitch"]);
    expect(look(0).map((x) => x[1])).toEqual([A, A, B, B]);
    actions.removeRunSignals("b");
    expect(look(0)).toEqual([["a/Roll", TRACE_COLORS[0], null, null, null], ["a/Pitch", TRACE_COLORS[1], null, null, null]]);
  });

  it("closing the last tab keeps the signals' colours and the joined recordings", () => {
    actions.addSignals(["a/Yaw", "a/Roll"]);
    useApp.getState().commit((ws) => { ws.recordingGroups = [{ id: "g1", name: "m", members: ["a", "b"] }] as never; return ws; });
    actions.closeTab(useApp.getState().ws.activeTab);
    const ws = useApp.getState().ws;
    expect(ws.recordingGroups?.[0].id).toBe("g1");
    expect(ws.nameColors).toEqual({ Yaw: TRACE_COLORS[0], Roll: TRACE_COLORS[1] });
    actions.addSignal("b/Roll");
    expect(look(0)[0][1]).toBe(TRACE_COLORS[1]);                             // Roll is still Roll's colour
  });

  it("a session saved and opened again: identical colours, styles and the name map", async () => {
    actions.addSignals(["a/Roll", "a/Pitch", "b/Roll", "b/Pitch"]);
    actions.addSignalToNewPlot("a/Yaw");
    actions.updateSignal(plots()[1].id, "a/Yaw", { lineStyle: "dot" });
    actions.updateSignal(plots()[0].id, "b/Pitch", { color: "#654321" });
    const before = [look(0), look(1)], names = useApp.getState().ws.nameColors;
    const saved = JSON.parse(JSON.stringify(currentState()));
    reset(runs);
    await applyState(saved, { announce: false });
    expect([look(0), look(1)]).toEqual(before);
    expect(useApp.getState().ws.nameColors).toEqual(names);
    actions.addSignalToNewPlot("b/Yaw");                                     // a name seen before keeps its colour
    expect(look(2)[0][1]).toBe(names?.Yaw);
  });

  it("a session opened without one of its files: a plot of two recordings left with one is coloured by signal, quietly", async () => {
    actions.addSignals(["a/Roll", "a/Pitch", "b/Roll"]);
    actions.updateSignal(plots()[0].id, "a/Pitch", { color: "#654321" });
    const saved = JSON.parse(JSON.stringify(currentState()));
    await flush();                                                            // the switch's own notice, before
    reset(runs);
    vi.mocked(api.restore).mockResolvedValueOnce({ restored: [runs[0]], missing: [{ id: "b", path: "/data/b.csv", name: "b.csv" }] } as never);
    vi.mocked(api.listRuns).mockResolvedValueOnce([runs[0]]);
    await applyState(saved, { announce: false });
    await flush();
    expect(look(0)).toEqual([["a/Roll", TRACE_COLORS[0], null, null, null], ["a/Pitch", "#654321", null, true, null]]);
    expect(notices()).toBe(0);
    await applyState(saved, { announce: false });                            // Locate…: the saved state again, as it was
    expect(look(0).map((x) => x[1])).toEqual([A, "#654321", B]);
  });

  it("a file inside a joined recording shows the joined recording's tag and colour", () => {
    const g = run("g", ["Roll"], { format: "group", tag: "A", color: A, group: { members: ["a", "b"], labels: ["x", "y"] } });
    const withGroup = [...runs, g] as RunInfo[];
    expect(fileMark(withGroup, "b/Roll")).toEqual({ tag: "A", color: A });
    expect(fileMark(withGroup, "b")).toEqual({ tag: "A", color: A });
    expect(fileMark(runs, "b/Roll")).toEqual({ tag: "B", color: B });       // not joined: its own
  });
});
