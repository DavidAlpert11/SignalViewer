// DRV-1 (5): deleting on one file offers the copies in the others, never ticked; the message's Undo by the same rule
import { beforeEach, expect, test, vi } from "vitest";
import { api, type RunInfo } from "./api";
import { announceMade, deleteMadeSignals } from "./derivedOps";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";

const asked = vi.hoisted(() => ({ tick: vi.fn(), confirm: vi.fn() }));
vi.mock("./components/Overlays", () => ({ confirmAsk: asked.confirm, prompt: vi.fn(async () => null) }));
vi.mock("./confirmTick", () => ({ confirmTick: asked.tick }));
const made = () => useApp.getState().runs.find((r) => r.format === "derived")!.signals.map((s) => s.name);
const toast = () => useApp.getState().toasts.at(-1)!;
const D = (f: string, on = `${f}/Speed`, name = `d (${f}.csv)`) => ({ id: `derived/${name}`, name, op: "derivative", sources: [on], params: {} });

beforeEach(() => {
  reset([...["a", "b", "c"].map((f) => run(f, ["Speed"], { tag: f.toUpperCase(), name: `${f}.csv` })),
    { ...run("derived", []), format: "derived", signals: [D("a"), D("b"), D("c"), { ...D("c", "derived/d (c.csv)", "only on c"), op: "abs" }] }] as unknown as RunInfo[]);
  useApp.setState({ lang: "en", linkEdits: false });
  vi.restoreAllMocks();
  asked.tick.mockReset(); asked.confirm.mockReset().mockResolvedValue(true);
  vi.spyOn(api, "deleteDerived").mockImplementation((async (n: string) => { useApp.setState({ runs: useApp.getState().runs.map((r) => (r.format === "derived" ? { ...r, signals: r.signals.filter((s) => s.name !== n) } : r)) }); }) as never);
  vi.spyOn(api, "listRuns").mockImplementation(async () => useApp.getState().runs);
});

test("the question names the signal and offers the other files, with what more goes there; not ticked: this file's alone", async () => {
  asked.tick.mockResolvedValue(false);
  await deleteMadeSignals(["derived/d (a.csv)"]);
  const [, text, ok, tick] = asked.tick.mock.calls[0];
  expect(text).toBe("Delete \u2068d · A\u2069?");
  expect(ok).toBe("Delete 1 made signal");
  expect(tick).toEqual({ label: "In the other 2 files too", okLabel: "Delete 4 made signals", note: "Also deleted - made from these (1): \u2068only on c · C\u2069" });
  expect(made()).toEqual(["d (b.csv)", "d (c.csv)", "only on c"]);
  expect(toast().action2).toBeUndefined();                                   // he was asked, and said no
});

test("ticked: all of them, as one; cancelled: none", async () => {
  asked.tick.mockResolvedValue(null);
  await deleteMadeSignals(["derived/d (a.csv)"]);
  expect(made()).toHaveLength(4);
  asked.tick.mockResolvedValue(true);
  await deleteMadeSignals(["derived/d (a.csv)"]);
  expect(made()).toEqual([]);
  expect(toast().text).toBe("4 made signals deleted (and taken out of every plot).");
});

test("the message's Undo takes this file's at once, says the others stay, and offers them", async () => {
  announceMade(["derived/d (a.csv)"]);
  toast().action!.run();
  await vi.waitFor(() => expect(made()).toEqual(["d (b.csv)", "d (c.csv)", "only on c"]));
  expect(asked.tick).not.toHaveBeenCalled();
  await vi.waitFor(() => expect(toast().text).toBe("\"d · A\" deleted (and taken out of every plot). Not deleted in the other 2 files."));
  expect(toast().action?.label).toBe("Undo");
  expect(toast().action2?.label).toBe("Delete in the other 2 files too");
  toast().action2!.run();
  await vi.waitFor(() => expect(made()).toEqual([]));                         // (what is made from them: asked, as in any delete)
  expect(asked.confirm).toHaveBeenCalledTimes(1);
});

test("no copy anywhere: no question, as before", async () => {
  await deleteMadeSignals(["derived/only on c"]);
  expect(asked.tick).not.toHaveBeenCalled();
  expect(asked.confirm).not.toHaveBeenCalled();
  expect(made()).toHaveLength(3);
});
