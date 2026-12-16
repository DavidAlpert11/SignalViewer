// RG3: joined recordings live in the workspace (Undo) and the backend is told the whole list whenever it changes
import { beforeEach, expect, test, vi } from "vitest";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";

vi.mock("./api", () => ({ api: {
  putGroups: vi.fn(async (groups: { id: string; name: string; members: string[] }[]) => ({ changed: [], runs: [] as unknown[] , groups })),
  groupsSuggest: vi.fn(async () => ({ groups: [{ ids: ["a", "b"], name: "mission", labels: ["6dof", "nav"], why: ["names", "time"] }], flights: [] })),
} }));
import { api } from "./api";
import { groupOf, joinRuns, offerGroups, splitGroup, watchGroups } from "./recGroups";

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
