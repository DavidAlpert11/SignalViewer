import { describe, expect, it } from "vitest";
import type { DivergenceRequest, DivergenceResult, PartedSignal, RunInfo } from "./api";
import { aboutTime, canPart, firstPair, heatPos, heatRGB, inputsOf, keepShown, lineUpBack, lineUpBy, nextCols, PARTED_LONG_S, PARTED_RATE, partedDefaults, partedRequest, partedSeconds, shownAnswer, partedSummary, rankBlocks, refusalKey, scopeNames, shiftHelps,
  type DivergenceSettings, type RGB } from "./parted";
import { analysisTargets } from "./recordings";

/* IV5: Where did the runs part - the mode's logic with no screen: the defaults, the request, the ties, the heat scale. */

const sig = (run: string, name: string) => ({ id: `${run}/${name}`, name });
const run = (id: string, names: string[], extra: Partial<RunInfo> = {}) =>
  ({ id, name: `${id}.csv`, path: `/d/${id}.csv`, format: "csv", tag: id.toUpperCase(), signals: names.map((n) => sig(id, n)), ...extra }) as unknown as RunInfo;
const TWO = [run("a", ["x", "y", "k"]), run("b", ["x", "y", "k"])];
// one joined recording of two files, and nothing else
const JOINED = [run("f1", ["x"]), run("f2", ["x"]),
  { ...run("g", ["x"]), format: "group", group: { members: ["f1", "f2"], labels: ["f1", "f2"] } } as unknown as RunInfo];

describe("A and B", () => {
  it("two recordings: A the first, B the second, no set-up", () => {
    expect(partedDefaults(TWO)).toEqual({ a: ["a"], b: ["b"], align: "start", range: "whole", scope: "all", floor: 0 });
    expect(canPart(TWO)).toBe(true);
  });
  it("one joined recording of two files: its two files (a joined recording never stops a tool choosing one)", () => {
    const p = firstPair(analysisTargets(JOINED));
    expect(p?.map((t) => t.id)).toEqual(["f1", "f2"]);
    expect(partedDefaults(JOINED)?.a).toEqual(["f1"]);
  });
  it("a joined recording's parts with different names are not two runs (the sceptical pass); alike ones still pair", () => {
    const PARTS = [run("f1", ["sim.x", "sim.y"]), run("f2", ["ctrl.u", "ctrl.v"]),
      { ...run("g", ["sim.x"]), format: "group", group: { members: ["f1", "f2"], labels: ["f1", "f2"] } } as unknown as RunInfo];
    expect(canPart(PARTS)).toBe(false);
    expect(partedDefaults(PARTS)).toBeNull();
    expect(canPart(JOINED)).toBe(true);
  });
  it("an explicit link set: its files' first pair is the default", () => {
    const three = [...TWO, run("c", ["x"])];
    expect(partedDefaults(three, undefined, undefined, ["a", "c"])).toMatchObject({ a: ["a"], b: ["c"] });
    expect(partedDefaults(three, undefined, undefined, ["c"])).toMatchObject({ a: ["a"], b: ["b"] });     // one ticked: the first pair
  });
  it("one file: nothing to compare", () => {
    expect(canPart([TWO[0]])).toBe(false);
    expect(partedDefaults([TWO[0]])).toBeNull();
  });
  it("named A and B (IV4's two runs of one system) are kept, even reversed", () => {
    expect(partedDefaults(TWO, ["b"], ["a"])).toMatchObject({ a: ["b"], b: ["a"] });
    expect(partedDefaults(TWO, ["gone"], ["a"])).toMatchObject({ a: ["a"], b: ["b"] });   // a closed one: the defaults
  });
});

describe("the request", () => {
  const S: DivergenceSettings = { a: ["a"], b: ["b"], align: "start", range: "whole", scope: "all", floor: 0 };
  it("the whole run, every signal: the runs and the columns", () => {
    expect(partedRequest(S, [], 812.4)).toEqual({ runsA: ["a"], runsB: ["b"], align: "start", range: "whole", floor: 0, cols: 812 });
  });
  it("columns within the server's bounds", () => {
    expect((partedRequest(S, [], 9000) as { cols: number }).cols).toBe(4000);
  });
  it("a span, an event, a state, a scope, a sensitivity", () => {
    expect(partedRequest({ ...S, range: "span", t0: 1, t1: 2 }, [], 100)).toMatchObject({ range: "span", t0: 1, t1: 2 });
    expect(partedRequest({ ...S, range: "event", event: 5 }, [], 100)).toMatchObject({ range: "event", event: 5 });
    expect(partedRequest({ ...S, align: "state", state: "mode" }, [], 100)).toMatchObject({ align: "state", state: "mode" });
    expect(partedRequest({ ...S, scope: "tab" }, ["x"], 100)).toMatchObject({ signals: ["x"] });
    expect(partedRequest({ ...S, floor: 0.05 }, [], 100)).toMatchObject({ floor: 0.05 });
  });
  it("what to do first when it cannot be asked yet", () => {
    expect(partedRequest({ ...S, range: "span" }, [], 100)).toEqual({ why: "pvWhySpan" });
    expect(partedRequest({ ...S, range: "event" }, [], 100)).toEqual({ why: "pvWhyEvent" });
    expect(partedRequest({ ...S, align: "state" }, [], 100)).toEqual({ why: "pvWhyState" });
    expect(partedRequest({ ...S, scope: "tab" }, [], 100)).toEqual({ why: "pvWhyNoPlotted" });
    expect(partedRequest({ ...S, b: [] }, [], 100)).toEqual({ why: "pvWhyRuns" });
  });
  it("a scope's names: the plotted signals of A or B, by name, once", () => {
    const [A, B] = analysisTargets(TWO);
    expect(scopeNames(TWO, A, B, ["a/x", "b/x", "b/y", "c/z", "derived/q"])).toEqual(["x", "y"]);
  });
});

describe("IV10: lined up by the shift the answer found", () => {
  const S: DivergenceSettings = { a: ["a"], b: ["b"], align: "start", range: "whole", scope: "all", floor: 0 };
  const TS = { shift: -0.37, later: 0.37, uncertainty: 0.0006, signals: ["x", "y"], explains: "all" as const, partedWith: 0, partedWithout: 3 };
  it("Line up by asks align shift with the shift; Back returns to the lining up before", () => {
    const by = lineUpBy({ ...S, align: "auto", alignSignal: "x" }, TS);
    expect(by).toMatchObject({ align: "shift", shiftBy: -0.37, alignBefore: "auto", alignSignal: "x" });
    expect(partedRequest(by, [], 100)).toMatchObject({ align: "shift", shiftBy: -0.37 });
    expect(lineUpBy(by, { ...TS, shift: -0.4 })).toMatchObject({ shiftBy: -0.4, alignBefore: "auto" });     // Back still to auto
    const back = lineUpBack(by);
    expect(back).toEqual({ ...S, align: "auto", alignSignal: "x" });
    expect(lineUpBack({ ...S, align: "shift", shiftBy: 1 })).toEqual(S);                                  // a saved case: back to the start
  });
  it("a shift with no number cannot be asked; an older case (no shiftBy) asks as before", () => {
    expect(partedRequest({ ...S, align: "shift" }, [], 100)).toEqual({ why: "pvWhyShift" });
    expect(partedRequest(S, [], 100)).not.toHaveProperty("shiftBy");
  });
  it("offered only when fewer signals would part", () => {
    expect(shiftHelps(TS)).toBe(true);
    expect(shiftHelps({ ...TS, explains: "none", partedWith: 3, partedWithout: 2 })).toBe(false);
    expect(shiftHelps(undefined)).toBe(false);
  });
});

describe("the ranking's rows", () => {
  const r = (name: string, t: number, group?: number) => ({ name, t, group, idA: `a/${name}`, idB: `b/${name}` }) as PartedSignal;
  it("earliest first, a tie as one block", () => {
    const b = rankBlocks([r("flow", 4, 1), r("torque", 3, 0), r("speed", 3.66, 0), r("level", 6.3, 2), r("pressure", 5.66, 2)]);
    expect(b.map((x) => x.rows.map((y) => y.name))).toEqual([["torque", "speed"], ["flow"], ["pressure", "level"]]);
    expect([b[0].t0, b[0].t1]).toEqual([3, 3.66]);
  });
  it("a signal with no group is a block of its own", () => {
    expect(rankBlocks([r("a", 1), r("b", 1)]).length).toBe(2);
  });
});

describe("what differs in the inputs", () => {
  const base = { ranked: [], same: [], already: [], range: { kind: "whole", t0: 0, t1: 1, event: null, eventA: null },
    skipped: [{ name: "kt", skip: "constantDiffers", a: 0.05, b: 0.055 }, { name: "v", skip: "constant", a: 48, b: 48 }] } as unknown as DivergenceResult;
  it("the answer's own list when it has one (every common name's, whatever signals were asked)", () => {
    expect(inputsOf({ ...base, inputs: [{ name: "kt2", a: 1, b: 2 }] })).toEqual([{ name: "kt2", a: 1, b: 2 }]);
  });
  it("else the constants that differ among the left-out", () => {
    expect(inputsOf(base)).toEqual([{ name: "kt", a: 0.05, b: 0.055 }]);
    expect(partedSummary(base).inputs).toEqual([{ name: "kt", a: 0.05, b: 0.055 }]);
  });
});

describe("the heat map's colours", () => {
  const scale = { lo: 0.1, hi: 1000 };
  const bg: RGB = [255, 255, 255], muted: RGB = [100, 100, 100];
  const seq = new Uint8ClampedArray(256 * 3).map((_, i) => Math.floor(i / 3));   // grey ramp stand-in: index k -> k
  it("log scale: lo 0, the threshold where it sits, hi 1, above clipped; nothing below lo", () => {
    expect(heatPos(0.1, scale)).toBe(0);
    expect(heatPos(1, scale)).toBeCloseTo(0.25);
    expect(heatPos(1000, scale)).toBe(1);
    expect(heatPos(1e9, scale)).toBe(1);
    for (const v of [0, 0.05, null, undefined, NaN]) expect(heatPos(v as number, scale)).toBeNull();
  });
  it("background below lo, grey under the threshold, the sequential palette from 1 up (the colour turns at 1)", () => {
    expect(heatRGB(null, scale, bg, muted, seq)).toEqual(bg);
    expect(heatRGB(0.01, scale, bg, muted, seq)).toEqual(bg);
    const under = heatRGB(0.5, scale, bg, muted, seq);
    expect(under[0]).toBeLessThan(255); expect(under[0]).toBeGreaterThan(100);
    expect(heatRGB(1, scale, bg, muted, seq)).toEqual([0, 0, 0]);          // the palette's start
    expect(heatRGB(1000, scale, bg, muted, seq)).toEqual([255, 255, 255]);  // its end
    const a = heatRGB(10, scale, bg, muted, seq)[0], b = heatRGB(100, scale, bg, muted, seq)[0];
    expect(a).toBeLessThan(b);
  });
});

describe("the route's refusals in words", () => {
  it("each known 400 has its words; the unknown ones and 'no signal of the same name' are shown as they came", () => {
    expect(refusalKey("Lined up this way the runs do not overlap in time. Try another way of lining them up.")).toBe("pvErrNoOverlap");
    expect(refusalKey("The runs cannot be lined up on mode: one of them never enters the state B is in there.")).toBe("pvErrState");
    expect(refusalKey("The range is outside the time both runs cover.")).toBe("pvErrOutside");
    expect(refusalKey("The two runs have no signal of the same name.")).toBeNull();
    expect(refusalKey("something else")).toBeNull();
  });

  it("IV perf: a resize of a few pixels asks nothing again; a real one asks for its width", () => {
    expect(nextCols(0, 812.4)).toBe(812);                     // the first width
    expect(nextCols(812, 815)).toBe(812);                     // a jitter: the columns asked stay
    expect(nextCols(812, 808)).toBe(812);
    expect(nextCols(812, 830)).toBe(830);                     // a real change
    expect(nextCols(812, 9000)).toBe(4000);
  });
  it("IV perf: the answer on screen serves the same question at another width (the guided example's next step)", () => {
    const S: DivergenceSettings = { a: ["a"], b: ["b"], align: "start", range: "whole", scope: "all", floor: 0 };
    const q = partedRequest(S, [], 812) as DivergenceRequest;
    const res = { ranked: [] } as unknown as DivergenceResult;
    keepShown(q, res);
    expect(shownAnswer(partedRequest(S, [], 400) as DivergenceRequest)).toBe(res);
    expect(shownAnswer(partedRequest({ ...S, floor: 0.01 }, [], 812) as DivergenceRequest)).toBeNull();   // another question: asked
    keepShown(null);                                          // the screen closed
    expect(shownAnswer(q)).toBeNull();
  });
});


describe("IV perf: how long the first question takes, said before it starts", () => {
  const big = (n: number) => [run("a", ["x"], { samples: n }), run("b", ["x"], { samples: n / 2 })];
  const AB = (runs: RunInfo[]) => { const [A, B] = analysisTargets(runs); return [A, B] as const; };
  it("by the sizes: signals x the longer run's samples at the measured rate", () => {
    const runs = big(1_000_000);
    const [A, B] = AB(runs);
    expect(partedSeconds(runs, A, B, 300)).toBeCloseTo((300 * 1_000_000) / PARTED_RATE);
    expect(partedSeconds(runs, B, A, 300)).toBe(partedSeconds(runs, A, B, 300));
    // a joined recording counts all its files
    const joined = [run("f1", ["x"], { samples: 400 }), run("f2", ["x"], { samples: 600 }),
      { ...run("g", ["x"]), format: "group", group: { members: ["f1", "f2"], labels: ["f1", "f2"] }, samples: 0 } as unknown as RunInfo,
      run("c", ["x"], { samples: 10 })];
    const [G, C] = analysisTargets(joined);
    expect(partedSeconds(joined, G, C, 1, 1)).toBe(1000);
  });
  it("long from the threshold on - the number of signals alone does not decide", () => {
    const runs = big(1_000_000);
    const [A, B] = AB(runs);
    const n = Math.ceil((PARTED_LONG_S * PARTED_RATE) / 1_000_000);
    expect(partedSeconds(runs, A, B, n)).toBeGreaterThanOrEqual(PARTED_LONG_S);
    expect(partedSeconds(runs, A, B, n - 1)).toBeLessThan(PARTED_LONG_S);
    const short = big(10_000);
    const [a, b] = AB(short);
    expect(partedSeconds(short, a, b, 1000)).toBeLessThan(PARTED_LONG_S);      // 1000 signals of 10 000 samples: quick
  });
  it("said as a reader rounds it", () => {
    expect(aboutTime(31)).toEqual({ n: 30, unit: "s" });
    expect(aboutTime(4)).toEqual({ n: 10, unit: "s" });
    expect(aboutTime(89)).toEqual({ n: 90, unit: "s" });
    expect(aboutTime(120)).toEqual({ n: 2, unit: "min" });
    expect(aboutTime(400)).toEqual({ n: 7, unit: "min" });
  });
});
