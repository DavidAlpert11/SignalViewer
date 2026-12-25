/* GEN: the shared vectors of the plain reading of names - run here and by pytest (backend/tests/test_plain_names.py). */
import { describe, expect, it } from "vitest";
import DOC from "../../tests/data/plain_name_cases.json";
import { setpointPairs } from "./desired";
import { detectObjects } from "./objectDetect";
import { oneSource, pairKey, plain } from "./plainNames";

describe("names written another way", () => {
  for (const c of DOC.names) it(c.name, () => expect({ plain: plain(c.name), ...pairKey(c.name) }).toEqual({ plain: c.plain, key: c.key, cmd: c.cmd }));
  for (const c of DOC.pairs) it(`pairs of ${c.names.join(", ")}`, () => expect(setpointPairs(c.names.map((n) => `r/${n}`)).map((p) => [p.setpoint.slice(2), p.measured.slice(2)])).toEqual(c.pairs));
  for (const c of DOC.sources) it(`sources of ${c.names.join(", ")}`, () => expect(Object.fromEntries(oneSource(c.names))).toEqual(c.sources));
  it("an object keeps the name it is written with", () => {
    const of = (names: string[]) => detectObjects({ id: "r", name: "a.csv", signals: names.map((n) => ({ id: `r/${n}`, name: n })) } as never).candidates.map((c) => [c.name, c.cls]);
    expect(of(["truthLat", "truthLon", "truthAlt", "insLat", "insLon"])).toEqual([["truth", "truth"], ["ins", "navigation"]]);
    expect(of(["אמת.קו_רוחב", "אמת.קו_אורך", "אמת.גובה"])).toEqual([["אמת", "truth"]]);
  });
});
