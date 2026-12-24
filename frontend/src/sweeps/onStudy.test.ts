import { describe, expect, it } from "vitest";
import { onStudy } from "./keptStudies";

type St = Parameters<typeof onStudy>[0];
const tab = (path: string, o: object = {}) => ({ tableId: path, path, tables: [{ id: path, recipe: { path } }], ...o });
const st = (active: number, paths = ["tables/a.csv"], open = true) => ({ active, studies: [tab("/w/next/collected_T1.csv", { studyTable: "T1" }), tab("/w/tables/a.csv"), tab("/x/b.csv"),
  { tableId: "m", path: "", tables: [{ id: "m", recipe: { merge: { parts: [{ path: "/w/tables/a.csv" }, { path: "/x/b.csv" }] } } }] }],
  common: { open, path: "/w/s.svstudy.json", study: { tables: [{ id: "T1", paths }] } } }) as unknown as St;

describe("J1: is the study in hand what is on screen", () => {
  it("its rounds' table, a file it names (from its own folder), one put together with that, and no table at all", () => {
    expect([0, 1, 3, -1].map((i) => onStudy(st(i)))).toEqual([true, true, true, true]);
    expect(onStudy(st(1, ["../w/tables/a.csv"]))).toBe(true);
  });
  it("not a table opened beside it, and none when no study is open", () => {
    expect(onStudy(st(2))).toBe(false);
    expect(onStudy(st(1, ["next/round_*/collected_T1.csv"]))).toBe(false);
    expect(onStudy(st(2, [], false))).toBe(false);
  });
});
