import { describe, expect, it } from "vitest";
import { clipOf } from "./edgeFade";

describe("clipOf: which edge of a sideways scroller hides something", () => {
  const box = { left: 100, right: 400 };
  it("nothing cut, or nothing inside", () => {
    expect(clipOf(box, { left: 100, right: 180 }, { left: 300, right: 400 })).toBe("");
    expect(clipOf(box)).toBe("");
  });
  it("the end, the start, both", () => {
    expect(clipOf(box, { left: 100, right: 180 }, { left: 380, right: 470 })).toBe("r");
    expect(clipOf(box, { left: 20, right: 110 }, { left: 320, right: 400 })).toBe("l");
    expect(clipOf(box, { left: 20, right: 110 }, { left: 380, right: 470 })).toBe("lr");
  });
  it("right to left: the first child is at the right - the sides are still the screen's", () => {
    expect(clipOf(box, { left: 320, right: 400 }, { left: 20, right: 110 })).toBe("l");
  });
});
