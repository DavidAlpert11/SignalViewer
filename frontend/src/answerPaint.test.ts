/* LEAP C: the report draws the answer with the app's own two files and by the same rule in Python - none of the copies may be old */
import { expect, test } from "vitest";
import asset from "../../backend/app/report_assets/answer.js?raw";
import raw from "../../backend/tests/data/answer_places.json?raw";
import { place } from "./answerPlaces";
import { columnsOf } from "./answerPaint";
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
