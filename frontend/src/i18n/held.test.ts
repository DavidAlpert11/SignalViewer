// RTL2 (a Hebrew-speaking engineer, 2026-12-25): "ניסוי_3.csv" beside "230 ש׳" was read 230.3; "לINS1" had no hyphen
import { beforeAll, expect, test } from "vitest";
import { dictionaries, loadLang, translate, type TKey } from "./index";
import { drawInHebrew, drawn, drawnProps, kept } from "./drawn";
import { held, quantity, unheld } from "./held";
import { fmtDistance, fmtHud } from "../mapDefaults";

beforeAll(() => loadLang("he"));
const isolated = (s: string, v: string) => [`\u2066${v}\u2069`, `\u2068${v}\u2069`, `\u2067${v}\u2069`].some((x) => s.includes(x));

test("in every Hebrew sentence every name and file that is put in is held in its own direction, and no letter is glued to it", () => {
  const he = dictionaries.he as Record<string, string>, bad: string[] = [];
  for (const key of Object.keys(he) as TKey[]) {
    const tpl = String(he[key]), names = [...new Set([...tpl.matchAll(/\{(\w+)\}/g)].map((m) => m[1]))];
    if (!names.length || !/[\u05d0-\u05ea]/.test(tpl)) continue;
    for (const v of ["INS1", "ניסוי_3.csv", "log 7.bin"]) {
      const said = translate("he", key, Object.fromEntries(names.map((n) => [n, v]))), out = drawn(said);
      if (/[\u200e\u200f\u2066-\u2069]/.test(said)) bad.push(`${key}: a mark in what is kept: ${said}`);
      if (out.includes(v) && !isolated(out, v)) bad.push(`${key}: ${v} is not held: ${out}`);
      if (/(^|[\s("'׳״])[ובלמהכש]{1,2}[\u2066-\u2068][A-Za-z]/.test(out)) bad.push(`${key}: no hyphen: ${out}`);
    }
  }
  expect(bad).toEqual([]);
});
test("what is held, and what is not", () => {
  expect(held("INS1")).toBe("\u2068INS1\u2069");
  expect(held("ניסוי_3.csv")).toBe("\u2066ניסוי_3.csv\u2069");       // a file's name: its extension last, as in every file manager
  expect(held("ניווט")).toBe("ניווט");
  expect(held("41.6")).toBe("41.6");
  expect(held("-2.65")).toBe("\u2066-2.65\u2069");
  expect(held("\u2068INS1\u2069")).toBe("\u2068INS1\u2069");           // once
  expect(translate("en", "relTabCompare", { frame: "NED", p: "INS1" })).not.toMatch(/[\u2066-\u2069]/);
});
test("a quantity: the unit of the one table, the number with its sign from left to right", () => {
  expect(quantity("41.1", "m", "en")).toBe("41.1 m");
  expect(unheld(quantity("41.1", "m", "he"))).toBe("41.1 מ׳");
  expect(unheld(fmtDistance(590, "he", "metric"))).toBe("590 מ׳");
  expect(drawn(fmtDistance(-2650, "he", "metric"))).toBe("\u2067\u2066-2.65\u2069 ק״מ\u2069");
  expect(fmtDistance(5, "en", "metric", true)).toBe("+5 m");
  expect(unheld(fmtHud(12.34, "speed", "he", "metric"))).toBe("12.3 מ׳/שנ׳");
  expect(fmtHud(12.34, "speed", "en", "metric")).toBe("12.3 m/s");
});
test("the marks are put on where an element is made, in Hebrew alone, and are off what goes out", () => {
  const said = translate("he", "relTabCompare", { frame: "NED", p: "INS1" }), marks = /[\u200e\u200f\u2066-\u2069]/;
  drawInHebrew(false);
  const props = { title: said, children: ["1. ", said] };
  expect(drawnProps("span", props)).toBe(props);
  drawInHebrew(true);
  const out = drawnProps("span", props) as { title: string; children: string[] };
  expect(out.title).toMatch(marks); expect(out.children[1]).toBe(out.title); expect(props.title).toBe(said);
  expect(drawnProps("textarea", { children: said }).children).toBe(said);
  expect(drawnProps("b", { children: "הקובץ ניסוי_3.csv נסגר" }).children).toBe("הקובץ \u2066ניסוי_3.csv\u2069 נסגר");      // a server's line, or one of a session
  drawInHebrew(false);
  const id = "0123abcd/a\u2068b\u2069";
  expect(kept({ name: `\u2068${said}\u2069`, list: [{ text: "\u2066x\u2069", sig: id }], n: 1 })).toEqual({ name: said, list: [{ text: "x", sig: id }], n: 1 });
  const clean = { a: ["x"] }; expect(kept(clean)).toBe(clean);
});
