/* SM-E19: the helpers of Run settings' command field - ready commands made from the study, a placeholder put in at the
   caret. */
import { describe, expect, it } from "vitest";
import { applyPreset, inputNames, insertAt, insertItems, presets, programWord } from "./commandPresets";
import { newSetupStudy, runWhere, setParam, setRun, setScenario } from "./setup";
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
