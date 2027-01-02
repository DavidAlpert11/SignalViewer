/* W9 / OR-D1: the 3D view's labels that would overlap on screen - the higher priority placed first (a mode before
   the log's events), as the 2D timeline does with its texts. Greedy and pure (screen boxes in, places out). */
/** OR-D1: a label with several places around its point (right-below, right-above, left-below, left-above): each in
 *  priority order takes the first place that touches nothing kept before it nor an obstacle (an object's marker),
 *  or is hidden. Returns per label the index of its place, or -1. With a `frame` no place reaches outside it. Pure. */
export interface PlacedLabel { x: number; y: number; w: number; h: number; prio: number; places: [number, number][];
  /** M5: which places lie on a drawn track: taken only when no other is free */ over?: boolean[];
  /** M5: the place it had last (-1: hidden) - it keeps it while it is free, and comes back only with room to spare */ was?: number }
export function placeLabels(labels: PlacedLabel[], obstacles: { x: number; y: number; w: number; h: number }[] = [], gap = 2, frame?: { w: number; h: number }): number[] {
  const order = labels.map((_, i) => i).sort((a, b) => labels[a].prio - labels[b].prio || a - b);
  const kept = [...obstacles];
  const out = new Array<number>(labels.length).fill(-1);
  const hits = (b: { x: number; y: number; w: number; h: number }, gap: number) =>
    (!!frame && (b.x < 0 || b.y < 0 || b.x + b.w > frame.w || b.y + b.h > frame.h)) ||
    kept.some((k) => b.x < k.x + k.w + gap && k.x < b.x + b.w + gap && b.y < k.y + k.h + gap && k.y < b.y + b.h + gap);
  for (const i of order) {
    const l = labels[i];
    if (!Number.isFinite(l.x) || !Number.isFinite(l.y)) continue;
    const tries = l.places.map((_, k) => k);
    if (l.was !== undefined && l.was > 0) tries.unshift(...tries.splice(l.was, 1));
    if (l.over) tries.sort((a, b) => Number(l.over![a]) - Number(l.over![b]));      // (a stable sort: the order holds within each)
    for (const k of tries) {
      const [dx, dy] = l.places[k];
      const b = { x: l.x + dx, y: l.y + dy, w: l.w, h: l.h };
      if (!hits(b, l.was === -1 ? gap + 6 : gap)) { kept.push(b); out[i] = k; break; }
    }
  }
  return out;
}

const TOGETHER = 28, MOST = 4;
/** The names of objects that stand at one place on the screen (a vehicle, its navigation, its waypoint), written once: the first one's
 *  label says them all ("sixdof · ekf · wp"), the others' is null. Stacked, a name stood beside another object. */
export function joinNames(at: { x: number; y: number; name: string }[]): (string | null)[] {
  const out: (string | null)[] = at.map(() => null), groups: number[][] = [];
  at.forEach((p, i) => {
    const g = groups.find(([k]) => Math.hypot(at[k].x - p.x, at[k].y - p.y) < TOGETHER);
    if (g) g.push(i); else groups.push([i]);
  });
  for (const g of groups) {
    const names = [...new Set(g.map((i) => at[i].name).filter(Boolean))];
    const between = names.some((n) => n.includes(" · ")) ? ", " : " · ";        // (named with its file: "GPS · flight_b")
    out[g[0]] = names.slice(0, MOST).join(between) + (names.length > MOST ? ` +${names.length - MOST}` : "");
  }
  return out;
}
