// PF-1: the report's scan of the open files is asked once for everyone who asks together, and the file list's small
// pictures are used again where a plot needs them
import { beforeEach, describe, expect, test, vi } from "vitest";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";

import { api } from "./api";
import { reportScan, scanKey, SCAN_KEEP_MS } from "./reportReady";
import { sparksOf, sparkVersion } from "./sparks";

// the one `api` object every module calls: its two questions answered here
const parts = vi.spyOn(api, "reportParts");
const sparks = vi.spyOn(api, "sparks");

describe("reportScan", () => {
  let clock = 1000;
  const now = () => clock;
  beforeEach(() => {
    reset();
    parts.mockReset();
    clock += 10 * SCAN_KEEP_MS;                 // nothing of the test before is still fresh
    useApp.setState({ runs: [{ ...run("r1", ["A", "B"]), version: "1.1" }] });
  });
  test("asked twice while it is on its way: one request, the same answer", async () => {
    let done: (v: unknown) => void = () => {};
    parts.mockImplementation(() => new Promise((r) => { done = r as (v: unknown) => void; }) as never);
    const a = reportScan(now), b = reportScan(now);
    expect(parts).toHaveBeenCalledTimes(1);
    done({ files: [], pairs: [] });
    expect(await a).toBe(await b);
  });
  test("asked again right after (the Report screen the automatic report opens): the answer kept; later: asked again", async () => {
    parts.mockImplementation(async () => ({ files: [] }) as never);
    const first = await reportScan(now);
    clock += SCAN_KEEP_MS - 1;
    expect(await reportScan(now)).toBe(first);
    expect(parts).toHaveBeenCalledTimes(1);
    clock += 2;
    await reportScan(now);
    expect(parts).toHaveBeenCalledTimes(2);
  });
  test("the files changed (a refresh, another file, other streams): asked again", async () => {
    parts.mockImplementation(async () => ({ files: [] }) as never);
    await reportScan(now);
    useApp.setState({ runs: [{ ...run("r1", ["A", "B"]), version: "1.2" }] });
    await reportScan(now);
    expect(parts).toHaveBeenCalledTimes(2);
    useApp.setState({ runs: [{ ...run("r1", ["A", "B"]), version: "1.2" }, { ...run("r2", ["A"]), version: "2.1" }] });
    await reportScan(now);
    expect(parts).toHaveBeenCalledTimes(3);
    useApp.setState((s) => ({ ws: { ...s.ws, messageStreams: [{ name: "tx", signals: ["r1/A"] }] as never } }));
    await reportScan(now);
    expect(parts).toHaveBeenCalledTimes(4);
    expect(parts.mock.calls[3][1]).toEqual([{ name: "tx", signals: ["r1/A"] }]);
  });
  test("a failure is not kept: the next one asks again", async () => {
    parts.mockImplementationOnce(async () => { throw new Error("no"); });
    await expect(reportScan(now)).rejects.toThrow("no");
    parts.mockImplementation(async () => ({ files: [] }) as never);
    await expect(reportScan(now)).resolves.toEqual({ files: [] });
    expect(parts).toHaveBeenCalledTimes(2);
  });
  test("the key holds every file's version", () => {
    expect(scanKey([{ id: "a", version: "1" }], null)).not.toBe(scanKey([{ id: "a", version: "2" }], null));
    expect(scanKey([{ id: "a", version: "1" }], null)).toBe(scanKey([{ id: "a", version: "1" }], undefined));
  });
});

describe("sparksOf", () => {
  beforeEach(() => { reset(); sparks.mockReset(); });
  test("only the pictures not here yet are asked, once; a new version asks again", async () => {
    const r1 = { ...run("s1", ["A", "B", "C"]), version: "1.1" };
    sparks.mockImplementation(async (ids: string[]) => ({ sparks: Object.fromEntries(ids.map((id) => [id, { lo: [0], hi: [1] }])) }));
    const got = await sparksOf(["s1/A", "s1/B"], [r1]);
    expect(Object.keys(got)).toEqual(["s1/A", "s1/B"]);
    expect(sparks).toHaveBeenCalledTimes(1);
    await sparksOf(["s1/A", "s1/B"], [r1]);
    expect(sparks).toHaveBeenCalledTimes(1);                    // both kept
    await sparksOf(["s1/A", "s1/C"], [r1]);
    expect(sparks).toHaveBeenLastCalledWith(["s1/C"]);          // only the new one
    const r2 = { ...r1, version: "1.2" };                       // read again
    expect(sparkVersion(r2.signals[0], [r2])).not.toBe(sparkVersion(r1.signals[0], [r1]));
    await sparksOf(["s1/A"], [r2]);
    expect(sparks).toHaveBeenLastCalledWith(["s1/A"]);
    expect(sparks).toHaveBeenCalledTimes(3);
  });
  test("a signal that is not open is asked and not kept", async () => {
    sparks.mockImplementation(async () => ({ sparks: {} }) as never);
    expect(await sparksOf(["gone/X"], [])).toEqual({ "gone/X": null });
    await sparksOf(["gone/X"], []);
    expect(sparks).toHaveBeenCalledTimes(2);
  });
});
