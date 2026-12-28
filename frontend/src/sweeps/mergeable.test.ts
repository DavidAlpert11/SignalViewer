import { describe, expect, it } from "vitest";
import { mergeable } from "./mergeable";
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
