// RP10 (owner, 2026-12-10): a tab's states strip - more states on it, their order, copied to another tab; the report
// and pictures draw it as the app does (once above a stacked tab, on every plot of a grid)
import { beforeEach, expect, test } from "vitest";
import { actions, activeTab, useApp } from "../store";
import { reset, run } from "../test/fixtures";
import { tabLanes } from "../plotSpec";

const tab = () => activeTab(useApp.getState().ws);

beforeEach(() => {
  const r = run("a", ["Roll", "Pitch", "Mode", "Ctrl"]);
  r.signals[2] = { ...r.signals[2], labels: { 0: "MANUAL", 1: "AUTO" } };
  r.signals[3] = { ...r.signals[3], labels: { 0: "RATE", 1: "ANGLE" } };
  reset([r]);
  useApp.getState().commit((ws) => {
    ws.tabs[0].plots = [{ id: "p1", title: "", signals: [] }, { id: "p2", title: "", signals: [] }] as never;
    ws.tabs[0].rows = 2; ws.tabs[0].cols = 1;
    ws.tabs.push({ id: "t2", name: "Other", rows: 1, cols: 2, active: 0, linkX: true,
      plots: [{ id: "q1", title: "", signals: [] }, { id: "q2", title: "", signals: [] }] } as never);
    return ws;
  });
});

test("states added to the strip keep their order, move, and are copied to another tab", () => {
  actions.addTabLane("a/Mode");
  actions.addTabLane("a/Ctrl");
  actions.addTabLane("a/Mode");                                 // once
  expect(tab().sharedStates).toEqual(["a/Mode", "a/Ctrl"]);
  actions.moveTabLane("a/Ctrl", -1);
  expect(tab().sharedStates).toEqual(["a/Ctrl", "a/Mode"]);
  actions.copyTabLanes("t2");
  expect(useApp.getState().ws.tabs[1].sharedStates).toEqual(["a/Ctrl", "a/Mode"]);
  useApp.getState().undo();
  expect(useApp.getState().ws.tabs[1].sharedStates ?? []).toEqual([]);    // one undo step
});

test("pictures and pages draw the strip as the app: once above a stacked tab, on every plot of a grid", () => {
  actions.addTabLane("a/Mode");
  actions.copyTabLanes(null);
  const ws = useApp.getState().ws;
  const [stack, grid] = ws.tabs;
  expect(tabLanes(stack, stack.plots[0])).toEqual(["a/Mode"]);
  expect(tabLanes(stack, stack.plots[1])).toEqual([]);
  expect(tabLanes(grid, grid.plots[0])).toEqual(["a/Mode"]);
  expect(tabLanes(grid, grid.plots[1])).toEqual(["a/Mode"]);
});
