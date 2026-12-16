import { describe, expect, it, vi } from "vitest";
const toasts: { text: string; action?: { label: string; run: () => void }; action2?: { label: string } }[] = [];
const tabs: { name: string; plots: { ids: string[]; mode?: string; patch?: { frf?: object } }[] }[] = [];
const plot = { id: "p1", signals: [] };
const tab = { id: "t1", plots: [plot], active: 0 };
const state = {
  lang: "en", runs: [], cursor: { on: true, dual: true, t1: 12, t2: 4 }, ranges: {},
  ws: { tabs: [tab], activeTab: "t1" }, toast: (t: (typeof toasts)[0]) => toasts.push(t),
};
const lagCalls: number[][] = [];
const edits: object[] = [];
vi.mock("./store", () => ({
  actions: { addTabOfPlots: (name: string, plots: (typeof tabs)[0]["plots"]) => tabs.push({ name, plots }) },
  useApp: { getState: () => state }, activeTab: () => tab, rangeKey: () => "k",
  signalName: (_r: unknown, id: string) => id.split("/")[1],
}));
vi.mock("./api", () => ({ api: { lag: (_a: string, _b: string, t0: number, t1: number) => {
  lagCalls.push([t0, t1]);
  return Promise.resolve({ status: "ok", lag: 0.18, r: 0.93, resolution: 0.01 });
} } }));
vi.mock("./transforms", () => ({ editInPlace: (_ids: string[], step: object) => { edits.push(step); return Promise.resolve(); } }));
vi.mock("./plotSpec", () => ({ exportRange: () => [4, 12] }));
import { delayAndCorrelation, frequencyResponse, pairOpItems } from "./pairOps";

describe("ANC C4 / C5: two chosen signals", () => {
  it("offers Delay and correlation and the frequency response A -> B", () => {
    expect(pairOpItems("r/A", "r/B").map((m) => m.label)).toEqual(["Delay and correlation", "Frequency response A → B"]);
  });
  it("says how much B follows A over the cursors' span; Shift moves B back by it", async () => {
    await delayAndCorrelation("r/A", "r/B");
    expect(lagCalls.at(-1)).toEqual([4, 12]);
    const t = toasts.at(-1)!;
    expect(t.text).toBe("B follows A by 0.18 s (r = 0.93)");
    expect(t.action?.label).toBe("Shift B by it");
    expect(t.action2?.label).toBe("Copy");
    t.action!.run();
    expect(edits.at(-1)).toEqual({ dt: -0.18 });
  });
  it("opens a tab of gain, phase and coherence plots that remember the input and the span", () => {
    frequencyResponse("r/A", "r/B");
    const made = tabs.at(-1)!;
    expect(made.name).toBe("Response A → B");
    expect(made.plots.map((p) => (p.patch!.frf as { part: string }).part)).toEqual(["gain", "phase", "coh"]);
    expect(made.plots[0]).toMatchObject({ ids: ["r/B"], mode: "fft", patch: { frf: { a: "r/A", t0: 4, t1: 12 } } });
  });
});
