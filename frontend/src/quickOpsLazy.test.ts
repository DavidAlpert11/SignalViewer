/* FINB: a selection menu opened before the vector operations' chunk arrived gets their rows as soon as it does. */
import { describe, expect, it, vi } from "vitest";
import type { MenuItem } from "./store";
import type { RunInfo } from "./api";
const state: { runs: unknown[]; lang: string; ws: object; menu: { x: number; y: number; items: MenuItem[] } | null } = { runs: [], lang: "en", ws: {}, menu: null };
vi.mock("./store", () => ({ actions: {}, useApp: { getState: () => state, setState: (p: Partial<typeof state>) => { Object.assign(state, p); } } }));
vi.mock("./api", () => ({ api: {} }));
import { loadVectorOps, quickOpItems } from "./quickOps";

const IMU = { id: "i", name: "imu.csv", path: "", format: "csv", samples: 1, start: 0, end: 1, tag: "", color: "#000",
  signals: ["AccX", "AccY", "AccZ", "GyrX", "GyrY", "GyrZ"].map((s) => ({ id: `i/${s}`, name: s })) } as unknown as RunInfo;

describe("FINB: the vector rows of a menu opened early", () => {
  it("join the open menu under its heading once the chunk is there", async () => {
    state.runs = [IMU];
    const six = ["AccX", "AccY", "AccZ", "GyrX", "GyrY", "GyrZ"].map((n) => `i/${n}`);
    const items = quickOpItems(six);                          // the chunk is not loaded yet in this file
    expect(items.map((m) => m.label)).not.toContain("Dot product Acc · Gyr");
    const extra: MenuItem = { label: "Other", run: () => {} };
    state.menu = { x: 1, y: 2, items: [extra, ...items] };    // a caller added its own rows around them
    await loadVectorOps();
    await new Promise((r) => setTimeout(r, 0));
    const labels = state.menu!.items.map((m) => m.label);
    expect(labels).toContain("Dot product Acc · Gyr");
    expect(labels.indexOf("Dot product Acc · Gyr")).toBe(labels.indexOf(items[0].label) + 1);   // right under the heading
    expect(labels[0]).toBe("Other");
    expect(quickOpItems(six).map((m) => m.label)).toContain("Dot product Acc · Gyr");      // and at once from then on
  });
});
