import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { foretoldSaid, jumpsSaid, movesSaid, promiseSaid, widened, withinSaid } from "./knownSaid";
import type { LoopProgress, Study } from "./studyTypes";

const t: TFn = (k, v) => translate("en", k, v);
const plain = (s: string) => s.replace(/[\u2066-\u2069]/g, "");
const loop = (over: object, point: object = {}) => ({ running: false, best: { values: { x: 9 }, score: 1 }, points: [{ round: 1, runs: 4, best: 1, gap_pct: null, ...point }], ...over }) as unknown as LoopProgress;

describe("what the engine knows (RES-1 C)", () => {
  it("says the best is outside what is typed now, and from where the search goes on", () => {
    expect(plain(withinSaid(t, "en", loop({}, { within: { values: { x: 4 }, best: 2 } })))).toBe("The best (x 9) lies outside what is typed now; the search goes on from x 4.");
    expect(plain(withinSaid(t, "en", loop({}, { within: null })))).toContain("none inside meets the limits");
    expect(withinSaid(t, "en", loop({}))).toBe("");
  });
  it("says that results jump", () => {
    expect(jumpsSaid(t, loop({}, { jumps: 0.3 }))).toContain("results that jump");
    expect(jumpsSaid(t, loop({}))).toBe("");
  });
  it("says what moves what and how well it is foretold", () => {
    const p = loop({ estimates: { moves: [{ limit: "temp <= 80", by: [{ name: "power", part: 0.66 }, { name: "cool", part: 0.27 }] }], foretold: [{ of: "temp <= 80", share: 0.9 }, { of: "#goal", share: 0.2 }], promise: 0.0016 } });
    expect(plain(movesSaid(t, "en", p)[0])).toBe("temp <= 80 is moved mostly by power (66 %) and cool (27 %).");
    expect(plain(foretoldSaid(t, p, "rise"))).toBe("Predictions are reliable for: temp <= 80. Not for: rise.");
    const of = (...x: [string, number][]) => plain(foretoldSaid(t, loop({ estimates: { moves: [], foretold: x.map(([a, share]) => ({ of: a, share })), promise: null } }), "rise"));
    expect(of(["#goal", 0.6])).toBe("Predictions are reliable for: rise (fairly).");
    expect(of(["#goal", 0.1])).toBe("Predictions are not reliable yet for: rise.");
    expect(promiseSaid(t, "en", p)).toBe("one more round is expected to better the goal by less than 0.2 % of its range");
    expect(promiseSaid(t, "en", loop({ estimates: { moves: [], foretold: [], promise: 0.4 } }))).toBe("");
  });
  it("widens a range or a list to hold the best, and says when there is nothing to widen", () => {
    const s = { version: 1, shared: [{ name: "x" }], tables: [{ id: "t", roles: { x: "param" } }], search: { params: { x: { text: "0:1:5" } } } } as unknown as Study;
    expect(widened(s, { x: 9 })!.search!.params.x.text).toBe("0:1:9");
    expect(widened(s, { x: 3 })).toBeNull();
  });
});
