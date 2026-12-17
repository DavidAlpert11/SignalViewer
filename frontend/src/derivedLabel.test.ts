// WA (1.58.0): readable names of vector / attitude results - made from the op's params and its sources' sets; the id
// and the name (formulas, sessions) do not change, a name the user gave wins
import { beforeEach, expect, test } from "vitest";
import { signalName, useApp } from "./store";
import { reset, run, sig } from "./test/fixtures";
import { derivedLabel, derivedParts } from "./derivedLabel";
import type { RunInfo } from "./api";

const Q = ["q.w", "q.x", "q.y", "q.z"].map((n) => `a/${n}`);
const made = (name: string, sources: string[], params: Record<string, unknown>) =>
  sig("derived", name, { op: "vector", sources, params: { axis: 0, ...params } } as never);

let runs: RunInfo[];
beforeEach(() => {
  const a = run("a", ["q.w", "q.x", "q.y", "q.z", "Acc.x", "Acc.y", "Acc.z", "Gyr.x", "Gyr.y", "Gyr.z"]);
  const d = run("derived", [], { format: "derived" });
  d.signals = [
    made("q_euler321.roll", Q, { fn: "attconv", att: "quat", out: "euler", out_order: "321", group: "q_euler321" }),
    made("q_euler321_2.yaw", Q, { fn: "attconv", att: "quat", out: "euler", out_order: "321", group: "q_euler321_2" }),
    made("q_dcm.R12", Q, { fn: "attconv", att: "quat", out: "dcm", group: "q_dcm" }),
    made("q_cont.qw", Q, { fn: "attconv", att: "quat", out: "quat", group: "q_cont" }),
    made("Acc×Gyr.x", ["a/Acc.x", "a/Acc.y", "a/Acc.z", "a/Gyr.x", "a/Gyr.y", "a/Gyr.z"], { fn: "cross", group: "Acc×Gyr" }),
    made("my roll", Q, { fn: "attconv", att: "quat", out: "euler", out_order: "321", group: "q_euler321_3" }),
  ];
  reset([a, d]);
  runs = useApp.getState().runs;
});

const of = (name: string) => runs[1].signals.find((s) => s.name === name);

test("labels say what was made, in both languages; the component names by the glossary", () => {
  expect(derivedLabel(runs, of("q_euler321.roll"), "en")).toBe("q → Euler 3-2-1 · roll");
  expect(derivedLabel(runs, of("q_euler321.roll"), "he")).toBe("q ← אוילר 3-2-1 · גלגול");
  expect(derivedLabel(runs, of("q_euler321_2.yaw"), "en")).toBe("q → Euler 3-2-1 · yaw");
  expect(derivedLabel(runs, of("q_dcm.R12"), "en")).toBe("q → matrix · R12");
  expect(derivedLabel(runs, of("q_cont.qw"), "en")).toBe("q · continuous sign · qw");
  expect(derivedLabel(runs, of("Acc×Gyr.x"), "en")).toBe("Acc × Gyr · x");
  expect(derivedParts(runs, of("q_euler321.roll"), "en")).toEqual({ group: "q → Euler 3-2-1", comp: "roll" });
});

test("the name a person reads is the label; the id and the name stay; a user's own name wins", () => {
  expect(signalName(runs, "derived/q_euler321.roll")).toBe("q → Euler 3-2-1 · roll");
  expect(of("q_euler321.roll")!.id).toBe("derived/q_euler321.roll");
  expect(derivedLabel(runs, of("my roll"), "en")).toBeNull();
  expect(signalName(runs, "derived/my roll")).toBe("my roll");
  expect(signalName(runs, "a/q.w", false)).toBe("q.w");                 // a file's signal: its name, as before
});
