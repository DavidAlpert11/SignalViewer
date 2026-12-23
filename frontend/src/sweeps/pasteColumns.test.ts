import { describe, expect, it } from "vitest";
import { swEn } from "./i18n";
import { swHe } from "../i18n/he/sweeps";
import { roleList } from "./columnRoles";
import { isMany, parsePaste, pasteColumns, ROLE_WORDS } from "./pasteColumns";
import { mcOf, newSetupStudy, planColumns, setMonteCarlo } from "./setup";

const rows = (text: string) => parsePaste(text).rows.map((r) => [r.name, r.values, r.role]);
const cols = (s: Parameters<typeof planColumns>[0]) => planColumns(s).map((c) => [c.name, c.role, c.text]);

describe("CO-1: columns pasted", () => {
  it("one cell is a name typed; several lines or a tab are many columns", () => {
    expect([isMany("azimuth"), isMany("azimuth\r\n"), isMany("a, b"), isMany("a\tb"), isMany("a\nb")]).toEqual([false, false, false, true, true]);
  });
  it("reads Excel's cells, commas and =, with a role in either language", () => {
    expect(rows('azimuth\t0:10:180\r\nwind\t0, 5\tScenario\r\nwind2\tתרחיש\t0\t5\r\n\r\nmiss_m\t\tOutput\r\n')).toEqual([
      ["azimuth", "0:10:180", null], ["wind", "0, 5", "hold"], ["wind2", "0, 5", "hold"], ["miss_m", "", "output"]]);
    expect(rows('a, 1, 2\nb = 0:5\nc,"0, 5",scenario\nd, פלט\ne\nf = scenario, 1, 2')).toEqual([
      ["a", "1, 2", null], ["b", "0:5", null], ["c", "0, 5", "hold"], ["d", "", "output"], ["e", "", null], ["f", "1, 2", "hold"]]);
  });
  it("knows every word of the role list, in both languages", () => {
    for (const r of roleList("plan")) for (const words of [swEn, swHe] as Record<string, string>[]) expect(ROLE_WORDS[words[r.one].toLowerCase()]).toBe(r.r);
  });
  it("takes the lines it can, says the others by number, updates what is there", () => {
    const one = pasteColumns(newSetupStudy("x"), "az\t1:3\nwind\t0, 5\tscenario\nmiss\toutput\n");
    expect([one.taken, one.bad]).toEqual([3, []]);
    const two = pasteColumns(one.study, "wind\t7\n\t5\n0:5\t1\naz\twords\nmiss\t3\nel\t2, 4\nkind\tA, B\toption");
    expect([two.taken, two.bad]).toEqual([3, [2, 3, 4, 5]]);
    expect(cols(two.study)).toEqual([["az", "param", "1:3"], ["wind", "hold", "7"], ["miss", "output", ""], ["el", "param", "2, 4"], ["kind", "option", "A, B"]]);
  });
  it("the seed column stays Monte Carlo's", () => {
    const s = pasteColumns(setMonteCarlo(newSetupStudy("x"), { on: true }), "seed\t1:4\naz\t1").study;
    expect(mcOf(s)?.seeds).toEqual([1, 2, 3, 4]);
    expect(cols(s)).toEqual([["az", "param", "1"]]);
  });
});
