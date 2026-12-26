import { describe, expect, it } from "vitest";
import { denseShapes } from "./denseLine";

const id = (v: number) => v;
// a dense zig-zag: two points per pixel column, 0 / 10 alternating
function zigzag(cols: number, spikeAt = -1) {
  const xs: number[] = [], ys: number[] = [];
  for (let c = 0; c < cols; c++) {
    xs.push(c, c + 0.2); ys.push(c === spikeAt ? 100 : 10, 0);
  }
  return { xs, ys };
}
const rectsOf = (r: number[]) => Array.from({ length: r.length / 4 }, (_, k) => r.slice(k * 4, k * 4 + 4));

describe("denseShapes (MRi: the dense-line fast path at the line's width)", () => {
  it("a solid line: one rect a column, w wide, its min-max extended by w/2", () => {
    const { xs, ys } = zigzag(50);
    const { rects, quads } = denseShapes(xs, ys, 0, xs.length - 1, id, id, { w: 2 });
    const rs = rectsOf(rects);
    expect(rs.length).toBe(50);
    expect(quads.length).toBe(0);
    expect(rs[10]).toEqual([9, -1, 2, 12]);              // x 10 - 1, y 0 - 1, 2 wide, 10 + 2 high
  });

  it("every column's min and max is covered (no point left out)", () => {
    const xs = Array.from({ length: 4000 }, (_, i) => i / 4), ys = xs.map((x, i) => Math.sin(x) * 30 + (i % 7));
    const { rects } = denseShapes(xs, ys, 0, xs.length - 1, id, id, { w: 3 });
    const rs = rectsOf(rects);
    xs.forEach((x, i) => {
      const r = rs.find((q) => x >= q[0] && x <= q[0] + q[2] && ys[i] >= q[1] && ys[i] <= q[1] + q[3]);
      expect(r, `point ${i}`).toBeTruthy();
    });
  });

  it("a gap in the data is not joined", () => {
    const xs = [0, 1, 2, 3, 4], ys = [0, 0, null, 50, 50];
    const rs = rectsOf(denseShapes(xs, ys, 0, 4, id, id, { w: 2 }).rects);
    expect(rs[2][1]).toBe(49);                           // column 3 starts at 50, not from column 1's 0
    expect(rs[2][3]).toBe(2);
  });

  it("columns far apart are joined by a band of the line's width, wound like the rects", () => {
    const { quads } = denseShapes([0, 10], [0, 0], 0, 1, id, id, { w: 2 });
    expect(quads.length).toBe(8);
    let a = 0;
    for (let k = 0; k < 8; k += 2) { const k2 = (k + 2) % 8; a += quads[k] * quads[k2 + 1] - quads[k2] * quads[k + 1]; }
    expect(a).toBeGreaterThan(0);
  });

  it("a dotted line skips the pattern's gaps along x but never a spike", () => {
    const { xs, ys } = zigzag(60, 33);
    const pattern = [2, 4];                              // columns 0-1 drawn, 2-5 not, 6-7 drawn...
    const rs = rectsOf(denseShapes(xs, ys, 0, xs.length - 1, id, id, { w: 2, pattern }).rects);
    const cols = rs.map((r) => Math.round(r[0] + r[2] / 2 - 0.01));
    expect(cols).not.toContain(3);
    expect(cols).toContain(0);
    expect(cols).toContain(33);                          // column 33 is in a gap, but holds the spike (100)
    expect(rs.length).toBeLessThan(60 * 0.5);
    // the dashes stay inside their x extent [6n - 0.5, 6n + 1.5]; the spike is one column wide
    for (const r of rs) {
      if (Math.abs(r[0] - 32.5) < 1e-9) { expect(r[2]).toBe(1); continue; }
      const n = Math.round(r[0] / 6);
      expect(r[0]).toBeGreaterThanOrEqual(6 * n - 0.5);
      expect(r[0] + r[2]).toBeLessThanOrEqual(6 * n + 1.5);
    }
  });
});

describe("a dashed line where it is steep", () => {
  it("a step and a ramp of a dashed command are never blank for longer than the pattern's own gap", () => {
    const pattern = [8, 5], xs = Array.from({ length: 300 }, (_, i) => i);
    const shapes = { ramp: xs.map((x) => (x < 100 ? 0 : x < 110 ? (x - 100) * 40 : 400)), step: xs.map((x) => (x < 104 ? 0 : 400)), down: xs.map((x) => (x < 100 ? 400 : Math.max(0, 400 - (x - 100) * 25))) };
    for (const [name, ys] of Object.entries(shapes)) {
      const rs = rectsOf(denseShapes(xs, ys, 0, xs.length - 1, id, id, { w: 2, pattern }).rects).filter((r) => r[0] >= 97 && r[0] <= 120);
      const inked = rs.map((r) => [r[1], r[1] + r[3]]).sort((a, b) => a[0] - b[0]);
      let end = inked[0][0], blank = 0;
      for (const [a, b] of inked) { blank = Math.max(blank, a - end); end = Math.max(end, b); }
      expect(blank, name).toBeLessThanOrEqual(6);
      expect(end - inked[0][0], name).toBeGreaterThan(380);
      const ink = inked.reduce((s, [a, b]) => s + b - a, 0);
      expect(ink, `${name}: still dashed`).toBeLessThan(400 * 0.85);
    }
  });
});

describe("two signals with clocks of their own on one plot", () => {
  it("a line is drawn whole across the other one's times, and broken only where its own data is", async () => {
    const { joinTables } = await import("../joinTables");
    const n = 400, ax = Array.from({ length: n }, (_, i) => i), bx = Array.from({ length: n }, (_, i) => i + 0.37);
    const wave = ax.map((x) => 100 + 80 * Math.sign(Math.sin(x / 9)));
    const gap = wave.map((v, i) => (i > 200 && i < 230 ? null : v));
    const alone = denseShapes(ax, wave, 0, n - 1, (x) => x, (y) => y, { w: 2 });
    const both = joinTables([[ax, wave], [bx, bx.map((x) => x)]] as never) as unknown as ArrayLike<number>[];
    const mine = denseShapes(both[0], both[1] as never, 0, both[0].length - 1, (x) => x, (y) => y, { w: 2 });
    expect(mine.rects).toEqual(alone.rects);
    const holed = joinTables([[ax, gap], [bx, bx]] as never) as unknown as ArrayLike<number>[];
    const h = denseShapes(holed[0], holed[1] as never, 0, holed[0].length - 1, (x) => x, (y) => y, { w: 2 });
    expect(h.rects.some((v, i) => i % 4 === 0 && v > 202 && v < 228)).toBe(false);
  });
});
