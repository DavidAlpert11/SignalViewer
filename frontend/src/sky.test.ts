import { describe, expect, it } from "vitest";
import { horizonY } from "./sky";

const fovy = (40 * Math.PI) / 180, H = 700;
describe("the sky behind the map follows the horizon", () => {
  it("level near the ground: the middle; looking down it goes up and out; from high up it is lower", () => {
    expect(horizonY(0, 0, fovy, H)).toBeCloseTo(350, 6);
    expect(horizonY(-0.1, 100, fovy, H)).toBeLessThan(300);
    expect(horizonY(-Math.PI / 2, 5000, fovy, H)).toBeLessThan(-1000);
    expect(horizonY(0.1, 0, fovy, H)).toBeGreaterThan(400);
    expect(horizonY(0, 400_000, fovy, H)).toBeGreaterThan(horizonY(0, 100, fovy, H) + 200);
  });
});
