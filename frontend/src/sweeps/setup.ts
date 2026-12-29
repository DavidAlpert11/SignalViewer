/* C6 / SF1: a study's *Send runs* (plan §4.3) - what varies (parameters: range, step, scale, how many in the start
   grid; constraints between them), the scenarios (per system: columns and their values) and how one run is started
   (this PC / a wrapper / a farm launcher). The outputs and the goal are not asked for here (SF1, owner 2026-11-16):
   they come from the results' table (Columns, Goal); the loop asks for a goal in Next runs. It is the study file's own blocks - `shared`,
   `search`, `start`, a table's roles / objective, `launcher` - edited in place, so the engine (the loop, the
   next runs) reads exactly what is shown. Pure functions on a Study: Vitest checks them. */
import { perPointLocal } from "./scenarioChoice";
import { asOption, baseOf, type RoleChoice } from "./columnRoles";
import { optionColumns, ownedColumns, prune, removeOption, type OptionNode } from "./options";
import { MC_STATISTICS, type Judge, type McStatistic } from "./model";
import { columnOf, limitOf, ref, renameNames } from "./colRef";
import { objectiveOf, termsOf, type Term } from "./objective";
import type { CleanWhen, GeneticSettings, MergeBy, RoundPick, StopRules, Strategy, SearchParam, SetAside, StartBlock, Study, StudyTable } from "./studyTypes";

type Scale = "linear" | "log" | "values";
interface ParamRow { name: string; min: number | null; max: number | null; step: number | null; scale: Scale; values: number[]; count: number;
  /** a parameter of words (`soft, hard`): how many - searched like numbers (svcore/next_sets.words_of) */ words?: number }
interface ScenarioRow { name: string; values: (number | string)[] }

const DEFAULT_COUNT = 4;
const RESULTS = "results/{{table}}/{{run_id}}.csv";
/** Next to the study, in a folder of the study's own (E1: two studies of one place never share it; {{study}} is the study's
 *  name, filled in by the server when round 1 is sent - launcher.DEFAULT_RESULTS). */
export const RESULTS_IN_STUDY = "{{study_dir}}/stat/{{study}}/round_{{round}}";
/** EV3: a new study's runs write into a folder of the round's own, any file names; it is emptied only when asked. */
const NEW_RESULTS = { dir: RESULTS_IN_STUDY, pattern: "*.csv", clean: "ask" as const, format: "csv_row" as const };
const PARAMS_NAME = "params/{{table}}/{{run_id}}.json";

/** A new study of one system, nothing run yet (*Start from nothing*). */
export function newSetupStudy(name = ""): Study {
  return {
    version: 1, name, tables: [{ id: "T1", name: "", paths: ["next/round_*/collected_T1.csv"], roles: {}, constraints: [], objective: { expr: "", sense: "min" }, aggregate: "worst" }],
    shared: [], combine: { mode: "auto" }, search: { params: {}, constraints: [] }, next: { batch: 20 },
    start: { grid: {}, scenarios: { T1: {} } },
    // D4: no local_workers - a study run per run here gets this PC's cores less one (launcher.default_workers)
    launcher: { params_name: PARAMS_NAME, submit: [], submit_mode: "run", results: { ...NEW_RESULTS } },
  };
}

/** The parameters the study varies: its shared ones, else its search space's (one system). */
export const paramNames = (s: Study): string[] => (s.shared?.length ? s.shared.map((p) => p.name) : Object.keys(s.search?.params ?? {}));

const countOf = (s: Study, name: string): number => {
  const g = s.start?.grid;
  const n = typeof g === "number" ? g : g?.[name];
  return Math.max(1, Math.round(n ?? DEFAULT_COUNT));
};

export function params(s: Study): ParamRow[] {
  return paramNames(s).map((name) => {
    const p: SearchParam = s.search?.params?.[name] ?? {};
    // SX2: a study file may keep only the envelope as typed (`text`, as the examples do) - read from it, so Next runs
    // and Columns agree with the server (svcore/envelope.py reads the same text)
    if (!p.values?.length && p.min == null && p.max == null && p.text?.trim() && !wordsOnly(p.text.trim()) && !oneWord(p.text)) {
      const r = paramFromText(name, p.text.trim(), countOf(s, name));
      return { ...r, count: r.scale === "values" ? Math.min(countOf(s, name), r.values.length) : countOf(s, name) };
    }
    const values = p.values ?? [];
    const said = p.text?.trim() ?? "";
    if (!values.length && p.min == null && (wordsOnly(said) || oneWord(said))) {
      const n = parseValues(said).length;
      return { name, min: null, max: null, step: null, scale: "values", values: [], words: n, count: Math.min(countOf(s, name), n) };
    }
    return { name, min: p.min ?? null, max: p.max ?? null, step: p.step ?? null, scale: values.length ? "values" : p.log ? "log" : "linear",
      values, count: values.length ? Math.min(countOf(s, name), values.length) : countOf(s, name) };
  });
}

function setGrid(s: Study, name: string, count: number | null): void {
  const g = s.start?.grid;
  const grid: Record<string, number> = typeof g === "number" ? Object.fromEntries(paramNames(s).map((n) => [n, g])) : { ...(g ?? {}) };
  if (count === null) delete grid[name]; else grid[name] = count;
  s.start = { ...(s.start ?? {}), grid };
}

/** A parameter written (`old`: its name before; "" for a new one). The study's own Set up: shared, search, start grid. */
export function setParam(s: Study, old: string, r: ParamRow): Study {
  const name = r.name.trim();
  if (!name) return s;
  const sp: SearchParam = { ...(s.search?.params?.[old] ?? {}) };
  delete sp.text;                       // EV0c: the values as typed belong to the edit that typed them (setEnvelope)
  delete sp.typed;                      // ... and so do the words they were typed in
  if (r.scale === "values") { sp.values = r.values; delete sp.min; delete sp.max; delete sp.step; sp.log = false; }
  else { sp.min = r.min; sp.max = r.max; sp.step = r.step; sp.log = r.scale === "log"; delete sp.values; }
  const search = { ...(s.search ?? { params: {} }), params: { ...(s.search?.params ?? {}) } };
  const names = paramNames(s);
  if (old && old !== name) {
    delete search.params[old];
    setGrid(s, old, null);
  }
  search.params[name] = sp;
  s.search = search;
  const list = old && names.includes(old) ? names.map((n) => (n === old ? name : n)) : names.includes(name) ? names : [...names, name];
  s.shared = list.map((n) => ({ ...(s.shared?.find((p) => p.name === n) ?? {}), name: n }));
  setGrid(s, name, r.count);
  return withTemplate(s);
}

export function removeParam(s: Study, name: string): Study {
  const search = { ...(s.search ?? { params: {} }), params: { ...(s.search?.params ?? {}) } };
  delete search.params[name];
  s.search = search;
  s.shared = (s.shared ?? []).filter((p) => p.name !== name);
  setGrid(s, name, null);
  return withTemplate(s);
}

/** The table the Set up's scenarios and goal belong to (the study's first system). */
const firstTable = (s: Study): StudyTable | undefined => s.tables[0];

export function scenarios(s: Study, table = firstTable(s)?.id ?? ""): ScenarioRow[] {
  // the demo keeps its start scenarios in its own block (the engine reads start's first, then the demo's)
  const sc = s.start?.scenarios?.[table] ?? s.demo?.scenarios?.[table] ?? {};
  return Object.entries(sc).map(([name, values]) => ({ name, values }));
}

const isNum = (x: string) => x.trim() !== "" && Number.isFinite(+x);

/** "0, 5, 10" -> [0, 5, 10]; text stays text. MATLAB-style ranges (owner, 2026-11-16): "1, 2, 8:0.5:10" ->
 *  1, 2, 8, 8.5 … 10 (start:step:end; start:end = step 1) - the same as the sweep wrapper's grid files. */
export function parseValues(text: string): (number | string)[] {
  const out: (number | string)[] = [];
  for (const x of text.split(/[,;]/).map((v) => v.trim()).filter(Boolean)) {
    const r = x.split(":");
    if ((r.length === 2 || r.length === 3) && r.every(isNum)) {
      const [a, st, b] = r.length === 2 ? [+r[0], 1, +r[1]] : [+r[0], +r[1], +r[2]];
      if (st === 0 || (b - a) / st < 0) { out.push(x); continue; }        // shown back as it was: the user sees it is wrong
      const n = Math.floor((b - a) / st + 1e-9) + 1;
      for (let k = 0; k < Math.min(n, 10000); k++) out.push(+(a + k * st).toPrecision(12));
    } else out.push(isNum(x) ? +x : x);
  }
  return out;
}

// ------------------------------------------------------------------ the inputs as text ("name: values" lines)

/** A parameter as one text line: a list of values, or its range (start:step:end; log a:b; start:end = no step). */
function paramLine(p: ParamRow): string {
  const v = p.scale === "values" ? p.values.join(", ")
    : p.min === null || p.max === null ? "" : p.scale === "log" ? `log ${p.min}:${p.max}`
    : p.step ? `${p.min}:${p.step}:${p.max}` : `${p.min}:${p.max}`;
  return `${p.name}: ${v}`;
}
export const paramsText = (s: Study): string => params(s).map(paramLine).join("\n");
export const scenariosText = (s: Study): string => scenarios(s).map((x) => `${x.name}: ${x.values.join(", ")}`).join("\n");

function lines(text: string): [string, string][] {
  return text.split("\n").map((l) => l.split("#")[0].trim()).filter(Boolean).map((l) => {
    const i = l.indexOf(":");
    return (i > 0 ? [l.slice(0, i).trim(), l.slice(i + 1).trim()] : [l, ""]) as [string, string];
  }).filter(([n]) => !!n);
}

/** One parameter's values as text: a range alone is the search range (`start:step:end`, or `start:end` - no step, a
 *  continuous range; `log a:b`), anything else a list of values (MATLAB ranges inside it expanded). */
function paramFromText(name: string, vals: string, count = DEFAULT_COUNT): ParamRow {
  const log = /^log\s+/i.test(vals);
  const r = vals.replace(/^log\s+/i, "").split(":");
  if (!vals.includes(",") && (r.length === 2 || r.length === 3) && r.every(isNum))
    return { name, min: +r[0], max: +r[r.length - 1], step: r.length === 3 && !log ? +r[1] : null, scale: log ? "log" : "linear", values: [], count };
  return { name, min: null, max: null, step: null, scale: "values", values: parseValues(vals).filter((x): x is number => typeof x === "number"), count };
}

/** The parameters from "name: values" lines: a line not changed keeps its row (its start count, its scale); a range
 *  alone is the search range (with its step when it has one), anything else the list of values. Names gone are removed. */
export function applyParamsText(s: Study, text: string): Study {
  const was = new Map(params(s).map((p) => [p.name, p]));
  const keep = new Set<string>();
  for (const [name, vals] of lines(text)) {
    keep.add(name);
    const old = was.get(name);
    if (old && paramLine(old) === `${name}: ${vals}`) continue;
    s = setParam(s, old ? name : "", paramFromText(name, vals, old?.count ?? DEFAULT_COUNT));
  }
  for (const n of was.keys()) if (!keep.has(n)) s = removeParam(s, n);
  return s;
}

/** The scenarios from "name: values" lines (text values too); names gone are removed. */
export function applyScenariosText(s: Study, text: string): Study {
  const was = new Set(scenarios(s).map((x) => x.name));
  const keep = new Set<string>();
  for (const [name, vals] of lines(text)) { keep.add(name); s = setScenario(s, was.has(name) ? name : "", { name, values: parseValues(vals) }); }
  for (const n of was) if (!keep.has(n)) s = removeScenario(s, n);
  return s;
}

export function setScenario(s: Study, old: string, r: ScenarioRow, table = firstTable(s)?.id ?? ""): Study {
  const name = r.name.trim();
  if (!name || !table) return s;
  const all = { ...(s.start?.scenarios ?? {}) };
  const was = Object.entries(all[table] ?? s.demo?.scenarios?.[table] ?? {});
  const key = old && was.some(([k]) => k === old) ? old : name;
  const sc = was.some(([k]) => k === key) ? was.filter(([k]) => k === key || k !== name).map(([k, v]): [string, (number | string)[]] => (k === key ? [name, r.values] : [k, v]))
    : [...was, [name, r.values] as [string, (number | string)[]]];
  all[table] = Object.fromEntries(sc);
  s.start = { ...(s.start ?? {}), scenarios: all };
  s.tables = s.tables.map((t) => {
    if (t.id !== table) return t;
    const roles = { ...(t.roles ?? {}) };
    if (old && old !== name) delete roles[old];
    roles[name] = "scenario";
    return { ...t, roles };
  });
  return withTemplate(s);
}

function removeScenario(s: Study, name: string, table = firstTable(s)?.id ?? ""): Study {
  const all = { ...(s.start?.scenarios ?? {}) };
  all[table] = Object.fromEntries(Object.entries(all[table] ?? {}).filter(([k]) => k !== name));
  s.start = { ...(s.start ?? {}), scenarios: all };
  s = dropRange(s, name, table);
  s.tables = s.tables.map((t) => (t.id === table ? { ...t, roles: Object.fromEntries(Object.entries(t.roles ?? {}).filter(([k]) => k !== name)) } : t));
  return withTemplate(s);
}

/** SC: a continuous scenario (no list of values) - typed `range lo:hi` in Columns; each proposed set runs the study's
 *  common draws of it (`start.ranges`, svcore/scenarios.py). */
const RANGE = /^range\s+(-?[\d.eE+-]+)\s*:\s*(-?[\d.eE+-]+)$/i;
export const rangeOf = (text: string): [number, number] | null => {
  const m = RANGE.exec(text.trim());
  if (!m || !isNum(m[1]) || !isNum(m[2])) return null;
  return [Math.min(+m[1], +m[2]), Math.max(+m[1], +m[2])];
};
export const ranges = (s: Study, table = firstTable(s)?.id ?? ""): Record<string, [number, number]> => s.start?.ranges?.[table] ?? {};

function setRange(s: Study, name: string, r: [number, number], table = firstTable(s)?.id ?? ""): Study {
  if (!table) return s;
  const sc = { ...(s.start?.scenarios ?? {}) };
  if (sc[table] && name in sc[table]) sc[table] = Object.fromEntries(Object.entries(sc[table]).filter(([k]) => k !== name));
  s.start = { ...(s.start ?? {}), scenarios: sc, ranges: { ...(s.start?.ranges ?? {}), [table]: { ...ranges(s, table), [name]: r } } };
  s.tables = s.tables.map((t) => (t.id === table ? { ...t, roles: { ...(t.roles ?? {}), [name]: "scenario" } } : t));
  return withTemplate(s);
}

function dropRange(s: Study, name: string, table: string): Study {
  if (!(name in ranges(s, table))) return s;
  const r = Object.fromEntries(Object.entries(ranges(s, table)).filter(([k]) => k !== name));
  const all = { ...(s.start?.ranges ?? {}) };
  if (Object.keys(r).length) all[table] = r; else delete all[table];
  const start: StartBlock = { ...(s.start ?? {}), ranges: all };
  if (!Object.keys(all).length) delete start.ranges;
  return { ...s, start };
}

export function setOutputs(s: Study, names: string[]): Study {
  const t = firstTable(s);
  if (!t) return s;
  const roles = Object.fromEntries(Object.entries(t.roles ?? {}).filter(([, r]) => r !== "output"));
  for (const n of names) roles[n] = "output";
  s.tables = [{ ...t, roles }, ...s.tables.slice(1)];
  return s;
}

export function setGoal(s: Study, expr: string, sense: "min" | "max", constraints: string[]): Study {
  const t = firstTable(s);
  if (!t) return s;
  s.tables = [{ ...t, objective: { expr, sense }, constraints }, ...s.tables.slice(1)];
  return s;
}

// ------------------------------------------------------------------ how to run

/** A command line as its arguments (no shell): spaces split, quotes keep a part whole. */
export function splitCommand(text: string): string[] {
  const out: string[] = [];
  for (const m of text.matchAll(/"([^"]*)"|'([^']*)'|(\S+)/g)) out.push(m[1] ?? m[2] ?? m[3]);
  return out;
}
export const joinCommand = (args: string[]): string => args.map((a) => (/\s/.test(a) ? `"${a}"` : a)).join(" ");

/** pc: a pool here runs the command per run; wrapper: the command is a sweep wrapper here that runs the round's
 *  runs itself (`run_as`); farm: the farm's launcher gets the round. D4: as the server reads it
 *  (svcore/launcher.default_workers) - a study run per run (`submit_mode: "run"`), not a wrapper and without a farm key
 *  (`submit_returns` / `poll` / `cancel`), runs here in a pool even without `local_workers` (cores - 1). */
export type RunWhere = "pc" | "wrapper" | "farm";
const FARM_KEYS = ["submit_returns", "poll", "cancel"] as const;
/** The farm keys the study sets (as the server reads them: a key with a value - an empty list or text is none). */
export const farmKeys = (s: Study): (typeof FARM_KEYS)[number][] => FARM_KEYS.filter((k) => {
  const v = s.launcher?.[k];
  return Array.isArray(v) ? v.length > 0 : v !== null && typeof v === "object" ? Object.keys(v).length > 0 : !!v;
});
export const runWhere = (s: Study): RunWhere => (s.launcher?.local_workers ? "pc" : s.launcher?.run_as === "wrapper" ? "wrapper"
  : farmKeys(s).length ? "farm" : s.launcher?.submit_mode === "run" ? "pc" : "farm");
/** D4: runs at once on this PC when the study does not say - the server's (loop progress `default_workers`) when known,
 *  else this PC's cores less one, at least 1 (svcore/launcher.cores_default). */
export const defaultWorkers = (server?: number | null): number => server ?? Math.max(1, (globalThis.navigator?.hardwareConcurrency || 2) - 1);
/** The wrapper's command when the user has none yet: the sweep wrapper beside the study, run by this program. */
const WRAPPER_COMMAND = "{{study_cli}} wrap {{study_dir}}/sweep_wrapper.py --list {{params_files}} --workers 2";

/** How a run is started. D4: "pc" writes no `local_workers` unless `workers` is given (null takes it away: the default),
 *  and takes the farm keys away (`submit_returns`, `poll`, `cancel` - Run settings says so; Undo brings them back);
 *  "farm" is said in the file: `submit_returns: "done"` (the farm's default) when it names no farm key, else a study
 *  run per run would read as this PC's. */
export function setRun(s: Study, p: { where?: RunWhere; command?: string; workers?: number | null }): Study {
  const l = { params_name: PARAMS_NAME, results: { ...NEW_RESULTS }, ...(s.launcher ?? {}) };
  const was = runWhere(s);
  if (p.command !== undefined) l.submit = splitCommand(p.command);
  const where = p.where ?? was;
  // the owner (2026-12-14: "switching to the wrapper and back lost my command"): each way keeps the command it had -
  // the one left is kept, the one come back to is restored
  const kept = { ...(l.commands ?? {}) };
  if (l.submit?.length) kept[was] = [...l.submit];
  const restored = p.command === undefined && where !== was && !!kept[where]?.length;
  if (restored) l.submit = [...kept[where]!];
  l.commands = kept;
  if (where === "pc") {
    if (p.command === undefined && !restored && l.run_as === "wrapper") l.submit = [];   // the wrapper's command runs a round, not one run
    if (p.workers !== undefined) { if (p.workers) l.local_workers = Math.max(1, Math.round(p.workers)); else delete l.local_workers; }
    else if (!l.local_workers) delete l.local_workers;          // null (a farm's or a wrapper's): the default
    l.submit_mode = "run"; delete l.run_as;
    for (const k of FARM_KEYS) delete l[k];
  }
  else if (where === "wrapper") {
    if (!l.submit?.some((a) => a.includes("{{params_files}}"))) l.submit = splitCommand(WRAPPER_COMMAND);
    l.local_workers = null; l.submit_mode = "round"; l.run_as = "wrapper";
    if (l.submit_returns === "done") delete l.submit_returns;         // the farm's word only (as study-set --run-on)
  } else {
    l.local_workers = null; delete l.run_as; l.submit_mode = l.submit?.some((a) => a.includes("{{params_files}}")) ? "round" : "run";
    if (!farmKeys({ ...s, launcher: l }).length) l.submit_returns = "done";
  }
  s.launcher = l;
  return withTemplate(s);
}

/** EV2: how each run is started on this PC - a time limit, what happens when one fails, a work folder per run. A
 *  value left out is not changed; null (or 0 retries, no work folder) takes the key away (the study as before). */
export function setRunOptions(s: Study, o: { timeout?: number | null; retries?: number; then?: "continue" | "stop"; perRun?: boolean; keep?: boolean; inProgram?: boolean; folder?: string; shown?: boolean }): Study {
  const l = { ...(s.launcher ?? {}) };
  if (o.timeout !== undefined) {
    const st = { ...(l.status ?? {}) };
    if (o.timeout && o.timeout > 0) st.run_timeout_s = o.timeout; else delete st.run_timeout_s;
    l.status = st;
  }
  if (o.retries !== undefined || o.then !== undefined) {
    const f = { ...(l.on_fail ?? {}), ...(o.retries !== undefined ? { retries: Math.max(0, Math.round(o.retries)) } : {}), ...(o.then ? { then: o.then } : {}) };
    if (!f.retries && f.then !== "stop") delete l.on_fail; else l.on_fail = f;
  }
  if (o.shown !== undefined) { if (o.shown) l.windows = "shown"; else delete l.windows; }
  if (o.inProgram !== undefined) { if (o.inProgram) l.workdir = { in_program: true }; else delete l.workdir; }   // one start folder: not with per_run
  if (o.folder !== undefined) { if (o.folder.trim()) l.workdir = { folder: o.folder.trim() }; else delete l.workdir; }   // SM-E9: one start folder too
  if (o.perRun !== undefined || o.keep !== undefined) {
    const w = { ...(l.workdir ?? {}), ...(o.perRun !== undefined ? { per_run: o.perRun } : {}), ...(o.keep !== undefined ? { keep: o.keep } : {}) };
    delete w.in_program; delete w.folder;
    if (!w.per_run) delete l.workdir; else l.workdir = w;
  }
  return { ...s, launcher: l };
}

/** SM-E12: the result columns that hold the run's number, lower case - the option the command gives {{run_index}} by
 *  (svcore/launcher.py index_columns): identifiers, never a scenario. */
export function numberColumns(s: Study): string[] {
  const out = ["run_index"];
  let prev = "";
  for (const a of s.launcher?.submit ?? []) {
    const m = /^(?:[-/]*([\w.-]+)[=:])?\{\{\s*run_index\s*\}\}$/.exec(a.trim());
    if (m) out.push((m[1] ?? (/^[-/]/.test(prev) ? prev.replace(/^[-/]+/, "") : "")).toLowerCase());
    prev = a.trim();
  }
  if (s.launcher?.by_number) out.push((s.launcher.by_number.flag ?? BY_NUMBER.flag).replace(/^[-/]+|[=:]+$/g, "").toLowerCase());
  return [...new Set(out)].filter(Boolean);
}

/** SM-E11: each run started by its number only, its command in a JSON file the program reads (`launcher.by_number`);
 *  a value left as the default is not written. Off takes the key away. */
export const BY_NUMBER = { flag: "-sweep", file: "permutations/permutations.json" };
export function setByNumber(s: Study, o: { on?: boolean; flag?: string; file?: string; format?: "map" | "rows" }): Study {
  const l = { ...(s.launcher ?? {}) };
  if (o.on === false) { delete l.by_number; return { ...s, launcher: l }; }
  const b = { ...(l.by_number ?? { flag: BY_NUMBER.flag }) };
  if (o.flag !== undefined) b.flag = o.flag.trim() || BY_NUMBER.flag;
  if (o.file !== undefined) { if (o.file.trim() && o.file.trim() !== BY_NUMBER.file) b.file = o.file.trim(); else delete b.file; }
  if (o.format === "rows") b.format = "rows"; else if (o.format) delete b.format;
  return { ...s, launcher: { ...l, by_number: b } };
}

/** SM-E10: one file for all of these columns. */
export const setSources = (s: Study, columns: string[], file: string): Study => columns.reduce((x, c) => setSource(x, c, file), s);

/** SM-E8: the file a column's value replaces a field of (`launcher.sources`); empty takes it away. */
export function setSource(s: Study, column: string, file: string): Study {
  const src = { ...(s.launcher?.sources ?? {}) };
  if (file.trim()) src[column] = file.trim(); else delete src[column];
  const l = { ...(s.launcher ?? {}), sources: src };
  if (!Object.keys(src).length) delete (l as { sources?: unknown }).sources;
  return { ...s, launcher: l };
}

/** C2-C5: a wrapper's or a farm's round - its time limit (`status.timeout_s`), what the submit command's return means
 *  (`submit_returns`), a failure marker, the queue check (`poll`) and the cancel command Stop now runs. A value left out
 *  is not changed; empty (or "done", null) takes the key away (the study as before). */
export function setFarmOptions(s: Study, o: { roundTimeout?: number | null; returns?: "done" | "queued"; failedGlob?: string;
  poll?: string; pollMatch?: string; cancel?: string }): Study {
  const l = { ...(s.launcher ?? {}) };
  if (o.roundTimeout !== undefined || o.failedGlob !== undefined) {
    const st = { ...(l.status ?? {}) };
    if (o.roundTimeout !== undefined) { if (o.roundTimeout && o.roundTimeout > 0) st.timeout_s = o.roundTimeout; else delete st.timeout_s; }
    if (o.failedGlob !== undefined) { if (o.failedGlob.trim()) st.failed_glob = o.failedGlob.trim(); else delete st.failed_glob; }
    l.status = st;
  }
  // D4: "done" is written too - a farm says so in the file (without a farm key a study run per run is this PC's)
  if (o.returns) l.submit_returns = o.returns;
  if (o.poll !== undefined || o.pollMatch !== undefined) {
    const was = l.poll;
    const p = typeof was === "object" && !Array.isArray(was) ? { ...was } : { command: was };
    if (o.poll !== undefined) p.command = splitCommand(o.poll);
    if (o.pollMatch !== undefined) { if (o.pollMatch.trim()) p.match = o.pollMatch.trim(); else delete p.match; }
    const cmd = typeof p.command === "string" ? p.command.trim() : p.command ?? [];
    if (!cmd.length) delete l.poll; else l.poll = { ...p, command: cmd };
  }
  if (o.cancel !== undefined) { const c = splitCommand(o.cancel); if (c.length) l.cancel = c; else delete l.cancel; }
  return { ...s, launcher: l };
}

/** The owner (2026-12-14: "how does the exe know it must write there?"): the app tells a program where to write only
 *  through these placeholders - in its command line or its parameters file. False: nothing names the folder. */
export const resultsTold = (s: Study): boolean => {
  const L = s.launcher;
  return !!L?.params_template_file || [...(L?.submit ?? []), L?.params_template ?? "", ...s.tables.map((x) => x.params_template ?? "")]
    .some((a) => /\{\{\s*(results_dir|results_file|round_dir|out)\s*\}\}/.test(a));
};

/** A command kept as a list or as one line (the study file allows both), as the field shows it. */
export const commandText = (v: string[] | string | undefined): string => (typeof v === "string" ? v : joinCommand(v ?? []));

/** EV3: where the runs write - a folder and its files (setting a folder replaces the older results glob), and
 *  whether it is emptied before a round. A value left out is not changed; an empty folder takes it away (the glob). */
/** SM-E5 (owner, 2026-12-22: "-o stat ... every round a new sub-folder"): a plain folder typed gets one per round -
 *  `stat` -> `stat/round_{{round}}` (made by the app). One with a placeholder is kept as typed ({{study_dir}}/stat: one
 *  folder for every round). */
export const perRound = (dir: string): string => {
  const d = dir.trim().replace(/[\\/]+$/, "");
  return !d || d.includes("{{") ? dir.trim() : `${d}/round_{{round}}`;
};

/** SM-E19: where the results go, as Run settings asks it - next to the study (each round's own folder), in the program
 *  folder, or a folder typed. Read from `results.dir` as it is (nothing is rewritten when a study opens): an older
 *  study's glob, a plain or a full path are "other". */
export type ResultsChoice = "study" | "program" | "other";
const IN_PROGRAM = "{{program_dir}}/", PER_ROUND = "/round_{{round}}";
export const resultsChoice = (dir: string | undefined): ResultsChoice => {
  const d = (dir ?? "").trim().replace(/\\/g, "/");
  // {{round_dir}}/results: the studies made before E1; stat/<name>: the name as the server filled it in
  return d === "{{round_dir}}/results" || /^\{\{study_dir\}\}\/stat\/[^/]+\/round_\{\{round\}\}$/.test(d) ? "study" : d.startsWith(IN_PROGRAM) ? "program" : "other";
};
/** The sub-folder of the program folder the results go to (`stat` of {{program_dir}}/stat/round_{{round}}); round:
 *  each round gets a folder of its own under it. */
export const programSub = (dir: string | undefined): { sub: string; round: boolean } => {
  const d = (dir ?? "").trim().replace(/\\/g, "/");
  const rest = d.startsWith(IN_PROGRAM) ? d.slice(IN_PROGRAM.length) : "";
  const round = rest === PER_ROUND.slice(1) || rest.endsWith(PER_ROUND);
  return { sub: round ? rest.slice(0, Math.max(0, rest.length - PER_ROUND.length)) : rest, round };
};
export const inProgram = (sub: string, round = true): string => {
  const x = sub.trim().replace(/\\/g, "/").replace(/^\/+|\/+$/g, "");
  return `${IN_PROGRAM}${x}${round ? (x ? PER_ROUND : PER_ROUND.slice(1)) : ""}`.replace(/\/$/, "");
};
/** The results folder set by one of the two ready choices: in the program folder the command gets it relative (the
 *  program starts there: `-o stat/round_1`), next to the study as a full path. */
export function setResultsChoice(s: Study, to: "study" | "program", sub = "stat"): Study {
  const now = s.launcher?.results?.dir;              // already next to the study: its folder is not changed
  return setResults(s, { dir: to === "program" ? inProgram(sub || "stat") : resultsChoice(now) === "study" ? now : RESULTS_IN_STUDY, relative: to === "program" });
}
/** D4: the command with each place every run would share put right (the server's one_place.fixes); past its end: added. */
export function fixOnePlace(s: Study, fixes: { at: number; arg: string }[]): Study {
  const submit = [...(s.launcher?.submit ?? [])];
  for (const f of fixes) submit[Math.min(f.at, submit.length)] = f.arg;
  return { ...s, launcher: { ...(s.launcher ?? {}), submit } };
}
/** A folder chosen with Browse as the study keeps it: under the study's folder it is written from {{study_dir}} (the
 *  study can move with it), else as the full path. */
export function portableFolder(picked: string, studyDir: string): string {
  const norm = (p: string) => p.replace(/\\/g, "/").replace(/\/+$/, "");
  const a = norm(picked), b = norm(studyDir);
  const win = /^[A-Za-z]:/.test(a);
  const same = (x: string, y: string) => (win ? x.toLowerCase() === y.toLowerCase() : x === y);
  if (!b) return a;
  if (same(a, b)) return "{{study_dir}}";
  return same(a.slice(0, b.length + 1), `${b}/`) ? `{{study_dir}}/${a.slice(b.length + 1)}` : a;
}

export function setResults(s: Study, o: { dir?: string; pattern?: string; clean?: CleanWhen; relative?: boolean }): Study {
  const r = { ...(s.launcher?.results ?? {}) };
  if (o.dir !== undefined) {
    if (o.dir.trim()) { r.dir = o.dir.trim(); r.pattern ??= "*.csv"; r.clean ??= "ask"; }
    else { delete r.dir; if (!r.glob) r.glob = RESULTS; }
  }
  if (o.pattern !== undefined) r.pattern = o.pattern.trim() || "*.csv";
  if (o.clean) r.clean = o.clean;
  if (o.relative !== undefined) { if (o.relative) r.relative = true; else delete r.relative; }   // SM-E9
  return { ...s, launcher: { ...(s.launcher ?? {}), results: r } };
}

/** EV4: who makes the round's table - the app (every file of the folder), the wrapper's one file, or my program (a
 *  command with {{results_dir}} {{out}} {{round_dir}}). Back to the app takes the key away (the study as before). */
export function setMerge(s: Study, o: { by?: MergeBy; file?: string; command?: string }): Study {
  const m = { ...(s.launcher?.merge ?? {}) };
  if (o.by) m.by = o.by;
  if (o.file !== undefined) m.file = o.file.trim();
  if (o.command !== undefined) m.command = splitCommand(o.command);
  if (m.by === "file" && !m.file) m.file = "{{round_dir}}/sweep.csv";
  if (m.by === "command" && !m.command?.length) m.command = ["python", "merge.py", "{{results_dir}}", "{{out}}"];
  const l = { ...(s.launcher ?? {}) };
  if (!m.by || m.by === "app") delete l.merge; else l.merge = m;
  return { ...s, launcher: l };
}

/** EV5: how the next round is chosen (near the best takes the key away: the study as before), what a round of the
 *  envelope's next part takes, my optimizer's command / snap, and the stop conditions (a rule set to null or 0 goes;
 *  none left: today's rule). */
export function setNext(s: Study, o: { strategy?: Strategy; pick?: RoundPick | null; command?: string; snap?: boolean;
  stop?: Partial<Record<keyof StopRules, number | null>>; genetic?: Partial<Record<keyof GeneticSettings, number | null>>;
  hand?: { envelope?: Record<string, string>; pick?: RoundPick | null };
  branch?: { label: string; stopped: boolean }; branchRule?: { pct?: number | null; rounds?: number | null }; batch?: number; batchIn?: "combos" | "runs"; run?: "round" | "rounds" | "runs" | "converge"; rounds?: number; runs?: number }): Study {
  const n = { ...(s.next ?? {}) };
  if (o.branch) {                        // SX3: a branch stopped / started again by hand
    const b = { ...(n.branches ?? {}) };
    if (o.branch.stopped) b[o.branch.label] = { stopped: true }; else delete b[o.branch.label];
    if (Object.keys(b).length) n.branches = b; else delete n.branches;
  }
  if (o.branchRule) {
    const r = { ...(n.branch_rule ?? {}) };
    for (const [k, v] of Object.entries(o.branchRule) as ["pct" | "rounds", number | null][]) {
      if (v === null || !(v > 0)) delete r[k]; else r[k] = v;
    }
    if (Object.keys(r).length) n.branch_rule = r; else delete n.branch_rule;
  }
  if (o.hand) {                          // SX2: an empty value runs as in the space (written only when typed)
    const m = { ...(n.manual ?? {}) };
    if (o.hand.envelope) {
      const env = { ...(m.envelope ?? {}) };
      for (const [k, v] of Object.entries(o.hand.envelope)) { if (v.trim()) env[k] = v.trim(); else delete env[k]; }
      if (Object.keys(env).length) m.envelope = env; else delete m.envelope;
    }
    if (o.hand.pick !== undefined) { if (o.hand.pick && o.hand.pick.how !== "all") m.pick = o.hand.pick; else delete m.pick; }
    if (Object.keys(m).length) n.manual = m; else delete n.manual;
  }
  // T3: *all that are left* remembers the way before it - the study goes back to it once they were sent (svcore/typed_left.py)
  if (o.strategy === "left") { if (n.strategy && n.strategy !== "left") n.strategy_before = n.strategy; } else if (o.strategy) delete n.strategy_before;
  if (o.strategy) { if (o.strategy === "near") delete n.strategy; else n.strategy = o.strategy; }
  if (o.pick !== undefined) { if (o.pick) n.pick = o.pick; else delete n.pick; }
  if (o.batch !== undefined) n.batch = o.batch;
  if (o.run !== undefined) { if (o.run === "round") delete n.run; else n.run = o.run; }
  if (o.rounds !== undefined) n.rounds = o.rounds;                    // SWP-5: how many rounds, or runs in all
  if (o.runs !== undefined) n.runs = o.runs;
  if (o.batchIn !== undefined) { if (o.batchIn === "runs") n.batch_in = "runs"; else delete n.batch_in; }
  if (o.command !== undefined || o.snap !== undefined) {
    const e = { ...(n.external ?? {}) };
    if (o.command !== undefined) e.command = splitCommand(o.command);
    if (o.snap !== undefined) { if (o.snap) delete e.snap; else e.snap = false; }
    n.external = e;
  }
  // SX8: no command written - the server runs the example optimizer (my_optimizer.py) with the app's own Python
  if (o.genetic) {                       // EV6: a field left empty takes the default (written only when set)
    const g: GeneticSettings = { ...(n.genetic ?? {}) };
    for (const [k, v] of Object.entries(o.genetic) as [keyof GeneticSettings, number | null][]) {
      if (v === null || !Number.isFinite(v)) delete g[k]; else g[k] = v;
    }
    if (Object.keys(g).length) n.genetic = g; else delete n.genetic;
  }
  if (o.stop) {
    const st: StopRules = { ...(n.stop ?? {}) };
    for (const [k, v] of Object.entries(o.stop) as [Exclude<keyof StopRules, "target_goal">, number | null][]) {
      if (v === null || (k !== "target" && !(v > 0))) delete st[k]; else st[k] = v;
    }
    if ("target" in o.stop) delete st.target_goal;      // MS-1: typed again - the next round ties it to the goal of then
    if (Object.keys(st).length) n.stop = st; else delete n.stop;
  }
  return { ...s, next: n };
}

// ------------------------------------------------------------------ SX2: the space and the round

/** The least and most number an envelope text holds (a list's, a range's ends); null when it has none. */
function textBounds(text: string): [number, number] | null {
  const r = paramFromText("x", text.trim());
  const xs = r.scale === "values" ? r.values : r.min !== null && r.max !== null ? [r.min, r.max] : [];
  return xs.length ? [Math.min(...xs), Math.max(...xs)] : null;
}

/** A round's values go beyond the space (below its least or above its most): the space must be widened first, so
 *  the two never disagree. Values between the space's own (a finer step, a value between two) are inside it. */
export function beyondSpace(space: string, round: string): boolean {
  const a = textBounds(space), b = textBounds(round);
  return !!a && !!b && (b[0] < a[0] - 1e-12 || b[1] > a[1] + 1e-12);
}

/** The space widened to take a round's values in: a continuous range's ends moved, else the round's values added. */
export function widenSpace(space: string, round: string): string {
  const sp = paramFromText("x", space.trim());
  const b = textBounds(round);
  if (b && sp.scale !== "values" && sp.step === null && sp.min !== null && sp.max !== null)
    return `${sp.scale === "log" ? "log " : ""}${Math.min(sp.min, b[0])}:${Math.max(sp.max, b[1])}`;
  return space.trim() ? `${space.trim()}, ${round.trim()}` : round.trim();
}

/** A parameter's values in the space as typed (Columns). */
export const spaceText = (s: Study, name: string): string => {
  const p = params(s).find((x) => x.name === name);
  return p ? envelopeText(s, p) : "";
};

/** The study as the round by hand would make it: the hand envelope in place of the space (for counting it). */
export function handStudy(s: Study): Study {
  let x: Study = structuredClone(s);
  for (const [n, text] of Object.entries(s.next?.manual?.envelope ?? {})) if (paramNames(x).includes(n)) x = setEnvelope(x, n, text);
  return x;
}

/** Where the results are read from, as the study says it (EV3's folder and files, else the results glob). */
export const resultsRead = (s: Study): string => {
  const r = s.launcher?.results;
  return r?.dir ? `${r.dir.replace(/\/+$/, "")}/${r.pattern || "*.csv"}` : r?.glob ?? "results/{{table}}/{{run_id}}*";
};

/** The parameters file one run gets (JSON), made from the Set up while the user has not given their own: every
 *  parameter and scenario, the run's id and where to write its result row. */
/** The placeholder of a column (svcore/placeholders.ref): a name the braces cannot hold - a quote, a brace, `: ` - has those characters as \\uXXXX. */
export function placeholderRef(n: string): string {
  if (/\p{L}|_/u.test(n) && !/["{}\n\\]|:\s/.test(n) && n === n.trim()) return `{{${n}}}`;
  return `{{${n.replace(/[^\p{L}]/gu, (c) => [...Array(c.length).keys()].map((i) => `\\u${c.charCodeAt(i).toString(16).padStart(4, "0")}`).join(""))}}}`;
}

export function autoTemplate(s: Study): string {
  const t = firstTable(s)?.id ?? "";
  const scen = s.start?.scenarios?.[t] ?? {};
  // MS-1: a renamed column goes to the program by the name it knows (`rename`: the program's -> the study's)
  const first = Object.fromEntries(Object.entries(firstTable(s)?.rename ?? {}).map(([o, c]) => [c, o]));
  const own = (n: string) => first[n] ?? n;
  const fields = [`"run_id": "{{run_id}}"`, `"table": "{{table}}"`,
    // (a word gets its quotes when the file is written, as every JSON writer does: svcore/placeholders.py)
    ...[...paramNames(s), ...Object.keys(scen), ...Object.keys(s.start?.ranges?.[t] ?? {}).filter((n) => !(n in scen))].map((n) => `${JSON.stringify(own(n))}: ${placeholderRef(own(n))}`),
    // EV2: the exact file the run writes, and its folder (the launcher renders both from the study's results glob)
    `"out": "{{results_file}}"`, `"out_dir": "{{results_dir}}"`];
  return `{${fields.join(", ")}}\n`;
}

/** The generated template follows the Set up (`template_auto`); one the user wrote is left alone. */
function withTemplate(s: Study): Study {
  const l = s.launcher;
  if (!l) return s;
  const auto = l.template_auto === true || (!l.params_template && !l.params_template_file);
  if (auto) s.launcher = { ...l, params_template: autoTemplate(s), template_auto: true };
  return s;
}

// ------------------------------------------------------------------ round 1: what it will run, what is missing

/** What round 1 still needs (SF1: what varies, its ranges and the command - no output, no goal). */
export type Missing = "params" | "range" | "command";
interface Readiness {
  /** values per parameter in the start grid, and their product */
  counts: number[]; sets: number;
  /** scenario combinations, and runs = sets x combinations */
  combos: number; runs: number;
  /** the full fine grid (values per parameter from range / step or the list), null when a range has no step */
  full: number[] | null; fullRuns: number | null;
  missing: Missing[];
  /** CO-1: the columns that lack values, by name: parameters (round 1 waits for them), scenarios (not sent) */
  noValues: { params: string[]; scenarios: string[] };
}

/** The values a parameter can take in the envelope (its list, or its range by its step); null: a continuous range. */
const fineCount = (p: ParamRow): number | null =>
  p.scale === "values" ? p.words ?? p.values.length : p.min !== null && p.max !== null && p.step ? Math.floor((p.max - p.min) / p.step + 1e-9) + 1 : null;

/** CO-1: the scenarios with no values to run, which no run is sent with. One whose values are in the study's results
 *  is not one of them: the rounds take them from there (svcore/scenarios.plan). `guess`: what the table was seen to
 *  have, when it was read. */
function emptyScenarios(s: Study, guess?: Pick<FromTable, "scenarios"> | null): string[] {
  const t = firstTable(s);
  const own = Object.fromEntries(Object.entries(t?.rename ?? {}).map(([o, c]) => [c, o]));
  const ran = new Set((s.history ?? []).flatMap((h) => (h.proposals[0] ? Object.keys(h.proposals[0].values) : [])));
  const table = !guess && !!t?.paths.some((p) => !/round_/.test(p));          // results not read yet: nothing to say
  return planColumns(s).filter((c) => baseOf(c.role) === "hold" && !c.text && !table && !ran.has(own[c.name] ?? c.name)
    && !guess?.scenarios.some((x) => x.name === c.name && x.values?.length)).map((c) => c.name);
}

export function readiness(s: Study, guess?: Pick<FromTable, "scenarios"> | null): Readiness {
  const ps = params(s);
  const counts = ps.map((p) => p.count);
  const sets = ps.length ? counts.reduce((a, b) => a * b, 1) : 0;
  const combos = perPointLocal(s);          // SC: as the study meets the scenarios (every one, chosen, sampled, drawn)
  const fine = ps.map(fineCount);
  const full = fine.every((x): x is number => x !== null) && ps.length ? fine : null;
  const missing: Missing[] = [];
  if (!ps.length) missing.push("params");
  // text that is no number yet ("20-80": in which step?) is no value either - but a design choice's values are words
  const words = new Set(optionColumns(s.options));
  const bare = ps.filter((p) => (p.scale !== "values" ? p.min === null || p.max === null || !(p.max > p.min) : !p.values.length && !p.words && !words.has(p.name))).map((p) => p.name);
  if (bare.length) missing.push("range");
  if (!s.launcher?.submit?.length) missing.push("command");
  // a table that is there keeps its scenarios' values in its file, not in the study: only the server can count its runs
  const unread = s.tables.some((t) => t.paths.some((p) => !/round_/.test(p)) && Object.entries(t.roles ?? {}).some(([c, r]) => (r === "scenario" || r === "local") && !s.start?.scenarios?.[t.id]?.[c]?.length));
  return { counts, sets, combos, runs: sets * combos, full, fullRuns: full && !unread ? full.reduce((a, b) => a * b, 1) * combos : null, missing,
    noValues: { params: bare, scenarios: emptyScenarios(s, guess) } };
}

/** EV1: what round 1 takes from the envelope (`start.pick`); null: today's start grid (`start.grid` values per parameter). */
export const pickOf = (s: Study): RoundPick | null => s.start?.pick ?? null;
export function setPick(s: Study, pick: RoundPick | null): Study {
  const start: StartBlock = { ...(s.start ?? {}) };
  if (pick) start.pick = { how: pick.how, ...(pick.how === "all" ? {} : { n: pick.n ?? null }), ...(pick.how === "where" ? { where: pick.where ?? "" } : {}) };
  else delete start.pick;
  return { ...s, start };
}

/** The loop (rounds aimed by the results, until converged) ranks the sets: it needs a goal - asked for in Next runs. */
/** A limit on anything, in any table: without one nothing "holds" and nothing fails. */
export const hasLimits = (s: Study): boolean => s.tables.some((t) => !!t.constraints?.length);
/** A goal to aim the loop by: something to minimise / maximise, or (the owner, 2026-12-14) only limits - the sets that
 *  hold are what is looked for. */
export const hasGoal = (s: Study): boolean => s.tables.some((t) => !!t.objective?.expr || !!t.constraints?.length);

/** Which of Send runs' three parts are filled (what varies, the scenarios, how to run) - SetupView's ✓, the
 *  navigator's and the stepper's count (C7). `fromTable`: the scenarios are an open table's columns (I have results). */
export function setupDone(s: Study, fromTable: boolean): boolean[] {
  const r = readiness(s);
  return [params(s).length > 0 && !r.missing.includes("range"), scenarios(s).length > 0 || Object.keys(ranges(s)).length > 0 || fromTable, !r.missing.includes("command")];
}

// ------------------------------------------------------------------ EV0c: Columns holds the definition

/** A column of the table round 1 will write, as Columns shows it before any run: its role and its envelope (the
 *  values to run, as typed) - parameters and scenarios from `shared` / `search` / `start.scenarios`, the rest from the
 *  first table's roles. The roles are the opened table's (sweeps/columnRoles.ts) without identifiers (a study's roles
 *  have no id): a design choice is a parameter named by the study's `options` tree (SX3), a working assumption a
 *  scenario named by the first table's `assume` list (TR9). */
export type PlanRole = Exclude<RoleChoice, "ident">;
interface PlanColumn { name: string; role: PlanRole; text: string; count: number | null }

/** A parameter's envelope as typed (`text`), else as its range / list reads back. */
const envelopeText = (s: Study, p: ParamRow): string => s.search?.params?.[p.name]?.text ?? paramLine(p).slice(p.name.length + 2);

/** TR9: the first table's working assumptions (scenario columns). */
const assumedOf = (s: Study): string[] => firstTable(s)?.assume ?? [];

function setAssumed(s: Study, name: string, on: boolean): Study {
  const t = firstTable(s);
  if (!t) return s;
  const had = (t.assume ?? []).filter((x) => x !== name);
  const assume = on ? [...had, name] : had;
  const next: StudyTable = { ...t, assume };
  if (!assume.length) delete next.assume;          // the field goes when none is left (as the table's question does)
  s.tables = [next, ...s.tables.slice(1)];
  return s;
}

/** T3: the value a working assumption is judged at (`assumed`), and the value of an input rather taken for other reasons
 *  than results (`prefer`); null: not said. */
export const setAssumedValue = (s: Study, name: string, v: number | string | null): Study => setOfColumn(s, "assumed", name, v);
export const setPrefer = (s: Study, name: string, v: number | string | null): Study => setOfColumn(s, "prefer", name, v);
function setOfColumn(s: Study, key: "assumed" | "prefer", name: string, v: number | string | null): Study {
  const all = { ...(s[key] ?? {}) };
  if (v === null) delete all[name]; else all[name] = v;
  if (Object.keys(all).length) s[key] = all; else delete s[key];
  return s;
}

/** SX3: the study's design choices with `name` out of them (an option column, or a parameter under a value). */
function dropFromTree(s: Study, name: string): Study {
  const tree = prune(removeOption(s.options, name), (c) => c !== name);
  if (tree) s.options = tree; else delete s.options;
  return s;
}

/** CO-1: rows in the order the user gave the columns (`column_order`); a name it does not list after them, in the
 *  order given here (a study without it: all of them - parameters, scenarios, the rest). */
export function inColumnOrder<T extends { name: string }>(s: Study, rows: T[]): T[] {
  const o = s.column_order;
  if (!Array.isArray(o)) return rows;
  const at = new Map(o.map((n, i) => [n, i]));
  const of = (r: T) => at.get(r.name) ?? o.length;
  return [...rows].sort((a, b) => of(a) - of(b));
}

/** The names of Columns' rows as on screen - the Monte Carlo seed's own row too. */
export function columnNames(s: Study): string[] {
  const mc = mcOf(s);
  return inColumnOrder(s, [...planColumns(s), ...(mc ? [{ name: mc.column }] : [])]).map((c) => c.name);
}

/** Some output of the program is known by its name (D6: else one run is tried to see them). */
export const knowsOutputs = (s: Study): boolean => planColumns(s).some((c) => c.role === "output") || !!s.history?.some((r) => r.proposals.some((p) => p.state === "done"));      // (a run that came back showed them)

/** CO-1: a column one place up (-1) or down (1). */
export function moveColumn(s: Study, name: string, by: -1 | 1): Study {
  const o = columnNames(s), i = o.indexOf(name), j = i + by;
  if (i < 0 || j < 0 || j >= o.length) return s;
  [o[i], o[j]] = [o[j], o[i]];
  s.column_order = o;
  return s;
}

export function planColumns(s: Study): PlanColumn[] {
  const opts = new Set(optionColumns(s.options)), assumed = new Set(assumedOf(s));
  const ps: PlanColumn[] = params(s).map((p) => ({ name: p.name, role: opts.has(p.name) ? "option" : "param", text: envelopeText(s, p), count: opts.has(p.name) ? parseValues(envelopeText(s, p)).length : fineCount(p) }));
  const hold = (name: string): PlanRole => (assumed.has(name) ? "assume" : "hold");
  const sc: PlanColumn[] = [...scenarios(s).map((x) => ({ name: x.name, role: hold(x.name), text: x.values.join(", "), count: x.values.length })),
    ...Object.entries(ranges(s)).map(([name, r]) => ({ name, role: hold(name), text: `range ${r[0]}:${r[1]}`, count: null }))];
  const seen = new Set([...ps, ...sc].map((c) => c.name));
  // a scenario named by the roles with no values to run yet (I have results: its values are the table's)
  const rest: PlanColumn[] = Object.entries(firstTable(s)?.roles ?? {}).filter(([n, r]) => !seen.has(n) && (r === "output" || r === "ignore" || r === "scenario"))
    .map(([n, r]) => ({ name: n, role: r === "scenario" ? hold(n) : r as PlanRole, text: "", count: null }));
  return inColumnOrder(s, [...ps, ...sc, ...rest]);
}

export const planRole = (s: Study, name: string): PlanRole | null => planColumns(s).find((c) => c.name === name)?.role ?? null;

/** A column's envelope typed: a parameter's values (kept as typed, `search.params[p].text`), a scenario's values; a
 *  design choice's values are its branches too (a value kept keeps what is under it). */
export function setEnvelope(s: Study, name: string, text: string): Study {
  const role = planRole(s, name);
  if (role === null) return s;
  const base = baseOf(role);
  if (base === "hold") {
    const r = rangeOf(text);
    return r ? setRange(s, name, r) : setScenario(dropRange(s, name, firstTable(s)?.id ?? ""), name, { name, values: parseValues(text) });
  }
  if (base !== "param") return s;
  const old = params(s).find((p) => p.name === name);
  s = setParam(s, name, paramFromText(name, text.trim(), old?.count ?? DEFAULT_COUNT));
  const sp = s.search!.params[name];
  s.search = { ...s.search!, params: { ...s.search!.params, [name]: { ...sp, ...(text.trim() ? { text: text.trim() } : {}) } } };
  return role === "option" ? setOptionValues(s, name, parseValues(text)) : s;
}

/** SX3: an option column's branches follow its values as typed - a value kept keeps its parameters and options. */
function setOptionValues(s: Study, name: string, values: (string | number)[]): Study {
  const walk = (n: OptionNode): OptionNode => {
    const vals = Object.fromEntries(Object.entries(n.values).map(([v, sub]) => [v, sub.options ? { ...sub, options: walk(sub.options) } : sub]));
    if (n.column !== name) return { ...n, values: vals };
    return { ...n, values: Object.fromEntries(values.map((v) => { const k = String(v); return [k, vals[k] ?? { params: [] }]; })) };
  };
  if (s.options) s.options = walk(s.options);
  return s;
}

function dropRole(s: Study, name: string): Study {
  const t = firstTable(s);
  if (t) s.tables = [{ ...t, roles: Object.fromEntries(Object.entries(t.roles ?? {}).filter(([k]) => k !== name)) }, ...s.tables.slice(1)];
  return s;
}

/** A column's role changed (or a new column, `planRole` null): its envelope goes with it between parameter and
 *  scenario. A design choice is a parameter put into the study's `options` (as the opened table's Columns does:
 *  sweeps/columnRoles.asOption), a working assumption a scenario listed in the first table's `assume`. */
export function setPlanRole(s: Study, name: string, role: PlanRole): Study {
  const was = planRole(s, name);
  if (was === role || !name.trim()) return s;
  // CO-1: a new column goes to the end and an old one keeps its place, whatever its role becomes
  const rows = columnNames(s);
  s.column_order = rows.includes(name) ? rows : [...rows, name];
  // MC: the seed column is the app's (the seeds are Monte Carlo's, at the side): this column becomes it
  if (role === "mc_seed") return setMonteCarlo(s, { on: true, column: name });
  if (mcOf(s)?.column === name) s = setMonteCarlo(s, { on: false });     // the seed column made something else: Monte Carlo off
  const own = carried(s, name), base = baseOf(role);
  s = removeColumn(s, name);
  if (base === "param") {
    s = setParam(s, "", { name, min: null, max: null, step: null, scale: "linear", values: [], count: DEFAULT_COUNT });
    const text = (own.values ?? "").replace(/^range\s+/i, "");
    // its place among the design choices, when they are still as it left them
    const back = own.options && optionColumns(own.options).includes(name) === (role === "option") && JSON.stringify(without(own.options, name)) === JSON.stringify(s.options);
    if (back) { s.options = own.options; delete own.options; }
    else if (role === "option") s.options = asOption(s.options, name, parseValues(text));
    return giveBack(text ? setEnvelope(s, name, text) : s, name, role, own);
  }
  if (base === "hold") {
    const text = (own.values ?? "").replace(/^log\s+/i, "range "), r = rangeOf(text);
    s = r ? setRange(s, name, r) : setScenario(s, "", { name, values: parseValues(text) });
    return giveBack(role === "assume" ? setAssumed(s, name, true) : s, name, role, own);
  }
  const t = firstTable(s);
  if (t) s.tables = [{ ...t, roles: { ...(t.roles ?? {}), [name]: role as "output" | "ignore" } }, ...s.tables.slice(1)];
  return giveBack(withTemplate(s), name, role, own);
}

/** W5: what a column carries besides its kind - its values as typed, the file it is a field of, its link and tolerance,
 *  the value assumed or preferred, its place among the design choices. A kind that has no place for one of them keeps it in
 *  the study's `set_aside`, so any change of kind and back leaves the column as it was. (Its limits and its part of the
 *  goal are never touched by a kind; svcore/study_edit.py does the same.) */
const EXTENT = ["min", "max", "step", "values", "text", "log"];
const without = (tree: OptionNode, name: string): OptionNode | undefined => prune(removeOption(tree, name), (c) => c !== name);
/** the same values, however written ("0:5" and "0, 1, 2, 3, 4, 5") */
const sameValues = (a: string | undefined, b: string): boolean => {
  const v = (x: string) => JSON.stringify(parseValues(x.replace(/^(?:log|range)\s+/i, "")));
  return a !== undefined && v(a) === v(b);
};
function carried(s: Study, name: string): SetAside {
  const c = planColumns(s).find((x) => x.name === name), own: SetAside = { ...(s.set_aside?.[name] ?? {}) };
  if (!c || (baseOf(c.role) !== "param" && baseOf(c.role) !== "hold")) return own;
  const put = <K extends keyof SetAside>(k: K, v: SetAside[K] | undefined) => { if (v === undefined || v === "") delete own[k]; else own[k] = v; };
  if (!sameValues(own.values, c.text)) put("values", c.text);              // what was typed, not the list made of it
  put("file", s.launcher?.sources?.[name]);
  if (c.role === "assume") put("assumed", s.assumed?.[name]);
  if (baseOf(c.role) !== "param") return own;
  put("prefer", s.prefer?.[name]);
  const more = Object.fromEntries(Object.entries(s.search?.params?.[name] ?? {}).filter(([k]) => !EXTENT.includes(k)));
  put("param", Object.keys(more).length ? more : undefined);
  put("tolerance", s.shared?.find((p) => p.name === name)?.tolerance);
  const n = s.start?.grid;
  put("grid", typeof n === "object" && n[name] !== DEFAULT_COUNT ? n[name] : undefined);
  const named = [...optionColumns(s.options), ...ownedColumns(s.options)];           // alone in the tree: its values make it again
  put("options", s.options && named.includes(name) && named.length > 1 ? structuredClone(s.options) : undefined);
  return own;
}
function giveBack(s: Study, name: string, role: PlanRole, own: SetAside): Study {
  const base = baseOf(role), left = { ...own };
  if (base === "param" || base === "hold") {
    if (left.file) { s = setSource(s, name, left.file); delete left.file; }
    if (planColumns(s).find((c) => c.name === name)?.text === left.values) delete left.values;
  }
  if (role === "assume" && left.assumed !== undefined) { s = setAssumedValue(s, name, left.assumed); delete left.assumed; }
  if (base === "param") {
    if (left.prefer !== undefined) { s = setPrefer(s, name, left.prefer); delete left.prefer; }
    if (left.param) { s.search = { ...s.search!, params: { ...s.search!.params, [name]: { ...left.param, ...s.search!.params[name] } } }; delete left.param; }
    if (left.tolerance !== undefined) { s.shared = s.shared?.map((p) => (p.name === name ? { ...p, tolerance: left.tolerance } : p)); delete left.tolerance; }
    if (left.grid !== undefined) { setGrid(s, name, left.grid); delete left.grid; }
  }
  return setAside(s, name, left);
}
function setAside(s: Study, name: string, own: SetAside | null): Study {
  const all = { ...(s.set_aside ?? {}) };
  if (own && Object.keys(own).length) all[name] = own; else delete all[name];
  if (Object.keys(all).length) s.set_aside = all; else delete s.set_aside;
  return s;
}

export function removeColumn(s: Study, name: string): Study {
  const was = planRole(s, name);
  s = setPrefer(setAssumedValue(setAsked(s, name, false), name, null), name, null);
  if (s.launcher?.sources?.[name]) s = setSource(s, name, "");
  if (was === "param" || was === "option") return removeParam(dropFromTree(s, name), name);
  if (was === "hold" || was === "assume") return removeScenario(setAssumed(s, name, false), name);
  return withTemplate(dropRole(s, name));
}

/** D5: the inputs whose kind was not said yet - chosen, or must the answer hold in all their values? The app never picks:
 *  such an input is kept as a parameter and asked about in its row once it has more than one value. */
export const askedKinds = (s: Study): string[] => (Array.isArray(s.unanswered) ? s.unanswered : []);
export function setAsked(s: Study, name: string, on: boolean): Study {
  const left = askedKinds(s).filter((x) => x !== name);
  if (on) left.push(name);
  if (left.length) s.unanswered = left; else delete s.unanswered;
  return s;
}
/** Words alone, one after another (`soft, hard`): no range to look along - a parameter is searched over them as over numbers,
 *  a design choice answers each (svcore/values_reader `choice`). */
export function wordsOnly(text: string): boolean {
  const parts = text.split(",").map((x) => x.trim()).filter(Boolean);
  return parts.length > 1 && parts.every((x) => /^(\p{L}|_)/u.test(x) && !/^(log|range)\s+[-+.\d]/i.test(x));
}
/** One word alone (`steel`): the value an input stays at - a value that runs, not a range whose step is missing. */
export const oneWord = (text: string): boolean => /^[\p{L}_][\p{L}\p{N}_.-]*$/u.test(text.trim());
/** What a column is, said by the user: the question about it is answered, also when it stays what it was. */
export function answerKind(s: Study, name: string, role: PlanRole): Study {
  return setAsked(setPlanRole(s, name, role), name, false);
}
/** A new input typed by its name alone: its kind is still to be asked. */
export const addInput = (s: Study, name: string): Study => setAsked(setPlanRole(s, name, "param"), name, true);

/** The values of a column in the app's own syntax: numbers, `a:b`, `a:step:b`, lists of them, `log a:b`, `range a:b`.
 *  Anything else is read by the server (helpApi.readValues), which understands it or asks. */
const NUMBER = String.raw`[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?`;
const PIECE = `${NUMBER}(?:\\s*:\\s*${NUMBER}){0,2}`;
const OWN_VALUES = new RegExp(`^(?:(?:log|range)\\s+${NUMBER}\\s*:\\s*${NUMBER}|${PIECE}(?:\\s*[,;]\\s*${PIECE})*)$`, "i");
export const isOwnValues = (text: string): boolean => !text.trim() || OWN_VALUES.test(text.trim());

/** *Paste a header line*: "a,b;c<TAB>d" -> the names, in order, once each. */
export const headerNames = (line: string): string[] => [...new Set(line.split(/[,;\t]/).map((x) => x.trim().replace(/^"(.*)"$/, "$1")).filter(Boolean))];

/** The pasted columns added with their guessed roles; columns there already keep theirs. */
export function addColumns(s: Study, roles: Record<string, PlanRole>): Study {
  for (const [n, r] of Object.entries(roles)) if (planRole(s, n) === null) s = setAsked(setPlanRole(s, n, r), n, r === "param" || r === "hold");   // a guess: asked
  return s;
}

/** Linked parameters (`search.params[p].link`, a group's name) move together: value k of one with value k of the others. */
export function linkGroups(s: Study): Record<string, string[]> {
  const out: Record<string, string[]> = {};
  for (const { name: n } of inColumnOrder(s, paramNames(s).map((name) => ({ name })))) { const g = s.search?.params?.[n]?.link; if (g) (out[g] ??= []).push(n); }
  return out;
}
export function setLink(s: Study, names: string[], group: string | null): Study {
  const ps = { ...(s.search?.params ?? {}) };
  for (const n of names) {
    const sp = { ...(ps[n] ?? {}) };
    if (group) sp.link = group; else delete sp.link;
    ps[n] = sp;
  }
  s.search = { ...(s.search ?? { params: {} }), params: ps };
  return s;
}
/** A group whose parameters have different counts cannot move together: its name, for the warning. */
export const badLinks = (s: Study): string[] => Object.entries(linkGroups(s))
  .filter(([, ns]) => new Set(ns.map((n) => fineCount(params(s).find((p) => p.name === n)!))).size > 1).map(([g]) => g);

// ------------------------------------------------------------------ I have results: the set-up from a table

/** What /api/sweeps/setup/from-table guessed from a table (C2). */
export interface FromTable {
  rows: number;
  params: { name: string; kind: "number" | "text"; distinct: number; values: (number | string)[] | null; min?: number; max?: number; integer?: boolean; log?: boolean }[];
  scenarios: { name: string; kind: "number" | "text"; distinct: number; values: (number | string)[] | null }[];
  outputs: string[]; other: string[];
  shared: { name: string }[]; search: { params: Record<string, SearchParam> }; roles: Record<string, "shared" | "scenario" | "output" | "ignore">;
}

/** A study of one table that is there already: its parameters' ranges, its scenario columns and outputs from the
 *  columns; the goal as the table's Goal step holds it (`goal`, C3). No start grid and no command yet: the study
 *  keeps being saved as the table's own `.svsweep` until something like that is added. */
export function setupFromResults(g: FromTable, path: string, name: string, goal: Pick<StudyTable, "constraints" | "objective" | "aggregate">): Study {
  const s = newSetupStudy(name);
  delete s.start;
  s.tables = [{ id: "T1", name, paths: [path], roles: { ...g.roles }, ...goal }];
  s.shared = g.shared;
  s.search = { params: structuredClone(g.search.params), constraints: [] };
  s.launcher = { ...s.launcher, submit: [], template_auto: true, params_template: "" };
  return s;
}

// ------------------------------------------------------------------ EV0d: the goal before any run

/** The study's goal as the Goal step shows it with no table: at least / at most per column (`col >= v`, `col <= v`
 *  in the first table's `constraints`), what to optimise (`objective`, a column or an expression) and the rest of the
 *  constraints as typed. The same fields the table's Goal writes (C11) - one goal. */
interface PlanGoal { limits: Record<string, { ">="?: number; "<="?: number }>; other: string[]; expr: string; sense: "min" | "max";
  /** SM-E17: what to optimise, output by output; [] with an expression of its own (`expr`) */
  terms: Term[] }

/** at least / at most on one column (colRef.ts) */
const limit = (c: string) => { const m = limitOf(c); return m && (m.op === ">=" || m.op === "<=") ? m : null; };

export function planGoal(s: Study): PlanGoal {
  const t = firstTable(s);
  const limits: PlanGoal["limits"] = {};
  const other: string[] = [];
  for (const c of t?.constraints ?? []) {
    const m = limit(c), op = m?.op as ">=" | "<=" | undefined;
    if (m && op && limits[m.column]?.[op] === undefined) (limits[m.column] ??= {})[op] = m.value;
    else other.push(c);
  }
  const expr = t?.objective?.expr ?? "", sense = t?.objective?.sense ?? "min";
  const many = termsOf(t?.objective);
  const terms: Term[] = many.length ? many : columnOf(expr) !== null ? [{ column: columnOf(expr)!, direction: sense, weight: 1 }] : [];
  return { limits, other, expr: many.length ? "" : expr, sense, terms };
}

/** A limit set (a number) or cleared (null); the other constraints keep their place and wording. */
export function setPlanLimit(s: Study, col: string, op: ">=" | "<=", value: number | null): Study {
  const t = firstTable(s);
  if (!t) return s;
  const kept = (t.constraints ?? []).filter((c) => { const m = limit(c); return !(m && m.column === col && m.op === op); });
  const constraints = value === null ? kept : [...kept, `${ref(col)} ${op} ${value}`];
  s.tables = [{ ...t, constraints }, ...s.tables.slice(1)];
  return s;
}

/** The constraints that are not a plain limit, typed one per line (the limits stay). */
export function setPlanOther(s: Study, lines: string[]): Study {
  const t = firstTable(s);
  if (!t) return s;
  const g = planGoal(s);
  const limits = Object.entries(g.limits).flatMap(([c, l]) => (Object.entries(l) as [string, number][]).map(([op, v]) => `${ref(c)} ${op} ${v}`));
  s.tables = [{ ...t, constraints: [...limits, ...lines.map((c) => c.trim()).filter(Boolean)] }, ...s.tables.slice(1)];
  return s;
}

/** What to optimise: a column (or an expression) and its sense; "" clears it. */
export function setPlanObjective(s: Study, expr: string, sense: "min" | "max"): Study {
  const t = firstTable(s);
  if (!t) return s;
  s.tables = [{ ...t, objective: { expr: expr.trim(), sense } }, ...s.tables.slice(1)];
  return s;
}

/** SM-E17: one output's part of the goal - its direction ("" takes it out), its weight. The others stay; an expression
 *  written by hand gives way to it. */
export function setPlanTerm(s: Study, column: string, o: { direction?: "" | "min" | "max"; weight?: number }): Study {
  const t = firstTable(s);
  if (!t) return s;
  let terms = planGoal(s).terms;
  if (o.direction === "") terms = terms.filter((x) => x.column !== column);
  else if (o.direction && !terms.some((x) => x.column === column)) terms = [...terms, { column, direction: o.direction, weight: 1 }];
  terms = terms.map((x) => (x.column !== column ? x : { ...x, ...(o.direction ? { direction: o.direction } : {}), ...(o.weight !== undefined ? { weight: Math.max(0, o.weight) } : {}) }));
  s.tables = [{ ...t, objective: objectiveOf(terms, t.objective?.front) }, ...s.tables.slice(1)];
  return s;
}

/** Of several results to optimise: the whole front, or one best by the weights. */
export function setFront(s: Study, on: boolean): Study {
  const t = firstTable(s), terms = termsOf(t?.objective);
  if (t && terms.length) s.tables = [{ ...t, objective: objectiveOf(terms, on) }, ...s.tables.slice(1)];
  return s;
}

/** How a set is judged over its runs (the scenarios). */
export function setAggregate(s: Study, j: Judge): Study {
  const t = firstTable(s);
  if (t) s.tables = [{ ...t, aggregate: j }, ...s.tables.slice(1)];
  return s;
}

/** SM-E17: the scales measured again, on the runs there are now (the next round measures those that have none). */
export function dropScales(s: Study): Study {
  s.tables = s.tables.map((t) => { const ts = termsOf(t.objective); return ts.length ? { ...t, objective: objectiveOf(ts.map(({ lo: _l, hi: _h, ...x }) => x), t.objective?.front) } : t; });
  return s;
}

/** A study that has runs to keep: rounds, or a table of results it was made from (not the plan's own round files). */
export const hasRuns = (s: Study): boolean => !!s.history?.length || s.tables.some((t) => t.paths.some((x) => !/round_/.test(x)));

/** MS-1: a study table's goal under other column names (`names`: from -> to) - the study names a column by its common
 *  name, the opened table by its own (`rename`), and the goal goes both ways. */
export function goalUnder<T extends Pick<StudyTable, "constraints" | "objective" | "drop">>(g: T, names: Record<string, string>): T {
  if (!Object.keys(names).length) return g;
  const out = { ...g };
  if (g.constraints) out.constraints = g.constraints.map((c) => renameNames(c, names));
  if (g.drop) out.drop = Object.fromEntries(Object.entries(g.drop).map(([k, v]) => [names[k] ?? k, v]));
  if (g.objective) {
    const ts = termsOf(g.objective);
    out.objective = ts.length ? objectiveOf(ts.map((x) => ({ ...x, column: names[x.column] ?? x.column, ...(x.expr ? { expr: renameNames(x.expr, names) } : {}) })), g.objective.front)
      : { ...g.objective, expr: renameNames(g.objective.expr, names) };
  }
  return out;
}

/** MS-1 `tables[].fill`: the value an input added in the middle of a study had in the runs made before it (null: not
 *  said - those runs' sets stay out of the best). */
export function setFill(s: Study, column: string, value: number | string | null): Study {
  s.tables = s.tables.map((t) => {
    const { fill: _f, ...rest } = t;
    const fill = { ...(t.fill ?? {}) };
    if (value === null || value === "") delete fill[column]; else fill[column] = value;
    return Object.keys(fill).length ? { ...rest, fill } : rest;
  });
  return s;
}

/** MS-1 `tables[].only`: of the earlier runs, only those made with this value of an input no longer varied count
 *  (null: all of them - runs that differ only in it are one set). */
export function setOnly(s: Study, column: string, value: number | string | null): Study {
  s.tables = s.tables.map((t) => {
    const { only: _o, ...rest } = t;
    const only = { ...(t.only ?? {}) };
    if (value === null || value === "") delete only[column]; else only[column] = value;
    return Object.keys(only).length ? { ...rest, only } : rest;
  });
  return s;
}

/** MS-1: the stop rule's target taken over for the goal of now (`next.stop.target_goal` dropped: the next round ties
 *  it to that goal). */
export function retarget(s: Study): Study {
  if (!s.next?.stop) return s;
  const { target_goal: _g, ...stop } = s.next.stop;
  return { ...s, next: { ...s.next, stop } };
}

/** SM-E17: a column under another name everywhere the study says it - its values, file, link, design choice, the
 *  conditions, the goal and the command's {{name}}. */
export function renameColumn(s: Study, from: string, to: string): Study {
  const n = to.trim();
  if (!n || n === from || planRole(s, from) === null || planRole(s, n) !== null) return s;
  const key = <T>(o: Record<string, T> | undefined) => (o ? Object.fromEntries(Object.entries(o).map(([k, v]) => [k === from ? n : k, v])) : o);
  const say = (x: string) => renameNames(x, { [from]: n });
  // MS-1: a study that has runs (rounds, or a table of results) - the name changes in the study only. The files and
  // the program keep theirs: each table's `rename` says which of its columns the study's name is, so the earlier
  // rounds follow (no "P = null" sets, nothing "not run" again), and the command's {{Kp}} still reaches the program.
  const kept = hasRuns(s);
  const esc = from.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const hole = new RegExp(`\\{\\{\\s*${esc}\\s*\\}\\}`, "g");
  const tell = (x: string) => (kept ? x : x.replace(hole, () => `{{${n}}}`));
  const named = (map: Record<string, string> | undefined): Record<string, string> | undefined => {
    const own = Object.keys(map ?? {}).find((k) => map![k] === from);
    if (own === undefined && !kept) return map;
    const out = { ...(map ?? {}) };
    if (own === undefined) out[from] = n;                // the files' column `from` is the study's `n`
    else if (own === n) delete out[own];                 // back to the files' own name
    else out[own] = n;
    return Object.keys(out).length ? out : undefined;
  };
  const maps = <T,>(o: Record<string, T> | undefined) => (kept && o ? Object.fromEntries(Object.entries(o).map(([k, v]) => [k === from ? n : k, v])) : o);
  const tree = (o: OptionNode): OptionNode => ({ ...o, column: o.column === from ? n : o.column,
    values: Object.fromEntries(Object.entries(o.values).map(([v, sub]) => [v, { ...sub, params: (sub.params ?? []).map((p) => (p === from ? n : p)), ...(sub.options ? { options: tree(sub.options) } : {}) }])) });
  // what is kept by its values keeps them under the new name (as svcore/study_edit.rename_column): the choice and its reason, the recordings, the next round as it was changed
  const deep = <T,>(x: T): T => (Array.isArray(x) ? x.map((y) => (y === from ? n : deep(y))) : x && typeof x === "object" ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k === from ? n : k, deep(v)])) : x) as T;
  const kept_ = <T,>(x: T): T => (x && typeof x === "object" ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, ["set", "measured_at", "values", "scenario", "before", "result"].includes(k) ? deep(v) : v])) as T : x);
  const more = s as Study & { chosen?: { best?: unknown } | null; recordings?: unknown[] };
  const nx = s.next as (Record<string, unknown> & Study["next"]) | undefined, part = (k: string, what: string) => { const v = nx?.[k] as Record<string, unknown> | undefined; return v?.[what] ? { [k]: { ...v, [what]: deep(v[what]) } } : {}; };
  const l = s.launcher;
  const start = s.start as (Record<string, unknown> & Study["start"]) | undefined;
  return {
    ...s,
    ...(more.chosen ? { chosen: { ...kept_(more.chosen), ...(more.chosen.best ? { best: kept_(more.chosen.best) } : {}) } } : {}), ...(more.recordings ? { recordings: more.recordings.map(kept_) } : {}),
    ...(nx ? { next: { ...nx, ...(nx.around ? { around: deep(nx.around) } : {}), ...(nx.edited_runs ? { edited_runs: deep(nx.edited_runs) } : {}), ...part("scenarios", "chosen"), ...part("manual", "envelope"), ...part("not_typed", "values") } } : {}),
    ...(s.prefer ? { prefer: key(s.prefer) } : {}), ...(s.assumed ? { assumed: key(s.assumed) } : {}),
    ...(s.set_aside ? { set_aside: Object.fromEntries(Object.entries(s.set_aside).map(([k, v]) => [k === from ? n : k, v.options ? { ...v, options: tree(v.options) } : v])) } : {}),
    ...(s.unanswered ? { unanswered: s.unanswered.map((c) => (c === from ? n : c)) } : {}),
    ...(s.column_order ? { column_order: s.column_order.map((c) => (c === from ? n : c)) } : {}),
    shared: s.shared?.map((p) => (p.name === from ? { ...p, name: n } : p)),
    search: s.search ? { ...s.search, params: key(s.search.params)!, constraints: s.search.constraints?.map(say) } : s.search,
    start: start ? { ...start, ...(start.grid && typeof start.grid === "object" ? { grid: key(start.grid as Record<string, number>) } : {}),
      ...(start.scenarios ? { scenarios: Object.fromEntries(Object.entries(start.scenarios).map(([t, v]) => [t, key(v)!])) } : {}),
      ...(start.ranges && typeof start.ranges === "object" ? { ranges: Object.fromEntries(Object.entries(start.ranges as Record<string, Record<string, unknown>>).map(([t, v]) => [t, key(v)!])) } : {}) } as Study["start"] : s.start,
    tables: s.tables.map((t) => {
      const ts = termsOf(t.objective);
      const rename = named(t.rename);
      const { rename: _was, ...rest } = t;
      return { ...rest, ...(rename ? { rename } : {}), ...(t.fill ? { fill: maps(t.fill) } : {}), ...(t.only ? { only: maps(t.only) } : {}),
        roles: key(t.roles), drop: key(t.drop), constraints: t.constraints?.map(say), ...(t.assume ? { assume: t.assume.map((a) => (a === from ? n : a)) } : {}),
        ...(t.params_template ? { params_template: tell(t.params_template) } : {}),
        ...(t.objective ? { objective: ts.length ? objectiveOf(ts.map((x) => ({ ...x, column: x.column === from ? n : x.column, ...(x.expr ? { expr: say(x.expr) } : {}) })), t.objective.front) : { ...t.objective, expr: say(t.objective.expr) } } : {}) };
    }),
    ...(s.options ? { options: tree(s.options) } : {}),
    ...(l ? { launcher: { ...l, ...(l.sources ? { sources: key(l.sources) } : {}), ...(l.submit ? { submit: l.submit.map(tell) } : {}), ...(l.params_template ? { params_template: tell(l.params_template) } : {}) } } : {}),
  };
}

/** SM-E17: a column taken out by hand takes its own limits and its part of the goal with it. */
export function dropColumn(s: Study, name: string): Study {
  s = setPlanLimit(setPlanLimit(s, name, ">=", null), name, "<=", null);
  if (planGoal(s).terms.some((t) => t.column === name)) s = setPlanTerm(s, name, { direction: "" });
  if (s.column_order) s.column_order = s.column_order.filter((c) => c !== name);
  return setAside(removeColumn(s, name), name, null);
}

/** Something was typed for the columns - values, a limit, a goal, a condition: deleting them all is asked first. */
export function typedForColumns(s: Study): boolean {
  const g = planGoal(s);
  return planColumns(s).some((c) => !!c.text) || Object.keys(g.limits).length > 0 || g.terms.length > 0 || g.other.length > 0 || !!g.expr || !!s.search?.constraints?.length;
}

/** *Delete all columns*: every row, and with them what was said of them (Monte Carlo's seed column, the conditions, the
 *  goal's other forms) - the study is as before its first column. One edit, so one Undo gives all of it back. */
export function dropAllColumns(s: Study): Study {
  s = setMonteCarlo(s, { on: false });
  for (const n of columnNames(s)) s = dropColumn(s, n);
  s = setPlanOther(s, []);
  if (s.tables[0]?.objective) s = setPlanObjective(s, "", planGoal(s).sense);
  if (s.search?.constraints) delete s.search.constraints;
  delete s.column_order; delete s.set_aside; delete s.unanswered;
  return s;
}

/** The parameters whose best value sits on the edge of the space (its first or last value): the answer may lie
 *  beyond it (the lecturer's review: "the best is at the edge of Kp's range - widen it"). */
export function atEdge(study: Study | null | undefined, values: Record<string, unknown>): string[] {
  const sp = study?.search?.params ?? {};
  return Object.entries(values).filter(([k, v]) => {
    if (typeof v !== "number" || !sp[k]) return false;
    const p = sp[k];
    const list = (p.values?.length ? p.values : p.text ? parseValues(p.text) : []).filter((x): x is number => typeof x === "number");
    const lo = list.length ? Math.min(...list) : p.min, hi = list.length ? Math.max(...list) : p.max;
    if (lo == null || hi == null || !(hi > lo) || (list.length > 0 && list.length < 3)) return false;
    const tol = (hi - lo) * 1e-9;
    return Math.abs(v - lo) <= tol || Math.abs(v - hi) <= tol;
  }).map(([k]) => k);
}

// ------------------------------------------------------------------ MC: Monte Carlo (the study's `monte_carlo` block)

export const MC_DEFAULT_COUNT = 20;
const MC_DEFAULT_COLUMN = "seed";
/** The block resolved as svcore/montecarlo.from_block reads it (null: off). */
export interface McSettings {
  count: number; seeds: number[]; mode: "per_run" | "inside"; statistic: McStatistic; column: string;
  adaptive: { top: number; up_to: number } | null;
  /** the share of samples a condition needs, when the block says one (null: the statistic's default, the server's) */
  chance: number | null;
}

/** The seeds as typed ("1:20", "3, 7, 11"): whole numbers, each once, in order; "" -> []; null: not whole numbers. */
export function readSeeds(text: string): number[] | null {
  const out: number[] = [];
  for (const v of parseValues(text)) {
    if (typeof v !== "number" || !Number.isInteger(v)) return null;
    if (!out.includes(v)) out.push(v);
  }
  return out;
}

/** The first n seeds: the list, then on after its largest (montecarlo.extend). */
function extendSeeds(seeds: number[], n: number): number[] {
  const out = seeds.slice(0, n);
  let next = (seeds.length ? Math.max(...seeds) : 0) + 1;
  while (out.length < n) { if (!out.includes(next)) out.push(next); next++; }
  return out;
}

export function mcOf(s: Study): McSettings | null {
  const b = s.monte_carlo;
  if (!b || typeof b !== "object" || b.enabled === false) return null;
  const typed = typeof b.seeds === "string" ? readSeeds(b.seeds) ?? [] : Array.isArray(b.seeds) ? b.seeds.filter((x) => Number.isInteger(x)) : [];
  const count = typeof b.count === "number" && Number.isFinite(b.count) ? Math.max(0, Math.trunc(b.count)) : typed.length || MC_DEFAULT_COUNT;
  if (count < 1) return null;
  const a = b.adaptive;
  const ad = a === true || (a && typeof a === "object" && a.enabled !== false) ? (typeof a === "object" ? a : {}) : null;
  return {
    count, seeds: typed.length ? extendSeeds(typed, count) : Array.from({ length: count }, (_, i) => i + 1),
    mode: b.mode === "inside" ? "inside" : "per_run", statistic: MC_STATISTICS.includes(b.statistic as McStatistic) ? b.statistic as McStatistic : "mean",
    column: typeof b.column === "string" && b.column.trim() ? b.column.trim() : MC_DEFAULT_COLUMN,
    adaptive: ad ? { top: Math.max(2, ad.top ?? 5), up_to: Math.max(ad.up_to ?? Math.max(100, count), count) } : null,
    chance: typeof b.chance === "number" && b.chance > 0 && b.chance <= 1 ? b.chance : null,
  };
}

/** MC: the study's judging of the samples as a table's question holds it (Results asks the server with it) - the
 *  statistic, and the chance when the study names one; null: Monte Carlo off. */
export function mcQuestion(s: Study): { statistic: McStatistic; chance?: number } | null {
  const mc = mcOf(s);
  return mc ? { statistic: mc.statistic, ...(mc.chance !== null ? { chance: mc.chance } : {}) } : null;
}

/** MC: what a table's question changed in the study's judging of the samples (written back to its block), or null. */
export function mcWriteBack(s: Study, was: { statistic?: McStatistic; chance?: number } | undefined,
  now: { statistic?: McStatistic; chance?: number } | undefined): { statistic?: McStatistic; chance?: number | null } | null {
  if (!mcOf(s) || !now) return null;
  const out: { statistic?: McStatistic; chance?: number | null } = {};
  if (now.statistic && now.statistic !== was?.statistic) out.statistic = now.statistic;
  if (now.chance !== was?.chance) out.chance = now.chance ?? null;
  return Object.keys(out).length ? out : null;
}

/** Samples per set and scenario a round runs (1: no Monte Carlo, or the program runs them) - the server pool's
 *  `scenarios.monte_carlo` when known, else the study's block. */
export function mcSamples(s: Study, info?: { monte_carlo?: { runs_per_combo: number } | null } | null): number {
  if (info && info.monte_carlo !== undefined) return info.monte_carlo?.runs_per_combo ?? 1;
  const mc = mcOf(s);
  return mc && mc.mode === "per_run" ? mc.count : 1;
}

/** Round 1 in words' numbers: sets x scenario combinations (x samples) = runs. `combos` as counted: `withSamples` - the
 *  server's (its per-point count holds the samples), else the study's own (readiness: without them). */
export function round1Parts(sets: number, combos: number, samples: number, withSamples: boolean): { sets: number; combos: number; samples: number; runs: number } {
  const scen = withSamples ? Math.max(1, Math.round(combos / Math.max(1, samples))) : combos;
  return { sets, combos: scen, samples, runs: sets * scen * samples };
}

/** The seeds as text for the screen: "1:20" for a plain run of numbers, else the list (the first 12, then …). */
export function seedsText(seeds: number[]): string {
  if (seeds.length > 2 && seeds.every((v, i) => i === 0 || v === seeds[i - 1] + 1)) return `${seeds[0]}:${seeds[seeds.length - 1]}`;
  return seeds.slice(0, 12).join(", ") + (seeds.length > 12 ? ", …" : "");
}

/** MC (C7): the study's Monte Carlo edited - on / off, the samples per set, the seeds as typed (empty: 1..count; not
 *  whole numbers: not written - the field says so), who runs the samples, the statistic (the Goal step's), adaptive
 *  (more samples for the leaders: on with top 5, up to 100). Turning it on gives the runs a seed column of the app's own
 *  (`column`, default "seed"): a typed column of that name becomes it (its values the seeds when they are whole numbers).
 *  Off: the block goes when it holds only what turning on wrote, else it is kept with `enabled: false`. */
export function setMonteCarlo(s: Study, o: { on?: boolean; count?: number | null; seeds?: string; mode?: "per_run" | "inside";
  statistic?: McStatistic; adaptive?: boolean | { top?: number; up_to?: number }; column?: string; chance?: number | null }): Study {
  if (o.on === false) {
    const b = { ...(s.monte_carlo ?? {}) };
    delete b.enabled;
    const plain = Object.entries(b).every(([k, v]) => (k === "count" && v === MC_DEFAULT_COUNT) || (k === "mode" && v === "per_run"));
    if (plain) delete s.monte_carlo; else s.monte_carlo = { ...b, enabled: false };
    return s;
  }
  if (!o.on && !mcOf(s)) return s;
  const b = { ...(s.monte_carlo ?? {}) };
  if (o.on) {
    delete b.enabled;
    if (b.count === undefined && b.seeds === undefined) b.count = MC_DEFAULT_COUNT;
    if (!b.mode) b.mode = "per_run";
  }
  if (o.column !== undefined) { const c = o.column.trim(); if (c && c !== MC_DEFAULT_COLUMN) b.column = c; else delete b.column; }
  if (o.count !== undefined && o.count !== null && o.count >= 1) b.count = Math.round(o.count);
  if (o.seeds !== undefined) { const t = o.seeds.trim(); if (!t) delete b.seeds; else if (readSeeds(t)?.length) b.seeds = t; }
  if (o.mode) { b.mode = o.mode; if (o.mode === "inside") delete b.adaptive; }      // more samples run more seeds: per run only
  if (o.statistic) b.statistic = o.statistic;
  // the chance: null takes it away (the statistic's default); a share outside (0, 1] is not written
  if (o.chance === null) delete b.chance; else if (o.chance !== undefined && o.chance > 0 && o.chance <= 1) b.chance = o.chance;
  if (o.adaptive !== undefined) {
    if (o.adaptive === false) delete b.adaptive;
    else {
      const was = b.adaptive && typeof b.adaptive === "object" ? { ...b.adaptive } : {};
      delete was.enabled;
      b.adaptive = { top: 5, up_to: 100, ...was, ...(o.adaptive === true ? {} : o.adaptive) };
    }
  }
  s.monte_carlo = b;
  const col = mcOf(s)!.column;
  // a column of the definition with the seed column's name is the seed column now (not a parameter or a scenario too)
  const text = planColumns(s).find((c) => c.name === col)?.text;
  if (text !== undefined) {
    const own = carried(s, col);
    s = setAside(removeColumn(s, col), col, own);             // (back to an input: as it was)
    if (b.seeds === undefined && readSeeds(text)?.length) s.monte_carlo = { ...s.monte_carlo, seeds: text };
  }
  return s;
}

/** MC: the server's warnings about the block (svcore/montecarlo.warnings - English text, no codes) in the page's words:
 *  the two known ones recognised by the key they name (`adaptive.up_to …`, `adaptive needs mode per_run …`), their
 *  numbers read from the text; any other shown as the server wrote it. */
export type McWarning = { key: "mcWarnUpTo"; upTo: string; stat: string; need: string } | { key: "mcWarnInside" } | { text: string };
export function mcWarnings(warnings: string[] | undefined): McWarning[] {
  return (warnings ?? []).map((w): McWarning => {
    const up = /^adaptive\.up_to is (\d+), .* by the (\w+) needs at least (\d+) samples/.exec(w);
    if (up) return { key: "mcWarnUpTo", upTo: up[1], stat: up[2], need: up[3] };
    if (/^adaptive needs mode per_run/.test(w)) return { key: "mcWarnInside" };
    return { text: w };
  });
}
