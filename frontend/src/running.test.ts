import { afterEach, expect, test, vi } from "vitest";
import { translate, type TFn } from "./i18n";
import { bySystem, endedSince, endedWhy, ranWith, refreshRunning, type Job, type Running } from "./running";
import { useApp } from "./store";
import { commandSaid } from "./sweeps/jobWords";

const job = (id: string, x: Partial<Job> = {}): Job => ({ id, study: `/s/${id}.svstudy.json`, ...x });
const list = (running: Job[], ended: Job[]): Running => ({ running, ended, computer: { cores: 4, set: false, of: 4, tell: true, command: "" }, used: 0 });

test("the first look tells what ended with no page open; later ones what was seen to end, once", () => {
  const first = list([job("a")], [job("b", { unseen: true }), job("c")]);
  expect(endedSince(null, first).map((x) => x.id)).toEqual(["b"]);
  const next = list([], [job("a", { how: "converged" }), job("b", { unseen: true }), job("c")]);
  expect(endedSince(first, next).map((x) => x.id)).toEqual(["a"]);
  expect(endedSince(next, next)).toEqual([]);
});

test("what went wrong with the command at the end", () => {
  const t: TFn = (k, v) => translate("en", k, v);
  expect(commandSaid(t, { late: 60 })).toContain("60 seconds");
  expect(commandSaid(t, { code: 3, text: "no such mail" })).toBe("The command at its end failed (exit code 3). \u2068no such mail\u2069");
  expect(commandSaid(t, { text: "" })).toBe("The command at its end could not be started.");
});

test("what ran is found by every word, in its name or its folder", () => {
  const ran = [{ id: "1", study: "/work/wing/aim.svstudy.json", name: "Aim", ended_at: 2 }, { id: "2", study: "/work/tail/drag.svstudy.json", name: "drag", ended_at: 1 }];
  expect(ranWith(ran, "").length).toBe(2);
  expect(ranWith(ran, " WING aim").map((x) => x.id)).toEqual(["1"]);
  expect(ranWith(ran, "wing drag")).toEqual([]);
});

test("a command that was not told where the study is", () => {
  const t: TFn = (k, v) => translate("en", k, v);
  expect(commandSaid(t, { no_path: true })).toMatch(/^The command did not get SV_STUDY/);
  expect(commandSaid(t, { code: 3, text: "no", no_path: true })).toMatch(/exit code 3\)\. \u2068no\u2069 The command did not get SV_STUDY/);
});

afterEach(() => { vi.unstubAllGlobals(); });
test("an end is said once: not by a page out of sight, and not again after the system", async () => {
  const now = Date.now() / 1000, page = { visibilityState: "visible" }, asked: string[] = [];
  let data = list([job("a"), job("b"), job("c"), job("d")], []);
  vi.stubGlobal("document", page);
  vi.stubGlobal("fetch", (url: string) => { asked.push(url); return Promise.resolve({ ok: true, json: () => Promise.resolve(data) }); });
  useApp.setState({ toasts: [] });
  const texts = () => useApp.getState().toasts.map((x) => x.text).filter((x) => x.includes("ended") || x.includes("begin"));
  const said = async () => {
    await refreshRunning();
    await new Promise((f) => setTimeout(f, 50));
    return texts();
  };
  expect(await said()).toEqual([]);
  page.visibilityState = "hidden";
  data = list([], [job("a", { how: "converged", unseen: true, system: "shown", ended_at: now }), job("b", { how: "converged", unseen: true, system: "asked", ended_at: now }),
    job("c", { how: "converged", unseen: true, system: "not", ended_at: now }), job("d", { how: "not_begun", ended_at: now })]);
  expect(await said()).toEqual([]);
  expect(asked.at(-1)).toContain("visible=false");
  page.visibilityState = "visible";
  await said();
  await vi.waitFor(() => expect(texts().length).toBe(2), 20000);
  const first = texts();
  expect(first.some((x) => x.startsWith("c ended"))).toBe(true);
  expect(first.some((x) => x.includes("Nothing ran"))).toBe(true);
  data = { ...data, ended: data.ended.map((x) => ({ ...x, system: x.id === "b" ? "not" : x.system, unseen: x.id === "b" })) };          // the system could not
  expect((await said()).length).toBe(3);
  data = { ...data };
  expect((await said()).length).toBe(3);
  expect(bySystem(job("b", { system: "asked", ended_at: now - 60 }))).toBe(false);
});

test("a study that looked for a whole front ended when the front stopped growing", () => {
  expect(endedWhy(job("a", { how: "converged" }))).toBe("the best no longer improves");
  expect(endedWhy(job("a", { how: "converged", front: true }))).toBe("the front stopped growing");
  expect(endedWhy(job("a", { how: "max_rounds", front: true }))).toBe("its rounds were done");
});

test("a round that began and ended between two looks is told", () => {
  const was = list([], [job("a", { ended_at: 1 })]);
  const now = list([], [job("a", { ended_at: 5, unseen: true }), job("b", { ended_at: 6, unseen: true })]);
  expect(endedSince(was, now).map((x) => x.id)).toEqual(["a", "b"]);
  expect(endedSince(now, now)).toEqual([]);
});

test("the study in hand is told when the user is in another area; and nothing says it still runs", async () => {
  vi.resetModules();                          // (the first look of a page)
  const { refreshRunning: look } = await import("./running");
  const { useApp: app } = await import("./store");
  const { useStudyPanel: panel } = await import("./sweeps/studyStore");
  let data = list([job("a")], []);
  vi.stubGlobal("document", { visibilityState: "visible" });
  vi.stubGlobal("fetch", () => Promise.resolve({ ok: true, json: () => Promise.resolve(data) }));
  app.setState({ toasts: [], area: "recordings" as never });
  panel.setState({ path: "/s/a.svstudy.json" });
  await look();
  expect(app.getState().toasts.map((x) => x.key)).toEqual(["running"]);
  data = list([], [job("a", { how: "converged", unseen: true, ended_at: 5 })]);
  await look();
  await vi.waitFor(() => expect(app.getState().toasts.some((x) => x.text.includes("a ended"))).toBe(true), 5000);
  expect(app.getState().toasts.some((x) => x.key === "running")).toBe(false);
  // on its own screen the study says it itself
  app.setState({ toasts: [], area: "sweeps" });
  data = list([job("a")], data.ended);
  await look();
  data = list([], [job("a", { how: "converged", unseen: true, ended_at: 9 })]);
  await look();
  await new Promise((f) => setTimeout(f, 80));
  expect(app.getState().toasts).toEqual([]);
});
