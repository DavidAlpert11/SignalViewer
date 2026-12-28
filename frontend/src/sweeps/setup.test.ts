import { describe, expect, it } from "vitest";
import { fileKind } from "./studyFile";
import SCHEMA from "../../../docs/dev/study.schema.json";
import { mcQuestion, mcSamples, mcWarnings, mcWriteBack, round1Parts, placeholderRef } from "./setup";
import { renameNames } from "./colRef";
import { defaultWorkers, farmKeys, mcOf, readSeeds, seedsText, setFarmOptions, setMonteCarlo, planColumns, setPlanRole, setEnvelope } from "./setup";
import { perRound, atEdge, setByNumber, numberColumns, setSource, setSources, applyParamsText, applyScenariosText, autoTemplate, newSetupStudy, params, paramsText, parseValues, readiness, removeParam, resultsRead, runWhere, setMerge, setNext, setResults, beyondSpace, widenSpace, handStudy,
  dropColumn, goalUnder, hasRuns, renameColumn, retarget, setFill, setOnly, setPlanTerm, hasGoal, planGoal, scenarios, scenariosText, setGoal, setPlanLimit, setPlanObjective, setPlanOther, setOutputs, setParam, setRun, setScenario, setupDone, setupFromResults, splitCommand, pickOf, setPick, setRunOptions, type FromTable } from "./setup";
import type { Study } from "./studyTypes";

/** SF1: Send runs - two parameters, one scenario column, the command (no output, no goal). */
function sendRuns() {
  let s = newSetupStudy("Roll tuning");
  s = setParam(s, "", { name: "a", min: 0, max: 2, step: 0.1, scale: "linear", values: [], count: 3 });
  s = setScenario(s, "", { name: "wind", values: parseValues("0, 5") });
  return setRun(s, { where: "pc", command: "python sim.py {{params_file}}" });
}

/** An older study from nothing (plan §4.7, 4): two parameters, one scenario column, an output and a goal typed in Set up, the command. */
function fromNothing() {
  let s = newSetupStudy("Roll tuning");
  s = setParam(s, "", { name: "a", min: 0, max: 2, step: 0.1, scale: "linear", values: [], count: 3 });
  s = setParam(s, "", { name: "b", min: 1, max: 3, step: 0.5, scale: "log", values: [], count: 2 });
  s = setScenario(s, "", { name: "wind", values: parseValues("0, 5") });
  s = setOutputs(s, ["err"]);
  s = setGoal(s, "err", "min", []);
  return setRun(s, { where: "pc", command: 'python "my sim.py" {{params_file}}' });
}

describe("Set up (C6)", () => {
  it("writes what varies, the scenarios and how to run into the study's own blocks", () => {
    const s = fromNothing();
    expect(s.shared).toEqual([{ name: "a" }, { name: "b" }]);
    expect(s.search?.params.a).toMatchObject({ min: 0, max: 2, step: 0.1, log: false });
    expect(s.search?.params.b.log).toBe(true);
    expect(s.start).toEqual({ grid: { a: 3, b: 2 }, scenarios: { T1: { wind: [0, 5] } } });
    expect(s.tables[0].roles).toEqual({ wind: "scenario", err: "output" });
    expect(s.tables[0].objective).toEqual({ expr: "err", sense: "min" });
    expect(s.launcher?.submit).toEqual(["python", "my sim.py", "{{params_file}}"]);
    expect(s.launcher?.local_workers).toBeUndefined();                       // D4: the default (cores - 1)
    expect(runWhere(s)).toBe("pc");
    expect(JSON.parse(autoTemplate(s).replace(/\{\{(\w+)\}\}/g, (_, n) => (n === "run_id" || n === "table" || n.startsWith("results_") ? n : "1")))).toEqual(
      { run_id: "run_id", table: "table", a: 1, b: 1, wind: 1, out: "results_file", out_dir: "results_dir" });
    expect(fileKind(s, 1)).toBe("svstudy");
  });

  it("says what round 1 will run and what is missing", () => {
    const empty = readiness(newSetupStudy());
    expect(empty.missing).toEqual(["params", "command"]);         // SF1: no output, no goal for round 1
    const r = readiness(fromNothing());
    expect(r.missing).toEqual([]);
    expect(r.counts).toEqual([3, 2]);
    expect([r.sets, r.combos, r.runs]).toEqual([6, 2, 12]);
    expect(r.full).toEqual([21, 5]);
    expect(r.fullRuns).toBe(21 * 5 * 2);
    const noRange = setParam(fromNothing(), "a", { name: "a", min: 2, max: 1, step: null, scale: "linear", values: [], count: 3 });
    expect(readiness(noRange).missing).toEqual(["range"]);
    expect(readiness(noRange).full).toBeNull();
  });

  it("SF1: round 1 is ready with what varies and a command; the loop asks for the goal", () => {
    const s = sendRuns();
    expect(readiness(s).missing).toEqual([]);
    expect(setupDone(s, false)).toEqual([true, true, true]);
    expect(hasGoal(s)).toBe(false);
    expect(hasGoal(fromNothing())).toBe(true);                    // an older study keeps its goal
    const limitsOnly = sendRuns();                                // limits alone are a goal (owner, 2026-12-14)
    limitsOnly.tables[0] = { ...limitsOnly.tables[0], constraints: ["overshoot < 5"] };
    expect(hasGoal(limitsOnly)).toBe(true);
    expect(setupDone(newSetupStudy(), false)).toEqual([false, false, false]);
  });

  it("renames and removes a parameter and a scenario everywhere it is written", () => {
    let s = fromNothing();
    s = setParam(s, "a", { ...params(s)[0], name: "kp" });
    expect(s.shared?.map((p) => p.name)).toEqual(["kp", "b"]);
    expect(Object.keys(s.search!.params)).toEqual(["b", "kp"]);
    expect(s.start?.grid).toEqual({ b: 2, kp: 3 });
    expect(s.launcher?.params_template).toContain('"kp": {{kp}}');
    s = removeParam(s, "b");
    expect(params(s).map((p) => p.name)).toEqual(["kp"]);
    s = setScenario(s, "wind", { name: "gusts", values: ["none", "strong"] });
    expect(scenarios(s)).toEqual([{ name: "gusts", values: ["none", "strong"] }]);
    expect(s.tables[0].roles).toEqual({ gusts: "scenario", err: "output" });
    expect(s.launcher?.params_template).toContain('"gusts": {{gusts}}');
    const values = setParam(s, "kp", { name: "kp", min: null, max: null, step: null, scale: "values", values: [1, 2, 4], count: 9 });
    expect(params(values)[0]).toMatchObject({ scale: "values", values: [1, 2, 4], count: 3 });
  });

  it("a template of the user's own is left alone; a farm launcher runs a round at once", () => {
    let s = fromNothing();
    s.launcher = { ...s.launcher, params_template: "<run kp='{{a}}'/>", template_auto: false };
    s = setParam(s, "", { name: "c", min: 0, max: 1, step: 0.5, scale: "linear", values: [], count: 2 });
    expect(s.launcher?.params_template).toBe("<run kp='{{a}}'/>");
    s = setRun(s, { where: "farm", command: "submit.bat {{round_dir}} {{params_files}}" });
    expect(s.launcher).toMatchObject({ local_workers: null, submit_mode: "round" });
    expect(splitCommand("a 'b c' \"d\"")).toEqual(["a", "b c", "d"]);
  });

  it("I have results: the set-up from the table's columns, still a .svsweep", () => {
    const g: FromTable = { rows: 270, params: [{ name: "kp_roll", kind: "number", distinct: 5, values: [0.1, 0.2], min: 0.1, max: 0.5 }],
      scenarios: [{ name: "wind", kind: "number", distinct: 3, values: [0, 5, 10] }], outputs: ["err"], other: ["run_id"],
      shared: [{ name: "kp_roll" }], search: { params: { kp_roll: { min: 0.1, max: 0.5, integer: false, log: false } } },
      roles: { kp_roll: "shared", wind: "scenario", err: "output", run_id: "ignore" } };
    const s = setupFromResults(g, "/x/t.csv", "t", { constraints: ["err < 3"], objective: { expr: "err", sense: "min" }, aggregate: "worst" });
    expect(params(s)).toEqual([{ name: "kp_roll", min: 0.1, max: 0.5, step: null, scale: "linear", values: [], count: 4 }]);
    expect(s.tables[0]).toMatchObject({ paths: ["/x/t.csv"], constraints: ["err < 3"], roles: { wind: "scenario" } });
    expect(fileKind(s, 1)).toBe("svsweep");
    expect(readiness(s).missing).toEqual(["command"]);
  });
});

describe("the inputs as text (owner, 2026-11-16: 'name: 1,2,5,8:0.1:9', MATLAB-style)", () => {
  it("expands ranges like MATLAB and keeps text values", () => {
    expect(parseValues("1,2,5,8:0.5:10")).toEqual([1, 2, 5, 8, 8.5, 9, 9.5, 10]);
    expect(parseValues("8:0.1:8.3")).toEqual([8, 8.1, 8.2, 8.3]);
    expect(parseValues("1:3; calm")).toEqual([1, 2, 3, "calm"]);
    expect(parseValues("5:1:2")).toEqual(["5:1:2"]);                        // a wrong range is shown back, not lost
  });
  it("writes and reads the parameters and scenarios as name: values lines", () => {
    let s = fromNothing();
    expect(paramsText(s)).toBe("a: 0:0.1:2\nb: log 1:3");
    expect(applyParamsText(s, paramsText(s))).toEqual(s);                     // unchanged lines keep their rows
    s = applyParamsText(s, "a: 0:0.25:1\nc: 1, 2, 4:2:8");
    expect(params(s).map((p) => [p.name, p.scale, p.min, p.max, p.step, p.values])).toEqual([
      ["a", "linear", 0, 1, 0.25, []], ["c", "values", null, null, null, [1, 2, 4, 6, 8]]]);
    s = applyScenariosText(s, "wind: 0:5:10\nmode: calm, gusty");
    expect(scenarios(s)).toEqual([{ name: "wind", values: [0, 5, 10] }, { name: "mode", values: ["calm", "gusty"] }]);
    expect(scenariosText(s)).toBe("wind: 0, 5, 10\nmode: calm, gusty");
    expect(s.tables[0].roles?.mode).toBe("scenario");
  });
  it("a sweep wrapper on this PC runs the whole round (round mode, its own workers)", () => {
    let s = setRun(fromNothing(), { where: "wrapper" });
    expect(runWhere(s)).toBe("wrapper");
    expect(s.launcher).toMatchObject({ submit_mode: "round", local_workers: null, run_as: "wrapper" });
    expect(s.launcher?.submit?.join(" ")).toContain("sweep_wrapper.py --list {{params_files}}");
    s = setRun(s, { where: "pc" });
    expect(runWhere(s)).toBe("pc");
    expect(s.launcher?.run_as).toBeUndefined();
  });
  it("each way to run keeps its command: to the wrapper and back restores this PC's (owner, 2026-12-14)", () => {
    let s = setRun(fromNothing(), { where: "pc", command: "my.exe {{params_file}}" });
    s = setRun(s, { where: "wrapper" });
    expect(s.launcher?.submit?.join(" ")).toContain("{{params_files}}");
    s = setRun(s, { command: "python my_wrapper.py --list {{params_files}}" });
    s = setRun(s, { where: "pc" });
    expect(s.launcher?.submit).toEqual(["my.exe", "{{params_file}}"]);
    s = setRun(s, { where: "wrapper" });
    expect(s.launcher?.submit).toEqual(["python", "my_wrapper.py", "--list", "{{params_files}}"]);
  });
});

describe("EV0c: Columns holds the definition", () => {
  it("a pasted header line: roles guessed, the envelope typed per column, counts", async () => {
    const { addColumns, headerNames, planColumns, setEnvelope, setPlanRole, setLink, badLinks, linkGroups } = await import("./setup");
    let s = newSetupStudy("PID");
    const names = headerNames("Kp,Ki,Kd,wind,overshoot,energy,run_id");
    expect(names).toEqual(["Kp", "Ki", "Kd", "wind", "overshoot", "energy", "run_id"]);
    s = addColumns(s, { Kp: "param", Ki: "param", Kd: "param", wind: "hold", overshoot: "output", energy: "output", run_id: "ignore" });
    s = setEnvelope(s, "Kd", "1:1:15, 18");
    s = setEnvelope(s, "Kp", "1, 2");
    s = setEnvelope(s, "Ki", "1:0.01:5");
    s = setEnvelope(s, "wind", "0, 5, 10");
    const cols = Object.fromEntries(planColumns(s).map((c) => [c.name, c]));
    expect(cols.Kd).toMatchObject({ role: "param", text: "1:1:15, 18", count: 16 });
    expect(cols.Ki).toMatchObject({ text: "1:0.01:5", count: 401 });
    expect(cols.wind).toMatchObject({ role: "hold", count: 3 });
    expect(cols.run_id.role).toBe("ignore");
    expect(s.search?.params.Ki).toMatchObject({ min: 1, max: 5, step: 0.01, text: "1:0.01:5" });
    expect(readiness(s).fullRuns).toBe(16 * 2 * 401 * 3);                      // the owner's envelope: 38,496
    expect(s.tables[0].roles).toMatchObject({ wind: "scenario", overshoot: "output", run_id: "ignore" });
    s = setPlanRole(s, "Kp", "hold");                                           // its values go with it
    expect(planColumns(s).find((c) => c.name === "Kp")).toMatchObject({ role: "hold", count: 2 });
    s = setPlanRole(s, "Kp", "param");
    expect(s.search?.params.Kp.values).toEqual([1, 2]);
    s = setLink(s, ["Kp", "Kd"], "A");
    expect(linkGroups(s)).toEqual({ A: ["Kd", "Kp"].sort((a, b) => planColumns(s).findIndex((c) => c.name === a) - planColumns(s).findIndex((c) => c.name === b)) });
    expect(badLinks(s)).toEqual(["A"]);                                         // 2 values against 16: cannot move together
  });

  it("WP-D1: a design choice and a working assumption, as the opened table's Columns makes them", async () => {
    const { planColumns, planRole, setEnvelope, setPlanRole, removeColumn } = await import("./setup");
    const { roleList } = await import("./columnRoles");
    // one list for both screens; the definition leaves identifiers out
    expect(roleList("plan").map((x) => x.r)).toEqual(roleList("table").map((x) => x.r).filter((r) => r !== "ident"));
    let s = newSetupStudy("Controllers");
    s = setPlanRole(s, "controller", "option");
    s = setEnvelope(s, "controller", "PID, LQR");
    s = setPlanRole(s, "kp", "param");
    s = setEnvelope(s, "kp", "1, 2");
    s = setPlanRole(s, "filter", "option");                                    // the second: under the root's first value
    s = setEnvelope(s, "filter", "A, B");
    // the study file's own blocks: a parameter (its values as typed) and the top-level `options` tree (SX3)
    expect(s.shared?.map((p) => p.name)).toEqual(["controller", "kp", "filter"]);
    expect(s.search?.params.controller.text).toBe("PID, LQR");
    expect(s.options).toEqual({ column: "controller", values: { PID: { params: [], options: { column: "filter", values: { A: { params: [] }, B: { params: [] } } } }, LQR: { params: [] } } });
    expect(planRole(s, "controller")).toBe("option");
    expect(planRole(s, "kp")).toBe("param");
    // the values typed again: a value kept keeps what is under it, a new one is a new branch
    s = setEnvelope(s, "controller", "PID, LQR, MPC");
    expect(Object.keys(s.options!.values)).toEqual(["PID", "LQR", "MPC"]);
    expect(s.options!.values.PID.options?.column).toBe("filter");
    // back to a plain parameter: out of the tree (the root: no tree), its values stay
    s = setPlanRole(s, "controller", "param");
    expect(s.options).toBeUndefined();
    expect(s.search?.params.controller.text).toBe("PID, LQR, MPC");
    // a working assumption: a scenario (it runs at every value) listed in the first table's `assume` (TR9)
    s = setPlanRole(s, "payload", "assume");
    s = setEnvelope(s, "payload", "1, 2, 3");
    expect(planColumns(s).find((c) => c.name === "payload")).toMatchObject({ role: "assume", count: 3 });
    expect(s.tables[0].roles?.payload).toBe("scenario");
    expect(s.start?.scenarios?.T1.payload).toEqual([1, 2, 3]);
    expect(s.tables[0].assume).toEqual(["payload"]);
    s = setPlanRole(s, "payload", "hold");                                      // a plain scenario again, the values kept
    expect(s.tables[0].assume).toBeUndefined();
    expect(s.start?.scenarios?.T1.payload).toEqual([1, 2, 3]);
    s = setPlanRole(s, "payload", "assume");
    s = removeColumn(s, "payload");
    expect(s.tables[0].assume).toBeUndefined();
    expect(planRole(s, "payload")).toBeNull();
  });

  it("WP-D1: the study file written fits its schema (option and assumption blocks)", async () => {
    const { setEnvelope, setPlanRole } = await import("./setup");
    let s = newSetupStudy("Controllers");
    s = setEnvelope(setPlanRole(s, "controller", "option"), "controller", "PID, LQR");
    s = setEnvelope(setPlanRole(s, "kp", "param"), "kp", "1:1:4");
    s = setEnvelope(setPlanRole(s, "wind", "assume"), "wind", "0, 5");
    // the parts the schema names for these blocks (no JSON-schema library in the frontend: the contract's own fields)
    const schema = SCHEMA as any;     // eslint-disable-line @typescript-eslint/no-explicit-any -- the contract read as data
    const tableProps = schema.properties.tables.items.properties;
    expect(tableProps.assume.type).toBe("array");
    expect(s.tables[0].assume!.every((x) => typeof x === "string")).toBe(true);
    expect(Object.values(s.tables[0].roles ?? {}).every((r) => tableProps.roles.additionalProperties.enum.includes(r))).toBe(true);
    const node = schema.$defs.optionNode;
    const check = (n: Record<string, unknown>) => {
      for (const k of node.required) expect(n).toHaveProperty(k);
      for (const sub of Object.values(n.values as Record<string, { params?: unknown[]; options?: Record<string, unknown> }>)) {
        expect(Object.keys(sub).every((k) => k in node.properties.values.additionalProperties.properties)).toBe(true);
        if (sub.options) check(sub.options);
      }
    };
    check(s.options as unknown as Record<string, unknown>);
  });
});

describe("EV0d: the goal before any run", () => {
  it("keeps limits, the other conditions and what to optimise on the study's first table", () => {
    let s = sendRuns();
    s = setPlanLimit(s, "overshoot", "<=", 5);
    s = setPlanLimit(s, "phase_margin", ">=", 45);
    s = setPlanOther(s, ["energy * 2 < 100", ""]);
    s = setPlanObjective(s, "energy", "min");
    expect(s.tables[0].constraints).toEqual(["overshoot <= 5", "phase_margin >= 45", "energy * 2 < 100"]);
    expect(planGoal(s)).toEqual({ limits: { overshoot: { "<=": 5 }, phase_margin: { ">=": 45 } }, other: ["energy * 2 < 100"], expr: "energy", sense: "min", terms: [{ column: "energy", direction: "min", weight: 1 }] });
    expect(hasGoal(s)).toBe(true);
    s = setPlanLimit(s, "overshoot", "<=", 4);                                  // moved: one limit, not two
    s = setPlanLimit(s, "phase_margin", ">=", null);                            // cleared
    s = setPlanOther(s, []);
    expect(s.tables[0].constraints).toEqual(["overshoot <= 4"]);
    s = setPlanObjective(s, "", "min");
    expect(hasGoal(s)).toBe(true);                                 // its limits alone are a goal (owner, 2026-12-14)
  });
  it("reads what the table's Goal wrote (C11): a limit written twice is kept as typed", () => {
    const s = sendRuns();
    s.tables[0].constraints = ["err <= 0.5", "err <= 0.4", "(a > 1) or (b < 2)"];
    expect(planGoal(s)).toMatchObject({ limits: { err: { "<=": 0.5 } }, other: ["err <= 0.4", "(a > 1) or (b < 2)"] });
  });
});

describe("EV1: what round 1 takes from the envelope", () => {
  it("is the start grid until a pick is set, and a pick keeps only its own fields", () => {
    let s = sendRuns();
    expect(pickOf(s)).toBeNull();
    s = setPick(s, { how: "first", n: 20, where: "a > 1" });
    expect(s.start?.pick).toEqual({ how: "first", n: 20 });
    expect(s.start?.grid).toBeDefined();                                   // the start grid stays for going back
    s = setPick(s, { how: "where", n: null, where: "a > 1" });
    expect(pickOf(s)).toEqual({ how: "where", n: null, where: "a > 1" });
    expect(setPick(s, { how: "all" }).start?.pick).toEqual({ how: "all" });
    expect(pickOf(setPick(s, null))).toBeNull();
  });
});

describe("EV2: how each run is started", () => {
  it("writes only what is asked, and takes a key away when it is back to the default", () => {
    let s = sendRuns();
    s = setRunOptions(s, { timeout: 60, retries: 2, then: "stop", perRun: true, keep: false });
    expect(s.launcher?.status?.run_timeout_s).toBe(60);
    expect(s.launcher?.on_fail).toEqual({ retries: 2, then: "stop" });
    expect(setRunOptions(s, { shown: true }).launcher?.windows).toBe("shown");
    expect(setRunOptions(setRunOptions(s, { shown: true }), { shown: false }).launcher).not.toHaveProperty("windows");
    expect(s.launcher?.workdir).toEqual({ per_run: true, keep: false });
    // SM-E1: one start folder - the program's own takes the work folder per run away, and back
    expect(setRunOptions(s, { inProgram: true }).launcher?.workdir).toEqual({ in_program: true });
    expect(setRunOptions(setRunOptions(s, { inProgram: true }), { perRun: true }).launcher?.workdir).toEqual({ per_run: true });
    expect(setRunOptions(setRunOptions(s, { inProgram: true }), { inProgram: false }).launcher?.workdir).toBeUndefined();
    s = setRunOptions(s, { timeout: null, retries: 0, then: "continue", perRun: false });
    expect(s.launcher?.status?.run_timeout_s).toBeUndefined();
    expect(s.launcher?.on_fail).toBeUndefined();
    expect(s.launcher?.workdir).toBeUndefined();
    expect(s.launcher?.local_workers).toBeUndefined();                      // untouched
  });
});

describe("EV3: where the runs write", () => {
  it("a new study writes into the round's own folder and asks before emptying it; a folder replaces the glob", () => {
    let s = newSetupStudy("PID");
    expect(s.launcher?.results).toEqual({ dir: "{{study_dir}}/stat/{{study}}/round_{{round}}", pattern: "*.csv", clean: "ask", format: "csv_row" });
    expect(resultsRead(s)).toBe("{{study_dir}}/stat/{{study}}/round_{{round}}/*.csv");
    s = setResults(s, { pattern: "statistics_*.csv", clean: "always" });
    expect(resultsRead(s)).toBe("{{study_dir}}/stat/{{study}}/round_{{round}}/statistics_*.csv");
    expect(s.launcher?.results?.clean).toBe("always");
    s = setResults(s, { dir: "" });                                         // no folder: the older results glob
    expect(s.launcher?.results?.dir).toBeUndefined();
    expect(resultsRead(s)).toBe("results/{{table}}/{{run_id}}.csv");
    const old = { ...s, launcher: { results: { glob: "out/{{run_id}}*" } } };
    expect(resultsRead(old)).toBe("out/{{run_id}}*");
    expect(setResults(old, { dir: "runs" }).launcher?.results).toEqual({ glob: "out/{{run_id}}*", dir: "runs", pattern: "*.csv", clean: "ask" });
  });
});

describe("EV4: who makes the round's table", () => {
  it("the app by default; a file or a program with a starting value; back to the app takes the key away", () => {
    let s = newSetupStudy("PID");
    expect(s.launcher?.merge).toBeUndefined();
    s = setMerge(s, { by: "file" });
    expect(s.launcher?.merge).toEqual({ by: "file", file: "{{round_dir}}/sweep.csv" });
    s = setMerge(s, { by: "command", command: "python my_merge.py {{results_dir}} {{out}}" });
    expect(s.launcher?.merge?.command).toEqual(["python", "my_merge.py", "{{results_dir}}", "{{out}}"]);
    expect(setMerge(s, { by: "app" }).launcher?.merge).toBeUndefined();
  });
});

describe("EV5: how the next round is chosen, when the loop stops", () => {
  it("writes only what is asked; near the best and no stop rule are the study as before", () => {
    let s = newSetupStudy("PID");
    s = setNext(s, { strategy: "pool", pick: { how: "spread", n: 30 } });
    expect(s.next?.strategy).toBe("pool");
    expect(s.next?.pick).toEqual({ how: "spread", n: 30 });
    s = setNext(s, { strategy: "external" });
    expect(s.next?.external?.command).toBeUndefined();      // SX8: empty = the example optimizer, run by the app
    s = setNext(s, { snap: false, stop: { max_rounds: 3, target: 0, hours: null } });
    expect(s.next?.external?.snap).toBe(false);
    expect(s.next?.stop).toEqual({ max_rounds: 3, target: 0 });
    expect(setNext(setNext(s, { strategy: "genetic" }), { strategy: "left" }).next).toMatchObject({ strategy: "left", strategy_before: "genetic" });
    expect(setNext(setNext(setNext(s, { strategy: "genetic" }), { strategy: "left" }), { strategy: "pool" }).next).not.toHaveProperty("strategy_before");
    s = setNext(s, { strategy: "near", stop: { max_rounds: null, target: null } });
    expect(s.next?.strategy).toBeUndefined();
    expect(s.next?.stop).toBeUndefined();
  });
  it("SX2: a round's envelope by hand - inside the space or beyond it, the space widened, the round counted", () => {
    expect(beyondSpace("1:1:15, 18", "2:0.5:4")).toBe(false);          // a finer step between the space's values
    expect(beyondSpace("1:1:15, 18", "20")).toBe(true);
    expect(beyondSpace("0:5", "-1, 2")).toBe(true);
    expect(widenSpace("1:1:15, 18", "20")).toBe("1:1:15, 18, 20");
    expect(widenSpace("0:5", "-1, 2")).toBe("-1:5");                    // a continuous range: its ends moved
    let s = newSetupStudy();
    s = applyParamsText(s, "Kp: 1, 2, 3\nKd: 0:0.5:2");
    s = setNext(s, { hand: { envelope: { Kp: "2", Kd: " " }, pick: { how: "first", n: 3 } } });
    expect(s.next?.manual).toEqual({ envelope: { Kp: "2" }, pick: { how: "first", n: 3 } });
    expect(params(handStudy(s)).find((p) => p.name === "Kp")?.values).toEqual([2]);
    expect(params(s).find((p) => p.name === "Kp")?.values).toEqual([1, 2, 3]);    // the space is not changed
    s = setNext(s, { hand: { envelope: { Kp: "" }, pick: { how: "all" } } });
    expect(s.next?.manual).toBeUndefined();
  });
  it("SX2: a parameter kept only as typed (the examples' text) is read from its text", () => {
    const s = { ...newSetupStudy(), shared: [{ name: "Kp" }, { name: "Ki" }], search: { params: { Kp: { text: "1, 2" }, Ki: { text: "1:0.01:5" } } } };
    expect(readiness(s).missing).not.toContain("range");
    expect(params(s).map((p) => [p.scale, p.min, p.max, p.values.length])).toEqual([["values", null, null, 2], ["linear", 1, 5, 0]]);
  });
});

describe("SX3 branches in Next runs", () => {
  it("stops a branch by hand and keeps the rule only when set", () => {
    let s = setNext(newSetupStudy("x"), { branch: { label: "controller=LQR", stopped: true } });
    expect(s.next?.branches).toEqual({ "controller=LQR": { stopped: true } });
    s = setNext(s, { branch: { label: "controller=LQR", stopped: false } });
    expect(s.next?.branches).toBeUndefined();
    s = setNext(s, { branchRule: { pct: 10 } });
    s = setNext(s, { branchRule: { rounds: 3 } });
    expect(s.next?.branch_rule).toEqual({ pct: 10, rounds: 3 });
    expect(setNext(s, { branchRule: { pct: null, rounds: null } }).next?.branch_rule).toBeUndefined();
  });
});


describe("RL: the best at the edge of the space", () => {
  it("names a parameter whose best value is the first or last of its values", () => {
    const s = newSetupStudy("x");
    s.search = { params: { Kp: { text: "1:1:5" }, Kd: { min: 0, max: 10 }, two: { text: "1, 2" } }, constraints: [] };
    expect(atEdge(s, { Kp: 5, Kd: 3, two: 2 })).toEqual(["Kp"]);
    expect(atEdge(s, { Kp: 3, Kd: 0 })).toEqual(["Kd"]);
    expect(atEdge(null, { Kp: 5 })).toEqual([]);
  });
});

describe("D4: where the runs go, as the server reads it", () => {
  it("a study run per run without local_workers and without a farm key is this PC's (launcher.default_workers)", () => {
    const s = fromNothing();
    s.launcher = { submit: ["sim.exe", "{{azimuth}}"], submit_mode: "run" };
    expect(runWhere(s)).toBe("pc");
    expect(runWhere({ ...s, launcher: { ...s.launcher, submit_mode: "round" } })).toBe("farm");
    expect(runWhere({ ...s, launcher: { ...s.launcher, poll: "squeue" } })).toBe("farm");
    expect(runWhere({ ...s, launcher: { ...s.launcher, poll: [] } })).toBe("pc");           // an empty key is none
    expect(runWhere({ ...s, launcher: { ...s.launcher, local_workers: 3, submit_mode: "round" } })).toBe("pc");
  });

  it("farm is said in the file (submit_returns done); pc takes it away and writes no local_workers", () => {
    let s = setRun(fromNothing(), { where: "farm", command: "qsub run.sh {{params_file}}" });
    expect(s.launcher).toMatchObject({ submit_returns: "done", submit_mode: "run", local_workers: null });
    expect(runWhere(s)).toBe("farm");
    s = setRun(s, { where: "pc" });
    expect(s.launcher?.submit_returns).toBeUndefined();
    expect("local_workers" in (s.launcher ?? {})).toBe(false);
    expect(runWhere(s)).toBe("pc");
    s = setRun(s, { where: "pc", workers: 6 });
    expect(s.launcher?.local_workers).toBe(6);
    s = setRun(s, { where: "pc", command: "other.exe {{params_file}}" });
    expect(s.launcher?.local_workers).toBe(6);                               // a number typed stays
    const w = setRun(setRun(structuredClone(s), { where: "farm" }), { where: "wrapper" });
    expect(w.launcher?.submit_returns).toBeUndefined();                     // a wrapper: the farm's "done" taken away
    expect(runWhere(w)).toBe("wrapper");
    s = setRun(s, { where: "pc", workers: null });
    expect("local_workers" in (s.launcher ?? {})).toBe(false);              // emptied: the default again
  });

  it("a farm with a queue check keeps it; choosing this PC takes the farm keys away (Run settings says so)", () => {
    let s = setRun(fromNothing(), { where: "farm", command: "sbatch run.sh {{params_file}}" });
    s = setFarmOptions(s, { returns: "queued", poll: "squeue -h", cancel: "scancel {{run_id}}" });
    expect(farmKeys(s)).toEqual(["submit_returns", "poll", "cancel"]);
    s = setRun(s, { where: "farm" });
    expect(s.launcher?.submit_returns).toBe("queued");                      // never overwritten by "done"
    s = setRun(s, { where: "pc" });
    expect(farmKeys(s)).toEqual([]);
    expect(runWhere(s)).toBe("pc");
  });

  it("the default shown: the server's when known, else this PC's cores less one", () => {
    expect(defaultWorkers(5)).toBe(5);
    expect(defaultWorkers(null)).toBeGreaterThanOrEqual(1);
  });
});

describe("MC (C7): the study's Monte Carlo block", () => {
  it("reads the seeds as typed: whole numbers, ranges, each once", () => {
    expect(readSeeds("1:5")).toEqual([1, 2, 3, 4, 5]);
    expect(readSeeds("3, 7, 7, 11")).toEqual([3, 7, 11]);
    expect(readSeeds("")).toEqual([]);
    expect(readSeeds("1.5, 2")).toBeNull();
    expect(readSeeds("a")).toBeNull();
    expect(seedsText([1, 2, 3, 4])).toBe("1:4");
    expect(seedsText([3, 7, 11])).toBe("3, 7, 11");
  });

  it("on with the defaults, the settings edited, off: the block goes when it held only the defaults", () => {
    let s = setMonteCarlo(fromNothing(), { on: true });
    expect(s.monte_carlo).toEqual({ count: 20, mode: "per_run" });
    expect(mcOf(s)).toMatchObject({ count: 20, mode: "per_run", statistic: "mean", column: "seed", adaptive: null });
    expect(mcOf(s)!.seeds).toEqual(Array.from({ length: 20 }, (_, i) => i + 1));
    expect(setMonteCarlo(structuredClone(s), { on: false }).monte_carlo).toBeUndefined();
    s = setMonteCarlo(s, { count: 4, seeds: "10, 20", statistic: "p90", adaptive: true });
    expect(s.monte_carlo).toEqual({ count: 4, mode: "per_run", seeds: "10, 20", statistic: "p90", adaptive: { top: 5, up_to: 100 } });
    expect(mcOf(s)!.seeds).toEqual([10, 20, 21, 22]);                      // a shorter list goes on after its last seed
    s = setMonteCarlo(s, { seeds: "1.5" });
    expect(s.monte_carlo?.seeds).toBe("10, 20");                            // not whole numbers: not written
    s = setMonteCarlo(s, { seeds: "" });
    expect(s.monte_carlo?.seeds).toBeUndefined();
    s = setMonteCarlo(s, { adaptive: { top: 3 } });
    expect(s.monte_carlo?.adaptive).toEqual({ top: 3, up_to: 100 });
    s = setMonteCarlo(s, { mode: "inside" });
    expect(s.monte_carlo?.adaptive).toBeUndefined();                        // more samples are per run only
    s = setMonteCarlo(s, { on: false });
    expect(s.monte_carlo).toMatchObject({ enabled: false, count: 4, statistic: "p90" });
    expect(mcOf(s)).toBeNull();
    s = setMonteCarlo(s, { on: true });
    expect(mcOf(s)).toMatchObject({ count: 4, mode: "inside" });           // back as it was
  });

  it("the block written fits its schema (docs/dev/study.schema.json)", () => {
    const s = setMonteCarlo(fromNothing(), { on: true, count: 12, seeds: "1:12", statistic: "worst", adaptive: { top: 3, up_to: 40 }, column: "rng" });
    const mcSchema = (SCHEMA as any).properties.monte_carlo;     // eslint-disable-line @typescript-eslint/no-explicit-any -- the contract read as data
    for (const [k, v] of Object.entries(s.monte_carlo!)) {
      const p = mcSchema.properties[k];
      expect(p, k).toBeDefined();
      if (p.enum) expect(p.enum).toContain(v);
      if (k === "adaptive") for (const ak of Object.keys(v as object)) expect(p.properties[ak], ak).toBeDefined();
    }
    const farm = setRun(fromNothing(), { where: "farm" });
    expect((SCHEMA as any).properties.launcher.properties.submit_returns.enum).toContain(farm.launcher?.submit_returns);   // eslint-disable-line @typescript-eslint/no-explicit-any
  });

  it("the seed column is the app's: a typed column of its name, or one given the role, becomes it", () => {
    let s = setPlanRole(fromNothing(), "seed", "param");
    s = setEnvelope(s, "seed", "1:8");
    s = setMonteCarlo(s, { on: true });
    expect(planColumns(s).map((c) => c.name)).not.toContain("seed");
    expect(s.monte_carlo?.seeds).toBe("1:8");
    s = setPlanRole(s, "iteration", "param");
    s = setPlanRole(s, "iteration", "mc_seed");
    expect(mcOf(s)?.column).toBe("iteration");
    expect(planColumns(s).map((c) => c.name)).not.toContain("iteration");
    s = setPlanRole(s, "iteration", "output");                             // made something else: Monte Carlo off
    expect(mcOf(s)).toBeNull();
    expect(planColumns(s).find((c) => c.name === "iteration")?.role).toBe("output");
  });
});

describe("MC: the study's judging of the samples reaches Results (statistic and chance)", () => {
  it("the table's question follows the study: the chance only when the study names one", () => {
    let s = setMonteCarlo(fromNothing(), { on: true, statistic: "p90" });
    expect(mcQuestion(s)).toEqual({ statistic: "p90" });
    s = setMonteCarlo(s, { chance: 0.95 });
    expect(s.monte_carlo?.chance).toBe(0.95);
    expect(mcQuestion(s)).toEqual({ statistic: "p90", chance: 0.95 });
    expect(mcOf(setMonteCarlo(structuredClone(s), { chance: 1.5 }))?.chance).toBe(0.95);   // out of (0, 1]: not written
    expect(setMonteCarlo(structuredClone(s), { chance: null }).monte_carlo?.chance).toBeUndefined();
    expect(mcQuestion(fromNothing())).toBeNull();
  });

  it("what the table changed is written back to the study, and only that", () => {
    const s = setMonteCarlo(fromNothing(), { on: true, statistic: "p90", chance: 0.95 });
    expect(mcWriteBack(s, { statistic: "p90", chance: 0.95 }, { statistic: "p90", chance: 0.95 })).toBeNull();
    expect(mcWriteBack(s, { statistic: "p90", chance: 0.95 }, { statistic: "worst", chance: 0.95 })).toEqual({ statistic: "worst" });
    expect(mcWriteBack(s, { statistic: "p90", chance: 0.95 }, { statistic: "p90", chance: 0.8 })).toEqual({ chance: 0.8 });
    expect(mcWriteBack(s, { statistic: "p90", chance: 0.95 }, { statistic: "p90" })).toEqual({ chance: null });
    expect(mcWriteBack(fromNothing(), undefined, { statistic: "worst" })).toBeNull();          // no Monte Carlo: nothing
    const back = setMonteCarlo(structuredClone(s), mcWriteBack(s, { statistic: "p90", chance: 0.95 }, { statistic: "mean", chance: 0.5 })!);
    expect(mcQuestion(back)).toEqual({ statistic: "mean", chance: 0.5 });
  });
});

describe("MC: round 1 in words names the samples", () => {
  it("per run: sets x scenarios x samples; the server's count holds the samples, the study's own does not", () => {
    const s = setMonteCarlo(fromNothing(), { on: true, count: 5 });
    expect(mcSamples(s)).toBe(5);
    expect(mcSamples(s, { monte_carlo: { runs_per_combo: 5 } })).toBe(5);
    expect(mcSamples(s, { monte_carlo: null })).toBe(1);                       // the server says off
    expect(mcSamples(setMonteCarlo(structuredClone(s), { mode: "inside" }))).toBe(1);
    expect(mcSamples(fromNothing())).toBe(1);
    expect(round1Parts(4, 10, 5, true)).toEqual({ sets: 4, combos: 2, samples: 5, runs: 40 });      // the server's 4 x 10
    expect(round1Parts(4, 2, 5, false)).toEqual({ sets: 4, combos: 2, samples: 5, runs: 40 });      // the study's 4 x 2
    expect(round1Parts(4, 2, 1, false)).toEqual({ sets: 4, combos: 2, samples: 1, runs: 8 });       // no Monte Carlo: as before
  });
});

describe("MC: the server's warnings about the block in the page's words", () => {
  it("the two known ones recognised with their numbers, any other as written", () => {
    const upTo = "adaptive.up_to is 10, but telling the best from the runner-up by the p90 needs at least 20 samples in common: "
      + "they can never be told apart - raise up_to to 20 or more.";
    const inside = "adaptive needs mode per_run (more seeds of a set); with mode inside raise count instead.";
    expect(mcWarnings([upTo, inside, "something new"])).toEqual([
      { key: "mcWarnUpTo", upTo: "10", stat: "p90", need: "20" }, { key: "mcWarnInside" }, { text: "something new" }]);
    expect(mcWarnings(undefined)).toEqual([]);
  });
});

it("SM-E5: a plain results folder gets a sub-folder per round; one with a placeholder is kept as typed", () => {
  expect(perRound("stat")).toBe("stat/round_{{round}}");
  expect(perRound("C:\\out\\stat\\")).toBe("C:\\out\\stat/round_{{round}}");
  expect(perRound("{{study_dir}}/stat")).toBe("{{study_dir}}/stat");
  expect(perRound("results/{{table}}")).toBe("results/{{table}}");
  expect(perRound(" ")).toBe("");
});

it("SM-E8 / E9: a file per variable, the program folder, a relative results folder", () => {
  const s = newSetupStudy("x");
  const a = setSource(setSource(s, "distance", " cfg/a.xml "), "wind", "b.xml");
  expect(a.launcher?.sources).toEqual({ distance: "cfg/a.xml", wind: "b.xml" });
  expect(setSource(setSource(a, "distance", ""), "wind", "").launcher?.sources).toBeUndefined();
  const f = setRunOptions(s, { folder: "C:/Tools/bin" });
  expect(f.launcher?.workdir).toEqual({ folder: "C:/Tools/bin" });
  expect(setRunOptions(f, { perRun: true }).launcher?.workdir).toEqual({ per_run: true });
  expect(setRunOptions(f, { folder: "" }).launcher?.workdir).toBeUndefined();
  expect(setResults(s, { relative: true }).launcher?.results?.relative).toBe(true);
  expect(setResults(setResults(s, { relative: true }), { relative: false }).launcher?.results?.relative).toBeUndefined();
});

describe("SM-E10 - E12: one file for all, a run by its number, the number's column", () => {
  const s = { name: "x", tables: [], launcher: { submit: ["p.exe", "-per", "{{run_index}}"], submit_mode: "run" } } as unknown as Study;
  it("gives one file to every column", () => {
    expect(setSources(s, ["a", "b"], "../model/config.xml").launcher?.sources).toEqual({ a: "../model/config.xml", b: "../model/config.xml" });
  });
  it("writes only what is not the default, and takes the key away", () => {
    const on = setByNumber(s, { on: true });
    expect(on.launcher?.by_number).toEqual({ flag: "-sweep" });
    const more = setByNumber(setByNumber(on, { flag: "--run", format: "rows" }), { file: "p.json" });
    expect(more.launcher?.by_number).toEqual({ flag: "--run", file: "p.json", format: "rows" });
    expect(setByNumber(setByNumber(more, { file: "" }), { format: "map" }).launcher?.by_number).toEqual({ flag: "--run" });
    expect(setByNumber(more, { on: false }).launcher).not.toHaveProperty("by_number");
    expect(numberColumns(more)).toEqual(["run_index", "per", "run"]);
  });
  it("reads --per={{run_index}} too", () => {
    expect(numberColumns({ ...s, launcher: { submit: ["p.exe", "--per={{run_index}}", "7", "{{run_index}}"] } })).toEqual(["run_index", "per"]);
  });
});

describe("a column and its goal are one row (SM-E17)", () => {
  const start = () => {
    let s = newSetupStudy("x");
    s = setEnvelope(setPlanRole(setPlanRole(s, "kp", "param"), "wind", "hold"), "wind", "0, 5");
    s = setEnvelope(s, "kp", "1:3");
    s = setPlanRole(setPlanRole(s, "err", "output"), "err2", "output");
    s = setRun(s, { where: "pc", command: "p.exe {{kp}} {{param_pairs}}" });
    s = setSource(s, "kp", "m.xml");
    s.search = { ...s.search!, constraints: ["kp + 1 < 9"] };
    return setPlanTerm(setPlanTerm(setPlanTerm(setPlanLimit(s, "err", "<=", 5), "err", { direction: "min" }), "err2", { direction: "max" }), "err", { weight: 3 });
  };
  it("renames everywhere: values, file, conditions, command, limit and weight", () => {
    let s = renameColumn(start(), "err", "miss");
    expect(planGoal(s)).toMatchObject({ limits: { miss: { "<=": 5 } }, terms: [{ column: "miss", direction: "min", weight: 3 }, { column: "err2", direction: "max", weight: 1 }] });
    s = renameColumn(s, "kp", "gain");
    s = renameColumn(s, "wind", "w");
    expect(planColumns(s).map((c) => [c.name, c.role, c.text])).toEqual([["gain", "param", "1:3"], ["w", "hold", "0, 5"], ["miss", "output", ""], ["err2", "output", ""]]);
    expect(s.launcher).toMatchObject({ sources: { gain: "m.xml" }, submit: ["p.exe", "{{gain}}", "{{param_pairs}}"] });
    expect(s.search?.constraints).toEqual(["gain + 1 < 9"]);
    expect(renameColumn(s, "gain", "miss")).toBe(s);                             // a name that is taken: nothing
  });
  it("MS-1: in a study with rounds a rename is the study's name only - the files and the program keep theirs", () => {
    const run: Study = { ...start(), history: [{ round: 1, date: "", folder: "", proposals: [] }] } as Study;
    expect(hasRuns(start())).toBe(false);
    expect(hasRuns(run)).toBe(true);
    let s = renameColumn(structuredClone(run), "kp", "gain");
    expect(s.tables[0].rename).toEqual({ kp: "gain" });                          // the earlier rounds' column kp is gain
    expect(s.launcher?.submit).toEqual(["p.exe", "{{kp}}", "{{param_pairs}}"]);    // the program still gets its kp
    expect(planColumns(s).map((c) => c.name)).toContain("gain");
    s = renameColumn(s, "err", "miss");                                          // an output: the goal follows
    expect(s.tables[0].rename).toEqual({ kp: "gain", err: "miss" });
    expect(planGoal(s).terms.map((x) => x.column)).toEqual(["miss", "err2"]);
    s = renameColumn(s, "gain", "P");                                            // again: still the files' kp
    expect(s.tables[0].rename).toEqual({ kp: "P", err: "miss" });
    s = renameColumn(s, "P", "kp");                                              // back to the files' own name: no entry
    expect(s.tables[0].rename).toEqual({ err: "miss" });
    // a study made from a table of results has runs too
    expect(hasRuns({ ...start(), tables: [{ ...start().tables[0], paths: ["results.csv"] }] } as Study)).toBe(true);
  });
  it("MS-1: the goal under the table's own names and back", () => {
    const g = { constraints: ["E < 4 and P > 1"], objective: { expr: "E + Pmax", sense: "min" as const }, drop: { W: [5] } };
    const own = goalUnder(g, { E: "energy", P: "Kp", W: "wind" });
    expect(own).toEqual({ constraints: ["energy < 4 and Kp > 1"], objective: { expr: "energy + Pmax", sense: "min" }, drop: { wind: [5] } });
    expect(goalUnder(own, { energy: "E", Kp: "P", wind: "W" })).toEqual(g);
    expect(renameNames("a + b * ab", { a: "b", b: "a" })).toBe("b + a * ab");     // all at once, whole words
  });
  it("MS-1: fill, only and the target's goal", () => {
    let s = setFill(start(), "kf", 0);
    expect(s.tables[0].fill).toEqual({ kf: 0 });
    s = setOnly(s, "kd", 8);
    expect(s.tables[0].only).toEqual({ kd: 8 });
    s = setOnly(setFill(s, "kf", null), "kd", null);
    expect("fill" in s.tables[0] || "only" in s.tables[0]).toBe(false);
    s = { ...s, next: { ...s.next, stop: { target: 1.2, target_goal: "T1: min err | ", max_rounds: 5 } } } as Study;
    expect(retarget(s).next?.stop).toEqual({ target: 1.2, max_rounds: 5 });
    expect(setNext(structuredClone(s), { stop: { target: 80 } }).next?.stop).toEqual({ target: 80, max_rounds: 5 });      // typed again
    expect(setNext(structuredClone(s), { stop: { max_rounds: 9 } }).next?.stop).toEqual({ target: 1.2, target_goal: "T1: min err | ", max_rounds: 9 });
  });
  it("takes a deleted column's limit and part of the goal with it", () => {
    expect(planGoal(dropColumn(start(), "err"))).toMatchObject({ limits: {}, terms: [{ column: "err2", direction: "max" }], expr: "err2" });
  });
  it("a placeholder for a name the braces cannot hold (as svcore/placeholders.ref)", () => {
    expect([placeholderRef("Kp [m/s]"), placeholderRef("הגבר"), placeholderRef('a "b"')]).toEqual(["{{Kp [m/s]}}", "{{הגבר}}", "{{a\\u0020\\u0022b\\u0022}}"]);
  });
});
