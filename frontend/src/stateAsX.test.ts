// "Use as X axis" on a state / text signal is refused with a message (its values are codes)
import { beforeEach, expect, test } from "vitest";
import { actions, useApp } from "./store";
import { reset, run, sig } from "./test/fixtures";

beforeEach(() => reset([run("a", ["Speed"], { signals: [sig("a", "Speed"), sig("a", "Mode", { labels: { "0": "Idle", "1": "Run" } })] })]));

test("a state signal cannot be the X axis; a number can", () => {
  const pid = useApp.getState().ws.tabs[0].plots[0].id;
  actions.setAsX(pid, "a/Mode");
  expect(useApp.getState().ws.tabs[0].plots[0].xSignal ?? null).toBeNull();
  expect(useApp.getState().toasts).toHaveLength(1);
  actions.setAsX(pid, "a/Speed");
  expect(useApp.getState().ws.tabs[0].plots[0].xSignal).toBe("a/Speed");
});
