import { expect, test } from "vitest";
import { addSpan, markSpan, moveEnd, removeSpan, spansOf, type Spans } from "./clockParts";
import { worthANotice, worthAsking } from "./clockWorth";

const spans: Spans = [[0, 300], [300, 600], [600, null]];

test("a stretch marked by hand wins where it meets another, and what is left beside it stays one", () => {
  expect(markSpan(spans, 250, 400, 900)).toEqual({ spans: [[0, 250], [250, 400], [400, 600], [600, null]], at: 1 });
  expect(markSpan(spans, 100, 50, 900)?.spans).toEqual([[0, 50], [50, 100], [100, 300], [300, 600], [600, null]]);
  expect(markSpan(spans, 5, 295, 900)?.spans).toEqual([[5, 295], [300, 600], [600, null]]);      // (5 samples are no stretch)
  expect(markSpan([], 40, 5000, 900)).toEqual({ spans: [[40, null]], at: 0 });
  expect(markSpan(spans, 40, 45, 900)).toBeNull();
});

test("one end is written as a number; the stretch keeps its other end", () => {
  expect(moveEnd(spans, 1, "first", 350, 900)?.spans).toEqual([[0, 300], [350, 600], [600, null]]);
  expect(moveEnd(spans, 1, "last", 699, 900)?.spans).toEqual([[0, 300], [300, 700], [700, null]]);
  expect(moveEnd(spans, 1, "first", 5000, 900)?.spans).toEqual([[0, 300], [590, 600], [600, null]]);
  expect(moveEnd(spans, 0, "last", NaN, 900)).toBeNull();
});

test("without the mouse a stretch is added where there is none, else it halves the longest", () => {
  expect(addSpan([], 900)?.spans).toEqual([[0, null]]);
  expect(addSpan([[0, 300]], 900)).toEqual({ spans: [[0, 300], [300, null]], at: 1 });
  expect(addSpan([[0, null]], 900)?.spans).toEqual([[0, 450], [450, null]]);
  expect(removeSpan(spans, 1)).toEqual([[0, 300], [600, null]]);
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
