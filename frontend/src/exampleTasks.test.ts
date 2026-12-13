import { describe, expect, it } from "vitest";
import type { ExampleId } from "./api";
import { EXAMPLE_TASKS, FEATURED } from "./exampleTasks";
import { en as welcome } from "./i18n/welcome";
import { en as templates } from "./i18n/templates";

/* EX: the examples are one list in one order - the server's (backend/app/routes/fs.py EXAMPLE_SETS; a backend test
   keeps that side). Help -> Examples shows every one of them once; the welcome cards are six of them. */
const ORDER: ExampleId[] = ["ardupilot", "bench", "servoStep", "simVsFlight", "gncEndToEnd", "bridgeInspection", "ballistics", "investigate",
  "engineMap", "serialLink", "gpsNmea", "canBus", "reportDemo", "sweepTable", "sweepAssumptions", "folderOfFlights", "smartSweepDemo",
  "runEnvelope"];

describe("the examples' menu", () => {
  it("lists the eighteen examples once, in the server's order", () => {
    expect(EXAMPLE_TASKS.flatMap((g) => g.ids)).toEqual(ORDER);
  });
  it("has a label for every group", () => {
    const strings: Record<string, string> = welcome;
    for (const g of EXAMPLE_TASKS) expect(strings[g.label], g.label).toBeTruthy();
  });
  it("shows six of them as welcome cards, each with its picture's words", () => {
    expect(FEATURED).toHaveLength(6);
    expect(new Set(FEATURED).size).toBe(6);
    const strings: Record<string, string> = welcome;
    for (const id of FEATURED) {
      expect(ORDER).toContain(id);
      expect(strings[`exampleAlt_${id}`], id).toBeTruthy();
    }
    // no words left for a picture that is no longer a card
    expect(Object.keys(strings).filter((k) => k.startsWith("exampleAlt_")).sort()).toEqual(FEATURED.map((id) => `exampleAlt_${id}`).sort());
  });
  it("labels start in lower case and end without a full stop (one style)", () => {
    const all: Record<string, string> = { ...welcome, ...templates };
    const labels = Object.keys(all).filter((k) => /^example[A-Z][A-Za-z]*$/.test(k) && !k.endsWith("Desc"));
    expect(labels).toHaveLength(ORDER.length);
    for (const k of labels) expect(all[k], k).toMatch(/^[a-z].*[^.]$/);
  });
});
