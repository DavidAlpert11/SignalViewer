/* A flight of the map's camera: what is pressed meanwhile counts. Cesium's flight says where the camera is at every picture, to its end: an arrow, a zoom
   or another mode between was taken back by the next one - Fit everything and then an arrow, and nothing happened (2027-01-01). */
import type { GlobeView, Live } from "./view";

type Flight = { duration: number; complete?: () => void; cancel?: () => void };

/** `go` starts the flight with what it is given (Cesium's flyTo, flyToBoundingSphere). */
export function fly(live: Live, cam: { cancelFlight: () => void }, duration: number, go: (f: Flight) => void): void {
  let over = false;
  const end = () => { over = true; live.flight = null; };
  go({ duration, complete: end, cancel: end });
  if (!over) live.flight = { land: () => go({ duration: 0 }), stop: () => cam.cancelFlight() };             // (both end this one: `cancel`)
}

/** Before a person's own move: the flight that is on is at its end now, so the move is from there - both presses count. */
export function arrive({ live, updateRef }: Pick<GlobeView, "live" | "updateRef">): void {
  live.flight?.land();
  if (live.fly) { live.fly = null; updateRef.current(); }
}
