/* Hebrew names beside their own numbers, and what a report says of a file: its name, never its folder. */
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { drawInHebrew, drawn } from "../i18n/drawn";
import { withoutFolder } from "./journal";
import { calledInOrder, setInOrder } from "./naming";
import { fmtValue } from "./scales";
import { goalWords } from "./goodWords";
import { translate, type TFn } from "../i18n";

const plain = (x: string) => x.replace(/[\u2060-\u2069]/g, "");
beforeAll(() => drawInHebrew(true));
afterAll(() => drawInHebrew(false));
describe("a list of names and values in its own direction", () => {
  it("Hebrew names: from the right, each with its number in a piece of its own", () => {
    const kept = calledInOrder({ "עובי (µm)": 90, "לחץ (MPa)": 200, "תוסף": "FEC" }), x = drawn(kept);
    expect(kept).toBe(plain(x));
    expect(x.startsWith("\u2067") && x.endsWith("\u2069")).toBe(true);
    expect(x).toContain("\u2068עובי (µm)\u2069 \u206890\u2069");
    expect(plain(x)).toBe("עובי (µm) 90, לחץ (MPa) 200, תוסף FEC");
    expect(drawn(setInOrder("עובי (µm) 90, לחץ (MPa) = 200 (sup_A)"))).toBe("\u2067\u2068עובי (µm)\u2069 \u206890\u2069, \u2068לחץ (MPa)\u2069 \u2068200 (sup_A)\u2069\u2069");
  });
  it("Latin names stay as they were", () => {
    expect(drawn(calledInOrder({ Kp: 2, Ki: 0.32 }, "design_A.csv"))).toBe("\u2066Kp 2, Ki 0.32 (design_A)\u2069");
    expect(drawn(setInOrder("a 1, b 2"))).toBe("\u2066a 1, b 2\u2069");
  });
});
describe("a small number in a Hebrew page", () => {
  const was = globalThis.document;
  afterEach(() => { Object.defineProperty(globalThis, "document", { value: was, configurable: true }); });
  it("is one piece that never breaks inside", () => {
    expect(fmtValue(4.22e-6)).toBe("4.22e-6");
    Object.defineProperty(globalThis, "document", { value: { documentElement: { dir: "rtl" } }, configurable: true });
    expect(fmtValue(4.22e-6)).toBe("4.22e-6");                      // (what is copied is a number)
    expect(drawn(fmtValue(4.22e-6))).toBe("\u20664.22e-\u20606\u2069");
  });
});
it("a sentence nobody said the form of: a small number stays whole", () => {
  expect(drawn("הערך 4.22e-6 נמוך")).toBe("הערך \u20684.22e-6\u2069 נמוך");
});
it("said again and again, a list has one form", () => {
  const forms = [1, 2, 3].map(() => drawn(setInOrder("עובי 90, לחץ 200")));
  expect(new Set(forms).size).toBe(1);
});
it("a report's journal names a file without its folder", () => {
  expect(withoutFolder({ at: "", kind: "report", args: { path: "/home/someone/out/rep1.html" } }).args.path).toBe("rep1.html");
  expect(withoutFolder({ at: "", kind: "report", args: { path: "C:\\Users\\x\\rep2.html" } }).args.path).toBe("rep2.html");
});
it("the goal in words begins with a column's Latin name, and is a Hebrew line all the same", () => {
  const t: TFn = (k, v) => translate("he", k, v);
  const say = goalWords(t, { temp: { "<=": 80 } }, [{ column: "time", direction: "min", weight: 1 }, { column: "cost", direction: "min", weight: 1 }], {});
  expect(plain(say)).toBe("time כמה שיותר קטן (50%); cost כמה שיותר קטן (50%); temp לכל היותר 80");
  const line = drawn(t("ecGoodSay", { g: say }));
  expect(line).toMatch(/^טוב: \u2067\u2066time\u2069 כמה/);
  expect(goalWords((k, v) => translate("en", k, v), { temp: { "<=": 80 } }, [], {})).toBe("temp at most 80");
});
