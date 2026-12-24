import { describe, expect, it } from "vitest";
import { answeredWith, type TableQuestion } from "./stripApi";

const q = (code: string, column: string) => ({ code, args: { column }, choices: [] }) as TableQuestion;

/* People test O3: *Change* wiped both answers. An answer given again takes the place of its own column's only. */
describe("an answer about an added table changed", () => {
  const now = { match: { D: "distance" }, unit: { azimuth: "same" as const }, values: { payload: 80 } };
  it("leaves the other columns' answers", () => {
    expect(answeredWith(now, q("missing_input", "payload"), { values: { payload: null } })).toEqual({ ...now, values: { payload: null } });
    expect(answeredWith(now, q("unit", "azimuth"), { unit: { azimuth: "other" } })).toEqual({ ...now, unit: { azimuth: "other" } });
  });
  it("a value in place of a column of the file, and the other way", () => {
    expect(answeredWith(now, q("missing_input", "distance"), { values: { distance: 5 } })).toEqual({ match: {}, unit: now.unit, values: { payload: 80, distance: 5 } });
    expect(answeredWith(now, q("missing_input", "payload"), { match: { M: "payload" } })).toEqual({ match: { D: "distance", M: "payload" }, unit: now.unit, values: {} });
  });
});
