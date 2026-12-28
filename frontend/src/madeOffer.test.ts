// DRV-1 (1): "I did an operation on one of them; now I want to apply it to the rest" - the message offers it
import { beforeEach, expect, test, vi } from "vitest";
import { api, type RunInfo } from "./api";
import { createSignalItem } from "./createSignalMenu";
import { fxGroups, fxMenuItems } from "./fxActions";
import { applyTransform, editInPlace } from "./transforms";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";

vi.mock("./components/Overlays", () => ({ confirmAsk: vi.fn(async () => true), prompt: vi.fn(async () => null) }));
const toast = () => useApp.getState().toasts.at(-1)!;
const tick = () => new Promise((r) => setTimeout(r, 5));
beforeEach(() => {
  reset([run("a", ["Speed", "RPM"], { tag: "A" }), run("b", ["Speed"], { tag: "B" }), run("c", ["Speed", "RPM"], { tag: "C" }), { ...run("derived", []), format: "derived" }] as RunInfo[]);
  useApp.setState({ linkRuns: false, linkEdits: false, lang: "en" });
  vi.restoreAllMocks();
  vi.spyOn(api, "createDerived").mockImplementation((async (op: string, sources: string[], params: object, name?: string) => {
    const n = name ?? `${op}(${sources[0].slice(2)})`;
    return { id: `derived/${n}`, runs: useApp.getState().runs.map((r) => (r.format === "derived" ? { ...r, signals: [...r.signals, { id: `derived/${n}`, name: n, op, sources, params }] } : r)) };
  }) as never);
});
const derivative = (sig: string) => createSignalItem(sig).items!.find((x) => x.label.startsWith("Derivative"))!.run();

test("one press makes it for the files that have the signal; the message then says so, with nothing more to offer", async () => {
  derivative("a/Speed");
  await vi.waitFor(() => expect(toast()?.text).toContain("Made"));
  expect(toast().action2?.label).toBe("For the other 2 files too");
  toast().action2!.run();
  await vi.waitFor(() => expect(toast().text).toBe('Made "derivative(Speed) · A" · also for 2 other files'));
  expect(toast().action2).toBeUndefined();
  expect(toast().action?.label).toBe("Undo");
  expect(useApp.getState().runs.find((r) => r.format === "derived")!.signals.map((s) => s.sources![0])).toEqual(["a/Speed", "b/Speed", "c/Speed"]);
});

test("only the files that can: one has no RPM", async () => {
  derivative("a/RPM");
  await vi.waitFor(() => expect(toast()?.action2?.label).toBe("For the other file too"));
});

test("not offered with Link operations on (made there already), nor when no other file has the signal", async () => {
  useApp.setState({ linkEdits: true });
  derivative("a/Speed");
  await vi.waitFor(() => expect(toast()?.text).toContain("also for 2 other files"));
  await tick();
  expect(toast().action2).toBeUndefined();
  reset([run("a", ["Speed"], { tag: "A" }), run("b", ["Alt"], { tag: "B" }), { ...run("derived", []), format: "derived" }] as RunInfo[]);
  useApp.setState({ linkEdits: false, toasts: [] });
  derivative("a/Speed");
  await vi.waitFor(() => expect(toast()?.text).toContain("Made"));
  expect(toast().action2).toBeUndefined();
});

/* (2): a change on the signal itself */
const specs = () => vi.mocked(api.setTransformSpecs).mock.calls.at(-1)![0];
const withSpecs = (s: Record<string, unknown>) => useApp.getState().runs.map((r) => ({ ...r, signals: r.signals.map((x) => (x.id in s ? { ...x, transform: s[x.id] ?? undefined } : x)) })) as RunInfo[];
const server = () => {
  const answer = (s: Record<string, unknown>) => ({ previous: Object.fromEntries(Object.keys(s).map((k) => [k, null])), runs: withSpecs(s) });
  vi.spyOn(api, "setTransformSpecs").mockImplementation((async (s: Record<string, unknown>) => answer(s)) as never);
  vi.spyOn(api, "setTransforms").mockImplementation((async (ids: string[], tf: unknown) => answer(Object.fromEntries(ids.map((i) => [i, tf])))) as never);
};
const change = (id: string, run = "b") => useApp.getState().runs.find((r) => r.id === run)!.signals.find((s) => s.id === `${run}/${id}`)!.transform;

test("a step on one file's signal, then the same step on the others - each on top of what it had", async () => {
  server();
  useApp.setState({ runs: withSpecs({ "b/Speed": { offset: 1 } }) });
  await editInPlace(["a/Speed"], { scale: 2 });
  expect(toast().action2?.label).toBe("For the other 2 files too");
  toast().action2!.run();
  await vi.waitFor(() => expect(Object.keys(specs())).toEqual(["b/Speed", "c/Speed"]));
  expect(change("Speed")).toMatchObject({ scale: 2, offset: 2 });              // (x + 1) · 2
  expect(change("Speed", "c")).toMatchObject({ scale: 2, offset: 0 });
  await vi.waitFor(() => expect(toast().action2).toBeUndefined());
});

test("the Change dialog's change; one that reads a signal the other file lacks is not offered there", async () => {
  server();
  await applyTransform(["a/Speed"], { expr: "x + {RPM}" });
  expect(toast().action2?.label).toBe("For the other file too");                // b has no RPM
  toast().action2!.run();
  await vi.waitFor(() => expect(change("Speed", "c")).toEqual({ expr: "x + {RPM}" }));
  expect(change("Speed")).toBeUndefined();
  useApp.setState({ linkEdits: true });
  await applyTransform(["a/Speed"], { scale: 3 });
  expect(toast().action2).toBeUndefined();                                       // linked: they have it already
});

test("later: The change also for ▸ - a file, or every file; one with another change says so, one that has it is greyed", async () => {
  server();
  useApp.setState({ runs: withSpecs({ "a/Speed": { scale: 2 }, "b/Speed": { scale: 3 }, "c/Speed": { scale: 2, offset: 0 } }) });
  const also = () => fxGroups(["a/Speed"])[0].actions.find((a) => a.id === "also")!;
  expect(also().items!.filter((x) => !x.sep).map((x) => [x.label.slice(0, 1), !!x.disabled, x.why ?? x.title])).toEqual([["B", false, "has another change - it is replaced"],
    ["C", true, "has this change already"], ["C", false, expect.any(String)], ["E", false, expect.any(String)]]);
  also().items!.find((x) => x.label === "Every file")!.run();
  await vi.waitFor(() => expect(specs()).toEqual({ "b/Speed": { scale: 2 } }));
  await vi.waitFor(() => expect(toast().text).toBe("The change made in 1 more file"));
  expect(also().disabled).toBe(true);
  // in the menu: under the ƒ's own submenu, named (one level)
  const sub = fxMenuItems(["a/Speed"])[0].items!;
  expect(sub.map((x) => x.label)).toContain("The change also for");
  expect(sub.some((x) => x.items)).toBe(false);
});
