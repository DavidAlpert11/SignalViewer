// FI 5b: the country borders' stroke in the globe's tiles - clipped to the picture, the
// dashes going on across a tile's edge - and the one rule for which names show at which zoom
import { describe, expect, test } from "vitest";
import type { Country } from "../worldCountries";
import { BORDER_DASH, borderRings, borderRuns, borderWidth, countryShown, landBorders, nearestTown, placeShown, strokeBorders, type BorderRing } from "./geoMap";

const lonOf = (x: number) => x * 360 - 180, latOf = (y: number) => (Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180) / Math.PI;

/** A ring given in world units (0..1), as borderRings makes them. */
const ring = (...xy: number[]): BorderRing => {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (let i = 0; i < xy.length; i += 2) { x0 = Math.min(x0, xy[i]); x1 = Math.max(x1, xy[i]); y0 = Math.min(y0, xy[i + 1]); y1 = Math.max(y1, xy[i + 1]); }
  return { x0, y0, x1, y1, pts: Float64Array.from(xy) };
};
const country = (p: number[][], r = 3): Country => ({ n: "A", h: "א", r, x: 0, y: 0, p });

describe("borderRings", () => {
  test("hundredths of a degree become world units, once per list of countries", () => {
    const cs = [country([[0, 0, 1000, 0, 1000, 1000, 0, 0]])];
    const rings = borderRings(cs);
    expect(rings).toHaveLength(1);
    expect(lonOf(rings[0].pts[2])).toBeCloseTo(10, 9);
    expect(latOf(rings[0].pts[5])).toBeCloseTo(10, 9);
    expect(rings[0].x0).toBeCloseTo(0.5, 12);
    expect(rings[0].y1).toBeCloseTo(0.5, 12);
    expect(borderRings(cs)).toBe(rings);
  });
});

describe("borderRuns", () => {
  const square = ring(0.25, 0.25, 0.75, 0.25, 0.75, 0.75, 0.25, 0.75, 0.25, 0.25);

  test("a ring inside the picture is one piece, from its first point", () => {
    const runs = borderRuns([square], 0, 0, 256, 256, 256);
    expect(runs).toHaveLength(1);
    expect(runs[0].off).toBe(0);
    expect(runs[0].pts).toEqual([64, 64, 192, 64, 192, 192, 64, 192, 64, 64]);
  });

  test("a ring left open in the data is closed", () => {
    const open = ring(0.25, 0.25, 0.75, 0.25, 0.75, 0.75);
    const pts = borderRuns([open], 0, 0, 256, 256, 256)[0].pts;
    expect(pts.slice(-2)).toEqual([64, 64]);
  });

  test("a ring outside the picture gives nothing", () => {
    expect(borderRuns([square], 0.8, 0.8, 256 * 8, 256, 256)).toEqual([]);     // (the tile 3 / 6 / 6: beyond the square)
    expect(borderRuns([square], 0.4, 0.4, 256 * 16, 256, 256)).toEqual([]);    // inside the square: its box holds the tile, no line does
  });

  test("every point stays within the picture and its margin, however deep the zoom", () => {
    const z = 18, n = 2 ** z, scale = 256 * n, pad = 6;
    const x = Math.floor(0.5 * n), y = Math.floor(0.25 * n);                   // the square's top side runs through this tile
    const runs = borderRuns([square], x / n, y / n, scale, 256, 256, pad);
    expect(runs.length).toBeGreaterThan(0);
    for (const r of runs) for (const v of r.pts) { expect(v).toBeGreaterThanOrEqual(-pad - 1e-6); expect(v).toBeLessThanOrEqual(256 + pad + 1e-6); }
  });

  test("the dashes go on across a tile's edge: the next tile starts where this one's line is", () => {
    // the square's top side at zoom 3 crosses the tiles x = 2..5 of the row y = 2 (its corner at the tile 2's corner)
    const period = BORDER_DASH[0] + BORDER_DASH[1], scale = 256 * 8, pad = 4;
    const at = (x: number) => borderRuns([square], x / 8, 2 / 8, scale, 256, 256, pad).find((r) => r.pts[1] === 0 && r.pts[3] === 0)!;
    const a = at(3), b = at(4);
    // tile 3: the line enters at x = -pad, having run 256 - pad from the ring's start (the corner of tile 2)
    expect(a.pts[0]).toBeCloseTo(-pad, 6);
    expect(a.off).toBeCloseTo((256 - pad) % period, 6);
    expect(b.off).toBeCloseTo((512 - pad) % period, 6);
    // the same point of the line (tile 3's x = 256, tile 4's x = 0) is at the same place in the pattern
    expect((a.off + 256 - a.pts[0]) % period).toBeCloseTo((b.off - b.pts[0]) % period, 6);
  });
});

describe("strokeBorders", () => {
  const fake = () => {
    const strokes: { width: number; dash: number[]; off: number; style: string; points: number }[] = [];
    let dash: number[] = [], points = 0;
    const ctx = {
      lineWidth: 1, strokeStyle: "" as string | CanvasGradient | CanvasPattern, lineDashOffset: 0, lineJoin: "miter" as CanvasLineJoin,
      beginPath() { points = 0; }, moveTo() { points++; }, lineTo() { points++; },
      setLineDash(d: number[]) { dash = d; },
      stroke() { strokes.push({ width: this.lineWidth, dash, off: this.lineDashOffset, style: String(this.strokeStyle), points }); },
    };
    return { ctx, strokes };
  };
  const square = ring(0.25, 0.25, 0.75, 0.25, 0.75, 0.75, 0.25, 0.75, 0.25, 0.25);
  const ink = { border: "purple", halo: "white" };

  test("a halo under the dashed line from a country's scale on", () => {
    const { ctx, strokes } = fake();
    expect(strokeBorders(ctx, [square], 0, 0, 256 * 16, 256 * 16, 256 * 16, 4, ink)).toBe(1);
    expect(strokes).toHaveLength(2);
    expect(strokes[0]).toMatchObject({ style: "white", dash: [], points: 5 });
    expect(strokes[0].width).toBeCloseTo(borderWidth(4) + 2.2, 9);
    expect(strokes[1]).toMatchObject({ style: "purple", dash: BORDER_DASH, width: borderWidth(4), off: 0 });
  });

  test("the whole world: the thin line alone; nothing to draw: nothing drawn", () => {
    const a = fake();
    strokeBorders(a.ctx, [square], 0, 0, 256, 256, 256, 0, ink);
    expect(a.strokes).toHaveLength(1);
    expect(a.strokes[0].width).toBe(borderWidth(0));
    const b = fake();
    expect(strokeBorders(b.ctx, [square], 0.4, 0.4, 256 * 16, 256, 256, 4, ink)).toBe(0);
    expect(b.strokes).toEqual([]);
  });

  test("the globe's thinner line keeps the halo's proportion", () => {
    const { ctx, strokes } = fake();
    strokeBorders(ctx, [square], 0, 0, 256 * 256, 256 * 256, 256 * 256, 8, ink, 0.5);
    expect(strokes[0].width).toBeCloseTo((borderWidth(8) + 2.2) / 2, 9);
    expect(strokes[1].width).toBeCloseTo(borderWidth(8) / 2, 9);
  });
});

describe("which names at which zoom", () => {
  const place = (r: number, a?: number) => ({ x: 0, y: 0, n: "P", h: "", r, a });
  test("places by importance, none over the whole world, airports from a town's scale", () => {
    expect(placeShown(place(1), 2.9)).toBe(false);
    expect(placeShown(place(2), 3)).toBe(true);
    expect(placeShown(place(3), 3.5)).toBe(false);
    expect(placeShown(place(6), 9)).toBe(true);
    expect(placeShown(place(9), 11.5)).toBe(false);
    expect(placeShown(place(9), 12)).toBe(true);
    expect(placeShown(place(1, 1), 7.9)).toBe(false);
    expect(placeShown(place(1, 1), 8)).toBe(true);
  });
  test("countries by rank, gone at a town's scale", () => {
    expect(countryShown(country([], 2), 0)).toBe(true);
    expect(countryShown(country([], 5), 2)).toBe(false);
    expect(countryShown(country([], 5), 2.5)).toBe(true);
    expect(countryShown(country([], 1), 9)).toBe(false);
  });
  test("landBorders: what two countries share, in one piece; not their shores, not an island", () => {
    const c = (p: number[][]) => ({ n: "", h: "", r: 1, x: 0, y: 0, p }) as never;
    // two squares side by side (the second has one more point on the shared side, 3 km off), and an island
    const lines = landBorders([c([[0, 0, 1000, 0, 1000, 1000, 0, 1000]]), c([[1000, 0, 2000, 0, 2000, 1000, 1000, 1000, 1003, 500], [5000, 0, 5100, 0, 5100, 100]])]);
    expect(lines.length).toBe(2);
    for (const l of lines) { expect(l.line).toBe(true); expect(l.x1 - l.x0).toBeLessThan(0.0002); expect(l.y1 - l.y0).toBeGreaterThan(0.02); }
    expect(borderRuns(lines, 0.5, 0.4, 2560, 256, 256).every((r) => r.pts.every((v, i) => i % 2 === 1 || Math.abs(v - 71.1) < 1))).toBe(true);   // never closed back
  });
});

test("the nearest town, over the date line too; none in the open sea", () => {
  const p = (n: string, x: number, y: number, a?: number) => ({ n, h: "", x, y, r: 5, a });
  const all = [p("Near", 9.7667, 47.5167), p("Quarter", 9.66, 47.394, 1), p("Dateline", 179.9, 0)];
  expect(nearestTown(all, 47.394, 9.66)?.place.n).toBe("Near");
  expect(nearestTown(all, 47.394, 9.66)!.m / 1000).toBeCloseTo(15.8, 0);
  expect(nearestTown(all, 0, -179.9)?.place.n).toBe("Dateline");
  expect(nearestTown(all, -40, -100)).toBeNull();
});
