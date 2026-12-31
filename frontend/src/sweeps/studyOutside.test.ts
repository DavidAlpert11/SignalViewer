import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Study as StudyFile } from "./studyTypes";

/* the server, as far as these need it: the file it holds, and what each call answers */
const server: { file: StudyFile; stamp: number; answers: Record<string, (body: Record<string, unknown>) => unknown>; asked: string[] } = { file: null as never, stamp: 1, answers: {}, asked: [] };
vi.mock("../api", async (real) => ({ ...(await real<object>()), call: async (url: string, body?: Record<string, unknown>) => {
  const at = url.split("?")[0];
  server.asked.push(at);
  if (server.answers[at]) return server.answers[at](body ?? {});
  if (at === "/api/sweeps/study/open") return { path: body!.study_path, study: structuredClone(server.file), stamp: String(server.stamp) };
  if (at === "/api/sweeps/study/changed") return { stamp: String(server.stamp), changed: !url.endsWith(`stamp=${server.stamp}`), missing: false };
  if (at === "/api/sweeps/loop/progress") return { points: [], running: false, runner: null };
  if (at === "/api/sweeps/common") return { rows: [], counts: { values: 0, feasible: 0 } };
  if (at === "/api/sweeps/study/tables") return { tables: [], history: [] };
  if (at === "/api/sweeps/whole-table") throw new Error("no rounds on the disk");
  return new Promise(() => { /* not what is tested */ });
} }));

const { emptyQuestion, emptyView } = await import("./model");
const { emptyCommon, useSweeps } = await import("./state");
const S = await import("./studyStore");
type TableStudy = import("./state").Study;

const col = (name: string, role: string, kind = "number") => ({ name, kind, role, scale: "linear", guessRole: role, guessScale: "linear", distinct: 4, missing: 0 });
const table = (id: string, columns = [col("Kp", "param"), col("err", "output")]) => ({
  tableId: id, path: `/x/${id}.csv`, name: id, rows: 4, seconds: 0, columns, head: [], summary: {} as never, question: emptyQuestion(), view: emptyView(), answer: null,
  evaluating: false, evalError: "", changed: false, offer: null, sources: [], merged: [], history: { past: [], future: [], kind: "", at: 0 }, log: [], iterations: [], tables: [], use: 0, shown: 0, picked: [],
}) as unknown as TableStudy;
const run = (round: number) => ({ round, date: "", folder: "", proposals: [{ run_id: `r${round}`, table: "T1", values: { Kp: round }, reason: "start" as const, state: "done" as const }] });
const study = (p: Partial<StudyFile> = {}): StudyFile => ({ version: 1, name: "s", tables: [{ id: "T1", paths: ["a.csv"], constraints: [], objective: { expr: "err", sense: "min" } }],
  shared: [{ name: "Kp" }], search: { params: { Kp: { values: [1, 2] } } }, next: { batch: 8 }, history: [run(1)], ...p }) as StudyFile;
const now = () => S.useStudyPanel.getState();
const other = (f: (s: StudyFile) => void) => { server.file = structuredClone(server.file); f(server.file); server.stamp++; };

beforeEach(async () => {
  S.closePanel();
  useSweeps.setState({ studies: [], active: 0, undoOrder: [], redoOrder: [], common: emptyCommon() });
  Object.assign(server, { file: study(), stamp: 1, answers: {}, asked: [] });
  await S.openStudyFile("/x/s.svstudy.json");
});

describe("the file changed by another program (E2)", () => {
  it("is taken in by itself; what was typed stays, unsaved, and Undo keeps the other program's rounds", async () => {
    S.editStudy((s) => ({ ...s, next: { ...s.next, batch: 4 } }));
    other((s) => { s.history!.push(run(2)); s.search!.params.Kp.values = [1, 2, 3]; });
    await S.lookAtFile();
    expect(now().study!.history!.map((r) => r.round)).toEqual([1, 2]);
    expect(now().study!.search!.params.Kp.values).toEqual([1, 2, 3]);
    expect(now().study!.next!.batch).toBe(4);
    expect(S.isUnsaved()).toBe(true);
    S.undoStudy();
    expect(now().study!.next!.batch).toBe(8);
    expect(now().study!.history!.length).toBe(2);
    expect(now().study!.search!.params.Kp.values).toEqual([1, 2, 3]);
    expect(S.isUnsaved()).toBe(false);
  });

  it("a save sends what it was read as; a setting changed on both sides is asked about, and cancelling saves nothing", async () => {
    const sent: Record<string, unknown>[] = [];
    server.answers["/api/sweeps/study/save"] = (b) => { sent.push(b); return b.prefer ? { path: b.path, saved: true, conflicts: [], study: b.study, written: [], stamp: "9" } : { path: b.path, saved: false, conflicts: ["next.batch"], written: [] }; };
    S.editStudy((s) => ({ ...s, next: { ...s.next, batch: 4 } }));
    expect(await S.saveStudyAs("/x/s.svstudy.json", async () => null)).toBe("");
    expect((sent[0].base as StudyFile).next!.batch).toBe(8);
    expect(S.isUnsaved()).toBe(true);
    let asked: string[] = [];
    await S.saveStudyAs("/x/s.svstudy.json", async (k) => { asked = k; return "mine"; });
    expect(asked).toEqual(["next.batch"]);
    expect(sent[2].prefer).toBe("mine");
    expect(S.isUnsaved()).toBe(false);
  });

  it("what is typed while the file is written stays typed", async () => {
    let done: (v: unknown) => void = () => {};
    server.answers["/api/sweeps/study/save"] = () => new Promise((r) => { done = r; });
    S.editStudy((s) => ({ ...s, name: "a" }));
    const saved = S.saveStudyAs("/x/s.svstudy.json");
    const sent = now().study!;
    S.editStudy((s) => ({ ...s, next: { ...s.next, batch: 5 } }));
    done({ path: "/x/s.svstudy.json", saved: true, conflicts: [], study: { ...sent, history: [run(1), run(2)] }, written: [], stamp: "2" });
    await saved;
    expect([now().study!.name, now().study!.next!.batch, now().study!.history!.length]).toEqual(["a", 5, 2]);
    expect(S.isUnsaved()).toBe(true);
  });

  it("a round's end does not drop what was typed while it ran", async () => {
    vi.useFakeTimers();
    try {
      server.answers["/api/sweeps/loop"] = () => ({ points: [], running: true });
      await S.loopAction("next");
      S.editStudy((s) => ({ ...s, next: { ...s.next, batch: 3 } }));
      other((s) => { s.history!.push(run(2)); });
      server.answers["/api/sweeps/loop/progress"] = () => ({ points: [{ round: 2, runs: 1, best: 1, gap_pct: null }], running: false });
      await vi.advanceTimersByTimeAsync(700);
      expect(now().study!.history!.length).toBe(2);
      expect(now().study!.next!.batch).toBe(3);
      expect(S.isUnsaved()).toBe(true);
    } finally { vi.useRealTimers(); }
  });

  it("a refusal says who runs the study, and its rounds are followed", async () => {
    server.answers["/api/sweeps/loop"] = () => { throw new Error("Not started: ..."); };
    server.answers["/api/sweeps/loop/progress"] = () => ({ points: [], running: true, runner: { by: "cli", pid: 7, host: "bench", since: "2026-12-23T10:05:00", round: 5, file: "" } });
    await S.loopAction("next");
    expect(now().error).toContain("round 5");
    expect(now().error).toContain("the command line");
    expect(now().loopProgress!.running).toBe(true);
  });
});

describe("the choices about rounds", () => {
  it.each(["not_counted", "by_number", "left_out", "gone_on_without"] as const)("%s: one Undo step, gone with its last round", (k) => {
    S.setRoundChoice(k, 1, true);
    expect(now().study![k]).toEqual([1]);
    expect(useSweeps.getState().undoOrder).toEqual(["setup"]);
    S.setRoundChoice(k, 1, false);
    expect(k in now().study!).toBe(false);
    S.undoStudy();
    expect(S.roundChoice(now().study, k)).toEqual([1]);
    S.undoStudy();
    expect(S.roundChoice(now().study, k)).toEqual([]);
  });

  it("start over clears them, and no Undo brings a round or a choice about it back", async () => {
    S.setNotCounted(1, true);
    server.file = study({ not_counted: [1] });
    server.answers["/api/sweeps/loop"] = () => { other((s) => { s.history = []; delete s.not_counted; }); return { points: [], running: false }; };
    await S.startOver();
    expect(now().study!.history).toEqual([]);
    S.undoStudy();
    S.redoStudy();
    expect(now().study!.history).toEqual([]);
    expect(S.roundChoice(now().study, "not_counted")).toEqual([]);
  });
});

describe("the open table of a study follows it (A3)", () => {
  const T = () => useSweeps.getState().studies[0];
  const role = (c: string) => T().columns.find((x) => x.name === c)?.role;
  beforeEach(() => { useSweeps.setState({ studies: [table("A", [col("Kp", "param"), col("Kd", "output"), col("err", "output"), col("note", "param", "text")])] }); S.applyStudyTable(0, "T1"); });

  it("the goal, the limits and a new input, and Undo of each - with no step of its own", () => {
    expect(T().question.goal).toEqual({ column: "err", direction: "min" });
    S.editStudy((s) => { s.tables[0].objective = { expr: "err", sense: "max" }; s.tables[0].constraints = ["err < 5"]; return s; });
    expect(T().question.goal).toEqual({ column: "err", direction: "max" });
    expect(T().question.conditions.map((c) => [c.column, c.op, c.value])).toEqual([["err", "<", 5]]);
    S.editStudy((s) => { s.shared!.push({ name: "Kd" }); return s; });
    expect(role("Kd")).toBe("param");
    expect(useSweeps.getState().undoOrder).toEqual(["setup", "setup"]);
    S.undoStudy();
    expect(role("Kd")).not.toBe("param");
    S.undoStudy();
    expect(T().question.goal).toEqual({ column: "err", direction: "min" });
    expect(T().question.conditions).toEqual([]);
    expect(now().study!.tables[0].constraints).toEqual([]);
  });

  it("a text column the study does not name is not an input", () => expect(role("note")).toBe("ignore"));

  it("a role set on the table by hand stays when something else of the study changes", () => {
    useSweeps.setState((st) => ({ studies: st.studies.map((t) => ({ ...t, columns: t.columns.map((c) => (c.name === "Kd" ? { ...c, role: "ignore" as const } : c)) })) }));
    S.editStudy((s) => ({ ...s, name: "other" }));
    expect(role("Kd")).toBe("ignore");
  });
});

describe("a round that is over before the page asked (rule G)", () => {
  for (const rounds of [1, 3]) it(`its results are brought in, whoever saw its progress first (${rounds})`, async () => {
    server.file = study({ history: [] });
    await S.openStudyFile("/x/new.svstudy.json");
    const over = { points: Array.from({ length: rounds }, (_, i) => ({ round: i + 1 })), running: false, runner: null };
    server.answers["/api/sweeps/loop"] = async () => {
      server.answers["/api/sweeps/loop/progress"] = () => over;
      await S.refreshLoop();                                       // the file's own watch, an edit...
      return over;
    };
    await S.loopAction("next");
    server.asked = [];
    await vi.waitFor(() => expect(server.asked).toContain("/api/sweeps/study/tables"), { timeout: 3000 });
  });
  /** The rounds are over before the page asked; what each brought back, by its runs' states. */
  const overWith = async (states: ("done" | "failed")[]) => {
    server.file = study({ history: [] });
    await S.openStudyFile("/x/new.svstudy.json");
    const back = states.at(-1) === "done" ? 1 : 0;
    server.answers["/api/sweeps/loop"] = () => {
      server.file = study({ history: states.map((state, i) => ({ ...run(i + 1), proposals: [{ ...run(i + 1).proposals[0], state }] })) });
      server.stamp++;
      const over = { points: states.map((_, i) => ({ round: i + 1, runs: i + 1 })), running: false, runner: null, round: states.length, last: { round: states.length, sent: 1, back, stopped: false } };
      server.answers["/api/sweeps/loop/progress"] = () => over;
      return over;
    };
    await S.loopAction("next");
    server.asked = [];
  };
  it("as the server says it (last), and also when only the last of them brought nothing", async () => {
    for (const states of [["done"], ["done", "done", "failed"]] as const) {
      await overWith([...states]);
      await vi.waitFor(() => expect(server.asked).toContain("/api/sweeps/study/tables"), { timeout: 3000 });
    }
  });
  it("and nothing is opened when no round brought anything", async () => {
    await overWith(["failed"]);
    await vi.waitFor(() => expect(server.asked).toContain("/api/sweeps/common"), { timeout: 3000 });
    expect(server.asked).not.toContain("/api/sweeps/study/tables");
  });
});

describe("results still on their way (4)", () => {
  it("are asked for again whoever asked first: a study opened after a crash too", async () => {
    server.answers["/api/sweeps/loop/progress"] = () => ({ points: [], running: false, runner: null, round: 1, arriving: true, last: { round: 1, sent: 2, back: 0, stopped: false } });
    await S.refreshLoop();
    server.asked = [];
    server.answers["/api/sweeps/loop/progress"] = () => ({ points: [], running: false, runner: null, round: 1, arriving: false });
    await vi.waitFor(() => expect(now().loopProgress?.arriving).toBe(false), { timeout: 5000 });
  }, 8000);
  it("also when one answer was missed", async () => {
    const at = (arriving: boolean) => ({ points: [], running: false, runner: null, round: 1, arriving, last: { round: 1, sent: 2, back: 0, stopped: false } });
    server.answers["/api/sweeps/loop/progress"] = () => at(true);
    await S.refreshLoop();
    let n = 0;
    server.answers["/api/sweeps/loop/progress"] = () => { if (!n++) throw new Error("away"); return at(false); };
    await vi.waitFor(() => expect(now().loopProgress?.arriving).toBe(false), { timeout: 9000 });
  }, 10000);
});

describe("a round gone on with (U7)", () => {
  it("has no new point and new results all the same: they are brought in", async () => {
    server.file = study({ history: [run(1)] });
    await S.openStudyFile("/x/s2.svstudy.json");
    const at = (runs: number, running = false) => ({ points: [{ round: 1, runs }], running, runner: null, round: 1 });
    server.answers["/api/sweeps/loop/progress"] = () => at(9);
    await S.refreshLoop();
    server.answers["/api/sweeps/loop"] = () => at(9, true);
    server.answers["/api/sweeps/loop/progress"] = () => at(24);
    server.asked = [];
    await S.loopAction("next");
    await vi.waitFor(() => expect(server.asked).toContain("/api/sweeps/common"), { timeout: 3000 });
  });
  it("and a round sent by hand is followed to its end as the loop's are", async () => {
    server.file = study({ history: [run(1), run(2)] });
    await S.openStudyFile("/x/s3.svstudy.json");
    server.answers["/api/sweeps/launcher/submit"] = () => ({ submitted: 1 });
    server.answers["/api/sweeps/launcher/status"] = () => ({ finished: true });
    server.answers["/api/sweeps/loop/progress"] = () => ({ points: [{ round: 1, runs: 1 }, { round: 2, runs: 2 }], running: false, runner: null, round: 2 });
    await S.sendToLauncher();
    await vi.waitFor(() => expect(now().loopProgress?.points.length).toBe(2), { timeout: 3000 });
  });
});

describe("an answer missed while a round runs", () => {
  it("is asked for again: the round's end is seen", async () => {
    server.file = study({ history: [] });
    await S.openStudyFile("/x/new.svstudy.json");
    server.answers["/api/sweeps/loop"] = () => ({ points: [], running: true, runner: null });
    let n = 0;
    server.answers["/api/sweeps/loop/progress"] = () => { if (!n++) throw new Error("away"); return { points: [{ round: 1 }], running: false, runner: null }; };
    await S.loopAction("next");
    await vi.waitFor(() => expect(now().loopProgress?.running).toBe(false), { timeout: 4000 });
    expect(now().error).toBe("");
  });
});

describe("two questions about the round on their way", () => {
  it("an older answer that comes last does not put the screen back", async () => {
    server.file = study({ history: [run(1)] });
    await S.openStudyFile("/x/two.svstudy.json");
    const late: ((v: unknown) => void)[] = [];
    server.answers["/api/sweeps/loop/progress"] = () => new Promise((r) => { late.push(r); });
    const first = S.refreshLoop(), second = S.refreshLoop();
    late[1]({ points: [{ round: 1 }, { round: 2 }], running: false });
    await second;
    late[0]({ points: [{ round: 1 }], running: true });
    await first;
    expect(now().loopProgress?.points.length).toBe(2);
    expect(now().loopProgress?.running).toBe(false);
  });
});

describe("another study shows nothing of the one before (A5)", () => {
  it("its tables, progress and late answers are gone; a table opened alone stays", async () => {
    useSweeps.setState({ studies: [table("A"), table("B")] });
    S.applyStudyTable(0, "T1");
    let late: (v: unknown) => void = () => {};
    server.answers["/api/sweeps/loop/progress"] = () => new Promise((r) => { late = r; });
    const asking = S.refreshLoop();
    S.startFromNothing();
    late({ points: [{ round: 1 }], running: true });
    await asking;
    expect(useSweeps.getState().studies.map((t) => t.tableId)).toEqual(["B"]);
    expect(now().loopProgress).toBeNull();
    expect(now().study!.history ?? []).toEqual([]);
    expect(now().past).toEqual([]);
  });
});
