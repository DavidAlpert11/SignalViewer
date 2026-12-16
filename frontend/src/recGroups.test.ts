// RG3: joined recordings live in the workspace (Undo) and the backend is told the whole list whenever it changes
import { beforeEach, expect, test, vi } from "vitest";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";

vi.mock("./api", () => ({ api: {
  putGroups: vi.fn(async (groups: { id: string; name: string; members: string[] }[]) => ({ changed: [], runs: [] as unknown[] , groups })),
  groupsSuggest: vi.fn(async () => ({ groups: [{ ids: ["a", "b"], name: "mission", labels: ["6dof", "nav"], why: ["names", "time"] }], flights: [] })),
} }));
import { api } from "./api";
import { groupOf, joinAll, joinCommand, joinFiles, joinRuns, offerGroups, splitGroup, watchGroups } from "./recGroups";
import { joinHintOf, joinName } from "./recordings";

beforeEach(() => { reset([run("a", ["x"]), run("b", ["y"]), run("c", ["z"])]); vi.clearAllMocks(); });

test("join, Undo, Redo and split are workspace changes the backend follows", async () => {
  watchGroups();
  const id = joinRuns(["a", "b"], "mission")!;
  expect(groupOf("a")?.id).toBe(id);
  await vi.waitFor(() => expect(api.putGroups).toHaveBeenLastCalledWith([{ id, name: "mission", members: ["a", "b"] }]));
  useApp.getState().undo();
  expect(groupOf("a")).toBeNull();
  await vi.waitFor(() => expect(api.putGroups).toHaveBeenLastCalledWith([]));
  useApp.getState().redo();
  await vi.waitFor(() => expect(api.putGroups).toHaveBeenLastCalledWith([{ id, name: "mission", members: ["a", "b"] }]));
  // a file is in one joined recording at most
  const id2 = joinRuns(["b", "c"], "other")!;
  expect(useApp.getState().ws.recordingGroups?.map((g) => g.id)).toEqual([id2]);
  splitGroup(id2);
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
  expect(joinRuns(["a"], "one")).toBeNull();
});

test("files that look like one recording are offered, never joined by themselves", async () => {
  await offerGroups();
  const t = useApp.getState().toasts.find((x) => x.key === "rg-offer");
  expect(t?.text).toContain("mission");
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
  t!.action!.run();
  expect(useApp.getState().ws.recordingGroups?.[0].members).toEqual(["a", "b"]);
});

test("several sets joined at once are one Undo (RG12)", () => {
  useApp.setState({ ws: { ...useApp.getState().ws, recordingGroups: undefined } });
  const ids = joinAll([{ ids: ["a", "b"], name: "one" }, { ids: ["c", "d"], name: "two" }, { ids: ["e"], name: "alone" }]);
  expect(ids).toHaveLength(2);
  expect(useApp.getState().ws.recordingGroups?.map((g) => g.name)).toEqual(["one", "two"]);
  useApp.getState().undo();
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
});

// MR6: joining made visible - files selected in the list joined in one click, the offer's sets kept for the *Join?* chip
test("files selected by hand are joined in one Undo, named by the offer or by what their names share", async () => {
  useApp.setState({ fileSel: ["a", "b"] });
  const ids = await joinFiles(["a", "b"]);
  expect(ids).toHaveLength(1);
  expect(useApp.getState().ws.recordingGroups?.[0]).toMatchObject({ name: "mission", members: ["a", "b"] });   // the offer named them
  expect(useApp.getState().fileSel).toEqual([]);
  useApp.getState().undo();
  expect(useApp.getState().ws.recordingGroups).toBeUndefined();
  reset([run("a", ["x"]), run("b", ["y"]), run("c", ["z"])]);         // (the mocked backend answered with no runs)
  await joinFiles(["b", "c"]);                                         // not the offer's set: what the names share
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
