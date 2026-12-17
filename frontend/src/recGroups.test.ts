// RG3: joined recordings live in the workspace (Undo) and the backend is told the whole list whenever it changes
import { beforeEach, expect, test, vi } from "vitest";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";
import { TRACE_COLORS } from "./store/model";

// what the mocked backend answers to PUT /api/groups (null: the runs as they are)
const answer = vi.hoisted(() => ({ runs: null as unknown[] | null }));
vi.mock("./api", () => ({ api: {
  putGroups: vi.fn(async (groups: { id: string; name: string; members: string[] }[]) => {
    const { useApp: app } = await import("./store");
    return { changed: [], runs: answer.runs ?? app.getState().runs, groups };
  }),
  groupsSuggest: vi.fn(async () => ({ groups: [{ ids: ["a", "b"], name: "mission", labels: ["6dof", "nav"], why: ["names", "time"] }], flights: [] })),
} }));
import { api } from "./api";
import { groupOf, joinAll, joinCommand, joinFiles, joinRuns, joined, offerGroups, splitGroup, watchGroups } from "./recGroups";
import { joinHintOf, joinName } from "./recordings";

beforeEach(() => { reset([run("a", ["x"]), run("b", ["y"]), run("c", ["z"])]); useApp.setState({ notJoin: [], joinFor: null }); vi.clearAllMocks(); answer.runs = null; });

test("join, Undo, Redo and split are workspace changes the backend follows", async () => {
  watchGroups();
  const id = joinRuns(["a", "b"], "mission")!;
  expect(await joined).toBe(true);
  expect(groupOf("a")?.id).toBe(id);
  await vi.waitFor(() => expect(api.putGroups).toHaveBeenLastCalledWith([{ id, name: "mission", members: ["a", "b"] }]));
  useApp.getState().undo();
  expect(groupOf("a")).toBeNull();
  await vi.waitFor(() => expect(api.putGroups).toHaveBeenLastCalledWith([]));
  useApp.getState().redo();
  await vi.waitFor(() => expect(api.putGroups).toHaveBeenLastCalledWith([{ id, name: "mission", members: ["a", "b"] }]));
  // a file is in one joined recording at most
  const id2 = joinRuns(["b", "c"], "other")!;
  await joined;
  expect(useApp.getState().ws.recordingGroups?.map((g) => g.id)).toEqual([id2]);
  await splitGroup(id2);
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
  expect(joinRuns(["a"], "one")).toBeNull();
});

// FX2: the backend renumbers the recordings after a join / split (A, B, C in colours 1, 2, 3); the lines already drawn
// follow in the same Undo step, a colour chosen by hand stays, every tab
test("a join recolours the lines on screen in the join's own Undo step", async () => {
  const [c1, c2, c3] = TRACE_COLORS;
  const files = [run("a", ["x"], { tag: "A", color: c1 }), run("b", ["y"], { tag: "B", color: c2 }), run("c", ["z"], { tag: "C", color: c3 })];
  reset(files);
  const line = (sig: string, color: string, extra = {}) => ({ sig, color, width: 2, scale: 1, offset: 0, ...extra });
  useApp.getState().commit((ws) => {
    ws.tabs[0].plots = [{ id: "p1", title: "", signals: [line("a/x", c1, { autoStyle: "solid" }), line("c/z", c3, { autoStyle: "solid" })] }];
    ws.tabs.push({ ...ws.tabs[0], id: "t2", plots: [{ id: "p2", title: "", signals: [line("b/y", c2, { autoStyle: "solid" }),
      line("c/z", "#123456", { autoStyle: "solid", colorSet: true })] }] });
    return ws;
  });
  const before = useApp.getState().past.length;
  // the backend's answer: a + b one recording (A, colour 1, in a's place), c now B in colour 2
  answer.runs = [run("a", ["x"], { tag: "A", color: c1 }), run("b", ["y"], { tag: "B", color: c2 }),
    run("g1", [], { format: "group", tag: "A", color: c1, group: { members: ["a", "b"], labels: [] } } as never),
    run("c", ["z"], { tag: "B", color: c2 })];
  joinRuns(["a", "b"], "mission");
  expect(await joined).toBe(true);
  const st = useApp.getState();
  expect(st.past.length).toBe(before + 1);                         // one step: the groups and the colours
  const [p1] = st.ws.tabs[0].plots, [p2] = st.ws.tabs[1].plots;
  expect(p1.signals.map((s) => s.color)).toEqual([c1, c2]);        // c/z took the new B's colour
  expect(p2.signals.map((s) => s.color)).toEqual([c1, "#123456"]); // another tab too; the colour chosen by hand stays
  useApp.getState().undo();
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
  expect(useApp.getState().ws.tabs[0].plots[0].signals.map((s) => s.color)).toEqual([c1, c3]);
});

test("files that look like one recording are offered, never joined by themselves", async () => {
  await offerGroups();
  const t = useApp.getState().toasts.find((x) => x.key === "rg-offer");
  expect(t?.text).toContain("mission");
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
  // IV4: a question - other names: *One recording, in parts* first (it opens the Join dialog on the set), then *Runs*
  expect(t!.action2!.label).toBe("One recording, in parts…");
  t!.action2!.run();
  expect(useApp.getState().joinFor).toBe("a");
  expect(t!.action!.label).toBe("Runs of one system");
});

test("several sets joined at once are one Undo (RG12)", async () => {
  useApp.setState({ ws: { ...useApp.getState().ws, recordingGroups: undefined } });
  const ids = joinAll([{ ids: ["a", "b"], name: "one" }, { ids: ["c", "d"], name: "two" }, { ids: ["e"], name: "alone" }]);
  expect(ids).toHaveLength(2);
  await joined;
  expect(useApp.getState().ws.recordingGroups?.map((g) => g.name)).toEqual(["one", "two"]);
  useApp.getState().undo();
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
});

// MR6: joining made visible - files selected in the list joined in one click, the offer's sets kept for the *Join?* chip
test("files selected by hand are joined in one Undo, named by the offer or by what their names share", async () => {
  useApp.setState({ fileSel: ["a", "b"] });
  const ids = await joinFiles(["a", "b"]);
  expect(ids).toHaveLength(1);
  await joined;
  expect(useApp.getState().ws.recordingGroups?.[0]).toMatchObject({ name: "mission", members: ["a", "b"] });   // the offer named them
  expect(useApp.getState().fileSel).toEqual([]);
  useApp.getState().undo();
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
  reset([run("a", ["x"]), run("b", ["y"]), run("c", ["z"])]);         // (the mocked backend answered with no runs)
  await joinFiles(["b", "c"]);                                         // not the offer's set: what the names share
  await joined;
  expect(useApp.getState().ws.recordingGroups?.[0].name).toBe("b");    // (b.csv, c.csv share nothing: the first's)
  expect(await joinFiles(["a"])).toEqual([]);                          // one file: says how, joins nothing
  expect(useApp.getState().toasts.some((x) => x.text.includes("two files or more"))).toBe(true);
  useApp.setState({ fileSel: [] });
  joinCommand();                                                        // Ctrl+K with nothing selected: the dialog
  expect(useApp.getState().joinFor).toBe("");
});

test("the offer leaves its sets for the chip; a set no longer holds once joined or a file closed", async () => {
  await offerGroups();
  const hints = useApp.getState().joinHints;
  expect(hints).toEqual([{ ids: ["a", "b"], name: "mission", labels: ["6dof", "nav"] }]);
  const runs = [run("a", ["x"]), run("b", ["y"]), run("c", ["z"])];
  expect(joinHintOf(hints, runs, "a")?.name).toBe("mission");
  expect(joinHintOf(hints, runs, "c")).toBeNull();
  expect(joinHintOf(hints, runs.filter((r) => r.id !== "b"), "a")).toBeNull();
  const g = { ...run("g", []), format: "group", group: { members: ["a", "b"], labels: [] } } as typeof runs[0];
  expect(joinHintOf(hints, [...runs, g], "a")).toBeNull();
});

test("a name for files joined by hand", () => {
  expect(joinName(["nominal_6dof.csv", "nominal_nav.csv", "nominal_control.mat"])).toBe("nominal");
  expect(joinName(["flight 3 - part1.bin", "flight 3 - part2.bin"])).toBe("flight 3 - part");
  expect(joinName(["a.csv", "b.csv"])).toBe("a");
  expect(joinName([])).toBe("recording");
});
