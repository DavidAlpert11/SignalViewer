/* SM-E19: the helpers of Run settings' command field - ready commands made from the study, a placeholder put in at the
   caret. */
import { describe, expect, it } from "vitest";
import { addSeed, applyPreset, cutMiddle, exampleArgs, inLine, insertArg, isolated, shellPieces, inputNames, insertAt, insertItems, pieces, presets, programWord, readyArgs, roundWrites, seedGiven, shownStudy } from "./commandPresets";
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
    expect(p[0]).toEqual({ id: "pairs", command: `"C:/My Tools/sim.exe" ${PAIRS}`, where: "pc" });
  });
  it("is the three usual cases, the seed in the first for a Monte Carlo study", () => {
    const p = presets(study());
    expect(p.map((x) => x.id)).toEqual(["pairs", "params_file", "wrapper"]);
    expect(p[1].command).toBe("Program.exe {{params_file}}");
    expect(p[2].command).toBe("Program.exe --list {{params_files}}");
    expect(presets({ ...study(), monte_carlo: { count: 5 } } as Study)[0].command).toContain("-seed {{seed}}");
  });
  it("replaces the command and says who runs it", () => {
    const s = study("old.exe 1");
    const p = presets(s);
    expect(applyPreset(s, p[0]).launcher?.submit).toEqual(["old.exe", "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"]);
    expect(runWhere(applyPreset(s, p[2]))).toBe("wrapper");
    expect(runWhere(applyPreset(setRun(s, { where: "wrapper" }), p[0]))).toBe("pc");
  });
});

describe("ready arguments", () => {
  const all = () => readyArgs(study());
  const of = (id: string) => all().find((x) => x.id === id)!;
  it("are made from the study's columns", () => {
    expect(inputNames(study())).toEqual(["azimuth", "distance", "wind"]);
    expect(all().map((x) => x.id)).toEqual(["results_dir", "results_file", "by_name", "pairs", "in_order", "params_file", "run_index"]);
    expect(of("by_name").piece).toBe("--azimuth {{azimuth}} --distance {{distance}} --wind {{wind}}");
    expect(of("in_order").piece).toBe("{{azimuth}} {{distance}} {{wind}}");
    expect(readyArgs(newSetupStudy("empty")).map((x) => x.id)).not.toContain("by_name");
    expect(readyArgs(setRun(study(), { where: "wrapper" })).map((x) => x.id)).toEqual(["results_dir", "params_files", "envelope"]);
  });
  it("are known when in the line, whatever the option before them", () => {
    expect(inLine("--out {{results_dir}} -x", of("results_dir"))).toBe(true);
    expect(inLine("-o {{results_file}}", of("results_dir"))).toBe(false);
    expect(inLine("-v {{param_pairs}}", of("pairs"))).toBe(true);
    expect(inLine("-perdata {{param_count}} {{param_pairs}}", of("pairs"))).toBe(true);
    const named = of("by_name"), order = of("in_order");
    expect([inLine(named.piece, named), inLine(named.piece, order)]).toEqual([true, false]);
    expect([inLine(order.piece, named), inLine(order.piece, order)]).toEqual([false, true]);
  });
  it("are cut into words and placeholders", () => {
    expect(pieces("-o {{results_dir}} -x")).toEqual([{ text: "-o ", name: false }, { text: "{{results_dir}}", name: true }, { text: " -x", name: false }]);
  });
});

describe("a whole command", () => {
  const mc = () => ({ ...study(), monte_carlo: { count: 5 } }) as Study;
  it("has the run's number and the pairs, and in Monte Carlo the seed before them", () => {
    expect(exampleArgs(study())).toBe(PAIRS);
    expect(exampleArgs(mc())).toBe("-o {{results_dir}} -per {{run_index}} -mc 1 -seed {{seed}} -perdata {{param_count}} {{param_pairs}}");
    expect(presets(mc())[0].command).toBe(`Program.exe ${exampleArgs(mc())}`);
  });
  it("offers the seed as a ready argument only in Monte Carlo", () => {
    expect(readyArgs(study()).map((x) => x.id)).not.toContain("seed");
    const seed = readyArgs(mc()).find((x) => x.id === "seed")!;
    expect(seed.piece).toBe("-mc 1 -seed {{seed}}");
  });
  it("gets the seed before -perdata, once", () => {
    const line = "-o {{results_dir}} -perdata {{param_count}} {{param_pairs}}";
    expect(addSeed(line)).toBe("-o {{results_dir}} -mc 1 -seed {{seed}} -perdata {{param_count}} {{param_pairs}}");
    expect(addSeed(addSeed(line))).toBe(addSeed(line));
    expect(addSeed("-mc 1 -x")).toBe("-mc 1 -x -seed {{seed}}");
    expect(insertArg(line, "-per {{run_index}}", null).text).toBe("-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}");
    expect(insertArg(line, "-x", 0).text).toBe(`-x ${line}`);
  });
  it("a seed written as a value becomes the run's: never a second -seed", () => {
    const pasted = "-o {{results_dir}} -mc 1 -seed 123 -per {{run_index}} -perdata {{param_count}} {{param_pairs}}";
    expect(addSeed(pasted)).toBe(pasted.replace("123", "{{seed}}"));
    expect(addSeed("--seed=123 {{param_pairs}}")).toBe("--seed={{seed}} {{param_pairs}}");
    expect(addSeed('-x 1 --random-seed "7"')).toBe("-x 1 --random-seed {{seed}}");
    expect(addSeed("-seeds 4 -x")).toBe("-seeds 4 -x -mc 1 -seed {{seed}}");          // another option
    expect(addSeed(addSeed(pasted))).toBe(addSeed(pasted));
    expect([pasted, addSeed(pasted), "-seeds 4"].map(seedGiven)).toEqual([true, false, false]);
  });
  it("is what is shown as run 1 while nothing follows the program", () => {
    expect(shownStudy(study()).launcher?.submit?.join(" ")).toBe(`Program.exe ${PAIRS}`);
    expect(shownStudy(study("p.exe")).launcher?.submit?.join(" ")).toBe(`p.exe ${PAIRS}`);
    expect(shownStudy(study("p.exe -x 1")).launcher?.submit).toEqual(["p.exe", "-x", "1"]);
    // a wrapper's list is of files made of a template: a study with none was refused, and *Reading...* stood for ever
    const farm = { ...study("p.exe"), launcher: { submit: ["p.exe"], submit_mode: "round" as const } };
    expect(shownStudy(farm).launcher?.submit?.join(" ")).toContain("--list {{params_files}}");
    expect(shownStudy(farm).launcher?.params_template).toBe("{}");
    expect(shownStudy({ ...farm, launcher: { ...farm.launcher, params_template: "<a/>" } }).launcher?.params_template).toBe("<a/>");
  });
  it("is cut into words that join back to it, each isolated", () => {
    const line = 'p.exe -o "C:\\my runs\\r 1" \'a b\' 2 ]עצכעג 1';
    expect(shellPieces(line).join("")).toBe(line);
    expect(shellPieces(line).filter((w) => w.trim())).toEqual(["p.exe", "-o", '"C:\\my runs\\r 1"', "'a b'", "2", "]עצכעג", "1"]);
    expect(isolated("a 1")).toBe("\u2066a\u2069 \u20661\u2069");
    expect(cutMiddle("short", 10)).toBe("short");
    expect(cutMiddle("D:/work/stat/study/round_1", 13)).toBe("D:/w…/round_1");
  });
});

describe("what a round writes", () => {
  const f = (over: object) => ({ round: 1, saved: true, study_dir: "D:/work", program_dir: "D:/work/bin", start: "", results_dir: "D:/work/stat/x/round_1", results_arg: "", pattern: "*.csv", error: "", clean: null, ...over });
  it("is the whole path with a file's name, also before the study is saved", () => {
    expect(roundWrites(f({}), "", "{{study_dir}}/stat", "*.csv")).toEqual({ path: "D:/work/stat/x/round_1/*.csv", later: false, beside: "" });
    expect(roundWrites(f({ saved: false }), "D:/work/x.svstudy.json", "{{study_dir}}/stat", "*.txt")).toEqual({ path: "D:/work/stat/x/round_1/*.txt", later: true, beside: "" });
    expect(roundWrites(f({ saved: false, program_dir: "" }), "", "{{study_dir}}/stat", "*.csv")).toEqual({ path: "", later: true, beside: "stat/x/round_1/*.csv" });
    expect(roundWrites(f({ saved: false, results_dir: "D:/work/bin/stat" }), "", "{{program_dir}}/stat", "*.csv").later).toBe(false);
    expect(roundWrites(f({ run_folder: "run_{{run_index}}" }), "", "a", "r.csv").path).toBe("D:/work/stat/x/round_1/run_1/r.csv");
    expect(roundWrites(undefined, "", "a", "").path).toBe("");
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
