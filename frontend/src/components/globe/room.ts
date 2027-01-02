/* Room for the track (M5): where the panels stand over the 3D map, and how far off and to which side the camera goes so that the whole track is
   seen between them. Screen boxes in the canvas' own pixels. */
import type { ScreenBox } from "./distancePlace";

/** What stands over the map: the bar and the Map button, the docks' cards, the mini map, the words at the bottom, the credits. */
const PANELS = ".map-bar, .map-dock > *, .g3-mini, .g3-cam-hint, .g3-measure, .g3-own, .ground-note, .map-layers-btn, .globe3d-credits";

export function panelBoxes(canvas: HTMLCanvasElement): ScreenBox[] {
  const me = canvas.getBoundingClientRect();
  return [...(canvas.closest(".globe3d")?.querySelectorAll(PANELS) ?? [])].flatMap((el) => {
    const r = el.getBoundingClientRect();
    // (the camera's line fades away by itself: gone, it is in nobody's way)
    return r.width && r.height && !(el.classList.contains("g3-cam-hint") && getComputedStyle(el).opacity === "0") ? [{ x: r.left - me.left, y: r.top - me.top, w: r.width, h: r.height }] : [];
  });
}

/** kept free beside a panel and inside the window's edge: a track's width, a small model at its end - less where the map is low */
const clearOf = (h: number) => Math.max(6, Math.min(14, h / 24));
/** beyond this many times as far the track would be a speck: the picture stays as it was */
const FARTHEST = 12;

/** A place of the track as the camera of a fit has it: to the right and up of where it looks, and beyond it (m). */
export type Seen3 = [x: number, y: number, z: number];

/** The largest parts of the window no panel stands in (each as wide, or as high, as it can be). */
export function freeRects(w: number, h: number, boxes: ScreenBox[]): ScreenBox[] {
  const xs = [...new Set([0, w, ...boxes.flatMap((b) => [b.x, b.x + b.w])])].filter((x) => x >= 0 && x <= w).sort((a, b) => a - b);
  const out: ScreenBox[] = [];
  xs.forEach((x0, i) => xs.slice(i + 1).forEach((x1) => {
    let y = 0;
    for (const b of boxes.filter((k) => k.x < x1 && k.x + k.w > x0).sort((a, c) => a.y - c.y)) {
      if (b.y > y) out.push({ x: x0, y, w: x1 - x0, h: Math.min(b.y, h) - y });
      y = Math.max(y, b.y + b.h);
    }
    if (y < h) out.push({ x: x0, y, w: x1 - x0, h: h - y });
  }));
  return out.filter((r) => r.w > 0 && r.h > 0 && !out.some((k) => k !== r && k.x <= r.x && k.y <= r.y && k.x + k.w >= r.x + r.w && k.y + k.h >= r.y + r.h && (k.w > r.w || k.h > r.h)));
}

/** How the whole track is seen clear of the panels by a camera that looks `range` m from its target, `f` its focal length in pixels: null - it is
 *  already (the picture stays as it was), or there is no way; else the distance (never nearer) and how far the target moves right and up. */
export function roomFit(points: Seen3[], { w, h, f, range }: { w: number; h: number; f: number; range: number }, panels: ScreenBox[]): { range: number; a: number; b: number } | null {
  const CLEAR = clearOf(h);
  const grown = panels.map((p) => ({ x: p.x - CLEAR, y: p.y - CLEAR, w: p.w + 2 * CLEAR, h: p.h + 2 * CLEAR }));
  const clear = points.every(([x, y, z]) => {
    const sx = w / 2 + (f * x) / (range + z), sy = h / 2 - (f * y) / (range + z);
    return sx >= CLEAR && sx <= w - CLEAR && sy >= CLEAR && sy <= h - CLEAR && !grown.some((p) => sx > p.x && sx < p.x + p.w && sy > p.y && sy < p.y + p.h);
  });
  if (clear) return null;
  let best: { range: number; a: number; b: number } | null = null;
  const edges = [{ x: -CLEAR, y: -CLEAR, w: w + 2 * CLEAR, h: CLEAR * 2 }, { x: -CLEAR, y: h - CLEAR, w: w + 2 * CLEAR, h: 2 * CLEAR },
    { x: -CLEAR, y: -CLEAR, w: 2 * CLEAR, h: h + 2 * CLEAR }, { x: w - CLEAR, y: -CLEAR, w: 2 * CLEAR, h: h + 2 * CLEAR }];
  for (const r of freeRects(w, h, [...grown, ...edges])) {
    const u0 = (r.x - w / 2) / f, u1 = (r.x + r.w - w / 2) / f, v0 = (h / 2 - r.y - r.h) / f, v1 = (h / 2 - r.y) / f;
    // the moves of the target at which every place falls inside this part, from this far; null: there is none
    const moves = (d: number) => {
      let a0 = -Infinity, a1 = Infinity, b0 = -Infinity, b1 = Infinity;
      for (const [x, y, z] of points) {
        const far = d + z;
        if (far <= 0) return null;
        a0 = Math.max(a0, x - u1 * far); a1 = Math.min(a1, x - u0 * far); b0 = Math.max(b0, y - v1 * far); b1 = Math.min(b1, y - v0 * far);
      }
      return a0 <= a1 && b0 <= b1 ? { a: Math.max(a0, Math.min(a1, 0)), b: Math.max(b0, Math.min(b1, 0)) } : null;      // (as near the middle as it can)
    };
    const most: number = best ? best.range : range * FARTHEST;
    let lo = range, hi = most, at = moves(hi);
    if (!at) continue;
    if (moves(lo)) { hi = lo; at = moves(lo); }
    else for (let k = 0; k < 24; k++) { const mid = (lo + hi) / 2, m = moves(mid); if (m) { hi = mid; at = m; } else lo = mid; }
    const got = { range: hi, ...at! };
    if (!best || got.range < best.range * 0.999 || (got.range <= best.range && Math.abs(got.a) + Math.abs(got.b) < Math.abs(best.a) + Math.abs(best.b))) best = got;
  }
  return best;
}
