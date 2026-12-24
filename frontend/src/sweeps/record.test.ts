import { describe, expect, it, vi } from "vitest";

const opened: unknown[][] = [];
vi.mock("../folderSummary", () => ({ openRecordings: (...a: unknown[]) => { opened.push(a); return Promise.resolve(); } }));
const { listed, openRecorded, recordingsOf } = await import("./record");
type Recorded = import("./record").Recorded;

const rec = (run: number, state: Recorded["state"], wind = 5): Recorded => ({ id: `1/${run}`, run, state, values: { azimuth: 60 }, scenario: { wind }, before: {},
  files: state === "done" ? [{ path: `/r/f${run}.csv`, size: 1, kind: "csv", opens: true }] : [] });

describe("the recordings (V3, V11)", () => {
  it("a failed or stopped run is not one, and the same list is given for the same study", () => {
    const s = { recordings: [rec(1, "failed"), rec(2, "done"), rec(3, "stopped")] } as never;
    expect(recordingsOf(s).map((r) => r.run)).toEqual([2]);
    expect(recordingsOf(s)).toBe(recordingsOf(s));
  });
  it("a failed run stays in sight until the same one was recorded", () => {
    expect(listed([rec(1, "failed"), rec(2, "failed", 0), rec(3, "done")]).map((r) => r.run)).toEqual([2, 3]);
    expect(listed([rec(1, "done"), rec(2, "failed")]).map((r) => r.run)).toEqual([1, 2]);
  });
  it("one flight's name says its scenario", () => {
    openRecorded([rec(1, "done")]);
    expect(opened[0][1]).toEqual(["azimuth 60, wind 5"]);
  });
});
