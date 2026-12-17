// the "Made X" toast: its Undo deletes the made signal and its plot line (a made signal lives on the server)
import { beforeEach, expect, test, vi } from "vitest";
import { useApp } from "./store";
import { reset, run, sig } from "./test/fixtures";

vi.mock("./api", () => ({ api: {
  deleteDerived: vi.fn(async () => ({})), restoreDerived: vi.fn(async () => ({})),
  listRuns: vi.fn(async () => []), setTransformSpecs: vi.fn(async () => ({ previous: {}, runs: [] })),
} }));
vi.mock("./components/Overlays", () => ({ confirmAsk: vi.fn(async () => true), prompt: vi.fn(async () => null) }));
import { api } from "./api";
import { announceMade, deleteMadeSignals, dependentsOf, stepReads } from "./derivedOps";
import type { RunInfo } from "./api";

beforeEach(() => reset([run("a", ["Speed"]),
  { ...run("derived", []), format: "derived", signals: [sig("derived", "d(Speed)", { op: "derivative", sources: ["a/Speed"] } as never)] }]));

test("Undo on the made-signal toast deletes it from the server and from the plot", async () => {
  useApp.getState().commit((ws) => {
    ws.tabs[0].plots[0].signals = [{ sig: "derived/d(Speed)", color: "#000000", width: 1, scale: 1, offset: 0 }];
    return ws;
  });
  announceMade(["derived/d(Speed)"]);
  const t = useApp.getState().toasts.find((x) => x.action);
  expect(t?.text).toContain("d(Speed)");
  t!.action!.run();
  await vi.waitFor(() => expect(api.deleteDerived).toHaveBeenCalledWith("d(Speed)"));
  await vi.waitFor(() => expect(useApp.getState().ws.tabs[0].plots[0].signals).toHaveLength(0));
});

// IV1: a step on a signal that names a made signal depends on it like a recipe made from it does
const tf = (expr: string) => ({ transform: { expr } });
const runsWithSteps = (): RunInfo[] => [
  run("a", ["Speed"]),
  { ...run("a", []), id: "b", signals: [sig("b", "Alt", tf("x + {@derived:neg}"))] },       // a file's signal whose step names neg
  { ...run("derived", []), format: "derived", signals: [
    sig("derived", "twice", { op: "affine", sources: ["a/Speed"] } as never),
    sig("derived", "neg", { op: "negate", sources: ["derived/twice"] } as never),               // made from twice
    sig("derived", "other", { op: "abs", sources: ["a/Speed"], ...tf("x + {twice}") } as never), // its step names twice
    sig("derived", "onOther", { op: "abs", sources: ["derived/other"] } as never),             // made from other
    sig("derived", "free", { op: "abs", sources: ["a/Speed"], ...tf("x + {@a:Speed}") } as never),
  ] },
];

test("the signals a step names", () => {
  const all = runsWithSteps().flatMap((r) => r.signals);
  expect(stepReads(all.find((x) => x.id === "derived/other")!)).toEqual(["derived/twice"]);
  expect(stepReads(all.find((x) => x.id === "derived/free")!)).toEqual(["a/Speed"]);
  expect(stepReads(all.find((x) => x.id === "b/Alt")!)).toEqual(["derived/neg"]);
});

test("deleting a made signal takes what is made from it AND what a step on it names, through both", () => {
  const { made, stepsOn } = dependentsOf(runsWithSteps(), ["derived/twice"]);
  expect(made.map((x) => x.name)).toEqual(["twice", "neg", "other", "onOther"]);
  expect(stepsOn.map((x) => x.id)).toEqual(["b/Alt"]);
  expect(dependentsOf(runsWithSteps(), ["derived/free"]).made.map((x) => x.name)).toEqual(["free"]);
});

test("one Undo brings the made signals back, then their steps and the file signal's step", async () => {
  reset(runsWithSteps());
  vi.mocked(api.setTransformSpecs).mockClear();
  vi.mocked(api.restoreDerived).mockClear();
  await deleteMadeSignals(["derived/twice"]);
  expect(api.setTransformSpecs).toHaveBeenCalledWith({ "b/Alt": null });               // the step that names neg goes
  const t = useApp.getState().toasts.find((x) => x.action);
  await t!.action!.run();
  expect(vi.mocked(api.restoreDerived).mock.calls[0][0].map((x) => x.name)).toEqual(["twice", "neg", "other", "onOther"]);
  expect(vi.mocked(api.setTransformSpecs).mock.calls.at(-1)![0]).toEqual({ "derived/other": { expr: "x + {twice}" }, "b/Alt": { expr: "x + {@derived:neg}" } });
});
