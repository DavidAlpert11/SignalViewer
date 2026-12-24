import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Study as StudyFile } from "./studyTypes";

const files: Record<string, StudyFile> = {};
let progress: () => unknown = () => ({ points: [], running: false });
vi.mock("../api", async (real) => ({ ...(await real<object>()), call: async (url: string, body?: Record<string, unknown>) => {
  const at = url.split("?")[0];
  if (at === "/api/sweeps/study/open") { const f = files[body!.study_path as string]; if (!f) throw new Error("no such file"); return { path: body!.study_path, study: structuredClone(f), stamp: "1" }; }
  if (at === "/api/sweeps/loop/progress") return progress();
  if (at === "/api/sweeps/common") return { rows: [], counts: { values: 0, feasible: 0 } };
  if (at === "/api/sweeps/study/tables") return { tables: [], history: [] };
  if (at === "/api/sweep/autosave") return { state: null };
  if (at === "/api/sweeps/whole-table") throw new Error("no rounds on the disk");
  return new Promise(() => { /* not what is tested */ });
} }));

const { emptyCommon, useSweeps } = await import("./state");
const { putKept, studyLabel } = await import("./keptStudies");
const S = await import("./studyStore");
const { newSetupStudy } = await import("./setup");
type Kept = import("./keptStudies").KeptStudy;

const now = () => S.useStudyPanel.getState();
const kept = () => useSweeps.getState().kept;
const run = (round: number) => ({ round, date: "", folder: "", proposals: [{ run_id: `r${round}`, table: "T1", values: { Kp: round }, reason: "start" as const, state: "done" as const }] });
const file = (name: string, p: Partial<StudyFile> = {}): StudyFile => ({ ...newSetupStudy(name), shared: [{ name: "Kp" }], search: { params: { Kp: { values: [1, 2] } } }, ...p });
const typeOne = () => S.editStudy((s) => ({ ...s, shared: [{ name: "mass" }], search: { params: { mass: { values: [1, 2] } } }, launcher: { ...s.launcher, submit: ["my.exe", "{{mass}}"] } }));

beforeEach(() => {
  S.closePanel();
  useSweeps.setState({ studies: [], active: 0, undoOrder: [], redoOrder: [], common: emptyCommon(), kept: [], part: "" });
  for (const k of Object.keys(files)) delete files[k];
  Object.assign(files, { "/ex.svstudy.json": file("ex"), "/mine.svstudy.json": file("mine", { history: [run(1)] }) });
  progress = () => ({ points: [], running: false });
});

describe("the study in hand waits when another takes its place (rule I.3)", () => {
  it("a half-built study with no file: every column, value and command, and the step", async () => {
    S.startFromNothing();
    typeOne();
    useSweeps.setState({ part: "run" });
    const mine = structuredClone(now().study);
    await S.openStudyFile("/ex.svstudy.json", false, true);
    expect(now().study!.name).toBe("ex");
    expect(kept().map((k) => [k.name, k.unsaved, k.path])).toEqual([["mass", true, ""]]);
    await S.backTo(kept()[0].id);
    expect(now().study).toEqual(mine);
    expect(S.isUnsaved()).toBe(true);
    expect(useSweeps.getState().part).toBe("run");
    expect(kept()).toEqual([]);                                   // the example was only looked at
  });

  it("an example that was changed waits too; an empty study does not", async () => {
    S.startFromNothing();
    await S.openStudyFile("/ex.svstudy.json", false, true);
    expect(kept()).toEqual([]);
    S.editStudy((s) => ({ ...s, next: { ...s.next, batch: 3 } }));
    S.startFromNothing();
    expect(kept().map((k) => k.name)).toEqual(["ex"]);
  });

  it("one with a file: what was typed stays, and what its file got meanwhile is there", async () => {
    await S.openStudyFile("/mine.svstudy.json");
    S.editStudy((s) => ({ ...s, next: { ...s.next, batch: 3 } }));
    S.startFromNothing();
    files["/mine.svstudy.json"].history!.push(run(2));
    progress = () => ({ points: [], running: true });
    await S.openStudyFile("/mine.svstudy.json");                    // opened from File: the one that waits, not a second one
    expect(now().study!.next!.batch).toBe(3);
    expect(now().study!.history!.map((r) => r.round)).toEqual([1, 2]);
    expect(S.isUnsaved()).toBe(true);
    await vi.waitFor(() => expect(now().loopProgress?.running).toBe(true));
    expect(kept()).toEqual([]);
  });

  it("its file is gone: it is here still, to be saved again", async () => {
    await S.openStudyFile("/mine.svstudy.json");
    S.startFromNothing();
    delete files["/mine.svstudy.json"];
    await S.backTo(kept()[0].id);
    expect(now().study!.shared).toEqual([{ name: "Kp" }]);
    expect([now().path, S.isUnsaved()]).toEqual(["", true]);
  });

  it("going to choose a new study and coming back: the step it was left at", () => {
    S.startFromNothing();
    typeOne();
    useSweeps.setState({ part: "run" });
    S.chooseNewStudy();
    S.startFromNothing();
    expect(kept()[0].part).toBe("run");
  });
});

describe("at most five wait", () => {
  const k = (id: string, unsaved: boolean, path = ""): Kept => ({ id, name: id, path, study: newSetupStudy(id), unsaved, studies: [], active: 0, part: "" });
  it("one that is in its file gives way first; an unsaved one that goes is said", () => {
    const five = [k("e", true), k("d", true), k("c", false, "/c"), k("b", true), k("a", true)];
    const a = putKept(five, k("f", true));
    expect([a.kept.map((x) => x.id), a.dropped]).toEqual([["f", "e", "d", "b", "a"], []]);
    const b = putKept(a.kept, k("g", true));
    expect([b.kept.map((x) => x.id), b.dropped.map((x) => x.id)]).toEqual([["g", "f", "e", "d", "b"], ["a"]]);
  });
  it("an older one of the same file with edits of its own is not replaced", () =>
    expect(putKept([k("old", true, "/x")], k("new", false, "/x")).kept.map((x) => x.id)).toEqual(["new", "old"]));
  it("is called by its file, its name or its first columns", () =>
    expect([studyLabel(file("n"), "C:\\a\\wing.svstudy.json"), studyLabel(file("n"), ""), studyLabel(file(""), "")]).toEqual(["wing", "n", "Kp"]));
});
