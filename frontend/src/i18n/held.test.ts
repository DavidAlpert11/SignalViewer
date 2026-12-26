import said from "./hebrewSaid.fixture.json";
// RTL2 (a Hebrew-speaking engineer, 2026-12-25): "ניסוי_3.csv" beside "230 ש׳" was read 230.3; "לINS1" had no hyphen
import { beforeAll, expect, test } from "vitest";
import { dictionaries, loadLang, translate, type TKey } from "./index";
import { drawInHebrew, drawn, drawnAs, drawnProps, joined, latinHeld, marked, nameIn, plainWords, undrawn } from "./drawn";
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
const MARKS = /[\u200e\u200f\u2066-\u2069]/;
test("the marks are put on where an element or a fragment is made, never into the string", () => {
  const said = translate("he", "relTabCompare", { frame: "NED", p: "INS1" }), props = { title: said, children: ["1. ", said] };
  expect(said).not.toMatch(MARKS);
  for (const type of ["span", null]) {
    const out = drawnProps(type, props) as { title: string; children: string[] };
    expect(out.children[1]).toMatch(MARKS); expect(out.title === said).toBe(type === null); expect(props.children[1]).toBe(said);
  }
  expect(drawnProps("textarea", { children: said }).children).toBe(said);
  expect(drawnProps("option", { children: said }).children).toBe(said);                  // its text is its value
  expect(drawnProps("option", { value: "x", children: said }).children).toMatch(MARKS);
});
test("a component's own names: the string plain, the line held, in a list each by itself", () => {
  const list = joined(["INS1", "INS2"].map((n) => marked`\u2068${n}\u2069`), ", ");
  expect(list).toBe("INS1, INS2");
  expect(drawn(translate("he", "csFiles", { files: list }))).toContain("\u2068INS1\u2069, \u2068INS2\u2069");
  expect(drawnProps("b", { children: "INS1" }).children).toBe("INS1");                     // alone it is what it is
  const odd = nameIn("a\u2068b\u2069.csv");                                                // a name that has such characters keeps them
  expect(odd).toBe("a\u2068b\u2069.csv"); expect(translate("he", "csFiles", { files: odd })).toContain(odd);
  expect(marked`\u2066${odd}\u2069`).toBe(odd);
  for (let i = 0; i < 3; i++) expect(joined([marked`\u2068${"motor torque"}\u2069`], ", ")).toBe("motor torque");
  drawInHebrew(true);
  expect(drawn("motor torque")).toBe("motor torque");                                        // said many times, held once, alone never
  expect(drawn(translate("he", "csFiles", { files: "motor torque" })).match(/\u2068/g)?.length).toBe(1);
  drawInHebrew(false);
});
test("a Hebrew line nobody said the form of (a saved title, two pieces put together) has its Latin runs held", () => {
  drawInHebrew(true);
  const by = (x: string) => drawnProps("b", { children: x }).children;
  expect(by("הקובץ ניסוי_3.csv, 230 שניות")).toBe("הקובץ \u2066ניסוי_3.csv\u2069, 230 שניות");
  expect(by("run_a.csv, 230 שניות")).toBe("\u2066run_a.csv\u2069, 230 שניות");
  expect(by("המרחק של INS2 מהאמצע (NED): 41.4 מ׳")).toBe("המרחק של \u2068INS2\u2069 מהאמצע (\u2068NED\u2069): 41.4 מ׳");
  expect(by("ב־Signal Viewer 1.62.0.")).toBe("ב־\u2066Signal Viewer 1.62.0\u2069.".replace("\u2066", "\u2068"));
  expect(by("run_a.csv")).toBe("run_a.csv"); expect(by("רק עברית 3.5")).toBe("רק עברית 3.5");
  drawnAs("שורה ידועה CSV", "שורה ידועה CSV"); expect(by("שורה ידועה CSV")).toBe("שורה ידועה CSV");
  expect(latinHeld("\u2068INS1\u2069 התרחק")).toBe("\u2068INS1\u2069 התרחק");
  drawInHebrew(false);
  expect(by("הקובץ ניסוי_4.csv, 230 שניות")).toBe("הקובץ ניסוי_4.csv, 230 שניות");
});
test("the server's sentences come in plain, their form kept; what names a thing is as it is", () => {
  const got = plainWords({ text: "\u2068INS2\u2069 התרחק", ids: ["a/\u2068x\u2069"], name: "\u2068x\u2069", rows: [{ cells: ["\u2068INS2\u2069 רחוק"] }] }, new Set(["text", "cells"]));
  expect(got).toEqual({ text: "INS2 התרחק", ids: ["a/\u2068x\u2069"], name: "\u2068x\u2069", rows: [{ cells: ["INS2 רחוק"] }] });
  expect(drawn("INS2 התרחק")).toBe("\u2068INS2\u2069 התרחק");
});
test("the rule on every sentence the server says of four recordings (backend/tests/test_hebrew_whole.py), its marks taken out", () => {
  const bad: string[] = [];
  for (const x of said) {
    const out = latinHeld(x);
    if (out.replace(/[\u2066-\u2069]/g, "") !== x) bad.push(`changed: ${out}`);
    if (!/[\u0590-\u05ff]/.test(x)) continue;
    if (/[A-Za-z]/.test(out.replace(/[\u2066-\u2068][^\u2066-\u2069]*\u2069/g, " "))) bad.push(`a Latin word outside: ${out}`);
    for (const m of out.matchAll(/[\u2066-\u2068]([^\u2066-\u2069]*)\u2069/g)) if (/[\u0590-\u05ff]/.test(m[1]) && !/\.[A-Za-z]\w*$/.test(m[1]) || /^\s|\s$/.test(m[1])) bad.push(`more than the run: ${out}`);
  }
  expect(said.length).toBeGreaterThan(150);
  expect(bad).toEqual([]);
});
test("a sentence that ends is not one piece with the next number; a number and its unit are; a range reads from the left", () => {
  drawInHebrew(true);
  expect(drawn("שגיאת RMS 1.152. 11 מדרגות")).toBe("שגיאת \u2068RMS 1.152\u2069. 11 מדרגות");
  expect(drawn("ctrlSpeed: 11 מדרגות, INS2 3 פעמים, RMS 11.5 מ׳")).toBe("\u2068ctrlSpeed\u2069: 11 מדרגות, \u2068INS2\u2069 3 פעמים, \u2068RMS\u2069 11.5 מ׳");      // the count is the word's
  expect(drawn("עד -2.65 m/s² בשיא")).toBe("עד \u2066-2.65 m/s²\u2069 בשיא");
  expect(drawn("שגיאת 3D error כאן")).toBe("שגיאת \u20683D error\u2069 כאן");
  expect(drawn("נשאר (50.8 – 55.8) כך")).toBe("נשאר (\u206650.8 – 55.8\u2069) כך");
  expect(drawn("09:36:40 – 09:44:59.5")).toBe("\u206609:36:40 – 09:44:59.5\u2069");
  expect(drawnProps("td", { children: [1.5, "–", 3] }).children).toEqual(["\u20661.5–3\u2069", "", ""]);
  drawInHebrew(false);
  expect(drawn("1 – 2")).toBe("1 – 2");
});
test("what is copied off the page and pasted into what is kept: the app's own marks come off, a person's stay", () => {
  drawInHebrew(true);
  const line = drawn(translate("he", "relTabCompare", { frame: "NED", p: "INS7" })), plain = translate("he", "relTabCompare", { frame: "NED", p: "INS7" });
  expect(line).toMatch(MARKS); expect(undrawn(line)).toBe(plain);
  expect(undrawn(line.slice(0, line.indexOf("INS7") + 3))).toBe(plain.slice(0, plain.indexOf("INS7") + 3));         // half of a pair
  expect(undrawn("x \u2068nobody drew this\u2069")).toBe("x \u2068nobody drew this\u2069");
  const own = "a\u2068b\u2069.csv", said = drawn(translate("he", "csFiles", { files: nameIn(own) }));
  expect(undrawn(said)).toContain(own); expect(undrawn(own)).toBe(own);
  drawInHebrew(false);
});
