import { beforeAll, describe, expect, it } from "vitest";
import { loadLang } from "./i18n";
import { answerOf, navFirst, runLineOn } from "./runAnswer";
import type { ChainElement, ChainResult, RunAnswer } from "./api";
import type { CheckStep } from "./store/model";

const plain = (s: string) => s.replace(/[\u2066-\u2069]/g, "");
const el = (label: string, status: ChainElement["status"], text = ""): ChainElement => ({ element: label, label, status, text, why: [], ids: [] });
const nav = (over: Partial<RunAnswer["nav"][number]> = {}) => ({ name: "ins", max: 25.92, t: 199.9, usual: 0.8, end: 1.4, seconds: 1.14, times: 7.36, stands: true, ...over });
const said = { head: "ins was off by up to 26 m, at 200 s.", lead: "The gap of ins: 1.1 s of flight, 7 × the usual error of gps.", against: "Compared with 6dof, the truth.", leads: true, short: "ins was off by up to 26 m, at 200 s" };
const ch = (a: Partial<RunAnswer>, stages: ChainResult["stages"] = {}) => ({ stages, answer: { ref: "6dof", kind: "truth", choices: [], said: a.nav?.length ? said : null, end: null, nav: [], gnss: { name: "gps", m: 3.5, lag: 0.25 }, waypoint: null, ...a } }) as unknown as ChainResult;
const HAVE: CheckStep[] = ["map", "navigation", "sensors", "guidance", "control", "sixdof"];
const map = (c: ChainResult, have = HAVE) => { const a = answerOf(c, "map", have, "en")!; return { ...a, head: plain(a.head), lead: plain(a.lead) }; };

describe("WA-6: the bottom line of a run", () => {
  beforeAll(() => loadLang("he"));

  it("how it ended and how far the navigation went; the gap in the terms of the situation; navigation next", () => {
    const a = map(ch({ end: { d: 12, t: 240, closing: true, rate: -19 }, nav: [nav()], waypoint: { k: 3, d: 150, t: 139.9, believed: 2.5 } }));
    expect(a.head).toBe("The recording ends 12 m from the target, still closing. ins was off by up to 26 m, at 200 s.");
    expect(a.lead).toBe("Guidance took waypoint 3 for reached (2.5 m) when it was 150 m away. The gap of ins: 1.1 s of flight, 7 × the usual error of gps. Compared with 6dof, the truth.");
    expect(a.next).toBe("navigation");
  });
  it("the server's own front: the report's first screen and the line over the map say the same", () => {
    const front = { end: "The recording ends 12 m from the target, still closing.", lines: ["Waypoint 3 was passed 150 m away, at 139.9 s.", "ins was off by up to 25.8 m, at 199.9 s."], more: 4,
      short: "Waypoint 3 was passed 150 m away, at 139.9 s", against: "Compared with 6dof, the truth." };
    const a = map(ch({ nav: [nav()], front }));
    expect(a.head).toBe("The recording ends 12 m from the target, still closing. Waypoint 3 was passed 150 m away, at 139.9 s.");
    expect(a.lead).toBe("ins was off by up to 25.8 m, at 199.9 s. Compared with 6dof, the truth.");
    expect([a.short, a.next]).toEqual(["Waypoint 3 was passed 150 m away, at 139.9 s", "navigation"]);
    // a site beside the recording is in the list already: the page puts nothing of its own before the first item
    const site = map(ch({ nav: [nav()], front }, { mission: { status: "error", elements: [el("mast", "error", "nearest 1.2 m; less than 3 m")] } }));
    expect(site.short).toBe(a.short);
    // nothing in the list: the server's short line, not the navigation's own
    expect(map(ch({ nav: [nav()], front: { ...front, end: "", lines: [], more: 0, short: "" } })).short).toBe("");
  });
  it("a navigation within its GNSS's usual error: on to guidance; no GNSS known: against what is usual in the run", () => {
    const near = ch({ nav: [nav({ max: 1.5, times: 0.5, seconds: 0.08 })] });
    expect(navFirst(near)).toBe(false);
    expect(map(near).next).toBe("guidance");
    expect(navFirst(ch({ gnss: null, nav: [nav({ times: null, max: 26, usual: 0.8 })] }))).toBe(true);
    expect(navFirst(ch({ gnss: null, nav: [nav({ times: null, max: 26, usual: 12 })] }))).toBe(false);
  });
  it("a real flight is compared with its GNSS: only a gap beyond what is usual between them sends to the navigation", () => {
    const c = (stands: boolean) => ch({ ref: "gps", kind: "gnss", gnss: null, nav: [nav({ stands })] });
    expect([map(c(true)).next, map(c(false)).next]).toEqual(["navigation", "guidance"]);
  });
  it("nothing to compare with: said in the largest text, also after how it ended", () => {
    const none = { head: "Nothing to compare the navigation with: its error was not checked.", lead: "", against: "The recording has no truth and no GNSS receiver.", leads: false, short: "" };
    const a = map(ch({ ref: null, kind: "none", nav: [], said: none, end: { d: 12, t: 240, closing: true, rate: -19 } }));
    expect(a.head).toBe("The recording ends 12 m from the target, still closing. Nothing to compare the navigation with: its error was not checked.");
    expect([a.lead, a.next]).toEqual(["The recording has no truth and no GNSS receiver.", "guidance"]);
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
    expect(answerOf(c, "sixdof", HAVE, "en")).toEqual({ head: "Nothing is off in this step (1 check).", lead: "", short: "", next: null });
  });
  it("one short line: the largest finding alone, in the server's words; nothing found - nothing", () => {
    const wp = { k: 3, d: 150, t: 139.9, believed: 2.5 }, quiet = { ...said, leads: false, short: "" };
    const off = { control: { status: "error", elements: [el("ctrl.q", "error", "off its command for 9.8 s; largest 8 at 161 s")] } } as ChainResult["stages"];
    const short = (c: ChainResult, step: CheckStep = "map") => plain(answerOf(c, step, HAVE, "en")!.short);
    expect(short(ch({ nav: [nav()], waypoint: wp }))).toBe("ins was off by up to 26 m, at 200 s");
    expect(short(ch({ nav: [nav()], said: quiet, waypoint: wp }))).toBe("Guidance took waypoint 3 for reached (2.5 m) when it was 150 m away");
    expect(short(ch({ nav: [nav()], said: quiet }, off))).toBe("ctrl.q: off its command for 9.8 s");
    expect(short(ch({ nav: [nav()], said: quiet }))).toBe("");
    expect(short(ch({}, off), "control")).toBe("ctrl.q: off its command for 9.8 s");
  });
  it("the line of a tab: what was pressed on it, else Settings; a tab no check made has none until asked for", () => {
    expect([runLineOn({ check: "map" }, "short"), runLineOn({ check: "map" }, "none"), runLineOn({}, "full")]).toEqual([true, false, false]);
    expect([runLineOn({ check: "map", runLine: "hidden" }, "full"), runLineOn({ runLine: "shown" }, "none")]).toEqual([false, true]);
  });
  it("in Hebrew too", () => {
    expect(plain(answerOf(ch({ end: { d: 12, t: 240, closing: true, rate: -19 } }), "map", HAVE, "he")!.head)).toBe("ההקלטה נגמרת 12 מ׳ מהמטרה, עדיין מתקרבת.");
  });
});
