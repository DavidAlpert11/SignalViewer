import { describe, expect, it } from "vitest";
import { cells, drawPicture, nearest, scalesOf, xTicks, type PictureXY } from "./picture";

const draw = { w: 900, h: 500, ink: (n: string) => n, words: { limit: "limit", lost: "did not come back" } };
const pic = (n: number, o: Partial<PictureXY> = {}): PictureXY => {
  const x = Float32Array.from({ length: n }, (_, i) => i % 40), y = Float32Array.from({ length: n }, (_, i) => 50 + (i % 97) / 10);
  return { kind: "xy", x: "azimuth", y: "miss", ticks: xTicks([...x]), dots: { x, y, ok: Float32Array.from(y, (v) => (v < 55 ? 1 : 0)) }, lines: [], marks: [], limits: [{ op: "<=", value: 55 }], lost: [], ...o };
};

describe("the one picture", () => {
  it("counts every point of a big table and draws a lone one as a dot of its own", () => {
    const p = pic(60_000);
    (p.dots.y as Float32Array)[31_234] = 9;                           // the needle: one far better than all
    const s = scalesOf(p, draw.w, draw.h), all = [...cells(p, s).values()];
    expect(all.reduce((k, c) => k + c.n, 0)).toBe(60_000);
    const lone = all.filter((c) => Math.abs(c.y - s.y(9)) <= 3);
    expect(lone).toHaveLength(1);
    const svg = drawPicture(p, draw);
    expect(svg).toContain('data-points="60000"');
    expect(svg).toContain(`M${lone[0].x} ${lone[0].y + 1.5}a1.7`);     // a dot, not a faint cell
    expect(nearest(p, s, s.x(31_234 % 40), s.y(9))).toBe(31_234);
  });
  it("breaks a line where a run is missing, and says what each line is at its end", () => {
    const svg = drawPicture(pic(80, { lines: [{ star: true, label: "★", pts: [{ x: 0, y: 52 }, { x: 10, y: 51 }, { x: 20, y: null }, { x: 30, y: 53 }] }] }), draw);
    const d = /data-line="star" d="([^"]+)"/.exec(svg)![1];
    expect(d.match(/M/g)).toHaveLength(2);
    expect(svg).toContain(">★<");
  });
  it("draws one that breaks a limit hollow and says the two kinds in words - only those there are (RES-1 A2)", () => {
    const legend = { holds: "meets the limit", breaks: "breaks it" }, some = drawPicture(pic(80, { legend }), draw);
    expect(some).toContain('data-hollow="1"');
    expect(some).toContain('data-legend="holds"');
    expect(some).toContain('data-legend="breaks"');
    const none = drawPicture(pic(3, { legend, dots: { x: [1, 2, 3], y: [60, 61, 62], ok: [0, 0, 0] } }), draw);
    expect(none).not.toContain('data-legend="holds"');
    expect(none.match(/data-hollow="1"/g)).toHaveLength(3);
  });
  it("shades the side of the limit that holds, and what did not come back", () => {
    const low = drawPicture(pic(10, { limits: [{ op: "<=", value: 50.4 }] }), draw), high = drawPicture(pic(10, { limits: [{ op: ">=", value: 50.4 }], lost: [39] }), draw);
    const y = (svg: string) => Number(/<rect x="[^"]+" y="([^"]+)"/.exec(svg)![1]);
    expect(y(low)).toBeGreaterThan(y(high));
    expect(high).toContain('data-lost="39"');
  });
  it("says once, with a count, that many did not come back", () => {
    const many = drawPicture(pic(80, { lost: Array.from({ length: 70 }, (_, i) => i) }), draw);
    expect(many.match(/did not come back/g)).toHaveLength(1);
    expect(many).toContain("70 did not come back");
    expect(many.match(/data-lost=/g)).toHaveLength(70);
  });
});

it("three goals or more: a run that breaks a limit is hollow there too, and both kinds are said (FIN-1 A11)", () => {
  const row = (name: string) => ({ name, down: true, values: [1, 2, 3], ok: [1, 0, 1], limits: [], marks: [] });
  const svg = drawPicture({ kind: "rows", rows: [row("a"), row("b"), row("c")], legend: { holds: "meets", breaks: "breaks" } }, { w: 600, h: 300, ink: (n) => n, words: { limit: "limit", lost: "lost" } });
  expect(svg.match(/data-hollow="1"/g)).toHaveLength(3);
  expect(svg).toContain('data-legend="holds"');
  expect(svg).toContain('data-legend="breaks"');
});
