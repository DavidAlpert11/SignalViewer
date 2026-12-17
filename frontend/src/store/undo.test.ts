// T1: every workspace change goes through commit - one Undo step each; UI state is not recorded
import { beforeEach, describe, expect, test } from "vitest";
import { actions, activeTab, undoHooks, useApp } from "../store";
import { reset, run } from "../test/fixtures";

const signals = () => activeTab(useApp.getState().ws).plots[0].signals.map((s) => s.sig);

describe("commit / undo / redo", () => {
  beforeEach(() => reset([run("a", ["Speed", "RPM"])]));

  test("a change is one step; undo and redo walk it", () => {
    actions.addSignal("a/Speed");
    actions.addSignal("a/RPM");
    expect(signals()).toEqual(["a/Speed", "a/RPM"]);
    useApp.getState().undo();
    expect(signals()).toEqual(["a/Speed"]);
    useApp.getState().undo();
    expect(signals()).toEqual([]);
    useApp.getState().redo();
    expect(signals()).toEqual(["a/Speed"]);
  });

  test("UAT: a change with its own undo (a closed file) - Undo runs it, also when it gets back there later", () => {
    actions.addSignal("a/Speed");
    let reopened = 0;
    undoHooks.set(useApp.getState().ws, () => { reopened++; });
    actions.addSignal("a/RPM");
    useApp.getState().undo();                       // the later change: a plain Undo
    expect(signals()).toEqual(["a/Speed"]);
    expect(reopened).toBe(0);
    useApp.getState().undo();                       // back at the change with its own undo
    expect(reopened).toBe(1);
    expect(signals()).toEqual(["a/Speed"]);        // the hook decides what comes back
    useApp.getState().undo();                       // once only - then the plain Undo again
    expect(reopened).toBe(1);
    expect(signals()).toEqual([]);
  });

  test("UAT: a joined change is part of the step before it - one Undo takes both back", () => {
    actions.addSignal("a/Speed");
    useApp.getState().commit((ws) => { ws.tabs[0].name = "With its condition"; return ws; }, { join: true });
    expect(useApp.getState().past.length).toBe(1);
    useApp.getState().undo();
    expect(signals()).toEqual([]);
    expect(useApp.getState().ws.tabs[0].name).not.toBe("With its condition");
  });

  test("a commit that changes nothing records nothing; a new change drops the redo steps", () => {
    actions.addSignal("a/Speed");
    useApp.getState().commit((ws) => ws);
    expect(useApp.getState().past.length).toBe(1);
    useApp.getState().undo();
    actions.addSignal("a/RPM");
    expect(useApp.getState().future).toEqual([]);
    expect(signals()).toEqual(["a/RPM"]);
  });

  test("the function gets a copy: the state before stays as it was (undo restores it)", () => {
    const before = useApp.getState().ws;
    useApp.getState().commit((ws) => { ws.tabs[0].name = "Renamed"; return ws; });
    expect(before.tabs[0].name).not.toBe("Renamed");
    useApp.getState().undo();
    expect(useApp.getState().ws).toBe(before);
  });

  test("UI state (panels, tolerances, the cursor) is not an undo step", () => {
    useApp.setState({ panel: "compare", compareTol: { default: { abs: 1 }, signals: {} } });
    expect(useApp.getState().past.length).toBe(0);
  });

  test("history keeps the last 100 changes", () => {
    for (let i = 0; i < 120; i++) useApp.getState().commit((ws) => { ws.tabs[0].name = `n${i}`; return ws; });
    expect(useApp.getState().past.length).toBe(100);
  });

  test("an undo removes the toasts whose action undid the last change", () => {
    actions.addSignal("a/Speed");
    useApp.setState({ toasts: [{ id: "x", kind: "info", text: "Removed", undoesWs: true } as never] });
    useApp.getState().undo();
    expect(useApp.getState().toasts).toEqual([]);
  });
});

describe("X-Y / Map -> another mode", () => {
  beforeEach(() => reset([run("a", ["Speed", "RPM"])]));
  const plot = () => activeTab(useApp.getState().ws).plots[0];

  test("the right-axis advice goes when the plot has no value axis any more", () => {
    actions.addSignal("a/Speed");
    useApp.getState().toast({ kind: "info", key: `flat|${plot().id}`, text: "advice" });
    actions.setPlotMode(plot().id, "xy");
    expect(useApp.getState().toasts.some((m) => m.text === "advice")).toBe(false);
  });

  test.each(["time", "fft", "hist", "xyz"] as const)("the X signal comes back as the first line (%s)", (mode) => {
    actions.addSignal("a/Speed");
    actions.addSignal("a/RPM");
    actions.setPlotMode(plot().id, "xy");
    expect(plot().xSignal).toBe("a/Speed");
    expect(signals()).toEqual(["a/RPM"]);
    actions.setPlotMode(plot().id, mode);
    expect(plot().xSignal).toBeNull();
    expect(signals()).toEqual(["a/Speed", "a/RPM"]);
  });
});
