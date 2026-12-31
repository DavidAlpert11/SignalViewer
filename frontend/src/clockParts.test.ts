import { expect, test } from "vitest";
import { addCut, moveCut, removeCut, spansOf, worthANotice, worthAsking, type Spans } from "./clockParts";

const spans: Spans = [[0, 300], [300, 600], [600, null]];

test("a cut is moved, removed and added", () => {
  expect(moveCut(spans, 0, 250, 900)).toEqual([[0, 250], [250, 600], [600, null]]);
  expect(moveCut(spans, 1, 5000, 900)).toEqual([[0, 300], [300, 899], [899, null]]);
  expect(removeCut(spans, 0)).toEqual([[0, 600], [600, null]]);
  expect(addCut(spans, 700, 900)).toEqual([[0, 300], [300, 600], [600, 700], [700, null]]);
  expect(addCut(spans, 300, 900)).toBe(spans);
});

test("a stretch left out between two parts stays out when the cut after it moves", () => {
  expect(moveCut([[0, 100], [200, null]], 0, 220, 300)).toEqual([[0, 100], [220, null]]);
});

test("the last part grows with the file", () => {
  const part = (a: number, b: number) => ({ rows: [a, b] as [number, number], start: 0, length: 1, n: b - a, offered: true });
  expect(spansOf({ rows: 600, parts: [part(0, 300), part(300, 600)] } as never)).toEqual([[0, 300], [300, null]]);
});

test("one stretch among other values is offered; a few samples out of place get no notice at the opening", () => {
  const part = { rows: [0, 99], start: 0, length: 1, n: 99, offered: true };
  const c = { rows: 100, total: 100, inside: 99, back: 1, restarts: 0, wrap: 0, parts: [part] } as never;
  expect(worthAsking(c)).toBe(true);
  expect(worthANotice(c)).toBe(false);
  expect(worthANotice({ ...(c as object), inside: 50 } as never)).toBe(true);
});
