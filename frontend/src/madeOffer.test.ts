// DRV-1 (1): "I did an operation on one of them; now I want to apply it to the rest" - the message offers it
import { beforeEach, expect, test, vi } from "vitest";
import { api, type RunInfo } from "./api";
import { createSignalItem } from "./createSignalMenu";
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
