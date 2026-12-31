/* LEAP C: the report draws the answer with the app's own two files and by the same rule in Python - none of the copies may be old */
import { expect, test } from "vitest";
import asset from "../../backend/app/report_assets/answer.js?raw";
import raw from "../../backend/tests/data/answer_places.json?raw";
import { place } from "./answerPlaces";
import { columnsOf, paintUnder } from "./answerPaint";
// @ts-expect-error a script of the tools, without types
import { geomOf, made, rounded } from "../../tools/make_report_answer.mjs";

test("the report's page has the app's files as they are (node tools/make_report_answer.mjs)", () => {
  expect(asset.replace(/\r\n/g, "\n")).toBe(made());
});

test("the places of the shared cases are this rule's (the Python one is held to them too: test_answer_plot.py)", () => {
  const cases = JSON.parse(raw);
  expect(cases.length).toBeGreaterThan(5);
  for (const c of cases) expect([c.name, rounded(place(c, geomOf({ columnsOf }, c)))]).toEqual([c.name, c.placed]);
});

test("a line is covered between its samples and not over a break", () => {
  expect(columnsOf([[0, 10], [12, 40], null, [30, 5], [31, 6]], 0, 40, 10)).toEqual([[10, 35], [35, 40], null, [5, 6]]);
});

test("a heading over north is filled the short way round: no piece as high as the circle", () => {
  const seen: { path: [number, number][] }[] = [];
  let path: [number, number][] = [];
  const ctx = new Proxy({}, { set: () => true, get: (_t, k) => k === "beginPath" ? () => { path = []; } : k === "moveTo" || k === "lineTo" ? (x: number, y: number) => path.push([x, y])
    : k === "fill" ? () => seen.push({ path }) : () => undefined }) as CanvasRenderingContext2D;
  const y = (v: number) => 400 - v, turn = (k: number) => (300 + 1.2 * k) % 360, box = { left: 0, top: 0, width: 200, height: 400 };
  const g = { box, d: 1, step: 4, x: (t: number) => t, y, measure: () => 0, lines: [] };
  const at = { labels: [], shapes: [{ type: "corridor" as const, ok: false, x0: 0, x1: 200, abs: 2, pct: 0 }, { type: "apart" as const, ok: false, x0: 0, x1: 200, period: 360 }] };
  const ks = Array.from({ length: 200 }, (_, k) => k);
  paintUnder(ctx, at, g, { signal: ks.map((k) => [k, y(turn(k + 195))]), ref: ks.map((k) => [k, turn(k + 200)]) }, { bad: "", ok: "", ink: "", bg: "", dark: false }, 1);
  const filled = seen[seen.length - 1].path, at0 = new Map<number, number[]>();
  for (const [px, py] of filled) at0.set(px, [...(at0.get(px) ?? []), py]);
  expect(filled.length).toBeGreaterThan(300);
  for (const ys of at0.values()) expect(Math.max(...ys) - Math.min(...ys)).toBeCloseTo(4, 5);      // 6 away, 2 allowed: 4 filled, everywhere
});
