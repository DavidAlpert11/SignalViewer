// FI 3: a template keeps a plot's own settings - saved by name (the order marks' speed signal like any signal), only
// those set, so an older template and the plots without them stay as they were
import { expect, test, vi } from "vitest";
import { api } from "./api";
import { actions, useApp } from "./store";
import { applyTemplate, templateFromTabs } from "./templates";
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
  const look = { curtain: true, attitudeTrack: true, comesDown: true as const, partsStill: true, relLines: "all" as const, relHidden: true, errorSurface: false, showProfile: true, showReadout: false, showEvents: true, mapUp: "track" as const, clean: true as const, showNames: false, showRings: false as const };
  actions.updatePlot(id, { mode: "3d", ...look, objects: [{ id: "o", name: "A", kind: "aircraft", kindSet: true, altRef: "home", altGuess: true, color: "#000000", lat: "a/lat", lon: "a/lon" }],
    signals: [{ sig: "a/vib", color: "#000000", width: 1, scale: 1, offset: 0, lineStyle: "dot" }] });
  actions.setRunLine(tab.id, "shown");
  const t = templateFromTabs(useApp.getState().ws.tabs, "T").template.tabs[0];
  expect(t.runLine).toBe("shown");
  expect(t.plots[0]).toMatchObject({ ...look, objects: [{ kind: "aircraft", kindSet: true, altRef: "home", altGuess: true }], signals: [{ lineStyle: "dot" }] });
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

test("what a person set between the objects of a map goes into the template and comes back on another recording", async () => {
  const names = ["t.lat", "t.lon", "n.lat", "n.lon", "w.lat", "w.lon", "roll", "yaw", "vn", "ve", "windN", "windE"];
  reset([run("a", names)]);
  const o = (id: string, p: string, more = {}) => ({ id, name: "Craft", kind: "aircraft" as const, color: "#000000", lat: `a/${p}.lat`, lon: `a/${p}.lon`, ...more });
  const model = { file: "/cad/quad.obj", heading: 270, scale: 0.001, up: "z" as const };
  const id = useApp.getState().ws.tabs[0].plots[0].id;
  actions.updatePlot(id, { mode: "3d", primaryObject: "o2", relatedObjects: ["o1"], followObject: "o2", camera: "chase", relPlace: "p1", objects: [
    o("o1", "t", { roll: "a/roll", yaw: "a/yaw", model }), o("o2", "n", { attitudeSource: { object: "o1" }, vel: ["a/vn", "a/ve", null], vecN: "a/windN", vecE: "a/windE" }),
    o("o3", "w", { aim: "waypoint", aimFrom: "o1", hidden: true })] });
  useApp.getState().commit((ws) => { ws.places = [{ id: "p1", name: "Pad", kind: "point", lat: 1, lon: 2 }]; return ws; });
  const t = templateFromTabs(useApp.getState().ws.tabs, "T").template, p = t.tabs[0].plots[0];
  expect(p.refs).toEqual({ primary: "o2", related: ["o1"], follow: "o2", camera: "chase", place: "p1" });
  expect(p.objects).toMatchObject([{ key: "o1", model }, { key: "o2", attitudeSource: "motion", attitudeFrom: "o1", vel: [{ name: "vn", slot: "main" }, { name: "ve" }, null], vecN: { name: "windN" }, vecE: { name: "windE" } },
    { key: "o3", aimFrom: "o1", hidden: true }]);
  // on another recording: the server's answer for it (backend/tests/test_round_n_templates.py checks that), turned into a map
  reset([run("b", names)]);
  const b = (x: string) => `b/${x}`;
  const spy = vi.spyOn(api, "resolveTemplate").mockResolvedValue({ dropped: [], missing: [], tabs: [{ name: "Map", rows: 1, cols: 1, plots: [{ title: "", mode: "3d", signals: [], refs: p.refs,
    objects: [{ name: "Craft", lat: b("t.lat"), lon: b("t.lon"), key: "o1", model }, { name: "Craft", lat: b("n.lat"), lon: b("n.lon"), key: "o2", attitudeSource: "motion", attitudeFrom: "o1", vel: [b("vn"), b("ve"), null], vecN: b("windN"), vecE: b("windE") },
      { name: "Craft", lat: b("w.lat"), lon: b("w.lon"), key: "o3", aim: "waypoint", aimFrom: "o1", hidden: true }] }] }] } as never);
  await applyTemplate(t, [t], { main: "b" });
  spy.mockRestore();
  const q = useApp.getState().ws.tabs.at(-1)!.plots[0], [x, y, z] = q.objects!;
  expect([q.primaryObject, q.relatedObjects, q.followObject, q.camera]).toEqual([y.id, [x.id], y.id, "chase"]);
  expect(q.relPlace).toBe(useApp.getState().ws.places!.find((k) => k.name === "Pad")!.id);
  expect(y).toMatchObject({ attitudeSource: { object: x.id }, vel: ["b/vn", "b/ve", null], vecN: "b/windN" });
  expect(z).toMatchObject({ aimFrom: x.id, hidden: true });
  expect(x.model).toEqual(model);
  for (const k of q.objects!) { expect(k).not.toHaveProperty("key"); expect(k).not.toHaveProperty("attitudeFrom"); }
});
