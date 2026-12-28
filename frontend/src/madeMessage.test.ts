// OPEN-1: one operation on linked files stood in three messages at once (made / also made / coloured by recording) - one says it all
import { beforeEach, expect, test, vi } from "vitest";
import { api, type RunInfo } from "./api";
import { createSignalItem } from "./createSignalMenu";
import { drawn } from "./i18n/drawn";
import { announceMade, deleteMadeSignals } from "./derivedOps";
import { linkMade } from "./peers";
import { actions, useApp } from "./store";
import { reset, run } from "./test/fixtures";

vi.mock("./components/Overlays", () => ({ confirmAsk: vi.fn(async () => true), prompt: vi.fn(async () => null) }));
vi.mock("./confirmTick", () => ({ confirmTick: vi.fn(async () => false) }));
const texts = () => useApp.getState().toasts.map((t) => t.text);
const tick = () => new Promise((r) => setTimeout(r, 5));
const create = async (op: string, sources: string[], params: object, name?: string) => {
  const st = useApp.getState(), n = name ?? `${op}(${sources[0].slice(2)})`;
  const s = { id: `derived/${n}`, name: n, op, sources, params } as never;
  return { id: `derived/${n}`, runs: st.runs.map((r) => (r.format === "derived" ? { ...r, signals: [...r.signals, s] } : r)) };
};

beforeEach(() => {
  reset([...["a", "b", "c"].map((id, i) => run(id, ["Speed", "RPM"], { tag: id.toUpperCase(), color: ["#111111", "#222222", "#333333"][i] })),
    { ...run("derived", []), format: "derived" }] as RunInfo[]);
  useApp.setState({ linkRuns: true, linkEdits: true, lang: "en" });
  vi.restoreAllMocks();
  vi.spyOn(api, "createDerived").mockImplementation(create as never);
  vi.spyOn(api, "deleteDerived").mockResolvedValue({} as never);
});
const derivative = () => createSignalItem("a/Speed").items!.find((x) => x.label.startsWith("Derivative"))!;

test("the menu's operation: what was made, for how many other files, the colours - one message with its Undo", async () => {
  derivative().run();
  await vi.waitFor(() => expect(useApp.getState().ws.tabs[0].plots[0].signals).toHaveLength(3));
  await tick();
  expect(texts()).toEqual(['Made "derivative(Speed) · A" · also for 2 other files · lines coloured by recording']);
  expect(useApp.getState().toasts[0].action?.label).toBe("Undo");
});

test("the colours are said only when they are new", async () => {
  actions.addSignals(["a/RPM", "b/RPM"]);                       // two recordings: by recording already
  await tick();
  useApp.setState({ toasts: [] });
  derivative().run();
  await vi.waitFor(() => expect(useApp.getState().ws.tabs[0].plots[0].signals).toHaveLength(5));
  await tick();
  expect(texts()).toEqual(['Made "derivative(Speed) · A" · also for 2 other files']);
});

test("announced before the other files are made (the quick operations): the same message grows; files are counted, not signals", async () => {
  for (const n of ["x", "y"]) useApp.setState({ runs: (await create(n, ["a/Speed"], {}, n)).runs as never });
  actions.addSignals(["derived/x", "derived/y"]);
  announceMade(["derived/x", "derived/y"]);
  expect(texts()).toEqual(["Made 2 signals."]);
  expect(await linkMade(["derived/x", "derived/y"])).toBe(4);
  await tick();
  expect(texts()).toEqual(["Made 2 signals · also for 2 other files · lines coloured by recording"]);
});

test("links off: the signal alone; a colour notice of an earlier act is not taken into it", async () => {
  useApp.setState({ linkRuns: false, linkEdits: false });
  actions.addSignals(["a/RPM", "b/RPM"]);
  await tick();
  derivative().run();
  await vi.waitFor(() => expect(texts().some((x) => x.startsWith("Made"))).toBe(true));
  await tick();
  expect(texts().at(-1)).toBe('Made "derivative(Speed) · A".');
});

test("Undo takes it away, and nothing of it is said of a signal made again under its name", async () => {
  derivative().run();
  await vi.waitFor(() => expect(texts()[0]).toContain("2 other files"));
  vi.spyOn(api, "listRuns").mockResolvedValue(useApp.getState().runs.map((r) => (r.format === "derived" ? { ...r, signals: [] } : r)));
  await deleteMadeSignals(["derived/derivative(Speed)"]);
  expect(texts().some((x) => x.startsWith("Made"))).toBe(false);
  useApp.setState({ linkEdits: false });
  derivative().run();
  await vi.waitFor(() => expect(texts()).toContain('Made "derivative(Speed) · A".'));
});

test("in Hebrew the signal's name keeps its own direction inside the message", async () => {
  useApp.setState({ lang: "he" });
  createSignalItem("a/Speed").items![0].run();
  await vi.waitFor(() => expect(texts()[0]).toContain("גם לעוד 2 קבצים"));
  expect(drawn(texts()[0])).toMatch(/[\u2066-\u2068]derivative\(Speed\) · A\u2069/);
});
