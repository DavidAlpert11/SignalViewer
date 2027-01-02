/* Room for the track (M5): where the panels stand over the 3D map, and how far off and to which side the camera goes so that the whole track is
   seen between them. Screen boxes in the canvas' own pixels. */
import type { ScreenBox } from "./distancePlace";

/** What stands over the map: the bar and the Map button, the docks' cards, the mini map, the words at the bottom, the credits. What comes with the
 *  pointer (its position's box, the camera's line) is no panel: nothing moves because a pointer is over the map. */
const PANELS = ".map-bar, .map-dock > *:not(.geo-readout), .g3-mini, .g3-measure, .g3-own, .ground-note, .map-layers-btn, .globe3d-credits";

export function panelBoxes(canvas: HTMLCanvasElement, except?: Element | null): ScreenBox[] {
  const me = canvas.getBoundingClientRect();
  return [...(canvas.closest(".globe3d")?.querySelectorAll(PANELS) ?? [])].filter((el) => !except || !el.contains(except)).flatMap((el) => {
    const r = el.getBoundingClientRect();
    return r.width && r.height ? [{ x: r.left - me.left, y: r.top - me.top, w: r.width, h: r.height }] : [];
  });
}

/** kept free beside a panel and inside the window's edge: a track's width, a small model at its end - less where the map is low */
const clearOf = (h: number) => Math.max(6, Math.min(14, h / 24));
/** the fit with no panel in mind sets the size: the track is never drawn under this much of that width or height - a large track partly under a
 *  panel is worth more than a small one that is free */
const SMALLEST = 0.8;

/** half a small model or a mark (px) */
const MARK = 14;

/** A place of the track as the camera of a fit has it: to the right and up of where it looks, beyond it (m), and how much it matters (1; its ends
 *  and what was found, more). */
export type Seen3 = [x: number, y: number, z: number, worth?: number];

/** how finely the moves of the target (to each side, up and down) and the distances are tried */
const ACROSS = 10, DOWN = 8, DEPTHS = 6;

/** The fit looks at no more places than this, over all the tracks together: 20 of them at 400 each held the page for seconds. */
const MOST = 400;

/** At most MOST of the places: what is worth more (ends, findings), the outermost ones (the size is theirs), and the rest evenly. The camera is
 *  aimed by them; every one is drawn as it is. */
export function fitPlaces(points: Seen3[]): Seen3[] {
  if (points.length <= MOST) return points;
  const keep = new Set<Seen3>();
  for (const i of [0, 1, 2]) {
    let low = points[0], high = points[0];
    for (const p of points) { if (p[i]! < low[i]!) low = p; if (p[i]! > high[i]!) high = p; }
    keep.add(low).add(high);
  }
  const more = points.filter((p) => (p[3] ?? 1) > 1), most = MOST / 2;
  for (let i = 0; i < Math.min(most, more.length); i++) keep.add(more[Math.floor((i * more.length) / Math.min(most, more.length))]);
  const rest = points.filter((p) => !keep.has(p)), n = MOST - keep.size;
  for (let i = 0; i < n; i++) keep.add(rest[Math.floor((i * rest.length) / n)]);
  return [...keep];
}

/** For the labels to keep off the tracks (names.ts): every how many points of each track is looked at, about MOST over all of them together - it
 *  is asked while the map turns. */
export const trackSteps = (lengths: number[]): number[] => lengths.map((n) => Math.max(1, Math.ceil((n * lengths.length) / MOST)));

export interface Fit { range: number; a: number; b: number; /** which of the chip's places */ chip: number }

/** Where the camera of a fit goes so that as little of the track as can be is under a panel or off the map. It looks `range` m from its target, `f`
 *  is its focal length in pixels; `chips`: the places the folded relation chip can stand in, its own first. Null: the picture stays as it was. Else
 *  the distance (never nearer, and the track never under SMALLEST of its size) and how far the target moves right and up. */
export function roomFit(all: Seen3[], { w, h, f, range }: { w: number; h: number; f: number; range: number }, panels: ScreenBox[], chips: ScreenBox[] = [],
  work?: { places: number }): Fit | null {
  const points = fitPlaces(all);
  const clear = clearOf(h);
  const grow = (p: ScreenBox) => ({ x0: p.x - clear, y0: p.y - clear, x1: p.x + p.w + clear, y1: p.y + p.h + clear, p });
  const fixed = panels.map(grow), moving = chips.map(grow), n = Math.max(1, moving.length);
  // under the panel itself: all of it; only nearer than is clear: a quarter
  // (`r`: what stands there is this large around its point - the vehicle at a track's end, a finding's mark)
  const under = (g: ReturnType<typeof grow>, x: number, y: number, r: number) =>
    (x <= g.x0 - r || x >= g.x1 + r || y <= g.y0 - r || y >= g.y1 + r ? 0 : x >= g.p.x - r && x <= g.p.x + g.p.w + r && y >= g.p.y - r && y <= g.p.y + g.p.h + r ? 1 : 0.25);
  const size = (d: number, a: number, b: number) => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const [x, y, z] of points) { const k = f / Math.max(1e-6, d + z), sx = (x - a) * k, sy = (y - b) * k; x0 = Math.min(x0, sx); x1 = Math.max(x1, sx); y0 = Math.min(y0, sy); y1 = Math.max(y1, sy); }
    return [x1 - x0, y1 - y0];
  };
  const full = size(range, 0, 0);
  const largeEnough = (d: number, a: number, b: number) => size(d, a, b).every((v, i) => v >= SMALLEST * full[i] - 1e-6);
  let best: Fit = { range, a: 0, b: 0, chip: 0 }, least = Infinity;
  const covered = new Float64Array(n), at = Float64Array.from(points.flatMap(([x, y, z, worth = 1]) => [x, y, z, worth]));
  // how many places are under a panel or off the map, whatever they are worth: never more than in the picture it started from
  const hidden = (d: number, a: number, b: number, chip: number) => points.reduce((sum, [x, y, z]) => {
    const sx = w / 2 + (f * (x - a)) / (d + z), sy = h / 2 - (f * (y - b)) / (d + z);
    const on = (p: ScreenBox) => sx >= p.x && sx <= p.x + p.w && sy >= p.y && sy <= p.y + p.h;
    return sum + Number(d + z <= 0 || sx < 0 || sy < 0 || sx > w || sy > h || panels.some(on) || (!!chips[chip] && on(chips[chip])));
  }, 0);
  const before = hidden(range, 0, 0, 0);
  // what is covered from `d` m with the target moved: kept when it beats the best so far (given up as soon as it cannot)
  const tryAt = (d: number, a: number, b: number) => {
    let rest = 0;
    if (work) work.places += points.length;
    covered.fill(0);
    for (let k = 0; k < at.length; k += 4) {                    // (plain numbers and loops: this is asked of thousands of moves)
      const x = at[k], y = at[k + 1], z = at[k + 2], worth = at[k + 3], far = d + z;
      if (far <= 0) return;
      const sx = w / 2 + (f * (x - a)) / far, sy = h / 2 - (f * (y - b)) / far, r = worth > 1 ? MARK : 0, edge = clear + r;
      let u = sx < 0 || sy < 0 || sx > w || sy > h ? 4 : sx < edge || sy < edge || sx > w - edge || sy > h - edge ? 1 : 0;      // (half a mark at the edge is as bad as under a panel)
      if (!u) for (let i = 0; i < fixed.length; i++) { const v = under(fixed[i], sx, sy, r); if (v > u) u = v; }
      rest += u * worth;
      if (rest >= least) return;
      for (let i = 0; i < moving.length; i++) { const v = under(moving[i], sx, sy, r) - u; if (v > 0) covered[i] += v * worth; }
    }
    let chip = 0;
    for (let i = 1; i < moving.length; i++) if (covered[i] < covered[chip] - 1e-9) chip = i;
    const got = rest + (moving.length ? covered[chip] : 0);
    if (got < least - 1e-9 && largeEnough(d, a, b) && hidden(d, a, b, chip) <= before) { least = got; best = { range: d, a, b, chip }; }
  };
  tryAt(range, 0, 0);
  if (least === 0) return best.chip ? best : null;
  const as_it_was = least;
  let lo = range, hi = range * 2;
  for (let k = 0; k < 24; k++) { const mid = (lo + hi) / 2; if (largeEnough(mid, 0, 0)) lo = mid; else hi = mid; }
  // the moves, in pixels at the target, the smallest first: on a tie the picture that changed least stays
  const grid = (nx: number, ny: number) => Array.from({ length: (2 * nx + 1) * (2 * ny + 1) }, (_, i) => [(i % (2 * nx + 1)) - nx, Math.floor(i / (2 * nx + 1)) - ny])
    .sort((p, q) => Math.hypot(p[0] / nx, p[1] / ny) - Math.hypot(q[0] / nx, q[1] / ny));
  const sx = w / (2 * ACROSS), sy = h / (2 * DOWN), moves = grid(ACROSS, DOWN);
  for (let i = 0; i <= DEPTHS && least > 0; i++) {
    const d = range + ((lo - range) * i) / DEPTHS;
    for (const [mx, my] of moves) { if (least === 0) break; tryAt(d, (mx * sx * d) / f, (my * sy * d) / f); }
  }
  if (least > 0) { const at = best; for (const [mx, my] of grid(4, 4)) tryAt(at.range, at.a + (mx * sx * at.range) / f / 4, at.b + (my * sy * at.range) / f / 4); }
  return least < as_it_was - 1e-9 || best.chip ? best : null;
}

/** a dock stands this far over the bottom edge, over the row of words (map.css) */
const LOW = 29;

/** Where the folded chip (`w` x `h`) can stand: the bottom corner that is its own, the other one, then the two under what is at the top -
 *  each moved past what already stands there; `rtl`: its own corner is on the left. */
export function chipPlaces(W: number, H: number, chip: { w: number; h: number }, panels: ScreenBox[], rtl: boolean): ScreenBox[] {
  const own = rtl ? 0 : 1;
  return ([[own, 1], [1 - own, 1], [own, 0], [1 - own, 0]] as const).flatMap(([right, low]) => {
    const b = { x: right ? W - 8 - chip.w : 8, y: low ? H - LOW - chip.h : 8, w: chip.w, h: chip.h };
    for (let k = 0; k < panels.length; k++) for (const p of panels) if (b.x < p.x + p.w && p.x < b.x + b.w && b.y < p.y + p.h && p.y < b.y + b.h) b.y = low ? p.y - 4 - b.h : p.y + p.h + 4;
    return b.y >= 0 && b.y + b.h <= H && b.x >= 0 ? [b] : [];
  });
}
