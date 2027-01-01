/* LEAP C: where the answer goes on a plot - at the check's own places, its words on no line and on no other word, and always there */
import { expect, test } from "vitest";
import type { AnswerPage } from "./api";
import { covers, place, type PlotGeom } from "./answerPlaces";

/** A step response from t = 1 (0 to 1, up to 1.2, settled at 2.73), as the homework example's. */
const y = (t: number) => (t < 1 ? 0 : 1 - Math.exp(-2.05 * (t - 1)) * (Math.cos(4 * (t - 1)) + 0.51 * Math.sin(4 * (t - 1))));
const PAGE: AnswerPage = { keys: ["a", "b"], checks: [0, 1], met: false, signal: "y", ref: "u", scale: 1, offset: 0, view: [0.65, 3.77], head: "", sub: "", marks: [
  { key: "a", kind: "overshoot", ok: false, parts: [{ type: "level", y: 1.1, spans: [[1.11, 5]], text: "limit 10 %" }, { type: "over", y: 1.1, side: 1, spans: [[1.54, 1.97]] },
    { type: "peak", t: 1.785, y: y(1.785), from: 1, text: "Overshoots by 20.2 %" }] },
  { key: "b", kind: "settle", ok: false, parts: [{ type: "band", lo: 0.98, hi: 1.02, a: 1, b: 5, text: "settled: within 2 %" },
    { type: "span", a: 1, b: 2.73, tick: 2.5, text: "Settles after 1.73 s", tickText: "limit 1.5 s" }] }] };

/** A plot of w x h px with those lines drawn from [t0, t1] x [v0, v1]; `flip`: a step down. */
function geom(w: number, h: number, o: { view?: [number, number]; flip?: boolean; d?: number } = {}): PlotGeom {
  const box = { left: 50, top: 10, width: w, height: h }, [t0, t1] = o.view ?? PAGE.view, [v0, v1] = [-0.15, 1.45], step = 4;
  const x = (t: number) => box.left + ((t - t0) / (t1 - t0)) * w, Y = (v: number) => box.top + (o.flip ? v - v0 : v1 - v) / (v1 - v0) * h;
  const lines = [(t: number) => (t < 1 ? 0 : 1), y].map((f) => Array.from({ length: Math.ceil(w / step) }, (_, k): [number, number] => {
    const at = (px: number) => t0 + (px / w) * (t1 - t0), a = at(k * step), b = at((k + 1) * step), ys = [0, 0.25, 0.5, 0.75, 1].map((q) => Y(f(a + q * (b - a))));
    return [Math.min(...ys), Math.max(...ys)];
  }));
  return { box, x, y: Y, d: o.d ?? 1, step, lines, measure: (s, big) => s.length * (big ? 7.2 : 6) * (o.d ?? 1) };
}
const SIZES: [number, number][] = [[1200, 560], [900, 300], [640, 180], [340, 160]];

test.each(SIZES)("at %i x %i: every word inside, none on another, the numbers always there and on no line", (w, h) => {
  for (const flip of [false, true]) {
    const g = geom(w, h, { flip }), { labels } = place(PAGE, g);
    expect(labels.filter((l) => l.big).map((l) => l.text)).toEqual(["Overshoots by 20.2 %", "Settles after 1.73 s"]);
    for (const l of labels) {
      expect([l.x >= g.box.left, l.x + l.w <= g.box.left + w, l.y >= g.box.top, l.y + l.h <= g.box.top + h]).toEqual([true, true, true, true]);
      if (w > 400) expect([l.text, covers(g, l)]).toEqual([l.text, 0]);
      for (const m of labels) if (m !== l) expect(l.x < m.x + m.w && l.x + l.w > m.x && l.y < m.y + m.h && l.y + l.h > m.y).toBe(false);
    }
  }
});

test("the marks are at the check's own places", () => {
  const g = geom(1200, 560), { shapes } = place(PAGE, g), of = (t: string) => shapes.find((s) => s.type === t) as never as Record<string, number>;
  expect(of("level")).toMatchObject({ y: g.y(1.1), x0: g.x(1.11), x1: 1250 });      // to the plot's edge: it goes on
  expect(of("over")).toMatchObject({ x0: g.x(1.54), x1: g.x(1.97), y: g.y(1.1) });
  expect(of("peak")).toMatchObject({ x: g.x(1.785), y0: g.y(1), y1: g.y(y(1.785)) });
  expect(of("span")).toMatchObject({ x0: g.x(1), x1: g.x(2.73), tick: g.x(2.5) });
  expect(of("band")).toMatchObject({ y0: g.y(1.02), y1: g.y(0.98), x0: g.x(1) });
});

test("a line drawn upside down is filled on the side its values are beyond", () => {
  const side = (flip: boolean) => (place(PAGE, geom(1200, 560, { flip })).shapes.find((s) => s.type === "over") as { side: number }).side;
  expect([side(false), side(true)]).toEqual([1, -1]);
});

test("the time it took is measured near the band, on the side the other mark is not", () => {
  for (const flip of [false, true]) {
    const g = geom(1200, 560, { flip }), s = place(PAGE, g).shapes.find((x) => x.type === "span") as never as { y: number; drop: number };
    const away = (s.y - g.y(1)) * (flip ? -1 : 1);
    expect([away > 60, away < 200]).toEqual([true, true]);
    expect(s.drop).toBe(g.y(0.98));
  }
});

test("zoomed to a part of it: what is outside the plot is not drawn at its edge as if it were there", () => {
  const g = geom(1200, 560, { view: [2.2, 3] }), { shapes, labels } = place(PAGE, g);
  expect(shapes.some((s) => s.type === "peak")).toBe(false);
  expect(labels.some((l) => l.text.startsWith("Overshoots"))).toBe(false);
  expect(shapes.find((s) => s.type === "span")).toMatchObject({ x0: 50, tick: g.x(2.5) });
  const far = place(PAGE, geom(1200, 560, { view: [3.2, 3.7] }));
  expect(far.shapes.map((s) => s.type).sort()).toEqual(["band", "level"]);
});
