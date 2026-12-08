import { describe, expect, it } from "vitest";
import { camera, rotate } from "./attitude";

/* N11: the attitude view turns each object by its own angles (aerospace z-y-x) and looks at them from a camera */
const near = (a: number[], b: number[]) => a.forEach((x, i) => expect(x).toBeCloseTo(b[i], 6));
describe("the attitude view's geometry", () => {
  it("yaw turns the nose east, pitch up raises it, roll right lowers the right wing", () => {
    near(rotate([1, 0, 0], 0, 0, 90), [0, 1, 0]);
    near(rotate([1, 0, 0], 0, 30, 0), [Math.cos(Math.PI / 6), 0, -0.5]);          // NED: up is -down
    near(rotate([0, 1, 0], 30, 0, 0), [0, Math.cos(Math.PI / 6), 0.5]);           // the right wing goes down
  });
  it("from behind, east is to the right and up is up; from above, north is up", () => {
    const behind = camera(180, 0);
    expect(behind([0, 1, 0]).x).toBeCloseTo(1); expect(behind([0, 0, -1]).y).toBeCloseTo(1);
    const top = camera(180, 89.999);
    expect(top([1, 0, 0]).y).toBeGreaterThan(0.99); expect(top([0, 1, 0]).x).toBeGreaterThan(0.99);
  });
});
