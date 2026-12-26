import { beforeEach, describe, expect, it, vi } from "vitest";

// the backend is never reached here: every call waits forever (the answers are not what is tested)
const reads: unknown[] = [];
let broken = false;
vi.mock("../api", () => ({ call: (url: string, body: { id: string; path: string; read: object }) => {
  if (!url.endsWith("/read-as")) return new Promise(() => { /* never */ });
  reads.push(body.read);
  if (broken) return Promise.reject(new Error("gone"));
  return Promise.resolve({ id: body.id, path: body.path, rows: 40, head: [], seconds: 0, summary: {}, columns: [
    { name: "kp", kind: "number", role: "param", scale: "linear", distinct: 4, missing: 0 }, { name: "err", kind: "number", role: "output", scale: "linear", distinct: 40, missing: 0 }],
    recipe: { path: body.path, ...(Object.keys(body.read).length ? { read: body.read } : {}) } });
} }));

const { emptyQuestion, emptyView } = await import("./model");
const { emptyCommon, useSweeps } = await import("./state");
const { applyStudyTable, editStudy, redoStudy, undoStudy, useStudyPanel } = await import("./studyStore");
type TableStudy = import("./state").Study;

function table(id: string): TableStudy {
  const columns = [
    { name: "kp", kind: "number", role: "param", scale: "linear", guessRole: "param", guessScale: "linear", distinct: 4, missing: 0 },
    { name: "err", kind: "number", role: "output", scale: "linear", guessRole: "output", guessScale: "linear", distinct: 40, missing: 0 },
  ];
  return {
    tableId: id, path: `/x/${id}.csv`, name: id, rows: 40, seconds: 0, columns, head: [], summary: {} as never,
    question: emptyQuestion(), view: emptyView(), answer: null, evaluating: false, evalError: "", changed: false, offer: null,
    sources: [], merged: [], history: { past: [], future: [], kind: "", at: 0 }, log: [], iterations: [],
    tables: [], use: 0, shown: 0, picked: [],
  } as unknown as TableStudy;
}

const goal = () => useSweeps.getState().studies[useSweeps.getState().active].question.goal;
const setupName = () => useStudyPanel.getState().study?.name;

beforeEach(() => {
  useSweeps.setState({ studies: [table("A"), table("B")], active: 0, undoOrder: [], redoOrder: [],
    common: { ...emptyCommon(), open: true, study: { version: 1, name: "s0", tables: [] } } });
});

describe("one Undo for the area (C4)", () => {
  it("undoes a set-up edit and a goal edit in the order they were made, and redoes them", () => {
    editStudy((s) => ({ ...s, name: "s1" }));                                         // the study file (Set up)
    useSweeps.getState().updateGoal({ optimize: [{ column: "err", direction: "min", weight: 1 }] });   // a table's goal
    expect(setupName()).toBe("s1");
    expect(goal()).toEqual({ column: "err", direction: "min" });
    expect(useSweeps.getState().undoOrder).toEqual(["setup", "t:A"]);

    undoStudy();
    expect(goal()).toBeNull();
    expect(setupName()).toBe("s1");
    undoStudy();
    expect(setupName()).toBe("s0");
    redoStudy();
    expect(setupName()).toBe("s1");
    expect(goal()).toBeNull();
    redoStudy();
    expect(goal()).toEqual({ column: "err", direction: "min" });
  });

  it("a table's edits made around a set-up edit are two steps, not one (no merging across it)", () => {
    const st = useSweeps.getState();
    st.updateGoal({ optimize: [{ column: "err", direction: "min", weight: 1 }] });
    editStudy((s) => ({ ...s, name: "s1" }));
    useSweeps.getState().updateGoal({ optimize: [{ column: "err", direction: "max", weight: 1 }] });   // within the merge time
    expect(useSweeps.getState().undoOrder).toEqual(["t:A", "setup", "t:A"]);
    undoStudy();
    expect(goal()).toEqual({ column: "err", direction: "min" });
    undoStudy();
    expect(setupName()).toBe("s0");
    undoStudy();
    expect(goal()).toBeNull();
  });

  it("the step of another table shows that table, and a new edit clears Redo", () => {
    useSweeps.getState().updateGoal({ optimize: [{ column: "err", direction: "min", weight: 1 }] });
    useSweeps.setState({ active: 1 });
    editStudy((s) => ({ ...s, name: "s1" }));
    undoStudy();
    undoStudy();
    expect(useSweeps.getState().active).toBe(0);
    expect(goal()).toBeNull();
    expect(useSweeps.getState().redoOrder).toEqual(["setup", "t:A"]);
    editStudy((s) => ({ ...s, name: "s2" }));
    expect(useSweeps.getState().redoOrder).toEqual([]);
    redoStudy();
    expect(goal()).toBeNull();
  });

  it("the study file's state is a view on the one store (old tests read __svStudy)", () => {
    editStudy((s) => ({ ...s, name: "s1" }));
    expect(useSweeps.getState().common.study?.name).toBe("s1");
    useStudyPanel.setState({ pinned: "3" });
    expect(useSweeps.getState().common.pinned).toBe("3");
    const view = (window as unknown as { __svStudy: { state: () => { pinned: string } } }).__svStudy;
    expect(view.state().pinned).toBe("3");
  });
});

describe("a study table's file opened in the area is that table (C11)", () => {
  it("its goal edited there is the study table's, and the one Undo gives back the study's own words", () => {
    const spec = { id: "T1", name: "A", paths: ["/x/A.csv"], roles: { err: "output" as const }, constraints: ["err < 5 and err > 0"],
      objective: { expr: "err", sense: "min" as const }, aggregate: "worst" as const };
    useSweeps.setState({ common: { ...emptyCommon(), open: true, study: { version: 1, name: "s0", tables: [spec] } } });
    applyStudyTable(0, "T1");
    const st = () => useStudyPanel.getState().study!.tables[0];
    expect(st().constraints).toEqual(["err < 5 and err > 0"]);                          // opening is no edit
    expect(useSweeps.getState().undoOrder).toEqual([]);
    useSweeps.getState().updateGoal({ optimize: [{ column: "err", direction: "max", weight: 1 }] });
    expect(st().objective).toEqual({ expr: "err", sense: "max" });                        // the study follows
    expect(useSweeps.getState().undoOrder).toEqual(["t:A"]);                              // one step, the table's
    undoStudy();
    expect(st()).toEqual(spec);                                                           // both back, as written
    redoStudy();
    expect(st().objective).toEqual({ expr: "err", sense: "max" });
  });

  it("what is changed in the study's own Columns is a line of its table's journal, and so is a choice (U8)", () => {
    const spec = { id: "T1", name: "A", paths: ["/x/A.csv"], roles: { err: "output" as const }, constraints: ["err < 5"], objective: { expr: "err", sense: "min" as const }, aggregate: "worst" as const };
    useSweeps.setState({ common: { ...emptyCommon(), open: true, study: { version: 1, name: "s0", tables: [spec] } } });
    applyStudyTable(0, "T1");
    const log = () => useSweeps.getState().studies[0].log;
    expect(log()).toEqual([]);                                                             // opened: nothing was done yet
    editStudy((s) => { s.tables[0].constraints = ["err < 4"]; return s; });
    expect(log().map((e) => e.kind)).toEqual(["goal"]);
    expect(log()[0].args.text).toBe("err < 4 · ↓err");
    editStudy((s) => ({ ...s, chosen: { set: { kp: 2 }, why: "calmer" } }) as never);
    expect(log().at(-1)).toMatchObject({ kind: "choose", args: { list: "kp 2", why: "calmer" } });
    undoStudy();
    expect(log().at(-1)?.args.list).toBe("-");
  });
});

describe("a reading changed by hand is a step of its own", () => {
  const readNow = () => (useSweeps.getState().studies[0].tables[0].recipe as { read?: object }).read;
  const limit = () => useSweeps.getState().studies[0].question.goal?.column ?? null;
  const settled = () => new Promise((r) => setTimeout(r, 5));
  beforeEach(() => {
    broken = false; reads.length = 0;
    const s = table("A");
    s.tables = [{ id: "A", name: "A", recipe: { path: "/x/A.csv" }, opened: { id: "A" } as never, merged: false }];
    useSweeps.setState({ studies: [s], active: 0, undoOrder: [], redoOrder: [] });
  });
  it("Undo right after it takes the reading back, and leaves the goal set before it", async () => {
    useSweeps.getState().updateGoal({ optimize: [{ column: "err", direction: "min", weight: 1 }] });
    await useSweeps.getState().readAs("/x/A.csv", { decimal: "," });
    expect(readNow()).toEqual({ decimal: "," });
    useSweeps.getState().undo();
    useSweeps.getState().undo();                           // pressed twice: the second waits for the file
    expect(limit()).toBe("err");
    await settled();
    expect([readNow(), limit(), reads]).toEqual([undefined, null, [{ decimal: "," }, {}]]);
    useSweeps.getState().redo();
    useSweeps.getState().redo();
    await settled();
    expect([readNow(), limit()]).toEqual([{ decimal: "," }, "err"]);
  });
  it("a file that cannot be read again changes nothing, and Undo is still there", async () => {
    await useSweeps.getState().readAs("/x/A.csv", { decimal: "," });
    broken = true;
    useSweeps.getState().undo();
    await settled();
    expect([readNow(), useSweeps.getState().undoOrder.length, useSweeps.getState().redoOrder.length, useSweeps.getState().studies[0].history.past.length]).toEqual([{ decimal: "," }, 1, 0, 1]);
  });
});
