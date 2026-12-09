import { describe, expect, it } from "vitest";
import { DEMOS, demoLineUp, type DemoGuide } from "./demoGuide";
import { EXAMPLE_TASKS } from "./exampleTasks";
import { CAPABILITIES } from "./capabilities";
import { en } from "./i18n/welcome";
import { he } from "./i18n/he/welcome";

/* EX: every example but the two that open as they always did has a line of two to four steps, each with a button
   and words in both languages; an example that opens in Sweeps has its line there. */
const ALL = EXAMPLE_TASKS.flatMap((g) => g.ids);
const words: Record<string, string> = en, hebrew: Record<string, string> = he;

describe("the examples' lines", () => {
  it("every example has one, except the two that open without", () => {
    expect(ALL.filter((id) => !DEMOS[id])).toEqual(["gncEndToEnd", "bridgeInspection"]);
    expect(Object.keys(DEMOS).filter((id) => !(ALL as string[]).includes(id))).toEqual([]);
  });
  it("two to four steps, each with its words and its button, and a last line", () => {
    for (const [id, d] of Object.entries(DEMOS)) {
      expect(d.steps.length, id).toBeGreaterThanOrEqual(2);
      expect(d.steps.length, id).toBeLessThanOrEqual(4);
      for (const k of [...d.steps.flatMap((s) => [s.text, s.act]), d.done]) {
        expect(k, id).toBeTruthy();
        expect(words[k!], `${id}: ${k}`).toBeTruthy();
        expect(hebrew[k!], `${id}: ${k} (he)`).toBeTruthy();
      }
      for (const s of d.steps) expect(typeof s.go, `${id}: ${s.text}`).toBe("function");
    }
  });
  it("no words are left of a step that is gone", () => {
    const used = new Set(Object.values(DEMOS).flatMap((d) => [...d.steps.flatMap((s) => [s.text, s.act]), d.done]) as string[]);
    const extra = new Set(["demoFailed", "demoStepOf", "demoFinish", "demoBenchEffTab"]);       // the line's own words; a tab a step makes
    expect(Object.keys(words).filter((k) => k.startsWith("demo") && !used.has(k) && !extra.has(k))).toEqual([]);
  });
  it("the Sweeps examples' lines are in Sweeps", () => {
    const sweeps = EXAMPLE_TASKS.find((g) => g.label === "exTaskManyRuns")!.ids;
    expect(Object.entries(DEMOS).filter(([, d]) => d.area === "sweeps").map(([id]) => id).sort()).toEqual([...sweeps].sort());
  });
  it("a Sweeps line shows in Recordings only over the report or the recordings its step opened", () => {
    const g: DemoGuide = { id: "sweepTable", runs: [], step: 1 };
    const s = { demoGuide: g, runs: [{ id: "r1" }], startOpen: false };
    expect(demoLineUp({ ...s, panel: "data" })).toBe(false);
    expect(demoLineUp({ ...s, panel: "report" })).toBe(true);
    expect(demoLineUp({ ...s, panel: "log", demoGuide: { ...g, id: "folderOfFlights", runs: ["r1"] } })).toBe(true);
    expect(demoLineUp({ ...s, panel: "log", demoGuide: { ...g, id: "folderOfFlights", runs: ["gone"] } })).toBe(false);
    // a recordings example: over its files, not over the welcome screen
    expect(demoLineUp({ ...s, panel: "data", demoGuide: { id: "bench", runs: ["r1"] } })).toBe(true);
    expect(demoLineUp({ ...s, panel: "data", startOpen: true, demoGuide: { id: "bench", runs: ["r1"] } })).toBe(false);
  });
});

describe("what the app can do", () => {
  it("every Show me opens an example of the menu", () => {
    for (const c of CAPABILITIES) if (c.example) expect(ALL, c.id).toContain(c.example);
  });
});
