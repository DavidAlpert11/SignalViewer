import { expect, test } from "vitest";
import { translate, type TFn } from "../i18n";
import { waitsWords } from "./jobWords";
import { beginOf, NOW, type When } from "./startWhen";

const noon = new Date(2026, 11, 29, 12, 0);
const at = (x: Partial<When>) => beginOf({ ...NOW, kind: "at", ...x }, [], noon);
const sec = (...x: [number, number, number, number, number]) => ({ begin: { at: new Date(...x).getTime() / 1000 } });

test("a time alone is the next one: today, or tomorrow when it has passed", () => {
  expect(beginOf(NOW, [], noon)).toBeNull();
  expect(at({ time: "20:00" })).toEqual(sec(2026, 11, 29, 20, 0));
  expect(at({ time: "08:00" })).toEqual(sec(2026, 11, 30, 8, 0));
  expect(at({ time: "12:00" })).toEqual(sec(2026, 11, 30, 12, 0));
});

test("with a date it is that day; one that has passed, or is not typed yet, is said", () => {
  expect(at({ time: "08:00", date: "2027-01-02" })).toEqual(sec(2027, 0, 2, 8, 0));
  expect(at({ time: "08:00", date: "2026-12-29" })).toEqual({ why: "rnwTimePassed" });
  expect(at({})).toEqual({ why: "rnwPickTime" });
});

test("after another study: one that is still on the Runs page", () => {
  const after = (id: string) => beginOf({ ...NOW, kind: "after", after: id }, ["a"], noon);
  expect([after("a"), after("b"), after("")]).toEqual([{ begin: { after: "a" } }, { why: "rnwEndedMeanwhile" }, { why: "rnwPickStudy" }]);
});

test("what it waits for, in words", () => {
  const t: TFn = (k, v) => translate("en", k, v);
  expect(waitsWords(t, { after: "a", name: "aim" }, "en")).toBe("waits for \u2068aim\u2069 to end");
  const d = new Date();
  d.setHours(23, 59, 0, 0);
  expect(waitsWords(t, { at: d.getTime() / 1000 }, "en")).toBe("waits until 23:59");
});
