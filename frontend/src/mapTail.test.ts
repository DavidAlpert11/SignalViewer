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
  it("no time: the whole track (the objects are at its end)", () => {
    expect(mapSpan({ tail: 30 }, { ...play, cursor: cur(null, false) })).toBeNull();
  });
  it("the faint rest only when asked, with a trail of the map's own", () => {
    expect(mapGhost({ tail: 30 })).toBe(false);
    expect(mapGhost({ tail: 30, tailGhost: true })).toBe(true);
  });
});
