// MR5 (owner, 2026-12-16): several state rows at once in both strips - a row for each pick in one Undo, numeric phases
// (a few whole numbers) beside the text states and offered after them, the reason when a signal cannot be a row, and
// the pages drawing every lane of the tab's strip
import { beforeEach, expect, test, vi } from "vitest";
vi.mock("./api", () => ({ api: { discrete: vi.fn(async (id: string) => ({ discrete: id.endsWith("Gear") })),
  overview: vi.fn(async () => ({ phaseSignal: "Mode" })) } }));
import { actions, activeTab, useApp } from "./store";
import { reset, run, sig } from "./test/fixtures";
import { tabLanes } from "./plotSpec";
import { COND, addStateRows, laneInPlot, laneName, rowKind, setOverviewNow, sortPicks, stateChoices } from "./stripRows";

const tab = () => activeTab(useApp.getState().ws);

beforeEach(() => {
  const r = run("a", []);
  r.signals = [sig("a", "Roll", { discrete: false }), sig("a", "CtrlPhase", { discrete: true }),
    sig("a", "Mode", { discrete: true, labels: { 0: "MANUAL", 1: "AUTO" } }), sig("a", "Gear"), sig("a", "Alt")];
  reset([r, run("derived", ["d"], { format: "derived" })]);
  setOverviewNow(null, []);
  useApp.getState().commit((ws) => { ws.tabs[0].plots = [{ id: "p1", title: "", signals: [] }, { id: "p2", title: "", signals: [] }] as never; ws.tabs[0].rows = 2; return ws; });
});

test("what can be a row: texts, a few whole numbers, unknown until asked; texts are offered first", () => {
  const sigs = useApp.getState().runs[0].signals;
  const ws = useApp.getState().ws;
  expect(sigs.map((s) => rowKind(ws, s))).toEqual([null, "number", "text", "unknown", "unknown"]);
  expect(rowKind(ws, sig("derived", "d", { discrete: false }))).toBeNull();
  expect(rowKind({ stateNames: { CtrlPhase: false } }, sigs[1])).toBeNull();          // the user said: not a state
  expect(rowKind({ stateNames: { Roll: true } }, sigs[0])).toBe("number");
  expect(stateChoices(ws, sigs).map((x) => x.sig.name)).toEqual(["Mode", "CtrlPhase"]);
});

test("the tab's strip takes a text and a numeric phase at once - one Undo - and says why another cannot be a row", async () => {
  const n = await addStateRows("tab", ["a/Mode", "a/CtrlPhase", "a/Roll"]);
  expect(n).toBe(2);
  expect(tab().sharedStates).toEqual(["a/Mode", "a/CtrlPhase"]);
  const why = useApp.getState().toasts.find((x) => x.key === "mrs-why");
  expect(why?.text).toContain("Roll");
  expect(why?.text).toContain("a few whole numbers");
  // the pages and pictures draw every lane (above a stacked tab: on its top time plot)
  expect(tabLanes(tab(), tab().plots[0])).toEqual(["a/Mode", "a/CtrlPhase"]);
  useApp.getState().undo();
  expect(tab().sharedStates ?? []).toEqual([]);                                       // one step
  // again: the ones there already are named, nothing vanishes silently
  await addStateRows("tab", ["a/Mode"]);
  await addStateRows("tab", ["a/Mode", "a/CtrlPhase"]);
  expect(tab().sharedStates).toEqual(["a/Mode", "a/CtrlPhase"]);
  expect(useApp.getState().toasts.find((x) => x.key === "mrs-why")?.text).toContain("already");
});

test("the overview strip keeps the row it showed by itself and adds several by name - one Undo", async () => {
  setOverviewNow("a", [{ kind: "state", name: "Mode" }]);                            // the file's phase signal, shown by default
  useApp.getState().commit((ws) => { ws.conditions = [{ id: "c1", name: "High", text: "Alt > 5" }] as never; return ws; });
  const n = await addStateRows("overview", ["a/CtrlPhase", "a/Gear", "a/Alt", COND + "c1", "a/Mode"]);
  expect(n).toBe(3);                                                                  // Gear: asked, a state; Alt: asked, not
  expect(useApp.getState().ws.overviewRows).toEqual([{ kind: "state", name: "Mode" }, { kind: "state", name: "CtrlPhase" },
    { kind: "state", name: "Gear" }, { kind: "cond", id: "c1" }]);
  const why = useApp.getState().toasts.find((x) => x.key === "mrs-why")?.text ?? "";
  expect(why).toContain("Alt");
  expect(why).toContain("Mode");                                                      // on the strip already
  useApp.getState().undo();
  expect(useApp.getState().ws.overviewRows).toBeUndefined();
});

test("a condition is a row of the overview strip only; a closed file's signal is said to be gone", async () => {
  useApp.getState().commit((ws) => { ws.conditions = [{ id: "c1", name: "High", text: "Alt > 5" }] as never; return ws; });
  const r = await sortPicks("tab", [COND + "c1", "z/Mode", "a/Mode"], async () => false);
  expect(r).toEqual({ ok: ["a/Mode"], not: [], gone: ["z/Mode"], have: [], condTab: [COND + "c1"] });
});

test("MRp: with the overview strip folded away, an add from Ctrl+K keeps its automatic phase row and unfolds it", async () => {
  useApp.setState({ ovHidden: true });                                                // folded: it never asked the server
  setOverviewNow("a", []);
  const n = await addStateRows("overview", ["a/CtrlPhase", "a/Mode"]);
  expect(n).toBe(2);
  expect(useApp.getState().ws.overviewRows).toEqual([{ kind: "state", name: "Mode" }, { kind: "state", name: "CtrlPhase" }]);
  expect(useApp.getState().ovHidden).toBe(false);
  useApp.getState().undo();
  expect(useApp.getState().ws.overviewRows).toBeUndefined();                          // one step
});

test("WA: a lane inside a plot is the recording of its lines; its name carries the tag when recordings mix", () => {
  const a = run("a", ["Roll"], { tag: "A", color: "#f00" }), b = run("b", ["Roll"], { tag: "B", color: "#00f" });
  a.signals.push(sig("a", "Mode", { labels: { 0: "MANUAL" } }));
  b.signals.push(sig("b", "Mode", { labels: { 0: "MANUAL" } }));
  reset([a, b]);
  useApp.getState().commit((ws) => {
    ws.tabs[0].plots = [{ id: "p1", title: "", signals: [{ sig: "a/Roll", color: "#111111", width: 1, scale: 1, offset: 0 }] }, { id: "p2", title: "", signals: [{ sig: "a/Roll", color: "#111111", width: 1, scale: 1, offset: 0 }] }] as never;
    ws.tabs[0].rows = 2; ws.tabs[0].sharedStates = ["a/Mode"]; return ws;
  });
  const runs = useApp.getState().runs;
  expect(laneInPlot(runs, "a/Mode", ["a/Roll"])).toBe("a/Mode");
  expect(laneInPlot(runs, "a/Mode", ["b/Roll"])).toBe("b/Mode");
  expect(laneInPlot(runs, "a/Mode", ["a/Roll", "b/Roll"])).toBe("a/Mode");      // mixed: the tab's, with its tag
  expect(laneName(runs, "a/Mode", ["a/Roll"])).toBe("Mode");
  expect(laneName(runs, "a/Mode", ["a/Roll", "b/Roll"])).toBe("Mode · A");
  // one plot swapped to B (one Undo): the band keeps A's lane (tagged), the swapped plot draws B's itself
  const before = useApp.getState().past.length;
  actions.showRecordingInstead(["p2"], "a", "b");
  expect(useApp.getState().past.length).toBe(before + 1);
  const [p1, p2] = tab().plots;
  expect(tabLanes(tab(), p1)).toEqual(["a/Mode"]);
  expect(tabLanes(tab(), p2)).toEqual(["b/Mode"]);
  useApp.getState().undo();
  expect(tabLanes(tab(), tab().plots[1])).toEqual([]);
});
