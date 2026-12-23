/* SM-E19: Run settings' Folders block - where the results go is read from results.dir (never rewritten on open), the two
   ready choices write it, a browsed program folder is kept portable. */
import { describe, expect, it } from "vitest";
import { fixOnePlace, inProgram, RESULTS_IN_STUDY, newSetupStudy, portableFolder, programSub, resultsChoice, resultsTold, setResultsChoice, setRun } from "./setup";

describe("where the results go", () => {
  it("is read from results.dir as it is", () => {
    expect(resultsChoice("{{round_dir}}/results")).toBe("study");                       // a study of before
    for (const d of [RESULTS_IN_STUDY, "{{study_dir}}/stat/wing-2/round_{{round}}"]) expect(resultsChoice(d)).toBe("study");
    expect(resultsChoice("{{program_dir}}/stat/round_{{round}}")).toBe("program");
    expect(resultsChoice("{{program_dir}}\\stat")).toBe("program");
    for (const d of [undefined, "", "stat/round_{{round}}", "C:/out", "{{study_dir}}/stat", "{{round_dir}}/out"]) expect(resultsChoice(d)).toBe("other");
  });
  it("the sub-folder of the program folder", () => {
    expect(programSub("{{program_dir}}/stat/round_{{round}}")).toEqual({ sub: "stat", round: true });
    expect(programSub("{{program_dir}}/a/b")).toEqual({ sub: "a/b", round: false });
    expect(programSub("{{program_dir}}/round_{{round}}")).toEqual({ sub: "", round: true });
    expect(programSub("stat")).toEqual({ sub: "", round: false });
    expect(inProgram(" out\\deep/ ")).toBe("{{program_dir}}/out/deep/round_{{round}}");
    expect(inProgram("", true)).toBe("{{program_dir}}/round_{{round}}");
    expect(inProgram("stat", false)).toBe("{{program_dir}}/stat");
  });
  it("the two ready choices write the folder and how the command gets it - nothing else", () => {
    const s = setRun(newSetupStudy("x"), { command: "Program.exe -o {{results_dir}}" });
    s.launcher!.results = { ...s.launcher!.results, clean: "never", pattern: "stat_*.csv" };
    const p = setResultsChoice(s, "program", "");
    expect(p.launcher?.results).toMatchObject({ dir: "{{program_dir}}/stat/round_{{round}}", relative: true, clean: "never", pattern: "stat_*.csv" });
    const back = setResultsChoice(p, "study");
    expect(back.launcher?.results?.dir).toBe(RESULTS_IN_STUDY);
    expect(setResultsChoice({ ...s, launcher: { results: { dir: "{{round_dir}}/results" } } }, "study").launcher?.results?.dir).toBe("{{round_dir}}/results");
    expect(back.launcher?.results?.relative).toBeUndefined();
    expect(back.launcher?.results?.clean).toBe("never");
  });
  it("a browsed folder under the study's is kept from {{study_dir}}", () => {
    expect(portableFolder("C:\\Work\\study\\bin", "c:/work/study")).toBe("{{study_dir}}/bin");
    expect(portableFolder("/home/me/study", "/home/me/study/")).toBe("{{study_dir}}");
    expect(portableFolder("/home/me/study2/bin", "/home/me/study")).toBe("/home/me/study2/bin");
    expect(portableFolder("/home/Me/study/bin", "/home/me/study")).toBe("/home/Me/study/bin");
    expect(portableFolder("D:\\Tools\\bin\\", "")).toBe("D:/Tools/bin");
  });
  it("D4: puts right each place every run would share, or adds what is missing at the end", () => {
    const s = { ...newSetupStudy("x"), launcher: { submit: ["p.exe", "-per", "7", "-o", "out"] } };
    expect(fixOnePlace(s, [{ at: 2, arg: "{{run_index}}" }, { at: 4, arg: "{{results_dir}}" }]).launcher?.submit).toEqual(["p.exe", "-per", "{{run_index}}", "-o", "{{results_dir}}"]);
    expect(fixOnePlace({ ...s, launcher: { submit: ["p.exe"] } }, [{ at: 1, arg: "{{param_pairs}}" }]).launcher?.submit).toEqual(["p.exe", "{{param_pairs}}"]);
  });
  it("knows whether anything tells the program where to write", () => {
    const s = newSetupStudy("x");
    expect(resultsTold(s)).toBe(false);
    expect(resultsTold(setRun(s, { command: "p.exe {{params_file}}" }))).toBe(true);        // the made parameters file names "out"
    expect(resultsTold({ ...s, launcher: { submit: ["p.exe", "-o", "{{ results_dir }}"] } })).toBe(true);
    expect(resultsTold({ ...s, launcher: { submit: ["p.exe", "{{azimuth}}"] } })).toBe(false);
  });
});
