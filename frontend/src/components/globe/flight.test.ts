import { expect, it } from "vitest";
import { arrive, fly } from "./flight";
import type { Live } from "./view";

/** Cesium's: a new flight cancels the one that is on; one of no duration is at its end at once */
function camera() {
  let on: { cancel?: () => void; complete?: () => void } | null = null;
  const c = { at: "start", flyTo: (to: string, f: { duration: number; complete?: () => void; cancel?: () => void }) => {
    on?.cancel?.(); on = null;
    if (f.duration === 0) { c.at = to; f.complete?.(); } else on = f;
  }, end: (to: string) => { c.at = to; const was = on; on = null; was?.complete?.(); } };
  return { ...c, get at() { return c.at; }, set at(x) { c.at = x; }, cancelFlight: () => { on?.cancel?.(); on = null; } };
}
const view = () => { let drawn = 0; const live = { flight: null, fly: null } as unknown as Live; return { live, updateRef: { current: () => { drawn++; } }, drawn: () => drawn }; };

it("a move in the middle of a flight is from its end", () => {
  const c = camera(), v = view();
  fly(v.live, c, 1.2, (f) => c.flyTo("all", f));
  expect(c.at).toBe("start");
  arrive(v);
  expect([c.at, v.live.flight]).toEqual(["all", null]);
});
it("a flight that ended, or another that took its place, is not flown again", () => {
  const c = camera(), v = view();
  fly(v.live, c, 1.2, (f) => c.flyTo("all", f)); c.end("all"); c.at = "moved by hand";
  arrive(v);
  expect(c.at).toBe("moved by hand");
  fly(v.live, c, 1.2, (f) => c.flyTo("all", f)); fly(v.live, c, 1.2, (f) => c.flyTo("a place", f));
  arrive(v);
  expect(c.at).toBe("a place");
  fly(v.live, c, 0, (f) => c.flyTo("there", f));                        // (at its end at once: none is on)
  expect(v.live.flight).toBeNull();
});
it("a flight left for another way is not ended", () => {
  const c = camera(), v = view();
  fly(v.live, c, 1.2, (f) => c.flyTo("all", f));
  v.live.flight?.stop(); arrive(v);
  expect([c.at, v.live.flight]).toEqual(["start", null]);
});
it("the camera's own way to an object is at its end too, and drawn there", () => {
  const v = view();
  v.live.fly = { t0: 0, fresh: true, raf: 0, start: null };
  arrive(v);
  expect([v.live.fly, v.drawn()]).toEqual([null, 1]);
});
