/* SM-E19: the helpers of Run settings' command field - ready commands made from the study, a placeholder put in at the
   caret, a command kept as a template (what it keeps, what it never keeps, what taking it changes). */
import { describe, expect, it } from "vitest";
import { applyCommandTemplate, applyPreset, commandTemplate, inputNames, insertAt, insertItems, presets, programWord, unknownNames } from "./commandPresets";
import { newSetupStudy, runWhere, setParam, setResults, setRun, setRunOptions, setScenario } from "./setup";
import type { Study } from "./studyTypes";

function study(command = ""): Study {
  let s = newSetupStudy("x");
  s = setParam(s, "", { name: "azimuth", min: 0, max: 180, step: 10, count: 3, scale: "linear", values: [] });
  s = setParam(s, "", { name: "distance", min: 500, max: 3000, step: 250, count: 3, scale: "linear", values: [] });
  s = setScenario(s, "", { name: "wind", values: [0, 5] });
  return command ? setRun(s, { command }) : s;
}
const PAIRS = "-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}";

describe("Start from", () => {
  it("keeps the program of the command there is", () => {
    expect(programWord("")).toBe("Program.exe");
    expect(programWord("{{study_cli}} wrap x.py")).toBe("Program.exe");
    expect(programWord('"C:/My Tools/sim.exe" -x 1')).toBe('"C:/My Tools/sim.exe"');
    expect(programWord("python sim.py -x 1")).toBe("python sim.py");
    const p = presets(study('"C:/My Tools/sim.exe" -x 1'));
    expect(p[0]).toEqual({ id: "pairs", command: `"C:/My Tools/sim.exe" ${PAIRS}` });
  });
  it("is made from the study's columns, in Columns' order", () => {
    const s = study();
    expect(inputNames(s)).toEqual(["azimuth", "distance", "wind"]);
    const p = presets(s);
    expect(p.map((x) => x.id)).toEqual(["pairs", "flags", "params_file", "python", "by_number"]);        // no Monte Carlo: no {{seed}}
    expect(p[1].command).toBe("Program.exe -o {{results_dir}} --azimuth {{azimuth}} --distance {{distance}} --wind {{wind}}");
    expect(p[2].command).toBe("Program.exe {{params_file}}");
    expect(presets({ ...s, monte_carlo: { count: 5 } } as Study).map((x) => x.id)).toContain("pairs_mc");
    expect(presets(newSetupStudy("empty")).map((x) => x.id)).not.toContain("flags");                  // no columns yet
  });
  it("replaces the command; by number also sets that", () => {
    const s = study("old.exe 1");
    const p = presets(s);
    const a = applyPreset(s, p[0]);
    expect(a.launcher?.submit).toEqual(["old.exe", "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"]);
    expect(a.launcher?.by_number).toBeUndefined();
    expect(applyPreset(s, p[p.length - 1]).launcher?.by_number).toBeTruthy();
    expect(runWhere(applyPreset(setRun(s, { where: "wrapper" }), p[0]))).toBe("pc");
  });
});

describe("Insert", () => {
  it("puts the text at the caret with a space on each side", () => {
    expect(insertAt("prog -o", "{{results_dir}}", 7)).toEqual({ text: "prog -o {{results_dir}}", caret: 23 });
    expect(insertAt("prog  -x", "{{a}}", 5)).toEqual({ text: "prog {{a}} -x", caret: 10 });
    expect(insertAt("prog -x", "{{a}}", 0)).toEqual({ text: "{{a}} prog -x", caret: 5 });
    expect(insertAt("", "{{a}}", null)).toEqual({ text: "{{a}}", caret: 5 });
    expect(insertAt("prog", "{{a}}", null)).toEqual({ text: "prog {{a}}", caret: 10 });            // never focused: at the end
    expect(insertAt("prog OLD -x", "{{a}}", 5, 8)).toEqual({ text: "prog {{a}} -x", caret: 10 }); // in place of the selection
    expect(insertAt("ab", "{{a}}", 99, 3)).toEqual({ text: "ab {{a}}", caret: 8 });
  });
  it("offers what this study and this way of running know", () => {
    const names = (s: Study) => insertItems(s).map((x) => x.name);
    const pc = names(study("p.exe"));
    expect(pc.slice(0, 4)).toEqual(["results_dir", "param_pairs", "param_count", "run_index"]);
    expect(pc).toEqual(expect.arrayContaining(["azimuth", "distance", "wind", "params_file", "results_file", "run_id", "round", "study_dir", "round_dir"]));
    for (const never of ["program_dir", "study_cli", "sim_exe", "seed", "table", "params_files"]) expect(pc).not.toContain(never);
    expect(names({ ...study("p.exe"), monte_carlo: { count: 5 } } as Study)).toEqual(expect.arrayContaining(["seed", "mc_count", "mc_index"]));
    const wrapper = names(setRun(study("p.exe"), { where: "wrapper" }));
    expect(wrapper).toEqual(expect.arrayContaining(["params_files", "envelope", "results_dir"]));
    expect(wrapper).not.toContain("param_pairs");
  });
});

describe("My commands", () => {
  const full = (): Study => {
    let s = study(`Program.exe ${PAIRS}`);
    s = setRunOptions(s, { folder: "C:/Tools/bin", timeout: 60, retries: 2 });
    s = setResults(s, { dir: "{{program_dir}}/stat/round_{{round}}", pattern: "stat_*.csv", clean: "always", relative: true });
    s = setRun(s, { where: "pc", workers: 7 });
    s.launcher = { ...s.launcher, sources: { distance: "../model/config.xml" }, by_number: { flag: "-sweep" }, pairs_exclude: ["seed"] };
    return s;
  };
  it("keeps the command, how it runs and where the results go - never emptying, workers, limits, the variables' files", () => {
    const t = commandTemplate(full());
    expect(t).toEqual({ version: 1, launcher: { submit: ["Program.exe", ...PAIRS.split(" ")], submit_mode: "run", by_number: { flag: "-sweep" }, pairs_exclude: ["seed"],
      results: { dir: "{{program_dir}}/stat/round_{{round}}", pattern: "stat_*.csv", relative: true } } });
    expect(commandTemplate(full(), true).launcher.workdir).toEqual({ folder: "C:/Tools/bin" });
    for (const d of ["C:\\out\\stat", "/abs/stat", "\\\\server\\x"]) expect(commandTemplate(setResults(full(), { dir: d })).launcher.results).toEqual({ pattern: "stat_*.csv", relative: true });
    expect(JSON.stringify(commandTemplate(full(), true))).not.toMatch(/clean|local_workers|sources|on_fail|run_timeout|commands|params_template/);
  });
  it("taken into another study: its keys, and nothing of that study's emptying or workers changes", () => {
    let other = study("old.exe {{params_file}}");
    other = setRun(setResults(other, { clean: "never" }), { where: "pc", workers: 3 });
    const got = applyCommandTemplate(other, commandTemplate(full(), true));
    expect(got.launcher?.submit?.[0]).toBe("Program.exe");
    expect(got.launcher?.results).toMatchObject({ dir: "{{program_dir}}/stat/round_{{round}}", pattern: "stat_*.csv", relative: true, clean: "never" });
    expect(got.launcher?.local_workers).toBe(3);
    expect(got.launcher?.workdir).toEqual({ folder: "C:/Tools/bin" });
    expect(got.launcher?.by_number).toEqual({ flag: "-sweep" });
    expect(got.launcher?.sources).toBeUndefined();
    // a template without by number / relative takes them away; without a program folder the study keeps its own
    const plain = applyCommandTemplate(got, { version: 1, launcher: { submit: ["p.exe", "{{azimuth}}", "{{speed}}"], submit_mode: "run", results: { dir: "out/round_{{round}}" } } });
    expect(plain.launcher?.by_number).toBeUndefined();
    expect(plain.launcher?.results?.relative).toBeUndefined();
    expect(plain.launcher?.results?.clean).toBe("never");
    expect(plain.launcher?.workdir).toEqual({ folder: "C:/Tools/bin" });
    expect(unknownNames(plain, plain.launcher!.submit!)).toEqual(["speed"]);
    // a wrapper's command makes the study a wrapper's
    const w = applyCommandTemplate(got, { version: 1, launcher: { submit: ["python", "w.py", "--list", "{{params_files}}"], submit_mode: "round", run_as: "wrapper" } });
    expect(runWhere(w)).toBe("wrapper");
    expect(w.launcher?.results?.clean).toBe("never");
  });
});
