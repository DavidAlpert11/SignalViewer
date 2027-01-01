/* W9: what is written on the map keeps apart - an object's name first, then a distance, then a mode, then the log's events (declutter.ts):
   checked a few times a second after a frame, not every frame */
import { joinNames, placeLabels, type PlacedLabel } from "../../declutter";
import { visualOrder } from "../../mapObjects";
import type { C } from "../globe3dParts";
import { distanceBox, distancePlace, type ScreenBox } from "./distancePlace";
import { sizeRings } from "./sizes";
import type { Drawn, GlobeParts, GlobeView } from "./view";

type Widget = import("cesium").CesiumWidget;
interface Point { x: number; y: number }

/** R48-E2: two objects at one point (a comparison's two flights at take-off) print their names over each other: a name that would touch an
 *  earlier one moves down a line (screen space, so it follows the camera) - and objects at one place are named together, in one label */
function placeNames(cz: C, w: Widget, G: GlobeParts, resize: () => boolean) {
  let moved = false;
  const placed: { x: number; y: number; w: number; h: number }[] = [], points: { x: number; y: number }[] = [], named: { d: Drawn; p: { x: number; y: number } }[] = [];
  for (const d of G.drawn.values()) {
    const p = d.label && d.named ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, d.label.position) : undefined;
    if (p) { named.push({ d, p }); points.push(p); }
  }
  const said = joinNames(named.map(({ d, p }) => ({ ...p, name: d.name ?? "" }))).map((x) => (x === null ? null : visualOrder(x) || " "));
  named.forEach(({ d }, i) => {
    const l = d.label!, text = said[i];
    d.joined = text === null;
    if (l.show !== !d.joined) { l.show = !d.joined; moved = true; }
    if (text !== null && l.text !== text) { l.text = text; moved = true; }
  });
  if (resize()) moved = true;
  for (const { d, p } of named) {
    const l = d.label!;
    if (d.joined) continue;
    const wpx = l.text.length * 6.4 + 8, hpx = 15;
    let dy = -22;
    const rect = () => ({ x: p.x + 22, y: p.y + dy - hpx / 2, w: wpx, h: hpx });
    let r = rect();
    for (let k = 0; k < 8 && placed.some((b) => r.x < b.x + b.w && b.x < r.x + r.w && r.y < b.y + b.h && b.y < r.y + r.h); k++) { dy += hpx; r = rect(); }
    placed.push(r);
    if (l.pixelOffset.y !== dy) { l.pixelOffset = new cz.Cartesian2(22, dy); moved = true; }
  }
  return { moved, placed, points };
}

/** a distance on a line gives way to the names and to what the line joins (globe/distancePlace.ts); true: one moved */
function placeDistances({ live }: GlobeView, cz: C, w: Widget, G: GlobeParts, placed: ScreenBox[], points: Point[]): boolean {
  let moved = false;
  const joined = [...points];
  for (const d of G.drawn.values()) { const q = d.mark?.show && !d.named ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, d.mark.position) : undefined; if (q) joined.push(q); }
  for (let k = 0; G.linkLabels && k < G.linkLabels.length; k++) {
    const l = G.linkLabels.get(k), p = String(l.id ?? "").startsWith("distance ") ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position) : undefined;
    if (!p) continue;
    const wpx = l.text.length * 6.4, at = distancePlace(p, wpx, joined, placed);
    live.distanceAt.set(String(l.id), at);
    if (at) placed.push(distanceBox(p, wpx, at.dx, at.dy));                  // (the modes' names keep off it)
    if (l.show !== !!at) { l.show = !!at; moved = true; }
    if (at && (l.pixelOffset.x !== at.dx || l.pixelOffset.y !== at.dy)) { l.pixelOffset = new cz.Cartesian2(at.dx, at.dy); moved = true; }
  }
  return moved;
}

/** the words beside a mark (G.notes) stand under it, over it or to its side - the first that is free; true: one moved */
function placeNotes(cz: C, w: Widget, G: GlobeParts, placed: ScreenBox[]): boolean {
  let moved = false;
  for (const l of G.notes) {
    const p = l.show ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position) : undefined;
    if (!p) continue;
    const wide = l.text.length * 5.8 + 12, h = 18, side = wide / 2 + 18;
    const box = ([dx, dy]: [number, number]) => ({ x: p.x + dx - wide / 2, y: p.y + dy - h / 2, w: wide, h });
    const free = ([[0, 24], [0, -24], [side, 0], [-side, 0], [0, 44], [0, -44]] as [number, number][]).find((d) => { const b = box(d); return placed.every((k) => b.x >= k.x + k.w || k.x >= b.x + b.w || b.y >= k.y + k.h || k.y >= b.y + b.h); }) ?? [0, 24];
    placed.push(box(free as [number, number]));
    if (l.pixelOffset.x !== free[0] || l.pixelOffset.y !== free[1]) { l.pixelOffset = new cz.Cartesian2(free[0], free[1]); moved = true; }
  }
  return moved;
}

const apart = (a: ScreenBox, b: ScreenBox) => a.x >= b.x + b.w || b.x >= a.x + a.w || a.y >= b.y + b.h || b.y >= a.y + a.h;
/** How large a label with a ground of its own is, of one line or more. */
const sizeOf = (text: string) => { const lines = text.split("\n"); return { wide: Math.max(...lines.map((x) => x.length)) * 6.8 + 12, high: lines.length * 15 + 5 }; };
/** The boxes of labels as they stand now, those that are shown. */
export function writtenBoxes(cz: C, w: Widget, labels: import("cesium").Label[]): ScreenBox[] {
  return labels.flatMap((l) => {
    const p = l.show ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position) : undefined;
    if (!p) return [];
    const { wide, high } = sizeOf(l.text);
    return [{ x: p.x + l.pixelOffset.x - wide / 2, y: p.y + l.pixelOffset.y - high / 2, w: wide, h: high }];
  });
}
const HEIGHTS: [number, number][] = [-1, 1].flatMap((up) => [0, 1, 2].flatMap((k) => [0, -1, 1].map((side) => [side, up * (k + 1)] as [number, number])));

/** how the recording ended (outcomes.ts) and the heights written on the tracks (heights.ts): over their point, else beside or under it - clear of the names, of what became of the points
 *  aimed at, and of the panels over the map; true: one moved */
function placeHeights(cz: C, w: Widget, G: GlobeParts, placed: ScreenBox[]): boolean {
  const mine = [...G.ends, ...G.heights].filter((l) => l.show);      // (how it ended first: at the vehicle, where the most is written)
  if (!mine.length) return false;
  const me = w.canvas.getBoundingClientRect(), taken = [...placed];
  for (const el of w.canvas.closest(".globe3d")?.querySelectorAll(".map-bar, .map-dock > *, .g3-mini, .g3-cam-hint, .ground-note") ?? []) {
    const r = el.getBoundingClientRect();
    if (r.width) taken.push({ x: r.left - me.left, y: r.top - me.top, w: r.width, h: r.height });
  }
  taken.push(...writtenBoxes(cz, w, G.tags));
  let moved = false;
  for (const l of mine) {
    const p = cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position);
    if (!p) continue;
    const { wide, high } = sizeOf(l.text);
    const at = ([side, up]: [number, number]) => ({ dx: side * (wide / 2 + 14), dy: up * (high / 2 + 12) + (Math.abs(up) - 1) * Math.sign(up) * 8 });
    const box = (d: { dx: number; dy: number }) => ({ x: p.x + d.dx - wide / 2, y: p.y + d.dy - high / 2, w: wide, h: high });
    const free = HEIGHTS.map(at).find((d) => { const b = box(d); return b.x >= 0 && b.y >= 0 && b.x + b.w <= me.width && b.y + b.h <= me.height && taken.every((k) => apart(b, k)); }) ?? at(HEIGHTS[0]);
    taken.push(box(free)); placed.push(box(free));
    if (l.pixelOffset.x !== free.dx || l.pixelOffset.y !== free.dy) { l.pixelOffset = new cz.Cartesian2(free.dx, free.dy); moved = true; }
  }
  return moved;
}

/** OR-D1: a mode's or an event's name takes the first free place around its point - right or left of it, below or above - clear of the
 *  objects' markers and names; with no place free it is hidden (its dot stays, hover names it). True: one changed */
function placeEvents(cz: C, w: Widget, events: import("cesium").LabelCollection, placed: ScreenBox[], points: Point[]): boolean {
  const obstacles = placed.map((r) => ({ ...r }));
  for (const p of points) obstacles.push({ x: p.x - 20, y: p.y - 20, w: 40, h: 40 });          // the model, at its least size
  const labels: import("cesium").Label[] = [];
  const want: PlacedLabel[] = [];
  for (let i = 0; i < events.length; i++) {
    const l = events.get(i);
    const p = cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position);
    const wpx = l.text.length * 6.4 + 8, hpx = 15;
    labels.push(l);
    want.push({ x: p ? p.x : NaN, y: p ? p.y : NaN, w: wpx, h: hpx, prio: (l as unknown as { svPrio?: number }).svPrio ?? 2,
      places: [[8, 3], [8, -hpx - 3], [-wpx - 8, 3], [-wpx - 8, -hpx - 3]] });
  }
  const at = placeLabels(want, obstacles);
  let changed = false;
  labels.forEach((l, i) => {
    const k = at[i], v = k >= 0;
    if (l.show !== v) { l.show = v; changed = true; }
    if (v) {
      const [dx, dy] = want[i].places[k];
      const off = new cz.Cartesian2(dx, dy + want[i].h / 2);       // the label is centred on its box (CENTER)
      if (!cz.Cartesian2.equals(l.pixelOffset, off)) { l.pixelOffset = off; changed = true; }
    }
  });
  return changed;
}

/** The returned function ends it. */
export function keepApart(view: GlobeView, w: Widget): () => void {
  const { scene3 } = view, cz = view.cz!;
  let last = 0, again = 0;
  return w.scene.postRender.addEventListener(() => {
    const now = performance.now(), G = scene3.current;
    // (the view is drawn on request: a frame too soon asks for one more, or the names would stay as they were)
    if (now - last < 150) { if (!again) again = window.setTimeout(() => { again = 0; if (!w.isDestroyed()) w.scene.requestRender(); }, 160); return; }
    last = now;
    G.stand?.();
    const { moved, placed, points } = placeNames(cz, w, G, () => sizeRings(view, w));
    const far = placeDistances(view, cz, w, G, placed, points), notes = placeNotes(cz, w, G, placed), heights = placeHeights(cz, w, G, placed);
    if (moved || far || notes || heights) w.scene.requestRender();
    if (G.eventLabels?.length && placeEvents(cz, w, G.eventLabels, placed, points)) w.scene.requestRender();
  });
}
