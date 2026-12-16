// ANB F10: Link X ▾ → …and every tab - a tab switched to opens on the time window of the one left (one zoom step);
// off: each tab keeps its own window, as before. The cursors are the app's, so they stay either way.
import { beforeEach, describe, expect, it } from "vitest";
import type { RunInfo } from "./api";
import { actions, activeTab, rangeKey, useApp } from "./store";
import { reset, run } from "./test/fixtures";

const runs = [run("a", ["Roll"], { tag: "A" }), run("b", ["Roll"], { tag: "B" })] as RunInfo[];
const tabs = () => useApp.getState().ws.tabs;

beforeEach(() => {
  reset(runs);
  useApp.setState({ ranges: {}, zoomHistory: {}, linkXTabs: false, cursor: { on: true, dual: true, t1: 2, t2: 4, active: 1 } });
  actions.addSignal("a/Roll");
  actions.addTab();
  actions.addSignal("b/Roll");
  actions.switchTab(tabs()[0].id);
});

const win = (i: number) => { const tb = tabs()[i]; return useApp.getState().ranges[rangeKey(tb, tb.plots[0])] ?? null; };

describe("ANB F10: the same view on every tab", () => {
  it("on: the new tab gets the window, one step back; the cursors stay", () => {
    useApp.setState({ linkXTabs: true });
    actions.setRange(rangeKey(tabs()[0], tabs()[0].plots[0]), [1, 5]);
    actions.switchTab(tabs()[1].id);
    expect(activeTab(useApp.getState().ws).id).toBe(tabs()[1].id);
    expect(win(1)).toEqual([1, 5]);
    expect(useApp.getState().cursor).toMatchObject({ t1: 2, t2: 4, dual: true });
    actions.zoomBack();
    expect(win(1)).toBeNull();                         // the tab's own window (the whole time) again
  });

  it("an unlinked tab: every time plot of it gets the window", () => {
    useApp.setState({ linkXTabs: true });
    actions.toggleLinkXTabs(); actions.toggleLinkXTabs();      // (the toggle flips the flag back and forth)
    expect(useApp.getState().linkXTabs).toBe(true);
    actions.switchTab(tabs()[1].id);
    actions.toggleLinkX();                                     // tab 2 unlinked: one window per plot
    actions.switchTab(tabs()[0].id);
    actions.setRange(rangeKey(tabs()[0], tabs()[0].plots[0]), [3, 6]);
    actions.switchTab(tabs()[1].id);
    expect(tabs()[1].linkX).toBe(false);
    expect(win(1)).toEqual([3, 6]);
  });

  it("off: the tab keeps its own window (as before)", () => {
    actions.setRange(rangeKey(tabs()[0], tabs()[0].plots[0]), [1, 5]);
    actions.switchTab(tabs()[1].id);
    expect(win(1)).toBeNull();
    expect(useApp.getState().cursor).toMatchObject({ t1: 2, t2: 4 });
  });
});
