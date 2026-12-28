import { describe, expect, it } from "vitest";
import { assign, labelsFor, typedTo, type Wanted } from "./letters";

describe("KEY-1: the letters over the controls", () => {
  it.each([0, 1, 26, 27, 51, 52, 120, 400])("%i controls: each its own label, none the beginning of another", (n) => {
    const all = labelsFor(n);
    expect(all.length).toBe(n);
    expect(new Set(all).size).toBe(n);
    for (const a of all) expect(all.filter((b) => b !== a && b.startsWith(a))).toEqual([]);
    expect(Math.max(0, ...all.map((x) => x.length))).toBeLessThanOrEqual(2);
  });
  it("the first ones are the keys under the fingers, one letter each", () => { expect(labelsFor(30).slice(0, 4)).toEqual(["a", "s", "d", "f"]); });
  it("a letter that begins pairs waits for the second; one that leads nowhere is none", () => {
    const all = labelsFor(27);
    expect(typedTo(all, "z")).toEqual({ at: -1, left: 2 });
    expect(all[typedTo(all, "zs").at]).toBe("zs");
    expect(typedTo(all, "zz")).toEqual({ at: -1, left: 0 });
  });
  const w = (id: string, rank = 2): Wanted => ({ id, words: id, rank });
  it("a letter of its name, and the same one the next time whatever else is on the screen", () => {
    const had = new Map<string, string>();
    expect(assign([w("Run"), w("Results"), w("Save")], had)).toEqual(["r", "e", "s"]);
    expect(assign([w("Search"), w("Reload"), w("Save"), w("Run")], had)).toEqual(["e", "l", "s", "r"]);
  });
  it("many controls: the main button and the tabs have one letter, rows of a list two; names in Hebrew have letters too", () => {
    const all = [...Array.from({ length: 60 }, (_, i) => w(`row ${i}`, 4)), w("הרצה", 1), w("Run 12 runs", 0)], got = assign(all, new Map());
    expect(got[61]).toBe("r");
    expect(got[60]).toHaveLength(1);
    expect(got.filter((x) => x.length === 2).length).toBeGreaterThan(30);
    expect(new Set(got).size).toBe(all.length);
  });
});
