import { describe, expect, it } from "vitest";
import { matlabCode } from "./matlabCode";
import type { RunInfo } from "./api";

const run = (id: string, path: string, format = "csv", column: string | null = "t [s]") =>
  ({ id, name: path.split(/[\\/]/).pop(), path, format, signals: [], timeAxis: { column } }) as unknown as RunInfo;

describe("matlabCode (N3)", () => {
  it("a CSV: readtable with the names as in the file, the span by its time column", () => {
    const code = matlabCode(["a/pitch_deg", "a/cmd"], [run("a", "C:\\lab\\step \"1\".csv")], [1, 4.5]);
    expect(code).toContain('T = readtable("C:\\lab\\step ""1"".csv", "VariableNamingRule", "preserve");');
    expect(code).toContain('T = T(:, {"t [s]", "pitch_deg", "cmd"});');
    expect(code).toContain('T = T(T.("t [s]") >= 1 & T.("t [s]") <= 4.5, :);');
    expect(code).toContain("head(T)");
    expect(code).not.toContain("py.");
  });
  it("a log: the app's reader through MATLAB's Python; a made signal in a comment", () => {
    const code = matlabCode(["b/ATT.Roll", "a/cmd", "derived/x"], [run("a", "/d/a.csv"), run("b", "/d/f.bin", "bin"), run("derived", "", "derived")]);
    expect(code).toContain('T1 = table(py.signalviewer.load("/d/f.bin").to_dataframe(py.list({"ATT.Roll"})));');
    expect(code).toContain("pip install signalviewer");
    expect(code).toContain("% made in the app, not in a file: x");
    expect(code).toContain("head(T1)\nhead(T2)");
  });
});
