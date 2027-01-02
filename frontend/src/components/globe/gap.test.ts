import { describe, expect, test } from "vitest";
import KEPT from "../../../../backend/tests/gap_words.json";
import type { TrackGap } from "../../api.gen";
import { translate, type Lang, type TFn } from "../../i18n";
import { useApp } from "../../store";
import { rowsOf } from "../../sky";
import { gapHolds, gapLine, gapText, gapWait } from "./gap";
import { rowsIn } from "./lost";
import { notesAt, type Note } from "./notes";

const objects = Object.entries(KEPT.names).map(([id, name]) => ({ id, name })), plain = (s: string) => s.replace(/[\u2066-\u2069\u200e\u200f]/g, "");
const say = (g: unknown, lang: Lang) => plain(gapText(gapLine(g as TrackGap[], objects, ((k, p) => translate(lang, k, p)) as TFn, lang)));

describe("the gap in words", () => {
  test.each(Object.entries(KEPT.cases))("%s: the map writes it as the report does, in both languages", (_k, c) => {
    expect([say(c.gaps, "en"), say(c.gaps, "he")]).toEqual([c.en, c.he]);
  });
  test("feet", () => {
    useApp.setState((s) => ({ mapPrefs: { ...s.mapPrefs, units: "imperial" } }));
    expect(say(KEPT.cases.one.gaps, "en")).toBe("Largest gap: ins 85 ft from 6dof, at 199.9 s");
    useApp.setState((s) => ({ mapPrefs: { ...s.mapPrefs, units: "metric" } }));
  });
  test("nothing for no gap", () => expect(say([], "en")).toBe(""));
});

test("an answer to the same question stays until the new one is here, one to another question does not", () => {
  expect([gapHolds("1 x", "1 x"), gapHolds("1 x", "2 x"), gapHolds("1 x", "1 y"), gapHolds("", "1 x")]).toEqual([true, true, false, false]);
});

test("while a recording comes in it is asked each few seconds, also while it goes on; never for more than a third of the time", () => {
  expect([gapWait(false, 10, 900), gapWait(true, Infinity, 0), gapWait(true, 1000, 20), gapWait(true, 2999, 20), gapWait(true, 3500, 20), gapWait(true, 3500, 4000)]).toEqual([0, 0, 2000, 1, 0, 8500]);
});

test("the row: brief words first, then the last notes go behind the press; the gap and an illustrated ground never", () => {
  const n = (key: string, x: Partial<Note> = {}): Note => ({ key, text: key, ...x }), all = [n("gap"), n("fact", { more: true }), n("low"), n("drawn", { brief: "d", keep: true }), n("size"), n("near")];
  const at = (k: number) => { const q = notesAt(all, k); return [q.row.map((x) => x.text).join(" "), q.away.length, q.last]; };
  expect([0, 1, 2, 3, 4, 5, 9].map(at)).toEqual([["gap fact low drawn size near", 0, false], ["gap fact low d size near", 0, false], ["gap fact low d size", 1, false], ["gap fact low d", 2, false],
    ["gap fact d", 3, false], ["gap d", 4, true], ["gap d", 4, true]]);
  expect(notesAt(all, 1).row[3].title).toBe("drawn");                  // (the whole of it on hover)
  expect(notesAt([n("gap"), n("near")], 1)).toMatchObject({ row: [{ key: "gap" }], last: true });
});

test("the stretches with no receiver, by the track's own samples", () => {
  expect(rowsIn([0, 1, 2, 3, 4, 5], [[1, 3], [3.2, 3.8], [4.5, 9]])).toEqual([[1, 3]]);
  expect(rowsIn([0, 1, 2], [[-5, 9]])).toEqual([[0, 2]]);
});

test("what is said on a saved picture: as many rows as it needs, no word lost", () => {
  const w = (x: string) => x.length;
  expect(rowsOf("aaa · bbb · ccc", w, 20)).toEqual(["aaa · bbb · ccc"]);
  expect(rowsOf("aaa · bbb · ccc", w, 10)).toEqual(["aaa · bbb", "ccc"]);
  expect(rowsOf("one two three four · x", w, 9).join(" ").replace(/ · /g, " ")).toBe("one two three four x");
});
