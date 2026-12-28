/* MAP-1: what keeps the 3D map moving smoothly - lighter effects while something moves, only where the pictures come too slowly without that */
import { useEffect } from "react";
import type { GlobeView } from "./view";

const SLOW = 25, SEEN = 12, REST = 400, CRAWL = 250;
/** Whether the pictures come slower than 40 a second (three in a row at under 4 a second say it at once): `gaps`, the times (ms) between the last ones while something moved. */
export const isSlow = (gaps: number[]) => (gaps.length >= 3 && gaps.slice(-3).every((g) => g > CRAWL)) || gaps.length >= SEEN && gaps.slice(-SEEN).reduce((a, b) => a + b, 0) / SEEN > SLOW;

/** While the time or the camera moves on a computer that cannot keep up: no shadows, and one sample a pixel instead of four (its edges are a
 *  little rougher - in motion nobody sees them). Everything is back as it stops. In the light mode there is nothing left to take off. */
export function useLighter({ cz, widgetRef, live, lightMode }: GlobeView) {
  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w || lightMode) return;
    const at = new cz.Cartesian3(), to = new cz.Cartesian3(), gaps: number[] = [];
    let last = 0, slow = false, timer = 0, moving = false;
    const set = (on: boolean) => {
      if (live.lighter === on || w.isDestroyed()) return;
      live.lighter = on;
      w.scene.msaaSamples = on ? 1 : 4;
      if (on) w.scene.shadowMap.enabled = false; else live.redraw();
    };
    const off = w.scene.postRender.addEventListener(() => {
      const now = performance.now(), c = w.camera;
      // (put on the same object again it differs in the last digits: that is no movement)
      if (cz.Cartesian3.distance(c.positionWC, at) > 0.005 || cz.Cartesian3.distance(c.directionWC, to) > 1e-5) { cz.Cartesian3.clone(c.positionWC, at); cz.Cartesian3.clone(c.directionWC, to); live.movedAt = now; }
      const gap = now - last, rest = Math.max(REST, 3 * Math.min(gap, 1000));          // (at two pictures a second the next one is no rest)
      const was = moving;
      moving = now - live.movedAt < rest;
      if (moving) {
        // (the time since a picture at rest says nothing; one that took over a second does - those were left out, and the slowest computers got no relief)
        if (was) { gaps.push(gap); if (gaps.length > SEEN) gaps.shift(); }
        slow ||= isSlow(gaps);
        if (slow) set(true);
        window.clearTimeout(timer);
        timer = window.setTimeout(() => { gaps.length = 0; moving = false; set(false); }, rest);
      }
      last = now;
    });
    return () => { window.clearTimeout(timer); live.lighter = false; if (!w.isDestroyed()) off(); };
  }, [cz, widgetRef, live, lightMode]);
}
