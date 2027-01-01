/* A map at rest is not drawn. Cesium's camera answers `heading`, `pitch` and `roll` by turning itself to the place's axes and back, which
   leaves it off by a last digit: asked at every frame - by Cesium itself, by the sky, by the scale - it had "moved" each time, and the map
   was drawn again for ever, with nobody near it: a computer with no graphics card had no time left for anything else (Compare objects took
   a minute), a laptop its battery. Here the three are worked out from where it looks, and nothing is turned. */
type Camera = import("cesium").Camera;
type V = { x: number; y: number; z: number };

export function looks(c: Pick<Camera, "directionWC" | "upWC" | "rightWC" | "positionCartographic">): { heading: number; pitch: number; roll: number } {
  const { longitude: lo, latitude: la } = c.positionCartographic, turn = 2 * Math.PI;
  const east = (v: V) => -Math.sin(lo) * v.x + Math.cos(lo) * v.y;
  const north = (v: V) => -Math.sin(la) * (Math.cos(lo) * v.x + Math.sin(lo) * v.y) + Math.cos(la) * v.z;
  const above = (v: V) => Math.cos(la) * (Math.cos(lo) * v.x + Math.sin(lo) * v.y) + Math.sin(la) * v.z;
  const rise = above(c.directionWC), upright = Math.abs(Math.abs(rise) - 1) <= 1e-3;         // straight down or up (Cesium's own bound): the picture's top says it
  const by = upright ? c.upWC : c.directionWC;
  return { heading: (Math.atan2(east(by), north(by)) + turn) % turn, pitch: Math.asin(Math.max(-1, Math.min(1, rise))),
    roll: upright ? 0 : (Math.atan2(-above(c.rightWC), above(c.upWC)) + turn) % turn };
}

/** The camera's three angles read without turning it (a globe in 3D: the only one the app has). The reading says `this`, never the camera it was made
 *  for: the browser keeps one description of all cameras, and the readings written in it held the first map of the day, closed, in memory. */
export function steady(c: Camera): void {
  for (const k of ["heading", "pitch", "roll"] as const) {
    const own = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(c), k)?.get;
    if (own) Object.defineProperty(c, k, reading(k, own));
  }
}
const reading = (k: "heading" | "pitch" | "roll", own: () => number): PropertyDescriptor & ThisType<Camera> =>
  ({ configurable: true, get() { return this.positionCartographic ? looks(this)[k] : own.call(this); } });
