import { describe, expect, it } from "vitest";
import { programText, readProgram, restText, setProgram, setRest, setStartsIn, splitProgram, studyPlace } from "./program";
import { newSetupStudy, setRun, setRunOptions } from "./setup";
import type { Study } from "./studyTypes";

const study = (command: string, folder?: string): Study => {
  const s = setRun(newSetupStudy("s"), { where: "pc", command });
  return folder ? setRunOptions(s, { folder }) : s;
};
const has = (s: Study) => ({ submit: s.launcher?.submit, folder: s.launcher?.workdir?.folder });

describe("the command split into its program and the rest (RN-2)", () => {
  it.each([
    ["Program.exe -o x", ["Program.exe"], ["-o", "x"]],
    ["python sim.py {{params_file}}", ["python", "sim.py"], ["{{params_file}}"]],
    ["C:/py/python3.exe -u sim.py -a", ["C:/py/python3.exe", "-u", "sim.py"], ["-a"]],
    ["{{study_cli}} wrap {{study_dir}}/w.py --list {{params_files}}", ["{{study_cli}}", "wrap", "{{study_dir}}/w.py"], ["--list", "{{params_files}}"]],
    ["{{study_dir}}/bin/Program.exe -o x", ["{{study_dir}}/bin/Program.exe"], ["-o", "x"]],
    ["{{param_pairs}}", [], ["{{param_pairs}}"]],
    ["-o {{results_dir}}", [], ["-o", "{{results_dir}}"]],
    ["", [], []],
  ])("%s", (command, program, rest) => {
    expect(splitProgram(study(command).launcher!.submit!)).toEqual({ program, rest });
  });

  it("the program is shown with its folder, and the rest without it", () => {
    const s = study("Program.exe -o {{results_dir}}", "C:/My Tools/bin");
    expect(programText(s)).toBe('"C:/My Tools/bin/Program.exe"');
    expect(restText(s)).toBe("-o {{results_dir}}");
    expect(programText(study("python program.py -a", "{{study_dir}}/bin"))).toBe("python {{study_dir}}/bin/program.py");
    expect(programText(study("matlab -batch run", "D:/models"))).toBe("matlab");       // a name on the PATH: the folder is where it starts
  });

  it("a program typed: its file name goes into the command, its folder is where each run starts", () => {
    const s = setProgram(study("Old.exe -o {{results_dir}}"), "C:\\My Tools\\bin\\Program.exe");
    expect(has(s)).toEqual({ submit: ["Program.exe", "-o", "{{results_dir}}"], folder: "C:\\My Tools\\bin" });
    expect(has(setProgram(s, programText(s)))).toEqual(has(s));                        // shown and typed again: the same
    expect(has(setProgram(s, "Other.exe"))).toEqual({ submit: ["Other.exe", "-o", "{{results_dir}}"], folder: "C:\\My Tools\\bin" });
    expect(has(setProgram(s, "matlab"))).toEqual({ submit: ["matlab", "-o", "{{results_dir}}"], folder: undefined });
    expect(has(setProgram(s, ""))).toEqual({ submit: ["-o", "{{results_dir}}"], folder: undefined });
    expect(has(setProgram(study("a.exe"), "python C:/my sims/sim.py"))).toEqual({ submit: ["python", "sim.py"], folder: "C:/my sims" });
    expect(has(setProgram(study("a.exe -x"), "C:/work/study/bin/P.exe", "C:/work/study"))).toEqual({ submit: ["P.exe", "-x"], folder: "{{study_dir}}/bin" });
  });

  it("a whole command pasted in either card is taken whole", () => {
    expect(readProgram("C:/My Tools/P.exe -o x")).toEqual({ program: ["C:/My Tools/P.exe"], rest: ["-o", "x"] });
    expect(has(setProgram(study("a.exe -old"), "C:/T/P.exe -o x"))).toEqual({ submit: ["P.exe", "-o", "x"], folder: "C:/T" });
    expect(has(setRest(study(""), "Program.exe -o x"))).toEqual({ submit: ["Program.exe", "-o", "x"], folder: undefined });
    expect(has(setRest(study(""), "C:/T/P.exe -o x"))).toEqual({ submit: ["P.exe", "-o", "x"], folder: "C:/T" });
    expect(has(setRest(study("Program.exe -o x"), "Program.exe -y"))).toEqual({ submit: ["Program.exe", "-y"], folder: undefined });
  });

  it("what follows the program is never taken for one", () => {
    expect(has(setRest(study("wrapper.exe a"), "sim.exe -o x")).submit).toEqual(["wrapper.exe", "sim.exe", "-o", "x"]);
    expect(has(setRest(study("Program.exe -o x"), "")).submit).toEqual(["Program.exe"]);
  });

  it("a study opened is not rewritten, and a work folder per run keeps the full path in the command", () => {
    const s = study("python {{study_dir}}/sim.py {{params_file}}");
    expect(programText(s)).toBe("python {{study_dir}}/sim.py");
    const per = setRunOptions(study("P.exe -o x"), { perRun: true });
    const y = setProgram(per, "C:/T/Q.exe");
    expect(y.launcher?.submit?.[0]).toBe("C:/T/Q.exe");
    expect(y.launcher?.workdir?.per_run).toBe(true);
  });
});

describe("where a study is first saved", () => {
  const of = (submit: string[], folder?: string) => studyPlace({ version: 1, tables: [], launcher: { submit, submit_mode: "run", ...(folder ? { workdir: { folder } } : {}) } } as never);
  it("beside its program's folder, by the program's name", () => {
    expect(of(["Program", "-o", "x"], "/w/project/bin")).toEqual({ name: "Program", folder: "/w/project" });
    expect(of(["Program.exe"], "C:\\Tools\\MySim\\bin")).toEqual({ name: "Program", folder: "C:\\Tools\\MySim" });
    expect(of(["Program.exe"], "C:\\bin")).toEqual({ name: "Program", folder: "C:\\bin" });
    expect(of(["python", "sim.py"], "/w/p/src")).toEqual({ name: "sim", folder: "/w/p" });
    expect(of(["{{study_cli}}", "wrap", "{{study_dir}}/a.py"]).name).toBeUndefined();
  });
});

describe("Starts in (SWP-1)", () => {
  it("the round's folder: a program named by its file name gets its whole path, so it is still found", () => {
    const s = setStartsIn(study("Program.exe -o x", "C:/Tools/bin"), "", "", "C:/Tools/bin");
    expect(has(s)).toEqual({ submit: ["C:/Tools/bin/Program.exe", "-o", "x"], folder: undefined });
    expect(has(setStartsIn(s, "C:/Tools/bin", "C:/Tools/bin", "C:/Tools/bin"))).toEqual({ submit: ["Program.exe", "-o", "x"], folder: "C:/Tools/bin" });
  });
  it("another folder keeps the program's whole path; a script of python's too", () => {
    expect(has(setStartsIn(study("Program.exe -o x", "C:/Tools/bin"), "D:/work", "D:/work", "C:/Tools/bin")))
      .toEqual({ submit: ["C:/Tools/bin/Program.exe", "-o", "x"], folder: "D:/work" });
    expect(has(setStartsIn(study("python /sim/run.py -a"), "/sim", "/sim", "/sim"))).toEqual({ submit: ["python", "run.py", "-a"], folder: "/sim" });
  });
  it("a program that is no file (on the PATH, or the study's own runner) is left as typed", () => {
    expect(has(setStartsIn(study("matlab -batch run"), "D:/w", "D:/w", ""))).toEqual({ submit: ["matlab", "-batch", "run"], folder: "D:/w" });
    expect(has(setStartsIn(study("{{study_dir}}/bin/P.exe"), "{{study_dir}}", "/s", "/s/bin"))).toEqual({ submit: ["{{study_dir}}/bin/P.exe"], folder: "{{study_dir}}" });
  });
});
