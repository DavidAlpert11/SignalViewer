// FI 3: a template keeps a plot's own settings - saved by name (the order marks' speed signal like any signal), only
// those set, so an older template and the plots without them stay as they were
import { expect, test } from "vitest";
import { actions, useApp } from "./store";
import { templateFromTabs } from "./templates";
import { reset, run } from "./test/fixtures";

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
