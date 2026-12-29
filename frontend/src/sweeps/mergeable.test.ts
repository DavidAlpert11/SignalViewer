import { describe, expect, it } from "vitest";
import { madeAlready, mergeable } from "./mergeable";
import type { Study } from "./state";

const table = (id: string, path: string, merged = false) => ({ id, name: id, recipe: path ? { path } : {}, merged });
const study = (tables: ReturnType<typeof table>[], more: Partial<Study> = {}) => ({ tables, picked: [], ...more }) as unknown as Study;

describe("what Data's merge card offers", () => {
  it("this tab's tables, and by their files those of other tabs", () => {
    const got = mergeable([study([table("a", "/a.csv")]), study([table("b", "/b.csv")])], 0);
    expect(got.map((x) => [x.table.id, x.path])).toEqual([["a", undefined], ["b", "/b.csv"]]);
  });
  it("never a file twice, a made table, a study's own round table or rows with no file", () => {
    const studies = [study([table("a", "/a.csv"), table("m", "", true)]), study([table("a2", "/a.csv"), table("r", "")]), study([table("c", "/c.csv")], { studyTable: "T1" })];
    expect(mergeable(studies, 0).map((x) => x.table.id)).toEqual(["a"]);
  });
  it("nothing for rows that are recordings", () => expect(mergeable([study([table("a", "/a.csv")], { recordings: true })], 0)).toEqual([]));
});

describe("a table that is merged already (FIN-1 A1)", () => {
  const spec = { how: "concat" as const, keys: [], source: "_source", dedupe: false };
  const made = { id: "m", name: "a + b", merged: true, recipe: { merge: { ...spec, names: ["a", "b"], parts: [{ path: "/a.csv" }, { path: "/b.csv" }] } } };
  const s = study([table("a", "/a.csv"), table("b", "/b.csv"), made as never]);
  const parts = () => mergeable([s], 0);
  it("is said, not offered to be made a second time", () => {
    expect(madeAlready(s, parts(), spec)?.name).toBe("a + b");
    expect(madeAlready(s, [...parts()].reverse(), spec)?.name).toBe("a + b");
  });
  it("another way, another column or other tables make another one", () => {
    expect(madeAlready(s, parts(), { ...spec, how: "join" })).toBeUndefined();
    expect(madeAlready(s, parts(), { ...spec, source: "version" })).toBeUndefined();
    expect(madeAlready(s, parts(), { ...spec, dedupe: true })).toBeUndefined();
    expect(madeAlready(s, [...parts(), { table: table("c", "/c.csv") as never }], spec)).toBeUndefined();
  });
});
