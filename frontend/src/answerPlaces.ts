/* The answer drawn on the signal (LEAP C): from the marks the server decided (backend app/on_the_line.py: places in the check's own
   values, words) to where each is on a plot. Pure (answerPlaces.test.ts); answerPaint.ts paints what it returns. The report's page runs
   these two files as they are (backend/app/report_assets/answer.js, made by tools/make_report_answer.py), its pictures the same rule in
   Python (backend/app/answer_plot.py; the cases both are held to: backend/tests/data/answer_places.json).
   A label goes to the first place where it hides no line and no other label; a small one that has none is left out - the number of the
   finding itself never is. */
import type { AnswerPage } from "./api";

/** Where the plot is and how the check's values become pixels (device px). `lines`: what each line covers, a column of `step` px each:
 *  [top, bottom] (a line by itself: what is between two of them is free). */
export interface PlotGeom {
  box: { left: number; top: number; width: number; height: number };
  x: (t: number) => number; y: (v: number) => number;
  /** px of one CSS pixel at the page's text size */
  d: number;
  measure: (text: string, big: boolean) => number;
  lines: ([number, number] | null)[][]; step: number;
}
export interface Rect { x: number; y: number; w: number; h: number }
export interface Label extends Rect { text: string; big: boolean; tone: "bad" | "ok" | "ink"; of: string }
export type Shape = { ok: boolean } & (
  | { type: "band"; x0: number; x1: number; y0: number; y1: number }
  | { type: "level"; x0: number; x1: number; y: number }
  /** the part of the signal's line between x0 and x1 that is above (side 1) or below the level on the screen is filled */
  | { type: "over"; x0: number; x1: number; y: number; side: number }
  | { type: "peak"; x: number; y0: number; y1: number }
  | { type: "span"; x0: number; x1: number; y: number; tick: number | null; drop: number }
  /** round the command's line: as far from it as is allowed, in the check's values */
  | { type: "corridor"; x0: number; x1: number; abs: number; pct: number }
  /** the part between the signal and the command that is outside the corridor is filled */
  | { type: "apart"; x0: number; x1: number });
export interface Placed { shapes: Shape[]; labels: Label[] }

export const BIG = 14, SMALL = 12;
const GAP = 7;

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
const meets = (a: Rect, b: Rect) => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;

/** How much of the lines a rectangle would cover, in columns. */
export function covers(g: PlotGeom, r: Rect): number {
  let n = 0;
  for (const cols of g.lines) for (let k = Math.max(0, Math.floor((r.x - g.box.left) / g.step)); k < cols.length && g.box.left + k * g.step < r.x + r.w; k++) {
    const c = cols[k];
    if (c && c[0] <= r.y + r.h && c[1] >= r.y) n++;
  }
  return n;
}

export function place(page: Pick<AnswerPage, "marks">, g: PlotGeom): Placed {
  const { box, d } = g, right = box.left + box.width, bottom = box.top + box.height;
  const shapes: Shape[] = [], labels: Label[] = [];
  const cx = (t: number) => clamp(g.x(t), box.left, right), cy = (y: number) => clamp(y, box.top, bottom);
  const seen = (y: number) => y >= box.top && y <= bottom;
  const inside = (r: Rect) => r.x >= box.left && r.x + r.w <= right && r.y >= box.top && r.y + r.h <= bottom;
  /** the stretches [from, to] that are in the plot, as pixels */
  const shown = (spans: [number, number][]) => spans.filter(([a, b]) => g.x(b) >= box.left && g.x(a) <= right).map(([a, b]): [number, number] => [cx(a), cx(b)]);
  /** a word standing on a mark's own line is not read */
  const onMark = (r: Rect) => shapes.some((s) => (s.type === "level" || s.type === "span") && meets(r, { x: s.x0, y: s.y - d, w: s.x1 - s.x0, h: 2 * d })
    || s.type === "span" && meets(r, { x: s.x1 - d, y: Math.min(s.y, s.drop), w: 2 * d, h: Math.abs(s.y - s.drop) })
    || s.type === "peak" && meets(r, { x: s.x - d, y: Math.min(s.y0, s.y1), w: 2 * d, h: Math.abs(s.y0 - s.y1) }));
  const cost = (r: Rect) => covers(g, r) + (onMark(r) ? 8 : 0) + (labels.some((l) => meets(l, r)) ? 1000 : 0) + (inside(r) ? 0 : 500);
  /** the best of the places [x, y] (a label's top left), in the order they are wished for */
  const put = (of: string, text: string | undefined, big: boolean, tone: Label["tone"], at: (w: number, h: number) => [number, number][]) => {
    if (!text) return;
    const w = g.measure(text, big), h = (big ? BIG : SMALL) * 1.3 * d;
    let best: Rect | null = null, least = Infinity;
    for (const [x, y] of at(w, h)) {
      const r = { x, y, w, h }, c = cost(r);
      if (c < least) { least = c; best = r; }
      if (!c) break;
    }
    if (!best || (least >= 1 && !big)) return;
    // the finding's own number is always there: kept whole inside the plot
    labels.push({ ...best, x: clamp(best.x, box.left, Math.max(box.left, right - w)), y: clamp(best.y, box.top, Math.max(box.top, bottom - h)), text, big, tone, of });
  };

  const parts = page.marks.flatMap((m) => m.parts.map((p) => ({ ...p, of: m.kind, ok: m.ok })));
  // the bands and the levels first: what the labels keep clear of is the line, and each other
  for (const p of parts) {
    const { ok } = p;
    if (p.type === "band") {
      const a = g.y(p.lo), b = g.y(p.hi);
      for (const [x0, x1] of shown([[p.a, p.b]])) shapes.push({ type: "band", ok, x0, x1, y0: cy(Math.min(a, b)), y1: cy(Math.max(a, b)) });
    } else if (p.type === "level") { if (seen(g.y(p.y))) for (const [x0, x1] of shown(p.spans)) shapes.push({ type: "level", ok, x0, x1, y: g.y(p.y) }); }
    else if (p.type === "over") for (const [x0, x1] of shown(p.spans)) shapes.push({ type: "over", ok, x0, x1, y: cy(g.y(p.y)), side: g.y(1) > g.y(0) ? -p.side : p.side });      // (a line drawn upside down, a scale below 0: above is below)
    else if (p.type === "corridor") for (const [x0, x1] of shown([[p.a, p.b]])) shapes.push({ type: "corridor", ok, x0, x1, abs: p.abs, pct: p.pct });
    else if (p.type === "apart") for (const [x0, x1] of shown(p.spans)) shapes.push({ type: "apart", ok, x0, x1 });
  }
  for (const p of parts) if (p.type === "peak") {
    const x = g.x(p.t), y0 = cy(g.y(p.from)), y1 = cy(g.y(p.y)), up = y1 <= y0;
    if (x < box.left - 1 || x > right + 1) continue;
    shapes.push({ type: "peak", ok: p.ok, x, y0, y1 });
    put(p.of, p.text, true, p.ok ? "ok" : "bad", (w, h) => {
      const beyond = up ? y1 - GAP * d - h : y1 + GAP * d, mid = clamp(x - w / 2, box.left + GAP * d, Math.max(box.left + GAP * d, right - w - GAP * d)), half = (y0 + y1 - h) / 2;
      const far = [1, 2, 3, 4, 5].flatMap((k): [number, number][] => [[mid, beyond + (up ? -1 : 1) * k * h * 0.8], [mid, (up ? y0 + GAP * d : y0 - GAP * d - h) + (up ? 1 : -1) * k * h * 0.8]]);
      return [[mid, beyond], [x + 2 * GAP * d, beyond], [x - w - 2 * GAP * d, beyond], [x + 1.5 * GAP * d, half], [x - w - 1.5 * GAP * d, half], [x + 4 * GAP * d, y1], [x - w - 4 * GAP * d, y1], ...far];
    });
  }
  for (const p of parts) if (p.type === "level" && seen(g.y(p.y))) {
    const y = g.y(p.y), in_ = shown(p.spans);
    if (!in_.length) continue;
    const a = in_[0][0], b = in_[in_.length - 1][1], tone = p.ok ? "ok" : "bad";
    put(p.of, p.text, false, tone, (w, h) => [[a - w - GAP * d, y - h / 2], ...[b - w - GAP * d, a + GAP * d, (a + b - w) / 2, a + (b - a) * 0.75 - w / 2, a + (b - a) * 0.25 - w / 2]
      .flatMap((x): [number, number][] => [[x, y - h - 2 * d], [x, y + 2 * d]])]);
  }
  for (const p of parts) if (p.type === "span") {
    if (g.x(p.b) < box.left || g.x(p.a) > right) continue;
    const x0 = cx(p.a), x1 = cx(p.b), band = shapes.find((s) => s.type === "band");
    const lo = band ? band.y1 : bottom, hi = band ? band.y0 : box.top, tick = g.x(p.tick);
    // the height that crosses the lines least, near the band: on the side the step came from (below it, for a step up), where no other mark is
    const peak = shapes.find((s) => s.type === "peak"), first = g.lines.length ? g.lines[g.lines.length - 1].find((c) => c) : null;
    const busy = peak ? (peak.y1 < peak.y0 ? -1 : 1) : first && first[0] < hi ? 1 : -1;
    const w = g.measure(p.text, true), h = BIG * 1.3 * d, room = right - x1 >= w + 2 * GAP * d;
    let row = lo, least = Infinity, drop = lo;
    for (const side of [1, -1]) for (let k = 9; k < 60; k++) {
      const y = side > 0 ? lo + k * 8 * d : hi - k * 8 * d;
      if (y > bottom - 26 * d || y < box.top + h + 4 * d) break;
      const text = room ? { x: x1 + GAP * d, y: y - h / 2, w, h } : { x: x1 - w, y: y - h - 4 * d, w, h };
      // (the rise itself is crossed once, by the signal and by its command: that is free, along a line is not)
      const c = Math.max(0, covers(g, { x: x0, y: y - 3 * d, w: x1 - x0, h: 6 * d }) - 6) * 2 + cost(text) * 4 + covers(g, { x: x0, y: y + 5 * d, w: x1 - x0, h: SMALL * 1.4 * d }) * 0.5
        + labels.filter((l) => meets(l, { x: x0, y: y - 4 * d, w: x1 - x0, h: 8 * d })).length * 300 + k * 0.4 + (side === busy ? 60 : 0);
      if (c < least) { least = c; row = y; drop = side > 0 ? lo : hi; }
    }
    if (least === Infinity) { row = cy((box.top + bottom) / 2); drop = row; }
    shapes.push({ type: "span", ok: p.ok, x0, x1, y: row, tick: tick >= box.left && tick <= right ? tick : null, drop });
    put(p.of, p.text, true, p.ok ? "ok" : "bad", (lw, lh) => [[x1 + GAP * d, row - lh / 2], [x1 - lw, row - lh - 4 * d], [(x0 + x1 - lw) / 2, row - lh - 4 * d], [x0, row - lh - 4 * d]]);
    if (tick >= box.left && tick <= right) put(p.of, p.tickText, false, "ink", (lw, lh) => [[tick - lw / 2, row + 9 * d], [tick - lw - GAP * d, row + 6 * d], [tick - lw / 2, row - lh - 9 * d], [tick - lw - GAP * d, row - lh - 3 * d]]);
  }
  for (const p of parts) if (p.type === "band") {
    const s = shapes.find((x) => x.type === "band"), b = cx(p.b);
    if (s) put(p.of, p.text, false, "ok", (w, h) => [[b - w - GAP * d, s.y1 + 3 * d], [b - w - GAP * d, s.y0 - h - 3 * d], [b - w - GAP * d, s.y1 + 14 * d], [b - w - GAP * d, s.y0 - h - 14 * d]]);
  } else if (p.type === "corridor") {
    // by the command's line, at the end that is free: outside what is allowed
    const line = g.lines[0] ?? [], tol = Math.abs(g.y(p.tol) - g.y(0));
    put(p.of, p.text, false, "ok", (w, h) => [0.98, 0.02, 0.75, 0.25, 0.5].flatMap((f): [number, number][] => {
      const x = box.left + f * (box.width - w), c = line[Math.floor((x + w / 2 - box.left) / g.step)];
      return c ? [[x, c[1] + tol + 3 * d], [x, c[0] - tol - h - 3 * d], [x, c[1] + tol + 14 * d], [x, c[0] - tol - h - 14 * d]] : [];
    }));
  }
  return { shapes, labels };
}
