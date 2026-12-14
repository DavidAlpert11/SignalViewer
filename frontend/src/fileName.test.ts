import { describe, expect, it } from "vitest";
import { safeFileName } from "./fileName";

describe("safeFileName", () => {
  it("turns a study title with a colon into a name every system saves", () => {
    expect(safeFileName("PID in wind: an exe per run.svstudy.json")).toBe("PID in wind - an exe per run.svstudy.json");
  });
  it("replaces the other characters Windows refuses", () => {
    expect(safeFileName('a<b>c"d/e\\f|g?h*i.csv')).toBe("a_b_c_d_e_f_g_h_i.csv");
  });
  it("leaves an ordinary name as it is", () => {
    expect(safeFileName("pid_run 2.svstudy.json")).toBe("pid_run 2.svstudy.json");
    expect(safeFileName("")).toBe("");
  });
  it("drops the dots and spaces Windows drops at the end of a name", () => {
    expect(safeFileName("study. .csv")).toBe("study.csv");
  });
});
