// FI 3: a template keeps a plot's own settings - saved by name (the order marks' speed signal like any signal), only
// those set, so an older template and the plots without them stay as they were
import { expect, test } from "vitest";
import { actions, useApp } from "./store";
import { templateFromTabs } from "./templates";
import { reset, run, sig } from "./test/fixtures";

test("a plot's bins, bands, spectrogram top, limits, legend and order marks go into the template", () => {
  reset([run("a", ["vib", "rpm [rpm]", "egt"])]);
  const tab = useApp.getState().ws.tabs[0];
  const id = tab.plots[0].id;
  actions.updatePlot(id, { mode: "hist", signals: [{ sig: "a/egt", color: "#000000", width: 1, scale: 1, offset: 0 }],
    histBins: 40, histNorm: "pct", contourLevels: 14, specFmax: 250, xlim: [10, 20], legend: "side", legendW: 180,
    fftOrders: { sig: "a/rpm [rpm]", unit: "rpm", blades: 3 } });
  const p = templateFromTabs(useApp.getState().ws.tabs, "T").template.tabs[0].plots[0];
  expect(p).toMatchObject({ histBins: 40, histNorm: "pct", contourLevels: 14, specFmax: 250, xlim: [10, 20], legend: "side", legendW: 180,
    fftOrders: { name: "rpm [rpm]", slot: "main", unit: "rpm", blades: 3 } });
  actions.updatePlot(id, { histBins: undefined, histNorm: undefined, contourLevels: undefined, specFmax: undefined, xlim: undefined,
    legend: undefined, legendW: undefined, fftOrders: undefined });
  const q = templateFromTabs(useApp.getState().ws.tabs, "T").template.tabs[0].plots[0];
  for (const k of ["histBins", "histNorm", "contourLevels", "specFmax", "xlim", "legend", "legendW", "fftOrders"]) expect(q).not.toHaveProperty(k);
});

test("what a map's Tools draw on it, a line's style and the line over the tab go into the template - only those set", () => {
  reset([run("a", ["lat", "lon", "vib"])]);
  const tab = useApp.getState().ws.tabs[0], id = tab.plots[0].id;
  const look = { curtain: true, attitudeTrack: true, partsStill: true, relLines: "all" as const, relHidden: true, errorSurface: false, showProfile: true, showReadout: false, showEvents: true, mapUp: "track" as const };
  actions.updatePlot(id, { mode: "3d", ...look, objects: [{ id: "o", name: "A", kind: "aircraft", kindSet: true, color: "#000000", lat: "a/lat", lon: "a/lon" }],
    signals: [{ sig: "a/vib", color: "#000000", width: 1, scale: 1, offset: 0, lineStyle: "dot" }] });
  actions.setRunLine(tab.id, "shown");
  const t = templateFromTabs(useApp.getState().ws.tabs, "T").template.tabs[0];
  expect(t.runLine).toBe("shown");
  expect(t.plots[0]).toMatchObject({ ...look, objects: [{ kind: "aircraft", kindSet: true }], signals: [{ lineStyle: "dot" }] });
  reset([run("a", ["vib"])]);
  actions.updatePlot(useApp.getState().ws.tabs[0].plots[0].id, { signals: [{ sig: "a/vib", color: "#000000", width: 1, scale: 1, offset: 0 }] });
  const q = templateFromTabs(useApp.getState().ws.tabs, "T").template.tabs[0];
  expect(q).not.toHaveProperty("runLine");
  for (const k of Object.keys(look)) expect(q.plots[0]).not.toHaveProperty(k);
});

test("REV B1: the groups of signals go into the template by name on their slot, other files' signals left out", () => {
  reset([run("a", ["vib", "rpm [rpm]", "egt"]), run("b", ["x"])]);
  const id = useApp.getState().ws.tabs[0].plots[0].id;
  actions.updatePlot(id, { signals: [{ sig: "a/egt", color: "#000000", width: 1, scale: 1, offset: 0 }] });
  useApp.getState().commit((ws) => { ws.sigGroups = [{ name: "Engine", sigs: ["a/egt", "a/rpm [rpm]", "b/x"] }, { name: "Other", sigs: ["b/x"] }]; return ws; });
  const t = templateFromTabs(useApp.getState().ws.tabs, "T").template;
  expect(t.groups).toEqual([{ name: "Engine", signals: [{ name: "egt", slot: "main" }, { name: "rpm [rpm]", slot: "main" }] }]);
  useApp.getState().commit((ws) => { ws.sigGroups = []; return ws; });
  expect(templateFromTabs(useApp.getState().ws.tabs, "T").template).not.toHaveProperty("groups");
});

test("US-1: a made signal on a plot goes into the template as a recipe (inputs by name), with its place and look", () => {
  const drv = run("derived", [], { format: "derived", signals: [
    sig("derived", "Temp − Pressure", { op: "sub", sources: ["a/Temp", "a/Pressure"], params: { hold: true } }),
    sig("derived", "smooth diff", { op: "lowpass", sources: ["derived/Temp − Pressure"], params: { cutoff: 10 } }),
    sig("derived", "py", {}),                                                   // no recipe (a Python signal)
  ] });
  reset([run("a", ["Temp", "Pressure", "Speed"]), drv]);
  const line = (s: string, extra = {}) => ({ sig: s, color: "#000000", width: 1, scale: 1, offset: 0, ...extra });
  actions.updatePlot(useApp.getState().ws.tabs[0].plots[0].id, { signals: [line("derived/smooth diff", { axis: "right" as const }), line("a/Speed"), line("derived/py")] });
  const { template: t, skipped } = templateFromTabs(useApp.getState().ws.tabs, "T");
  expect(skipped).toBe(1);
  expect(t.made).toEqual([
    { name: "Temp − Pressure", op: "sub", params: { hold: true }, sources: [{ name: "Temp", slot: "main" }, { name: "Pressure", slot: "main" }] },
    { name: "smooth diff", op: "lowpass", params: { cutoff: 10 }, sources: [{ name: "Temp − Pressure", made: true }] },
  ]);
  expect(t.tabs[0].plots[0].signals.map((s) => s.name)).toEqual(["Speed"]);
  expect(t.tabs[0].plots[0].made).toMatchObject([{ name: "smooth diff", at: 0, axis: "right" }]);
  expect(t.slots).toHaveLength(1);
  // a template whose only lines are made signals still has its file's slot (the inputs' file)
  actions.updatePlot(useApp.getState().ws.tabs[0].plots[0].id, { signals: [line("derived/Temp − Pressure")] });
  expect(templateFromTabs(useApp.getState().ws.tabs, "T").template.slots[0]).toMatchObject({ id: "main", file: "a.csv" });
});
