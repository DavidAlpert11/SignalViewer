import { expect, it } from "vitest";
import { looks, steady } from "./steadyCamera";

const at = { longitude: 0.6, latitude: 0.55, height: 900 };
const E = [-Math.sin(at.longitude), Math.cos(at.longitude), 0];
const N = [-Math.sin(at.latitude) * Math.cos(at.longitude), -Math.sin(at.latitude) * Math.sin(at.longitude), Math.cos(at.latitude)];
const U = [Math.cos(at.latitude) * Math.cos(at.longitude), Math.cos(at.latitude) * Math.sin(at.longitude), Math.sin(at.latitude)];
const v = (e: number, n: number, u: number) => ({ x: E[0] * e + N[0] * n + U[0] * u, y: E[1] * e + N[1] * n + U[1] * u, z: E[2] * e + N[2] * n + U[2] * u });
const camera = (h: number, p: number) => ({ positionCartographic: at, directionWC: v(Math.sin(h) * Math.cos(p), Math.cos(h) * Math.cos(p), Math.sin(p)),
  upWC: v(-Math.sin(h) * Math.sin(p), -Math.cos(h) * Math.sin(p), Math.cos(p)), rightWC: v(Math.cos(h), -Math.sin(h), 0) });

it("where the camera looks, worked out and nothing turned", () => {
  for (const [h, p] of [[2.1, -0.6], [0.001, -0.02], [5.9, 0.4]]) {
    const x = looks(camera(h, p) as never);
    expect(x.heading).toBeCloseTo(h, 9); expect(x.pitch).toBeCloseTo(p, 9); expect(Math.sin(x.roll)).toBeCloseTo(0, 9);
  }
  const down = looks(camera(0.4, -Math.PI / 2) as never);                                     // from exactly above: the heading is the picture's top
  expect(down.heading).toBeCloseTo(0.4, 9); expect(down.pitch).toBeCloseTo(-Math.PI / 2, 6);
});
it("the camera's own angles, which turn it, are not asked", () => {
  let turned = 0;
  class Cam { get heading() { turned++; return 0; } get pitch() { turned++; return 0; } get roll() { turned++; return 0; } }
  const c = Object.assign(new Cam(), camera(1, -0.5));
  steady(c as never);
  expect(c.heading).toBeCloseTo(1, 9); expect(c.pitch).toBeCloseTo(-0.5, 9); expect(turned).toBe(0);
});
it("a reading holds no camera: the browser keeps it with the shape of every later one, and the first map with it", () => {
  class Cam { get heading() { return 0; } get pitch() { return 0; } get roll() { return 0; } }
  const c = Object.assign(new Cam(), camera(1, -0.5)), later = camera(2, -0.3);
  steady(c as never);
  expect(Object.getOwnPropertyDescriptor(c, "heading")!.get!.call(later)).toBeCloseTo(2, 9);      // of who asks, not of who it was made for
});
