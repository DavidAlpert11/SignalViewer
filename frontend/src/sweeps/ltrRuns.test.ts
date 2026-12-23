import { describe, expect, it } from "vitest";
import { ltrRuns } from "./ltrRuns";

const runs = (x: string) => ltrRuns(x).filter((p) => p.ltr).map((p) => p.text);

describe("ltrRuns: the technical runs of a Hebrew sentence", () => {
  it("leaves a text with no Hebrew as it is", () => {
    expect(ltrRuns("Press Run round 1: program.py -o ../stat")).toEqual([{ text: "Press Run round 1: program.py -o ../stat", ltr: false }]);
  });
  it("keeps a whole command line as one run, without the Hebrew prefix's hyphen or the sentence's full stop", () => {
    expect(runs("כל אחת מופעלת בתוך bin כ-program.py -o ../stat/round_1 -per <n> ../model/config.xml:distance <d> wind <w>. הקבצים"))
      .toEqual(["bin", "program.py -o ../stat/round_1 -per <n> ../model/config.xml:distance <d> wind <w>"]);
  });
  it("keeps a flag's own hyphen and a path's leading dots", () => {
    expect(runs("הנתיב של -o יחסי, ונשלח כ-\u200e../model/config.xml:distance, ואילו")).toEqual(["-o", "../model/config.xml:distance"]);
  });
  it("leaves the sentence's brackets and numbers to the sentence", () => {
    expect(runs("(כאן sweep_wrapper.py, 3 בכל פעם) ועוד 8 ריצות (kp, kd).")).toEqual(["sweep_wrapper.py", "(kp, kd)"]);
    expect(runs("כל סבב בתיקייה משלו (stat/round_2 ...), והשורות")).toEqual(["(stat/round_2 ...)"]);
  });
  it("gives back every character, in order", () => {
    const s = "לחצו: -mc {{mc_count}} (ריצה אחת), ואז abs(x) בסוף.";
    expect(ltrRuns(s).map((p) => p.text).join("")).toBe(s);
    expect(runs(s)).toEqual(["-mc {{mc_count}}", "abs(x)"]);
  });
});
