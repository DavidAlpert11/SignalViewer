import { beforeEach, expect, it, vi } from "vitest";
vi.mock("./api", async (orig) => ({ ...(await orig<typeof import("./api")>()), api: { patchRun: vi.fn(async () => ({})), listRuns: vi.fn(async () => []), restoreDerived: vi.fn(async () => ({})) } }));
import { api } from "./api";
import { madeSettled } from "./madeHistory";
import { forgetRuns } from "./runGone";
import { newPlotSignal, useApp } from "./store";
import { moveFile } from "./sync";

const lines = () => useApp.getState().ws.tabs[0].plots[0].signals.map((s) => s.tOffset ?? 0);
const moved = () => vi.mocked(api.patchRun).mock.calls.at(-1);

beforeEach(() => {
  vi.mocked(api.patchRun).mockClear();
  const runs = [{ id: "A", signals: [], timeOffset: 0 }, { id: "B", signals: [], timeOffset: 0 }] as never;
  vi.mocked(api.listRuns).mockResolvedValue(runs);
  useApp.setState({ runs });
  useApp.getState().commit((w) => { w.tabs[0].plots[0].signals = [{ ...newPlotSignal("A/x", w), tOffset: 1.7 }, newPlotSignal("B/x", w)]; return w; });
});

it("Ctrl+Z after Align takes the file back with its lines' own shift, and Redo does both again", async () => {
  await moveFile("B", -1.7);
  expect([moved(), lines()]).toEqual([["B", { timeOffset: -1.7 }], [0, 0]]);
  useApp.getState().undo(); await madeSettled();
  expect([moved(), lines()]).toEqual([["B", { timeOffset: 0 }], [1.7, 0]]);
  useApp.getState().redo(); await madeSettled();
  expect([moved(), lines()]).toEqual([["B", { timeOffset: -1.7 }], [0, 0]]);
});
it("the message's own Undo is a step too: Ctrl+Z after it moves the file again", async () => {
  const undo = await moveFile("B", -1.7);
  await undo!();
  expect([moved(), lines()]).toEqual([["B", { timeOffset: 0 }], [1.7, 0]]);
  useApp.getState().undo(); await madeSettled();
  expect([moved(), lines()]).toEqual([["B", { timeOffset: -1.7 }], [0, 0]]);
});
it("before / after a moment goes when the last recording is closed", () => {
  useApp.setState({ statsSplit: { a: 1, b: 2 } });
  forgetRuns(["A"]);
  expect(useApp.getState().statsSplit).not.toBeNull();
  useApp.setState({ runs: useApp.getState().runs.filter((r) => r.id !== "A") });
  forgetRuns(["B"]);
  expect(useApp.getState().statsSplit).toBeNull();
});
