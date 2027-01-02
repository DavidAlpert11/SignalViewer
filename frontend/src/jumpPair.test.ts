/* The words of a jump and the curves they stand over are of the very same samples, or neither is shown; and what makes the page ask again. */
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, type JumpHere, type RunInfo } from "./api";
import { askPair, readNow, readSince } from "./jumpPair";
import type { SpreadCurves } from "./spread";

const answer = (stamp: number) => ({ about: { id: "a/S", name: "S" }, stretch: [1, 2], jump: null, others: null, before: [], with: [], after: [], cannotTell: [], read: { span: [1, 2], of: { "a/S": stamp } } }) as unknown as JumpHere;
const curves = (stamp: number) => ({ drawn: [], rows: { "a/S": { own: { t: [], y: [], level: null }, behind: [], turn: null, read: stamp } } }) as SpreadCurves;
const Q = { signal: "a/S", a: 1, b: 2, sigs: [], runs: ["a"] };
const run = (o: Partial<RunInfo> = {}) => ({ id: "a", format: "csv", version: "1", samples: 100, start: 0, end: 10, timeOffset: 0, importSettings: {}, signals: [{ id: "a/S", name: "S" }], ...o }) as RunInfo;

describe("the answer and its curves", () => {
  beforeEach(() => vi.restoreAllMocks());
  it("are asked again together while they are of other samples", async () => {
    const here = vi.spyOn(api, "jumpHere").mockResolvedValueOnce(answer(7)).mockResolvedValueOnce(answer(8)), drawn = vi.spyOn(api, "jumpCurves").mockResolvedValue(curves(8));
    const pair = await askPair(Q, 500, () => true);
    expect([pair!.r.read!.of["a/S"], pair!.c.rows["a/S"].read, here.mock.calls.length, drawn.mock.calls.length]).toEqual([8, 8, 2, 2]);
    expect(drawn.mock.calls[0][0].span).toEqual([1, 2]);
  });
  it("are not shown when they never agree, nor when nobody waits for them", async () => {
    vi.spyOn(api, "jumpHere").mockResolvedValue(answer(7));
    const drawn = vi.spyOn(api, "jumpCurves").mockResolvedValue(curves(8));
    await expect(askPair(Q, 500, () => true)).rejects.toThrow("changing");
    drawn.mockClear();
    let asked = 0;
    expect(await askPair(Q, 500, () => asked++ < 1)).toBeNull();
    expect(drawn).not.toHaveBeenCalled();
  });
  it("are of another thing when the time, the file or a signal's own change is another; a followed recording only goes on", () => {
    const was = readNow([run()], "a", ["a"]), since = (o: Partial<RunInfo>, live = true) => readSince(was, readNow([run(o)], "a", ["a"]), live);
    expect(since({ name: "renamed", color: "red" })).toBe("same");
    expect([since({ timeOffset: 5, start: 5, end: 15 }), since({ version: "2" }), since({ importSettings: { time_scale: 2 } }), since({ signals: [{ id: "a/S", name: "S", transform: { scale: 2 } }] })]).toEqual(["other", "other", "other", "other"]);
    expect([since({ version: "2", samples: 120, end: 12 }), since({ version: "2", samples: 120, end: 12 }, false)]).toEqual(["longer", "other"]);
    const made = (v: string) => readNow([run(), { ...run({ id: "derived", format: "derived" }), signals: [{ id: "derived/M", name: "M", version: v }] }], "a", ["a"]);
    expect(readSince(made("1"), made("2"), true)).toBe("other");
    expect(readNow([run({ timeOffset: 5 })], "a", []).shift).toBe(5);
    // another recording that is open is not what was read
    expect(readSince(was, readNow([run(), run({ id: "b" })], "a", ["a"]), true)).toBe("same");
  });
});
