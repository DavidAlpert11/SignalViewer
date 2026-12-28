/* Where the distance written on a line between two objects stands (OPEN-1: "499 m straight to…" lay on the ✕ it points at): on
   the line's middle, else the nearest free place under it, over it or beside it - clear of every mark and name. */
export interface ScreenBox { x: number; y: number; w: number; h: number }
/** a mark on the map (the ✕, a small model) around its point */
const MARK = 14, GAP = 2;
const PLACES: [number, number][] = [[0, 0], [0, 29], [0, -21], [0, 45], [0, -37], [0, 61], [0, -53]];

/** The text's box on the screen when its middle stands `dx, dy` from the line's middle (its baseline is there). */
export const distanceBox = (mid: { x: number; y: number }, w: number, dx: number, dy: number): ScreenBox => ({ x: mid.x + dx - w / 2, y: mid.y + dy - 12, w, h: 16 });

/** `mid`: the line's middle, `w`: the text's width, `points`: the objects, `names`: what is written already. Null: no place (it is
 *  not drawn) - or the two are at one point, where there is no line to write on and the relation box says it. */
export function distancePlace(mid: { x: number; y: number }, w: number, points: { x: number; y: number }[], names: ScreenBox[]): { dx: number; dy: number } | null {
  if (points.some((q) => Math.hypot(q.x - mid.x, q.y - mid.y) < 20)) return null;
  const taken = [...names, ...points.map((q) => ({ x: q.x - MARK, y: q.y - MARK, w: 2 * MARK, h: 2 * MARK }))];
  const side = w / 2 + MARK + 8;
  for (const [dx, dy] of [...PLACES, [side, 0], [-side, 0]]) {
    const b = distanceBox(mid, w, dx, dy);
    if (taken.every((k) => b.x >= k.x + k.w + GAP || k.x >= b.x + b.w + GAP || b.y >= k.y + k.h + GAP || k.y >= b.y + b.h + GAP)) return { dx, dy };
  }
  return null;
}
