// TR8: [[sweep NAME]] - the table's name read from the reference, matched against the tables open in Sweeps
import { describe, expect, test } from "vitest";
import { matchSweepName, resolveRef, sweepRef } from "./reportDoc";
import { initialWorkspace } from "./store";

describe("sweepRef", () => {
  test("no name: the active table, as before; across stays the server's", () => {
    expect(sweepRef("")).toEqual({ name: "", arg: "" });
    expect(sweepRef("across")).toEqual({ name: "", arg: "across" });
    expect(sweepRef("across payload_kg")).toEqual({ name: "", arg: "across payload_kg" });
  });
  test("a name, with or without across", () => {
    expect(sweepRef("drone_tuning")).toEqual({ name: "drone_tuning", arg: "" });
    expect(sweepRef(" my table.csv ")).toEqual({ name: "my table.csv", arg: "" });
    expect(sweepRef("payload_transfer across payload_kg")).toEqual({ name: "payload_transfer", arg: "across payload_kg" });
  });
});

describe("matchSweepName", () => {
  const names = ["drone_tuning.csv", "Payload_Transfer.csv", "merged"];
  test("any case, the extension optional", () => {
    expect(matchSweepName(names, "drone_tuning")).toBe(0);
    expect(matchSweepName(names, "DRONE_TUNING.CSV")).toBe(0);
    expect(matchSweepName(names, "payload_transfer")).toBe(1);
    expect(matchSweepName(names, "merged")).toBe(2);
  });
  test("not open, or two tables it could mean: none", () => {
    expect(matchSweepName(names, "nosuch")).toBe(-1);
    expect(matchSweepName(names, "")).toBe(-1);
    expect(matchSweepName(["a.csv", "a.parquet"], "a")).toBe(-1);
    expect(matchSweepName(["a.csv", "a.parquet"], "a.csv")).toBe(0);
  });
  test("two tables of one name: the active one when it is one of them", () => {
    expect(matchSweepName(["a.csv", "b.csv", "a.csv"], "a", 2)).toBe(2);
    expect(matchSweepName(["a.csv", "b.csv", "a.csv"], "a.csv", 1)).toBe(0);
    expect(matchSweepName(["a.csv", "a.parquet"], "a", 1)).toBe(1);
  });
});

describe("resolveRef [[sweep NAME]]", () => {
  test("a name not open says so in its place (en + he)", () => {
    const en = resolveRef(initialWorkspace(), "sweep nosuch", "en");
    expect(en.kind).toBe("error");
    expect(String((en as unknown as { error: string }).error)).toContain("nosuch is not open in Sweeps");
    expect(String((resolveRef(initialWorkspace(), "sweep nosuch", "he") as unknown as { error: string }).error)).toContain("nosuch");
  });
  test("plain [[sweep]] stays the part (the active table)", () => {
    const r = resolveRef(initialWorkspace(), "sweep", "en") as unknown as { kind: string; part?: string; arg?: string };
    expect(r.kind).toBe("part");
    expect(r.part).toBe("sweep");
    expect(r.arg).toBe("");
  });
});
