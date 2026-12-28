import { describe, expect, it } from "vitest";
import { isSlow } from "./ease";

describe("MAP-1: lighter effects only where the pictures come too slowly", () => {
  it("twelve in a row, slower than 40 a second", () => {
    expect(isSlow(new Array(12).fill(16.7))).toBe(false);
    expect(isSlow([...new Array(11).fill(16.7), 60])).toBe(false);       // one late picture is not a slow computer
    expect(isSlow(new Array(12).fill(33))).toBe(true);
    expect(isSlow(new Array(5).fill(90))).toBe(false);                   // not known yet
    expect(isSlow([1500, 1800, 1400])).toBe(true);                       // over a second each: known at once
    expect(isSlow([16, 1500, 17])).toBe(false);
  });
});
