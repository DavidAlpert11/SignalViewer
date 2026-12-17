import { describe, expect, it } from "vitest";
import type { ExampleId } from "./api";
import { EXAMPLE_AREAS, EXAMPLE_AREAS_ORDER, EXAMPLE_TASKS, FEATURED, galleryIds } from "./exampleTasks";
import { en as welcome } from "./i18n/welcome";
import { en as templates } from "./i18n/templates";

/* EX: the examples are one list in one order - the server's (backend/app/routes/fs.py EXAMPLE_SETS; a backend test
   keeps that side). Help -> Examples shows every one of them once; the welcome cards are six of them. */
const ORDER: ExampleId[] = ["ardupilot", "bench", "servoStep", "homework", "simVsFlight", "gncEndToEnd", "gncSplit", "bridgeInspection", "ballistics", "investigate",
  "engineMap", "paramChange", "navFault", "serialLink", "gpsNmea", "canBus", "reportDemo", "sweepTable", "sweepAssumptions", "folderOfFlights", "smartSweepDemo",
  "runEnvelope"];

describe("the examples' menu", () => {
  it("lists the twenty-two examples once, in the server's order", () => {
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

describe("the welcome gallery (SX11)", () => {
  it("puts every example in at least one area, every area has examples", () => {
    for (const id of ORDER) expect(EXAMPLE_AREAS[id].length, id).toBeGreaterThan(0);
    for (const a of EXAMPLE_AREAS_ORDER) expect(galleryIds(a, ORDER).length, a).toBeGreaterThan(0);
  });
  it("shows the six first, then every example once", () => {
    const all = galleryIds("all", ORDER);
    expect(all.slice(0, FEATURED.length)).toEqual(FEATURED);
    expect([...all].sort()).toEqual([...ORDER].sort());
    expect(galleryIds("featured", ORDER)).toEqual(FEATURED);
  });
  it("keeps only the examples the server has", () => {
    expect(galleryIds("messages", ["canBus", "bench"])).toEqual(["canBus"]);
  });
});
