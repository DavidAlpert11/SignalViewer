// WCH-1: what changed, in words (changeSaid.ts)
import { expect, test } from "vitest";
import { changeSign, changeSize, changeWord } from "./changeSaid";
import { en as words } from "./i18n/investigate";

const en = words as Record<string, string>;
const t = ((k: string, p?: Record<string, string | number>) => (en[k] ?? k).replace(/\{(\w+)\}/g, (_, n: string) => String(p?.[n] ?? ""))) as never;
const say = (x: Parameters<typeof changeWord>[1]) => [changeSign(x), changeWord(t, x), changeSize(t, "en", x).replace(/[\u2066-\u2069]/g, "")].join(" ").trim();

test("each kind of change in its own words", () => {
  expect(say({ kind: "level", up: true, strength: 22.9 })).toBe("↑ rose 23×");
  expect(say({ kind: "slope", up: true, strength: 77, slopes: [2, 5] })).toBe("↑ climbs faster 77×");
  expect(say({ kind: "slope", up: true, strength: 77, slopes: [-2, -1] })).toBe("↑ falls slower 77×");
  expect(say({ kind: "slope", up: false, strength: 77, slopes: [2, -1] })).toBe("↓ turned back 77×");
  expect(say({ kind: "scatter", up: true, strength: 9, times: 2.09 })).toBe("≈ shakes more 2.1×");
  expect(say({ kind: "frozen", up: false, strength: 1000, seconds: 2.7 })).toBe("– froze still for 2.7 s");
  expect(say({ kind: "cycle", up: false, strength: 12 })).toBe("↓ left its regular motion 12×");
});

test("no noise before: no times its noise; an older server's answer is as it was", () => {
  expect(say({ kind: "level", up: true, strength: 5, of: "steps" })).toBe("↑ rose");
  expect(say({ up: false, strength: 1e14 })).toBe("↓ fell 1,000×");
});
