/* The owner, 2026-12-23: an opened brace in the command shows what can be put there. */
import { describe, expect, it } from "vitest";
import { complete, completionAt, insertItems, matching, runOfStudy } from "./commandPresets";
import { newSetupStudy, setPlanRole } from "./setup";

describe("the command's completion", () => {
  it("starts at the first brace and ends with the placeholder", () => {
    expect(completionAt("Program.exe -o {", 16)).toEqual({ from: 15, typed: "" });
    expect(completionAt("Program.exe -o {{res", 20)).toEqual({ from: 15, typed: "res" });
    expect(completionAt("-o {{results_dir}} -x", 21)).toBeNull();
    expect(completionAt("-o {{results_dir}}", 18)).toBeNull();
  });
  it("puts the whole placeholder in, braces already there not doubled", () => {
    expect(complete("a -o {{re -per 1", 9, "results_dir")).toEqual({ text: "a -o {{results_dir}} -per 1", caret: 20 });
    expect(complete("a {{re}} b", 6, "results_dir").text).toBe("a {{results_dir}} b");
    expect(complete("a {", 3, "run_index").text).toBe("a {{run_index}}");
  });
  it("finds by name first, then by the meaning, and offers the study's own columns", () => {
    const items = insertItems(setPlanRole(newSetupStudy(), "azimuth", "param"));
    const said = (x: { name: string }) => (x.name === "results_dir" ? "The results folder of this round" : x.name);
    expect(matching(items, "", said)).toHaveLength(items.length);
    expect(matching(items, "azi", said).map((x) => x.name)).toEqual(["azimuth"]);
    expect(matching(items, "folder", said).map((x) => x.name)).toContain("results_dir");
    expect(matching(items, "zzz", said)).toEqual([]);
  });
});

describe("how another study runs, taken into this one", () => {
  it("keeps the command and the folders, the other study's own folder as a full path, and nothing of its rounds", () => {
    const other = { ...newSetupStudy("a"), launcher: { submit: ["Program.exe", "-c", "{{study_dir}}/cfg.xml", "{{param_pairs}}"], submit_mode: "run" as const,
      workdir: { folder: "../Tools/bin" }, results: { dir: "{{program_dir}}/stat/round_{{round}}", pattern: "stat_*.csv", clean: "always" as const, relative: true } } };
    const l = runOfStudy(other, "C:\\work\\a.svstudy.json").launcher;
    expect(l.submit).toEqual(["Program.exe", "-c", "C:\\work/cfg.xml", "{{param_pairs}}"]);
    expect(l.workdir).toEqual({ folder: "C:\\work/../Tools/bin" });
    expect(l.results).toEqual({ dir: "{{program_dir}}/stat/round_{{round}}", pattern: "stat_*.csv", relative: true });      // emptying: never
  });
});
