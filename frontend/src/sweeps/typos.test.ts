import { describe, expect, it } from "vitest";
import { renameTypo } from "./typos";
import type { Study } from "./studyTypes";

const study = { version: 1, tables: [{ id: "T1", paths: [], constraints: [], constrains: ["miss < 1"] }] } as unknown as Study;

describe("renameTypo", () => {
  it("renames the key to the one meant, leaving the study given as it was", () => {
    const got = renameTypo(study, { at: "tables[0].constrains", key: "constrains", meant: "constraints" })!;
    expect(got.tables[0]).toEqual({ id: "T1", paths: [], constraints: ["miss < 1"] });
    expect("constrains" in study.tables[0]).toBe(true);
  });
  it("does not write over a key that holds something, nor invent one", () => {
    const set = { ...study, tables: [{ ...study.tables[0], constraints: ["a > 0"] }] } as Study;
    expect(renameTypo(set, { at: "tables[0].constrains", key: "constrains", meant: "constraints" })).toBeNull();
    expect(renameTypo(study, { at: "tables[1].constrains", key: "constrains", meant: "constraints" })).toBeNull();
  });
});
