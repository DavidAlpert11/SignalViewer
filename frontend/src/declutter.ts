/* W9 / OR-D1: the 3D view's labels that would overlap on screen - the higher priority placed first (a mode before
   the log's events), as the 2D timeline does with its texts. Greedy and pure (screen boxes in, places out). */
/** OR-D1: a label with several places around its point (right-below, right-above, left-below, left-above): each in
 *  priority order takes the first place that touches nothing kept before it nor an obstacle (an object's marker),
 *  or is hidden. Returns per label the index of its place, or -1. Pure. */
export interface PlacedLabel { x: number; y: number; w: number; h: number; prio: number; places: [number, number][] }
export function placeLabels(labels: PlacedLabel[], obstacles: { x: number; y: number; w: number; h: number }[] = [], gap = 2): number[] {
  const order = labels.map((_, i) => i).sort((a, b) => labels[a].prio - labels[b].prio || a - b);
  const kept = [...obstacles];
  const out = new Array<number>(labels.length).fill(-1);
  const hits = (b: { x: number; y: number; w: number; h: number }) =>
    kept.some((k) => b.x < k.x + k.w + gap && k.x < b.x + b.w + gap && b.y < k.y + k.h + gap && k.y < b.y + b.h + gap);
  for (const i of order) {
    const l = labels[i];
    if (!Number.isFinite(l.x) || !Number.isFinite(l.y)) continue;
    for (let k = 0; k < l.places.length; k++) {
      const [dx, dy] = l.places[k];
      const b = { x: l.x + dx, y: l.y + dy, w: l.w, h: l.h };
      if (!hits(b)) { kept.push(b); out[i] = k; break; }
    }
  }
  return out;
}
