// RP9 (owner, 2026-12-10): a command, its execution and their difference - the difference on the right axis at once
import { beforeEach, expect, test } from "vitest";
import { actions, activeTab, useApp } from "../store";
import { reset, run } from "../test/fixtures";

const plotSignals = () => activeTab(useApp.getState().ws).plots[0].signals;

beforeEach(() => {
  const d = run("derived", ["err", "sum"]);
  d.signals[0] = { ...d.signals[0], op: "sub", sources: ["a/Roll", "a/RollCmd"] };
  d.signals[1] = { ...d.signals[1], op: "add", sources: ["a/Roll", "a/RollCmd"] };
  reset([run("a", ["Roll", "RollCmd", "Speed"]), d]);
});

test("the difference of two lines in the plot goes on the right axis", () => {
  actions.addSignal("a/Roll");
  actions.addSignal("a/RollCmd");
  actions.addSignal("derived/err");
  expect(plotSignals().map((s) => s.axis ?? "left")).toEqual(["left", "left", "right"]);
});

test("not when its sources are not both there, nor for another operation", () => {
  actions.addSignal("a/Roll");
  actions.addSignal("derived/err");
  actions.addSignal("derived/sum");
  expect(plotSignals().map((s) => s.axis ?? "left")).toEqual(["left", "left", "left"]);
});
