/* W9 / M5: what is written on the map keeps apart, off the panels and off the window's edge - by its worth (words, below), then the distances,
   then the log's modes and events, then the places' names (declutter.ts): checked at most five times a second after a frame, not every frame */
import { joinNames, placeLabels, type PlacedLabel } from "../../declutter";
import { visualOrder } from "../../mapObjects";
import type { C } from "../globe3dParts";
import { panelBoxes, trackSteps } from "./room";
import { distanceBox, distancePlace, type ScreenBox } from "./distancePlace";
import { sizeRings } from "./sizes";
import type { Drawn, GlobeParts, GlobeView } from "./view";

type Widget = import("cesium").CesiumWidget;
type Label = import("cesium").Label;
interface Point { x: number; y: number }

/** R48-E2 / FI: objects at one place are named together, in one label */
function placeNames(cz: C, w: Widget, G: GlobeParts, resize: () => boolean) {
  let moved = false;
  const points: Point[] = [], named: Drawn[] = [];
  for (const d of G.drawn.values()) {
    const p = d.label && d.named ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, d.label.position) : undefined;
    if (p) { named.push(d); points.push(p); }
  }
  const said = joinNames(named.map((d, i) => ({ ...points[i], name: d.name ?? "" }))).map((x) => (x === null ? null : visualOrder(x) || " "));
  named.forEach((d, i) => {
    const l = d.label!, text = said[i];
    d.joined = text === null;
    if (l.show !== !d.joined) { l.show = !d.joined; moved = true; }
    if (text !== null && l.text !== text) { l.text = text; moved = true; }
  });
  if (resize()) moved = true;
  return { moved, points };
}

/** A label with no place to stand is not drawn (asked by distance, which nothing else sets: its `show` is its owner's). */
export const crowded = (l: Label) => !!l.distanceDisplayCondition;

const measured = new Map<string, number>();
let pen: CanvasRenderingContext2D | null = null;
/** A label's box against its point, from its own font, ground and origins. */
export function labelBox(cz: C, l: Label): { w: number; h: number; dx: number; dy: number } {
  const key = `${l.font}|${l.text}`;
  let wide = measured.get(key);
  if (wide === undefined) {
    pen ??= document.createElement("canvas").getContext("2d")!;
    pen.font = l.font;
    wide = Math.max(...l.text.split("\n").map((x) => pen!.measureText(x).width));
    if (measured.size > 2000) measured.clear();
    measured.set(key, wide);
  }
  const pad = l.showBackground ? l.backgroundPadding : { x: 2, y: 1 };
  const size = Number(/([\d.]+)px/.exec(l.font)?.[1] ?? 12), lines = l.text.split("\n").length;
  const bw = Math.ceil(wide + 2 * pad.x), h = Math.ceil(lines * size * 1.2 + 2 * pad.y);
  // from its pixelOffset to the box's top-left corner
  const dx = l.horizontalOrigin === cz.HorizontalOrigin.CENTER ? -bw / 2 : 0;
  const dy = l.verticalOrigin === cz.VerticalOrigin.CENTER ? -h / 2 : l.verticalOrigin === cz.VerticalOrigin.TOP ? 0 : -h;
  return { w: bw, h, dx, dy };
}

type Spots = (w: number, h: number) => [number, number][];
/* where a label may stand: its middle from its point, the best first */
const OVER: Spots = (w, h) => [-1, 1].flatMap((up) => [0, 1, 2].flatMap((k) => [0, -1, 1].map((side) => [side * (w / 2 + 14), up * (h / 2 + 12 + k * (h / 2 + 12) + k * 8)] as [number, number])));
const NAME: Spots = (w) => { const r = 22 + w / 2; return [[r, -30], [r, -13], [r, 6], [-r, -30], [-r, -13], [-r, 6], [0, -36], [0, 36], [r, 25], [-r, 25], [r, -47], [-r, -47]]; };
const TAG: Spots = (w) => { const side = w / 2 + 12; return [[0, 14], [0, -16], [side, 0], [-side, 0], [0, 32], [0, -34], [side, 18], [-side, 18]]; };
const BESIDE: Spots = (w) => { const side = w / 2 + 18; return [[0, 24], [0, -24], [side, 0], [-side, 0], [0, 44], [0, -44]]; };
const PLACE: Spots = (w) => { const r = 16 + w / 2; return [[r, -14], [-r, -14], [r, 12], [-r, 12], [0, -30]]; };

/** Which label goes first when there is no room for all (the owner's rule, M5): how it ended, what was found (a point missed, where it would come
 *  down, no receiver), the highest point, the names, the points aimed at, the places of the map. */
interface Word { l: Label; prio: number; spots: Spots }
function words(G: GlobeParts): Word[] {
  const of = (list: Label[], prio: number, spots: Spots) => list.map((l) => ({ l, prio, spots }));
  const drawn = [...G.drawn.values()];
  const places = G.placeLabels;
  return [...of(G.ends, 0, OVER), ...of(G.notes, 1, BESIDE), ...of(drawn.flatMap((d) => (d.lostWord ? [d.lostWord] : [])), 1, BESIDE),
    ...G.tags.map((l) => ({ l, prio: (l as Ranked).svPrio ?? 4, spots: TAG })), ...of(G.heights, 2, OVER),
    ...of(drawn.flatMap((d) => (d.label && d.named ? [d.label] : [])), 3, NAME),
    ...of(places?.show ? Array.from({ length: places.length }, (_, i) => places.get(i)) : [], 6, PLACE)].filter((x) => x.l.show);
}
export type Ranked = Label & { svPrio?: number };

/** where each stood last (its place's number; -1: hidden) */
const stood = new WeakMap<Label, number>();

/** The cells of the screen a drawn track passes through: asked of a label's place (`covers`). */
const CELL = 6;
export function trackCells(points: ({ x: number; y: number } | undefined)[]): (b: ScreenBox) => boolean {
  const cells = new Set<number>(), key = (i: number, j: number) => i * 10000 + j;
  points.forEach((p, k) => {
    const q = points[k - 1];
    if (!p) return;
    const steps = q ? Math.min(200, Math.ceil(Math.hypot(p.x - q.x, p.y - q.y) / CELL)) : 0;
    for (let s = 0; s <= steps; s++) { const u = steps ? s / steps : 1; cells.add(key(Math.floor((q ? q.x + (p.x - q.x) * u : p.x) / CELL), Math.floor((q ? q.y + (p.y - q.y) * u : p.y) / CELL))); }
  });
  return (b) => {
    for (let i = Math.floor(b.x / CELL); i <= Math.floor((b.x + b.w) / CELL); i++) for (let j = Math.floor(b.y / CELL); j <= Math.floor((b.y + b.h) / CELL); j++) if (cells.has(key(i, j))) return true;
    return false;
  };
}
/** ... of the tracks as they are on the screen now (`undefined` breaks the line: a gap, the next track). */
function tracksOn(cz: C, w: Widget, G: GlobeParts) {
  const out: ({ x: number; y: number } | undefined)[] = [];
  const drawn = [...G.drawn.values()].filter((d) => [d.full, d.part, ...(d.runs?.map((r) => r.line) ?? [])].some((l) => l?.show));
  const steps = trackSteps(drawn.map((d) => d.pos.length));
  for (const [n, d] of drawn.entries()) {
    const step = steps[n];
    for (let i = 0; i < d.pos.length; i += step) {
      out.push(cz.SceneTransforms.worldToWindowCoordinates(w.scene, d.pos[i]));
      for (let k = i; k < i + step; k++) if (d.cuts.has(k)) { out.push(undefined); break; }
    }
    out.push(undefined);
  }
  return trackCells(out);
}

/** Each label in the order of its worth takes the first place where it touches no panel, no label before it and not the window's edge - the one it
 *  had while that is free; with none it is not drawn until there is room again. `taken` gains what was placed. */
function placeWords(cz: C, w: Widget, list: Word[], taken: ScreenBox[], covers: (b: ScreenBox) => boolean): boolean {
  let moved = false;
  const frame = { w: w.canvas.clientWidth, h: w.canvas.clientHeight };
  const sized = list.map(({ l, prio, spots }) => {
    const p = cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position), b = labelBox(cz, l);
    const x = p ? p.x : NaN, y = p ? p.y : NaN, places = spots(b.w, b.h).map(([cx, cy]) => [Math.round(cx - b.w / 2), Math.round(cy - b.h / 2)] as [number, number]);
    return { l, b, x, y, w: b.w, h: b.h, prio, was: stood.get(l), places, over: places.map(([dx, dy]) => covers({ x: x + dx, y: y + dy, w: b.w, h: b.h })) };
  });
  const at = placeLabels(sized, taken, 2, frame);
  sized.forEach((s, i) => {
    const k = at[i], l = s.l;
    stood.set(l, k);
    if ((k < 0) !== crowded(l)) { l.distanceDisplayCondition = (k < 0 ? new cz.DistanceDisplayCondition(0, 1e-3) : undefined) as import("cesium").DistanceDisplayCondition; moved = true; }
    if (k < 0) return;
    const [x, y] = s.places[k];
    taken.push({ x: s.x + x, y: s.y + y, w: s.w, h: s.h });
    const off = new cz.Cartesian2(x - s.b.dx, y - s.b.dy);
    if (!cz.Cartesian2.equals(l.pixelOffset, off)) { l.pixelOffset = off; moved = true; }
  });
  return moved;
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

/** The boxes of labels as they stand now, those that are drawn. */
export function writtenBoxes(cz: C, w: Widget, labels: Label[]): ScreenBox[] {
  return labels.flatMap((l) => {
    const p = l.show && !crowded(l) ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position) : undefined;
    if (!p) return [];
    const b = labelBox(cz, l);
    return [{ x: p.x + l.pixelOffset.x + b.dx, y: p.y + l.pixelOffset.y + b.dy, w: b.w, h: b.h }];
  });
}

/** OR-D1: a mode's or an event's name takes the first free place around its point - right or left of it, below or above - clear of the
 *  objects' markers and names; with no place free it is hidden (its dot stays, hover names it). True: one changed */
function placeEvents(cz: C, w: Widget, events: import("cesium").LabelCollection, placed: ScreenBox[], points: Point[], covers: (b: ScreenBox) => boolean): boolean {
  const frame = { w: w.canvas.clientWidth, h: w.canvas.clientHeight };
  const obstacles = placed.map((r) => ({ ...r }));
  for (const p of points) obstacles.push({ x: p.x - 20, y: p.y - 20, w: 40, h: 40 });          // the model, at its least size
  const labels: Label[] = [];
  const want: PlacedLabel[] = [];
  for (let i = 0; i < events.length; i++) {
    const l = events.get(i);
    const p = cz.SceneTransforms.worldToWindowCoordinates(w.scene, l.position);
    const wpx = l.text.length * 6.4 + 8, hpx = 15;
    labels.push(l);
    want.push({ x: p ? p.x : NaN, y: p ? p.y : NaN, w: wpx, h: hpx, prio: (l as unknown as { svPrio?: number }).svPrio ?? 2,
      was: stood.get(l), places: [[8, 3], [8, -hpx - 3], [-wpx - 8, 3], [-wpx - 8, -hpx - 3]] });
  }
  for (const l of want) l.over = l.places.map(([dx, dy]) => covers({ x: l.x + dx, y: l.y + dy, w: l.w, h: l.h }));
  const at = placeLabels(want, obstacles, 2, frame);
  let changed = false;
  labels.forEach((l, i) => {
    const k = at[i], v = k >= 0;
    stood.set(l, k);
    if (l.show !== v) { l.show = v; changed = true; }
    if (v) {
      const [dx, dy] = want[i].places[k];
      const off = new cz.Cartesian2(dx, dy + want[i].h / 2);       // the label is centred on its box (CENTER)
      if (!cz.Cartesian2.equals(l.pixelOffset, off)) { l.pixelOffset = off; changed = true; }
    }
  });
  return changed;
}

/** While the camera moves, where the tracks are on the screen is asked only this often (ms). */
const CELLS_EVERY = 600;

/** The returned function ends it. */
export function keepApart(view: GlobeView, w: Widget): () => void {
  const { scene3 } = view, cz = view.cz!;
  let last = 0, again = 0, late = 0, on = { of: "", at: -CELLS_EVERY, covers: (() => false) as (b: ScreenBox) => boolean };
  const covered = (G: GlobeParts, now: number) => {
    const of = `${w.canvas.clientWidth}x${w.canvas.clientHeight} ${w.camera.viewMatrix} ${view.live.shownT} ${[...G.drawn.keys()]}`;
    if (of !== on.of && now - on.at >= CELLS_EVERY) on = { of, at: now, covers: tracksOn(cz, w, G) };
    else if (of !== on.of && !late) late = window.setTimeout(() => { late = 0; if (!w.isDestroyed()) w.scene.requestRender(); }, CELLS_EVERY);      // (the last look is a true one)
    return on.covers;
  };
  return w.scene.postRender.addEventListener(() => {
    const now = performance.now(), G = scene3.current;
    // (the view is drawn on request: a frame too soon asks for one more, or the names would stay as they were)
    if (now - last < 200) { if (!again) again = window.setTimeout(() => { again = 0; if (!w.isDestroyed()) w.scene.requestRender(); }, 210); return; }
    last = now;
    G.stand?.();
    const { moved, points } = placeNames(cz, w, G, () => sizeRings(view, w));
    // the panels first, and the marks of the points aimed at; then the words by their worth, then the distances
    const placed = panelBoxes(w.canvas);
    for (const d of G.drawn.values()) { const q = d.mark?.show ? cz.SceneTransforms.worldToWindowCoordinates(w.scene, d.mark.position) : undefined; if (q) placed.push({ x: q.x - 9, y: q.y - 9, w: 18, h: 18 }); }
    const all = words(G), covers = covered(G, now), said = placeWords(cz, w, all.filter((x) => x.prio < 6), placed, covers), far = placeDistances(view, cz, w, G, placed, points);
    const maps = placeWords(cz, w, all.filter((x) => x.prio === 6), placed, covers);
    if (moved || said || far || maps) w.scene.requestRender();
    if (G.eventLabels?.length && placeEvents(cz, w, G.eventLabels, placed, points, covers)) w.scene.requestRender();
  });
}
