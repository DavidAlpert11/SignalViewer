import { beforeAll, describe, expect, it } from "vitest";
import { loadLang } from "./i18n";
import { answerOf, navFirst } from "./runAnswer";
import type { ChainElement, ChainResult, RunAnswer } from "./api";
import type { CheckStep } from "./store/model";

const plain = (s: string) => s.replace(/[\u2066-\u2069]/g, "");
const el = (label: string, status: ChainElement["status"], text = ""): ChainElement => ({ element: label, label, status, text, why: [], ids: [] });
const nav = (over: Partial<RunAnswer["nav"][number]> = {}) => ({ name: "ins", max: 25.92, t: 199.9, usual: 0.8, end: 1.4, seconds: 1.14, times: 7.36, ...over });
const ch = (a: Partial<RunAnswer>, stages: ChainResult["stages"] = {}) => ({ stages, answer: { ref: "6dof", truth: true, end: null, nav: [], gnss: { name: "gps", m: 3.5, lag: 0.25 }, waypoint: null, ...a } }) as unknown as ChainResult;
const HAVE: CheckStep[] = ["map", "navigation", "sensors", "guidance", "control", "sixdof"];
const map = (c: ChainResult, have = HAVE) => { const a = answerOf(c, "map", have, "en")!; return { ...a, head: plain(a.head), lead: plain(a.lead) }; };

describe("WA-6: the bottom line of a run", () => {
  beforeAll(() => loadLang("he"));

  it("how it ended and how far the navigation went; the gap in the terms of the situation; navigation next", () => {
    const a = map(ch({ end: { d: 12, t: 240, closing: true, rate: -19 }, nav: [nav()], waypoint: { k: 3, d: 150, t: 139.9, believed: 2.5 } }));
    expect(a.head).toBe("The recording ends 12 m from the target, still closing. ins was off by up to 26 m, at 200 s.");
    expect(a.lead).toBe("Guidance took waypoint 3 for reached (2.5 m) when it was 150 m away. The gap of ins: 1.1 s of flight, 7 × the usual error of gps.");
    expect(a.next).toBe("navigation");
  });
  it("a navigation within its GNSS's usual error: on to guidance; no GNSS known: against what is usual in the run", () => {
    const near = ch({ nav: [nav({ max: 1.5, times: 0.5, seconds: 0.08 })] });
    expect(navFirst(near)).toBe(false);
    expect(map(near).next).toBe("guidance");
    expect(navFirst(ch({ gnss: null, nav: [nav({ times: null, max: 26, usual: 0.8 })] }))).toBe(true);
    expect(navFirst(ch({ gnss: null, nav: [nav({ times: null, max: 26, usual: 12 })] }))).toBe(false);
  });
  it("a real flight is measured against its GNSS, and that is said to be no truth", () => {
    expect(map(ch({ ref: "gps", truth: false, gnss: null, nav: [nav({ times: null })] })).lead).toContain("Measured against gps, which is not the truth itself.");
  });
  it("nothing known: no line; the step's tab is not there: the one after it", () => {
    expect(answerOf(ch({}), "map", HAVE, "en")).toBeNull();
    expect(map(ch({ nav: [nav()] }), ["map", "control", "sixdof"]).next).toBe("control");
  });
  it("a stage: its worst element in front, the others named; all well is said with what was checked", () => {
    const c = ch({}, { control: { status: "error", elements: [el("ctrl.p", "ok"), el("ctrl.roll", "limit", "slow"), el("ctrl.q", "error", "off its command for 9.8 s; largest 8 at 161 s; third")] },
      sixdof: { status: "ok", elements: [el("6dof", "ok"), el("x", "none")] } });
    const a = answerOf(c, "control", HAVE, "en")!;
    expect([plain(a.head), plain(a.lead), a.next]).toEqual(["ctrl.q: off its command for 9.8 s", "largest 8 at 161 s. One more is off: ctrl.roll.", "sixdof"]);
    expect(answerOf(c, "sixdof", HAVE, "en")).toEqual({ head: "Nothing is off in this step (1 check).", lead: "", next: null });
  });
  it("in Hebrew too", () => {
    expect(plain(answerOf(ch({ nav: [nav()] }), "map", HAVE, "he")!.head)).toBe("ins סטה עד 26 מ׳, בשנייה 200.");
  });
});
