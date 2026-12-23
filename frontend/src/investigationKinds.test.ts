// IV6: one registry of investigation kinds - each gives its settings, its identity, its view, its place on the plots,
// its report part and its template; a kind added here gets the case, saving, the list and the report by itself.
import { beforeEach, describe, expect, it } from "vitest";
import type { DivergenceResult, FirstChange, RunInfo } from "./api";
import { divergenceKind, kindOf, kinds, registerKind, stableKey, wcSignalIds, wcSnapshot, whatChangedKind, type CaseKind } from "./investigationKinds";
import { partedSnapshot } from "./parted";
import { caseAnswered, caseRef, templateOf } from "./cases";
import { useApp, type Case } from "./store";
import { reset, run } from "./test/fixtures";

const runs = [run("a", ["x", "y"]), run("b", ["x", "y"], { name: "run b.csv" })] as RunInfo[];
const snap = { at: 1, n: 1, top: [{ name: "x", t: 3 }] };
const caseOf = (kind: string, settings: Record<string, unknown>, extra: Partial<Case> = {}): Case =>
  ({ id: "c1", kind, name: "n", at: 0, settings, files: [{ id: "a", name: "a.csv" }, { id: "b", name: "run b.csv" }], snapshot: snap, ...extra });

beforeEach(() => reset(runs));

describe("the registry", () => {
  it("has What changed and Where they parted first", () => {
    expect(kinds().map((k) => k.id).slice(0, 2)).toEqual(["whatChanged", "divergence"]);
  });

  it("a kind added gets the case, the report part and the template with no other change", () => {
    let opened: unknown = null;
    const toy: CaseKind<{ run: string[]; k: number }> = {
      id: "toy", label: "csKindChanged",
      settings: (x) => ({ run: [], k: 1, ...(x as object) }) as { run: string[]; k: number },
      key: (s) => stableKey(["toy", s]), runIds: (s) => s.run, title: () => "Toy", where: (s) => `k ${s.k}`,
      open: (s, id) => { opened = { s, id }; }, place: () => null,
      reportRef: (s, _c, rs) => `toy ${rs.find((r) => r.id === s.run[0])?.name}`,
      template: (s) => ({ k: s.k }), needs: () => 1, apply: (tpl, picks) => ({ run: picks[0], k: Number(tpl.k) }),
      roles: (s) => [s.run], run: async (s) => ({ at: 2, n: 1, top: [{ name: "x", t: s.k }] }),
    };
    registerKind(toy);
    expect(kindOf("toy")).toBe(toy);
    const id = caseAnswered("toy", { run: ["a"], k: 2 }, snap)!;
    const c = useApp.getState().ws.cases!.find((x) => x.id === id)!;
    expect(c).toMatchObject({ kind: "toy", name: "Toy", files: [{ id: "a", name: "a.csv" }], snapshot: snap });
    expect(caseRef(c, runs)).toBe("toy a.csv");
    expect(templateOf(c)).toEqual({ name: "Toy", kind: "toy", settings: { k: 2 } });
    kindOf("toy")!.open(kindOf("toy")!.settings(c.settings), c.id);
    expect(opened).toEqual({ s: { run: ["a"], k: 2 }, id });
  });
});

describe("What changed", () => {
  it("completes what a case stored, and the key does not depend on the fields' order", () => {
    expect(whatChangedKind.settings({ a: 1, b: 2, rec: ["a"] })).toEqual({ a: 1, b: 2, rec: ["a"], scope: "file" });
    expect(whatChangedKind.key({ a: 1, b: 2, rec: ["a"], scope: "file" })).toBe(whatChangedKind.key({ scope: "file", rec: ["a"], b: 2, a: 1 }));
    expect(whatChangedKind.runIds({ a: 1, b: 2, rec: ["a"], scope: "file", cmp: ["b"] })).toEqual(["a", "b"]);
  });

  it("writes its report part as [[changed FILE | from, to, compare, state]]", () => {
    const s = { a: 2.0000001, b: 8, rec: ["a"], scope: "file" as const, cmp: ["b"], align: "state" as const, state: "Mode" };
    expect(whatChangedKind.reportRef(s, caseOf("whatChanged", s), runs)).toBe('changed a.csv | from 2, to 8, compare "run b.csv", state Mode');
    const tab = { a: 2, b: 8, rec: ["a"], scope: "tab" as const };
    expect(whatChangedKind.reportRef(tab, caseOf("whatChanged", tab, { snapshot: { ...snap, signals: ["x", "y"] } }), runs))
      .toBe("changed a.csv | from 2, to 8, signals x; y");
  });

  it("a template keeps the settings without the files, and needs a second recording only with a compare", () => {
    const s = { a: 2, b: 8, rec: ["a"], scope: "file" as const, cmp: ["b"], align: "start" as const };
    const tpl = whatChangedKind.template(s);
    expect(tpl).toEqual({ a: 2, b: 8, scope: "file", align: "start", withCompare: true });
    expect(whatChangedKind.needs(tpl)).toBe(2);
    expect(whatChangedKind.needs(whatChangedKind.template({ a: 2, b: 8, rec: ["a"], scope: "file" }))).toBe(1);
    expect(whatChangedKind.apply(tpl, [["c"], ["d"]])).toEqual({ a: 2, b: 8, scope: "file", align: "start", rec: ["c"], cmp: ["d"] });
  });

  it("is shown in the plots as its span", () => {
    expect(whatChangedKind.place({ a: 2, b: 8, rec: ["a"], scope: "file" }, caseOf("whatChanged", {}))).toEqual({ t1: 2, t2: 8 });
  });
});

describe("Where they parted", () => {
  const base = { a: ["a"], b: ["b"], align: "start" as const, range: "whole" as const, scope: "all" as const, floor: 0 };

  it("keeps a newer version's settings as they are (IV9's reference)", () => {
    const s = divergenceKind.settings({ a: ["a"], b: ["b"], reference: "b", range: "span", t0: 1, t1: 2 });
    expect(s).toMatchObject({ align: "start", scope: "all", floor: 0, reference: "b", range: "span", t0: 1, t1: 2 });
    expect(divergenceKind.template(s)).toMatchObject({ reference: "b" });
  });

  it("writes its report part as [[parted A B | options]] - only what is not the default", () => {
    expect(divergenceKind.reportRef(base, caseOf("divergence", base), runs)).toBe('parted a.csv "run b.csv"');
    const s = { ...base, align: "auto" as const, alignSignal: "x", range: "span" as const, t0: 2, t1: 8, floor: 0.02 };
    expect(divergenceKind.reportRef(s, caseOf("divergence", s), runs)).toBe('parted a.csv "run b.csv" | align auto x, from 2, to 8, ignore 2%');
    const ev = { ...base, align: "state" as const, state: "Mode", range: "event" as const, event: 30, scope: "tab" as const };
    expect(divergenceKind.reportRef(ev, caseOf("divergence", ev, { snapshot: { ...snap, signals: ["x"] } }), runs))
      .toBe('parted a.csv "run b.csv" | align state Mode, event 30, signals x');
  });

  it("a file not open is named as the case kept it", () => {
    const s = { ...base, b: ["gone"] };
    expect(divergenceKind.reportRef(s, caseOf("divergence", s, { files: [{ id: "gone", name: "old.csv" }] }), runs)).toBe("parted a.csv old.csv");
  });

  it("a template needs two recordings and fills them in order", () => {
    const tpl = divergenceKind.template({ ...base, floor: 0.1 });
    expect(tpl).toEqual({ align: "start", range: "whole", scope: "all", floor: 0.1 });
    expect(divergenceKind.needs(tpl)).toBe(2);
    expect(divergenceKind.apply(tpl, [["c"], ["d"]])).toEqual({ ...base, floor: 0.1, a: ["c"], b: ["d"] });
  });

  it("is shown in the plots at its span, its event, or else its first parting", () => {
    expect(divergenceKind.place({ ...base, range: "span", t0: 1, t1: 4 }, caseOf("divergence", {}))).toEqual({ t1: 1, t2: 4 });
    expect(divergenceKind.place({ ...base, range: "event", event: 7 }, caseOf("divergence", {}))).toEqual({ t1: 7, t2: null });
    expect(divergenceKind.place(base, caseOf("divergence", {}))).toEqual({ t1: 3, t2: null });
    expect(divergenceKind.place(base, caseOf("divergence", {}, { snapshot: undefined }))).toBeNull();
  });
});

describe("IV7b: the report part by tag, the call, What changed's named signals", () => {
  const tagged = [run("a", ["x", "y"], { tag: "A" }), run("b", ["x", "y"], { name: "run b.csv", tag: "B" })] as RunInfo[];
  const base = { a: ["a"], b: ["b"], align: "start" as const, range: "whole" as const, scope: "all" as const, floor: 0 };

  it("by tag, the same text runs on any new pair; a run with no tag keeps its name", () => {
    expect(divergenceKind.reportRef(base, caseOf("divergence", base), tagged, "tag")).toBe("parted A B");
    const s = { a: 2, b: 8, rec: ["b"], scope: "file" as const, cmp: ["a"] };
    expect(whatChangedKind.reportRef(s, caseOf("whatChanged", s), tagged, "tag")).toBe("changed B | from 2, to 8, compare A");
    expect(divergenceKind.reportRef(base, caseOf("divergence", base), runs, "tag")).toBe('parted a.csv "run b.csv"');
    expect(divergenceKind.roles(base)).toEqual([["a"], ["b"]]);
    expect(whatChangedKind.roles(s)).toEqual([["b"], ["a"]]);
  });

  it("What changed of the tab's signals writes the signals it named (its settings), else its snapshot's", () => {
    const s = { a: 2, b: 8, rec: ["a"], scope: "tab" as const, signals: ["y"] };
    expect(whatChangedKind.reportRef(s, caseOf("whatChanged", s, { snapshot: { ...snap, signals: ["x"] } }), runs)).toBe("changed a.csv | from 2, to 8, signals y");
  });

  it("wcSignalIds: the names in what is looked at, and the ones it has no more", () => {
    expect(wcSignalIds(runs, ["a"], ["y", "gone", "x"])).toEqual({ ids: ["a/y", "a/x"], missing: ["gone"] });
  });

  it("wcSnapshot: every signal that changed counted, the first ten by time with a sample period as uncertainty", () => {
    const it = (name: string, t: number, extra = {}) => ({ id: `a/${name}`, name, status: "changed", t, rate: 10, ...extra }) as unknown as FirstChange;
    const s = wcSnapshot([it("late", 5), it("early", 1), it("skipped", 0, { skip: "constant" }), it("ev", 0.5, { isEvent: true }),
      { id: "a/s", name: "s", status: "same" } as unknown as FirstChange], ["late", "early"]);
    expect(s.n).toBe(3);
    expect(s.top).toEqual([{ name: "early", t: 1, u: 0.1 }, { name: "late", t: 5, u: 0.1 }]);
    expect(s.signals).toEqual(["late", "early"]);
  });

  it("partedSnapshot keeps the brief account's lines and where to look first", () => {
    const sum = { at: 1, range: { kind: "whole" as const, t0: 0, t1: 10 }, ranked: [{ name: "x", t: 3, tUncertainty: 0 }], nRanked: 1, nSame: 0, nAlready: 0, inputs: [] };
    const r = { story: [{ t: 3, kind: "parted", signals: ["x"], brief: true }, { t: 4, kind: "jump", signals: ["y"], brief: true, tUncertainty: 0.1 },
      { t: 5, kind: "outside", signals: ["z"], brief: false }], lookFirst: { parted: { t: 3 } } } as unknown as DivergenceResult;
    const s = partedSnapshot(sum, base, [], r);
    expect(s.events).toEqual([{ kind: "parted", t: 3, signals: ["x"] }, { kind: "jump", t: 4, signals: ["y"], u: 0.1 }]);
    expect((s.detail as { lookFirst: unknown }).lookFirst).toEqual({ parted: { t: 3 } });
    expect(partedSnapshot(sum, base, []).events).toBeUndefined();          // an answer with no account: none kept
  });
});

// US-1: "How to reproduce" printed the Create panel's whole form for one subtraction
describe("a made signal's parameters in the report", () => {
  it("only those its operation reads; the backend's defaults are not said", async () => {
    const { nameValues, recipeParams } = await import("./investigation");
    const form = { seconds: 1, cutoff: 10, alignment: "linear", gain: 1, bias: 0, expr: "x * 8", shift: 0.1, f1: 1, f2: 10, rad: false, hold: true };
    expect(nameValues(recipeParams("sub", form))).toBe("");
    expect(nameValues(recipeParams("lowpass", { ...form, sampling: "time" }))).toBe("cutoff=10");
    expect(nameValues(recipeParams("affine", form))).toBe("gain=1, bias=0");
    expect(nameValues(recipeParams("sub", { ...form, alignment: "previous", group: "g" }))).toBe("alignment=previous, group=g");
    expect(nameValues(recipeParams("somethingNew", { cutoff: 3 }))).toBe("cutoff=3");
  });
});
