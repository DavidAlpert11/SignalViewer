import { describe, expect, it } from "vitest";
import { mapGhost, mapSpan } from "./store/selectors";

/* MT1: the map's own trail - always ending at the time, how far back chosen on the map */
const cur = (t1: number | null, on = true) => ({ on, t1, t2: null, dual: false }) as never;
const play = { playMode: "cursor" as const, windowSec: 10 };

describe("mapSpan", () => {
  it("follows the timeline's Playback when the map has no trail of its own", () => {
    expect(mapSpan({}, { ...play, cursor: cur(50) })).toBeNull();                       // cursor mode: the whole track
    expect(mapSpan({}, { playMode: "window", windowSec: 10, cursor: cur(50) })).toEqual([40, 50]);
    expect(mapGhost({})).toBe(true);
  });
  it("all the way up to now, whatever the Playback", () => {
    expect(mapSpan({ tail: 0 }, { ...play, cursor: cur(50) })).toEqual([-Infinity, 50]);
    expect(mapSpan({ tail: 0 }, { playMode: "window", windowSec: 10, cursor: cur(50) })).toEqual([-Infinity, 50]);
  });
  it("the last N seconds", () => {
    expect(mapSpan({ tail: 30 }, { ...play, cursor: cur(50) })).toEqual([20, 50]);
  });
  it("no time: the trail ends at the recording's end, where the objects stand (at once, before any Play)", () => {
    expect(mapSpan({ tail: 30 }, { ...play, cursor: cur(null, false), end: 100 })).toEqual([70, 100]);
    expect(mapSpan({ tail: 0 }, { ...play, cursor: cur(null, false), end: 100 })).toEqual([-Infinity, 100]);
    expect(mapSpan({ tail: -1 }, { ...play, cursor: cur(null, false), end: 100 })).toEqual([100, 100]);
    expect(mapSpan({ tail: 30 }, { ...play, cursor: cur(null, false) })).toBeNull();          // no data: everything
  });
  it("the faint rest only when asked, with a trail of the map's own", () => {
    expect(mapGhost({ tail: 30 })).toBe(false);
    expect(mapGhost({ tail: 30, tailGhost: true })).toBe(true);
  });
});

describe("N5: the trail slider (Tacview's trail length)", () => {
  it("no trail at the left end, the whole way at the right, seconds on a log scale between", async () => {
    const { posToTail, tailToPos, TAIL_STEPS } = await import("./store/selectors");
    expect(posToTail(0, 600)).toBe(-1);
    expect(posToTail(TAIL_STEPS, 600)).toBe(0);
    expect(posToTail(1, 600)).toBe(1);
    expect(tailToPos(-1, 600)).toBe(0);
    expect(tailToPos(0, 600)).toBe(TAIL_STEPS);
    for (const s of [3, 30, 300]) expect(Math.abs(posToTail(tailToPos(s, 600), 600) - s) / s).toBeLessThan(0.05);
    expect(tailToPos(10, 600)).toBeLessThan(tailToPos(60, 600));
  });
  it("no trail: only where the object is", () => {
    expect(mapSpan({ tail: -1 }, { ...play, cursor: cur(50) })).toEqual([50, 50]);
    expect(mapSpan({ tail: -1 }, { ...play, cursor: cur(null, false) })).toEqual([Infinity, Infinity]);
  });
});
