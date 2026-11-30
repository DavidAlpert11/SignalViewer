import { describe, expect, it } from "vitest";
import { pandasCode } from "./pandasCode";
import type { RunInfo } from "./api";

const run = (id: string, path: string, format = "csv") => ({ id, name: path.split(/[\\/]/).pop(), path, format, signals: [] }) as unknown as RunInfo;

describe("pandasCode", () => {
  it("one file: one DataFrame of the plot's signals, the span when given", () => {
    const code = pandasCode(["r1/ATT.Roll", "r1/ATT.Pitch"], [run("r1", "C:\\logs\\f 1.bin", "bin")], [1.5, 30]);
    expect(code).toContain('df = sv.load("C:\\\\logs\\\\f 1.bin").to_dataframe(["ATT.Roll", "ATT.Pitch"], t0=1.5, t1=30)');
    expect(code).toContain("print(df.head())");
  });
  it("two files: one DataFrame each; a derived signal named in a comment", () => {
    const code = pandasCode(["a/x", "b/x", "derived/x_minus"], [run("a", "/d/a.csv"), run("b", "/d/b.csv"), run("derived", "", "derived")]);
    expect(code).toContain('df1 = sv.load("/d/a.csv").to_dataframe(["x"])');
    expect(code).toContain('df2 = sv.load("/d/b.csv")');
    expect(code).toContain("# made in the app, not in a file: x_minus");
  });
});
