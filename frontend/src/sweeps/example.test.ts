/* Rule S: the example in words, clean of direction marks, and the place of its box. */
import { beforeAll, describe, expect, it } from "vitest";
import { loadLang, translate, type TFn } from "../i18n";
import { clean, exampleOf, placeBox, valuesInWords, type Box } from "./example";

const en: TFn = (k, v) => translate("en", k, v), he: TFn = (k, v) => translate("he", k, v);
beforeAll(() => loadLang("he"));

describe("the example's text", () => {
  it("says values as a person does, with one more way beside it", () => {
    expect(valuesInWords(en, "20:20:100")).toEqual({ text: "20 to 100 step 20", or: "20, 40, 60" });
    expect(valuesInWords(he, "20:20:100")).toEqual({ text: "20 עד 100 בקפיצות של 20", or: "20, 40, 60" });
    expect(valuesInWords(en, "0:0.1:0.3").or).toBe("0, 0.1, 0.2");
    expect(valuesInWords(en, "5:5:10").or).toBe("5, 10");
    expect(valuesInWords(en, "0, 5, 10")).toEqual({ text: "0, 5, 10" });
  });
  it("has no direction marks in what is put in or copied", () => {
    expect(clean("\u2066Program.exe\u2069 -o \u200estat")).toBe("Program.exe -o stat");
    expect(clean(valuesInWords(he, "20:20:100").text)).toBe(valuesInWords(he, "20:20:100").text);
  });
  it("is what is put - the written form of a command - and the server's text where nothing is put", () => {
    const a = { field: "command", code: "command", what: "", mistake: "", example: "P -o {{results_dir}}", becomes: "P -o /r/round_1", put: "P -o {{results_dir}}" };
    expect(exampleOf(en, a).text).toBe("P -o {{results_dir}}");
    expect(exampleOf(en, { ...a, field: "file", code: "file", example: "x.xml", put: "x.xml" }).text).toBe("x.xml");
  });
});

describe("the box's place", () => {
  const b = (left: number, top: number, w: number, h: number): Box => ({ left, top, right: left + w, bottom: top + h });
  const size = { w: 300, h: 30 }, win = { w: 1440, h: 900 };
  const hits = (p: { left: number; top: number }, x: Box) => p.left < x.right && x.left < p.left + size.w && p.top < x.bottom && x.top < p.top + size.h;
  it("is under the field when that covers nothing one goes to", () => {
    expect(placeBox(b(100, 100, 200, 28), size, win, false, [])).toEqual({ left: 100, top: 132 });
    expect(placeBox(b(1000, 100, 200, 28), size, win, true, [])).toEqual({ left: 900, top: 132 });
  });
  it("in a table: under the row and beside the column, the cell below stays free", () => {
    const field = b(400, 200, 200, 26), cell = b(394, 196, 212, 34), row = b(0, 196, 1400, 34), below = b(394, 230, 212, 34), side = b(700, 200, 80, 26);
    for (const rtl of [false, true]) {
      const p = placeBox(field, size, win, rtl, [below, side], { cell, row });
      expect(p.top).toBe(231);
      expect(hits(p, below) || hits(p, side)).toBe(false);
    }
  });
  it("goes over the field where a question's choices are under it, and stays in a small window", () => {
    const field = b(20, 300, 300, 28), choices = b(20, 332, 300, 30);
    expect(placeBox(field, size, win, false, [choices]).top).toBe(266);
    const p = placeBox(b(20, 560, 300, 28), size, { w: 360, h: 600 }, false, []);
    expect(p.top + size.h).toBeLessThanOrEqual(600);
    expect(p.left).toBeGreaterThanOrEqual(8);
  });
});
