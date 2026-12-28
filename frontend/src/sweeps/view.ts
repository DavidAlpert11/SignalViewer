/* What the plot and the table show for a study: the columns of the current mode, their names on
   screen, their scales, and which axes can be added. Pure functions of the study. */
import { judgeText, noScenario, oneRun } from "./coverage";
import type { TFn, TKey } from "../i18n";
import type { Col, DeskPane, Judge, MapSpec, PlotStyle, Role, Scale, View } from "./model";
import { usedInRuns, useSweeps, wireQuestion, type Study, type StudyColumn } from "./state";
import { setKeep } from "./tabs";
import { FLAG_COLS } from "./colors";
import { groupColumn, hiddenMask, maskOfKey } from "./groups";

/** The columns the plot draws: one entry per parameter set, or per run. */
export function modeColumns(s: Study): { cols: Map<string, Col>; n: number } {
  const a = s.answer;
  if (!a) return { cols: new Map(), n: 0 };
  const list = s.view.mode === "runs" && a.runs ? a.runs.columns : a.sets;
  const cols = new Map(list.map((c) => [c.name, c]));
  const n = list[0]?.values.length ?? 0;
  // colour = group (MF00): the sets' group, per run in the runs mode
  if (s.view.groups?.length) {
    const g = groupColumn(a, s.view.groups);
    const setOf = s.view.mode === "runs" && a.runs ? cols.get("#set")?.values : null;
    cols.set("#group", setOf ? { ...g, values: Float32Array.from(setOf, (k) => g.values[k]) } : g);
  }
  return { cols, n };
}

/** The table's columns of a role that the question uses: a column taken out in *Clean columns* is
 *  not one (the server sees it as not used). */
export const activeColumns = (s: Study, role: "param" | "hold" | "output") => {
  const removed = new Set(s.question.removed);
  return s.columns.filter((c) => c.role === role && !removed.has(c.name)).map((c) => c.name);
};
export const activeParams = (s: Study) => activeColumns(s, "param");

/** Two parameters of a map, checked: the chosen ones while they are parameters of the question,
 *  else the first ones that are. */
function pairOf(params: string[], wx?: string | null, wy?: string | null): { x: string | undefined; y: string | undefined } {
  const x = wx && params.includes(wx) ? wx : params[0];
  const y = wy && params.includes(wy) && wy !== x ? wy : params.find((p) => p !== x);
  return { x, y };
}

/** The maps on screen, checked (S05): the study's list, or one map of mapX / mapY (older studies).
 *  Empty with fewer than two parameters. One answer for the maps, next runs' marks and the report. */
export function mapList(s: Study): MapSpec[] {
  const params = activeParams(s);
  if (params.length < 2) return [];
  const want = s.view.maps?.length ? s.view.maps : [{ x: s.view.mapX ?? "", y: s.view.mapY ?? "", rest: "all" as const }];
  return want.map((m) => { const p = pairOf(params, m.x, m.y); return { x: p.x!, y: p.y!, rest: m.rest ?? "all", ...("color" in m && m.color ? { color: m.color } : {}) }; });
}

/** A map's spec from a pane: its two parameters (the study's first two when not parameters); the
 *  report draws the same map. */
export function mapSpec(s: Study, pane: DeskPane): MapSpec {
  const ps = s.answer?.sets.filter((c) => c.group === "param").map((c) => c.name) ?? [];
  const x = pane.x && ps.includes(pane.x) ? pane.x : ps[0];
  const y = pane.y && ps.includes(pane.y) && pane.y !== x ? pane.y : ps.find((p) => p !== x);
  return { x: x ?? "", y: y ?? "", rest: "all" };
}

/** The first map's two parameters (and the parameters there are). */
export function mapAxes(s: Study): { x: string | undefined; y: string | undefined; params: string[] } {
  const params = activeParams(s);
  return { ...pairOf(params, s.view.maps?.[0]?.x ?? s.view.mapX, s.view.maps?.[0]?.y ?? s.view.mapY), params };
}

/** A pair of parameters not on any map yet, for "+ map" (or the first pair again). */
export function nextMapPair(s: Study): MapSpec | null {
  const params = activeParams(s), used = new Set(mapList(s).map((m) => `${m.x}|${m.y}`));
  for (let i = 0; i < params.length; i++)
    for (let j = 0; j < params.length; j++)
      if (i !== j && !used.has(`${params[i]}|${params[j]}`) && !used.has(`${params[j]}|${params[i]}`)) return { x: params[i], y: params[j], rest: "all" };
  return params.length >= 2 ? { x: params[0], y: params[1], rest: "all" } : null;
}

/** The sets' columns (the table, the detail). */
export const setColumns = (s: Study) => new Map((s.answer?.sets ?? []).map((c) => [c.name, c]));

/** C4: the scenario each combination was measured in, a column of the ready tables where none ran in every one. */
export const atColumn = (s: Study) => (s.answer?.counts.where ? s.answer.sets.find((c) => c.name.startsWith("#at:")) : undefined);

/** SX5: the goal's label says how each set is judged ("energy_wh · mean over scenarios (minimize)") */
/** "fuel · worst case (minimize)" - with no scenario and one run a set, "fuel (minimize)": nothing was judged */
const goalLabel = (t: TFn, s: Study, column: string, max: boolean, judge: Judge | undefined): string => {
  const j = judgeText(t, s, judge);
  return j ? t(max ? "swGoalLabelMax" : "swGoalLabelMin", { c: column, j }) : t(max ? "swGoalPlainMax" : "swGoalPlainMin", { c: column });
};

/** `bare`: without how an output was put together per combination (the column itself: *Columns*). */
export function colLabel(t: TFn, s: Study, name: string, bare = false): string {
  if (s.columns.some((x) => x.name === name && x.why?.code === "source")) return t("tpDtTable");           // (of several tables: which one, not "_source")
  const c = s.answer?.sets.find((x) => x.name === name);
  if (name === "#goal") {
    const g = s.question.goal;
    return g ? goalLabel(t, s, g.column, g.direction === "max", g.judge) : t("swGoal");
  }
  const obj = /^#obj(\d+)$/.exec(name);
  if (obj) {                                     // a further objective's worst case (S19)
    const o = s.question.goals[s.question.active]?.optimize[Number(obj[1])];
    const j = s.question.goals[s.question.active]?.judge ?? "worst";
    return o ? goalLabel(t, s, o.column, o.direction === "max", j) : name;
  }
  if (name.startsWith("#at:")) return c?.column ?? name.slice(4);
  if (name === "#beside") return t(s.question.conditions.length === 1 ? "rhNeighbours1" : "rhNeighbours");
  if (name === "#runs") return t("rvRunsCol");
  if (name === "#holds") return t("swHoldsCol");
  if (name === "#rank") return t("swRankCol");
  if (name === "#covered") return t("swCoveredCol");
  if (name === "#judged") return t("swJudgedCol");
  if (name === "#complete") return t("swCompleteCol");
  if (name === "#set") return t("swSetCol");
  if (name === "#pareto") return t("swParetoCol");
  if (name === "#front") return t("swFrontCol");
  if (name === "#knee") return t("swKneeCol");
  if (name === "#group") return t("swGroupsCol");
  if (name === "#score") return t("swScoreCol");
  if (name === "#partial") return t("swPartialCol");
  if (name === "#robustHolds") return t("swRobustHoldsCol");
  if (name === "#robustSeen") return t("swRobustSeenCol");
  if (name === "#robustGoal") {
    const g = s.question.goal;
    return g ? t("swRobustGoalCol", { c: g.column }) : t("swRobustGoalCol", { c: "" });
  }
  if (c?.group === "condition" && c.label) return `${c.label} · ${t(c.part === "worst" ? (noScenario(s) || oneRun(s) ? "swValueWord" : "swWorst") : c.part === "margin" ? "swMargin" : "swPassed")}`;
  const unit = s.question.units?.[name] || s.columns.find((x) => x.name === name)?.unit;
  const shown = (s.question.labels?.[name] || name) + (unit ? ` [${unit}]` : "");
  if (!bare && c?.group === "output" && c.agg && s.view.mode === "sets" && !oneRun(s)) return `${shown} · ${t(`swAgg_${c.agg}` as TKey)}`;
  return shown;
}

/** ... short, where the direction is said elsewhere: "miss · worst case". */
export const shortLabel = (t: TFn, s: Study, name: string): string => {
  const c = name.startsWith("#") ? s.answer?.sets.find((x) => x.name === name) : undefined, q = c?.part === "worst" ? s.question.conditions[c.condition ?? -1] : undefined;
  return q && oneRun(s) ? q.column : colLabel(t, s, name).replace(/ \([^()]*\)$/, "");          // (one run each: the limit's column as it is)
};

export function scaleOf(s: Study, name: string, col?: Col): Scale {
  const tc = s.columns.find((c) => c.name === name);
  if (s.view.scales[name]) return s.view.scales[name];
  // an output per set is a mean / worst case: no longer the few values of the table column
  if (tc && s.view.mode === "sets" && tc.role === "output" && (tc.scale === "category" || tc.scale === "ordinal")) return "linear";
  if (tc) return tc.scale;
  if (col?.kind === "cat") return "category";
  if (name === "#complete" || FLAG_COLS.has(name)) return "category";
  return "linear";
}

/** Columns that can be an axis (and a colour) in the current mode; what tells nothing is left out
 *  when the view says so. */
export function axisChoices(s: Study): string[] {
  const { cols } = modeColumns(s);
  const out: string[] = [];
  for (const c of cols.values()) {
    if (c.name === "#set" || c.name === "#row" || c.name === "#group" || c.name === "#apart" || c.name === "#first" || c.name === "#unknown" || c.name === "#neverRan") continue;
    const meta = s.answer?.sets.find((x) => x.name === c.name);
    if (s.view.hideConstant && meta?.constant) continue;
    if (s.view.hideFlat && meta?.flat) continue;
    out.push(c.name);
  }
  // a line per run: any other column of the table too (a round, a run's number) - asked of the server once chosen
  if (s.view.mode === "runs" && s.answer?.runs)
    for (const c of s.columns) if (!usedInRuns(s, c) && !c.constant && !c.empty && !out.includes(c.name)) out.push(c.name);
  return out;
}

/** The shown axes that exist in the current mode. All runs (owner, 2026-11-13): each scenario column is an
 *  axis too, after the parameters - how the runs spread over each scenario - unless it was taken off. */
export function shownAxes(s: Study): string[] {
  const { cols } = modeColumns(s);
  const ok = new Set(axisChoices(s));
  const axes = s.view.axes.filter((a) => cols.has(a) && ok.has(a));
  if (s.view.mode !== "runs" || !s.answer?.runs) return axes;
  const off = new Set(s.view.axesOff ?? []);
  const holds = activeColumns(s, "hold").filter((h) => cols.has(h) && ok.has(h) && !axes.includes(h) && !off.has(h));
  if (!holds.length) return axes;
  const params = new Set(activeParams(s));
  let at = 0;
  axes.forEach((a, i) => { if (params.has(a)) at = i + 1; });
  return [...axes.slice(0, at), ...holds, ...axes.slice(at)];
}

/** The axes list after dragging a shown axis to place `to` among the shown ones (an axis shown only in this
 *  mode - a scenario in All runs - becomes one of the view's axes). */
export function reorderedAxes(s: Study, name: string, to: number): string[] {
  const shown = shownAxes(s).filter((a) => a !== name);
  shown.splice(Math.max(0, Math.min(shown.length, to)), 0, name);
  return [...shown, ...s.view.axes.filter((a) => !shown.includes(a))];
}

/** What a set number means: the parameter sets of these roles, kept values, new columns and left-out runs. */
export function scopeKey(s: Study): string {
  const q = wireQuestion(s);
  return JSON.stringify([q.roles, q.holdValues, q.derived, q.exclude, q.cells, q.rowFilter]);
}

/** 1 for each parameter set the keep / exclude steps leave on screen; null when there are none. */
export function scopeMask(s: Study): Uint8Array | null {
  const sc = s.view.scope;
  const n = s.answer?.sets[0]?.values.length ?? 0;
  // a hidden group (its eye) leaves every plot and the table, like an exclude step
  const hid = s.answer && s.view.groups?.length ? hiddenMask(s.answer, s.view.groups) : null;
  if ((!sc.steps.length || sc.key !== scopeKey(s)) && !hid) return null;
  if (!n) return null;
  const m = new Uint8Array(n).fill(1);
  if (hid) for (let i = 0; i < n; i++) if (hid[i]) m[i] = 0;
  if (!sc.steps.length || sc.key !== scopeKey(s)) return m;
  for (const st of sc.steps) {
    const on = new Set(st.sets);
    for (let i = 0; i < n; i++) if (m[i] && (st.kind === "keep" ? !on.has(i) : on.has(i))) m[i] = 0;
  }
  return m;
}

/** The current mode's columns with only what the keep / exclude steps leave (axes rescale to it, as
 *  in HiPlot); `index` maps a row back to its row in the full columns. */
export function scopedColumns(s: Study): { cols: Map<string, Col>; n: number; index: Int32Array | null } {
  const { cols, n } = modeColumns(s);
  const m = scopeMask(s);
  if (!m) return { cols, n, index: null };
  const setOf = s.view.mode === "runs" ? cols.get("#set")?.values : null;
  const idx: number[] = [];
  for (let i = 0; i < n; i++) if (m[setOf ? setOf[i] : i]) idx.push(i);
  const index = Int32Array.from(idx);
  const out = new Map<string, Col>();
  // every run on the page: the axes rescale to what is left (its own values); a sample or a density picture keeps
  // the whole table's range (the runs it has are not all of them)
  const partial = s.view.mode === "runs" && !!(s.answer?.runs?.sampled || s.answer?.runs?.density);
  for (const [k, c] of cols) {
    const v = new Float32Array(index.length);
    for (let j = 0; j < index.length; j++) v[j] = c.values[index[j]];
    out.set(k, { ...c, values: v, domain: partial ? c.domain : undefined });
  }
  return { cols: out, n: index.length, index };
}

/** A new column that is a scenario (S1): asked so, or its formula gives text (the server says). */
const isNewHold = (s: Study, name: string) =>
  s.question.derived.some((d) => d.name === name && d.kind === "row" && d.role === "hold") || !!s.answer?.newHolds?.[name];

/** The new columns used as scenarios, as columns of the table (the conditions' cards, their kept values). */
export function newHoldColumns(s: Study): StudyColumn[] {
  return s.question.derived.filter((d) => d.kind === "row" && isNewHold(s, d.name)).map((d) => {
    const values = s.answer?.newHolds?.[d.name] ?? [];
    const text = values.some((v) => typeof v === "string");
    return { name: d.name, kind: text ? "text" : "number", distinct: values.length, missing: 0, constant: values.length === 1,
      empty: !values.length, values, role: "hold", scale: text ? "categorical" : "linear", guessRole: "hold",
      guessScale: text ? "categorical" : "linear" } as StudyColumn;
  });
}

/** Which columns to show, at once: every one, or a group by role. */
export type ColumnPreset = "all" | "params-outputs" | "params-goal" | "params" | "scenarios" | "outputs";
const PRESETS: ColumnPreset[] = ["all", "params-outputs", "params-goal", "params", "scenarios", "outputs"];

/** The columns of a group, in table order, among `available` (what the current view can show). */
function presetColumns(s: Study, preset: ColumnPreset, available: string[]): string[] {
  const role = (r: "param" | "hold" | "output") => activeColumns(s, r);
  const newHolds = s.question.derived.filter((d) => isNewHold(s, d.name)).map((d) => d.name);
  const derived = s.question.derived.map((d) => d.name).filter((n) => !newHolds.includes(n));
  const goalCols = ["#goal", ...(s.answer?.sets.filter((c) => c.group === "condition" && c.part === "worst").map((c) => c.name) ?? [])];
  const want = preset === "all" ? [...role("hold"), ...newHolds, ...role("param"), ...role("output"), ...derived, "#goal"]
    : preset === "params-outputs" ? [...role("param"), ...role("output"), ...derived]
    : preset === "params-goal" ? [...role("param"), ...goalCols]
    : preset === "params" ? role("param")
    : preset === "scenarios" ? [...role("hold"), ...newHolds]
    : [...role("output"), ...derived];
  const ok = new Set(available);
  return want.filter((c, i) => ok.has(c) && want.indexOf(c) === i);
}

/** A column's group in the column picker: its role, a new column, or part of the answer. */
export function groupLabel(t: TFn, group: Col["group"] | Role): string {
  return group === "param" ? t("swRoleParam") : group === "hold" || group === "scenario" ? t("swRoleHold") : group === "output" ? t("swRoleOutput")
    : group === "derived" ? t("swNewColumns") : group === "id" ? t("swRoleId") : group === "recording" ? t("swRoleRecording")
    : group === "ignore" ? t("swRoleIgnore") : group === "mc_seed" ? t("swRoleMcSeed") : t("swGroupAnswer");
}

/** The column picker's choices for the plot of the results: what can be an axis now, by group. */
export function axisOptions(t: TFn, s: Study): { id: string; label: string; group: string }[] {
  const { cols } = modeColumns(s);
  const role = new Map(s.columns.map((c) => [c.name, c.role]));
  return axisChoices(s).map((name) => {
    const g = cols.get(name)?.group;
    // in the runs mode a table column comes back as "run": its role says more
    const group = g && g !== "run" ? g : role.get(name) ?? "derived";
    return { id: name, label: colLabel(t, s, name), group: groupLabel(t, group) };
  });
}

/** The groups as one-click choices of the picker (Show columns: all, parameters, outputs...). */
export function presetChoices(t: TFn, s: Study, available: string[], keys: Record<ColumnPreset, TKey>, skip: ColumnPreset[] = []) {
  return PRESETS.filter((p) => !skip.includes(p)).map((p) => ({ label: t(keys[p]), ids: presetColumns(s, p, available) })).filter((p) => p.ids.length);
}

/* ------------------------------------------------------------------ the table of sets
   One answer for the table on screen, its export and the report's table: which sets, in which
   order, with which columns. */

/** always in the table, kept in view when it scrolls (SetsTable draws them itself) */
export const TABLE_FIXED = ["#rank", "#holds"];
const NOT_IN_TABLE = new Set(["#set", "#row", "#judged", "#apart", "#first", "#unknown", "#neverRan", ...TABLE_FIXED]);
/** With no goal and no limit yet the results are what there is to look at (an answer of inputs alone said nothing): each of them. */
const plainResults = (s: Study): string[] => (s.question.goal || s.question.conditions.length ? [] : (s.answer?.sets ?? []).filter((c) => c.group === "output").map((c) => c.name));

/** The columns a table starts with: the parameters, the goal, each condition's worst case and
 *  margin, the scores there are, and how many combinations ran. */
function defaultTableColumns(s: Study): string[] {
  const sets = (s.answer?.sets ?? []);
  const have = new Set(sets.map((c) => c.name));
  return [...sets.filter((c) => c.group === "param" || c.group === "scenario").map((c) => c.name), ...plainResults(s), ...(have.has("#goal") ? ["#goal"] : []),
    ...sets.filter((c) => /^#obj\d+$/.test(c.name)).map((c) => c.name),
    ...sets.filter((c) => c.group === "condition" && c.part !== "passed").map((c) => c.name),
    ...["#robustHolds", "#robustGoal", "#robustSeen", "#score", "#pareto", "#front", ...(s.answer?.counts.where ? [] : ["#covered"])].filter((x) => have.has(x))];
}

/** The answer with the column of neighbours (G11), sorted by the share of those run that meet the limits; none was run: no value. */
export function withBeside(s: Study, n: { hold: number[]; run: number[] } | null | undefined): Study {
  if (!s.answer || !n || n.hold.length !== s.answer.sets[0]?.values.length) return s;
  const col: Col = { name: "#beside", kind: "num", group: "result", values: Float32Array.from(n.hold, (h, i) => (n.run[i] ? h / n.run[i] : Number.NaN)) };
  return { ...s, answer: { ...s.answer, sets: [...s.answer.sets, col] } };
}

/** The table's columns now: the chosen ones that this answer has, else the default. */
export function tableColumns(s: Study): string[] {
  const have = new Set((s.answer?.sets ?? []).map((c) => c.name));
  const chosen = s.view.tableColumns?.filter((c) => have.has(c) && !NOT_IN_TABLE.has(c));
  return chosen?.length ? chosen : defaultTableColumns(s);
}

/** Every column the table can show, for the picker. */
export function tableOptions(t: TFn, s: Study): { id: string; label: string; group: string }[] {
  return (s.answer?.sets ?? []).filter((c) => !NOT_IN_TABLE.has(c.name))
    .map((c) => ({ id: c.name, label: colLabel(t, s, c.name), group: groupLabel(t, c.group) }));
}

/** The columns the table has until *Every column* is pressed (T2: the inputs, what is optimized, what is limited - each once). */
export function leanTableColumns(s: Study): string[] {
  const sets = (s.answer?.sets ?? []), judged = new Set([s.question.goal?.column, ...s.question.objectives.map((o) => o.column)]), of = s.answer?.conditions ?? [];
  return [...sets.filter((c) => c.group === "param" || c.group === "scenario").map((c) => c.name), ...plainResults(s), ...sets.filter((c) => c.name === "#goal" || /^#obj[1-9]\d*$/.test(c.name)).map((c) => c.name),
    ...sets.filter((c) => c.part === "worst" && !judged.has(s.question.conditions[c.condition ?? -1]?.column) && of.length > 0).map((c) => c.name),
    ...sets.filter((c) => c.name === "#robustHolds" || c.name === "#score").map((c) => c.name)];
}

/** Which sets the results show: all of them (T3: those that fail are drawn too, dashed), those that hold, those that
 *  fail, a group. */
const showKey = (v: View): string => v.show ?? (v.onlyHolding ? "holds" : "all");
/** Is the active goal without any limit: nothing judged, so no set "holds" or "fails" (review C1) */
export const noGoal = (s: Study): boolean => !s.question.conditions.length;
/** What colours the lines and points: with no limit nothing holds or fails, so the goal does (none yet: one plain colour). */
export const colourOf = (s: Study): string | null => (s.view.colorBy !== "#holds" || !noGoal(s) ? s.view.colorBy : s.question.goal ? "#goal" : null);
/** showKey for a study: with no limit in the goal "holds" / "fail" mean nothing - every set is shown */
export const showKeyOf = (s: Study): string => { const k = showKey(s.view); return noGoal(s) && (k === "holds" || k === "fail") ? "all" : k; };
/** ... in words: those that hold, those that fail, a group's name. */
export const showWord = (t: TFn, s: Study): string => { const k = showKeyOf(s); return k === "holds" ? t("swShowHoldsWord") : k === "fail" ? t("swShowFailWord") : (s.view.groups ?? []).find((g) => g.id === k)?.name ?? k; };
/** The sets shown, as a mask over the answer's sets (null: every one). */
export function showMask(s: Study): Uint8Array | null {
  const a = s.answer, k = showKeyOf(s);
  if (!a || k === "all") return null;
  return maskOfKey(a, s.view.groups ?? [], k === "fail" ? "fails" : k, s.view.rerun) ?? null;
}

/** The sets the table shows, in its order: kept by the plot's filters, the keep / exclude steps and
 *  "only those that hold"; sorted by the chosen column, else best first (rank, holds, the goal). `ranking`: Results'
 *  table - what is looked at in Data changes nothing there, only its own Show does. */
/** The first few of the ranking, for the list beside the picture: only those that are ranked (U5: the list was filled up with ones over
 *  a limit, numbered as if they were next) - with nothing ranked, the first there are. Where nothing
 *  meets the limits, which are the closest is the server's (conclusion.closest.order), the headline's own first. */
export function firstFew(s: Study, n: number): number[] {
  const rows = tableRows({ ...s, view: { ...s.view, show: "all", tableSort: null } }, true), rank = setColumns(s).get("#rank")?.values;
  const ranked = rank ? rows.filter((i) => Number.isFinite(rank[i])) : [];
  return (!ranked.length ? rows : ranked).slice(0, n);
}

/** The combinations measured only in part (`partly`: where each was, the server's words), for the end of a list of ranked ones: they ran, and
 *  why they have no rank is said beside them. over: what did come back breaks a limit already. Those nothing came back from are not among them. */
export function inPart(s: Study, partly: Record<string, { code: string }> | undefined, listed: number[], n: number): { set: number; over: boolean }[] {
  const cols = setColumns(s), rank = cols.get("#rank")?.values, open = cols.get("#unknown")?.values;
  if (!partly || !rank || !listed.some((i) => Number.isFinite(rank[i]))) return [];                   // (nothing is ranked: they are the list)
  return tableRows({ ...s, view: { ...s.view, show: "all", tableSort: null } }, true)
    .filter((i) => partly[i] && partly[i].code !== "h_only_none" && !Number.isFinite(rank[i]) && !listed.includes(i))
    .map((i) => ({ set: i, over: open?.[i] !== 1 })).sort((a, b) => Number(a.over) - Number(b.over)).slice(0, n);
}

export function tableRows(s: Study, ranking = false): number[] {
  const a = s.answer;
  const cols = setColumns(s);
  const n = a?.sets[0]?.values.length ?? 0;
  if (!a || !n) return [];
  const kept = ranking ? null : setKeep(s).mask;              // FT9: by the tab each filter was made in
  const scope = ranking ? null : scopeMask(s);
  const holds = cols.get("#holds")!.values;
  const rows: number[] = [];
  const show = showMask(s);
  for (let i = 0; i < n; i++) if ((!kept || kept[i]) && (!scope || scope[i]) && (!show || show[i] === 1)) rows.push(i);
  const sort = s.view.tableSort, sc = sort ? cols.get(sort.column) : undefined;
  if (sort && sc) {
    const v = sc.values, lab = sc.kind === "cat" ? sc.labels ?? [] : null, dir = sort.desc ? -1 : 1;
    rows.sort((x, y) => {
      const fx = Number.isFinite(v[x]), fy = Number.isFinite(v[y]);
      if (fx !== fy) return fx ? -1 : 1;                                    // no value: last, either way
      if (!fx) return x - y;
      const d = lab ? String(lab[v[x]] ?? "").localeCompare(String(lab[v[y]] ?? ""), undefined, { numeric: true }) : v[x] - v[y];
      return d ? dir * d : x - y;
    });
    return rows;
  }
  const rank = cols.get("#rank")!.values, goal = cols.get("#goal")?.values;
  const g = s.question.goal?.direction === "min" ? 1 : -1;
  return rows.sort((x, y) => {
    const rx = Number.isFinite(rank[x]) ? rank[x] : Infinity, ry = Number.isFinite(rank[y]) ? rank[y] : Infinity;
    if (rx !== ry) return rx - ry;
    if (holds[x] !== holds[y]) return holds[y] - holds[x];
    if (goal) { const gx = goal[x], gy = goal[y]; if (gx !== gy) return Number.isFinite(gx) ? (Number.isFinite(gy) ? g * (gx - gy) : -1) : 1; }
    return x - y;
  });
}

/** The plots' style with its defaults filled in. */
export function styleOf(s: Study): Required<Omit<PlotStyle, "opacity">> & { opacity?: number } {
  const st = s.view.style ?? {};
  return { cmap: st.cmap ?? "viridis", size: st.size ?? 6, opacity: st.opacity, grid: st.grid ?? true, minor: st.minor ?? false, numbers: st.numbers ?? true };
}

/** MF02: 1 for each row of the scoped columns whose set is in the group `key` (an automatic group,
 *  "marked" or a user group's id); null: every row (no group, or "all"). */
export function groupRows(s: Study, key: string | undefined, cols: Map<string, Col>, n: number, index: Int32Array | null): Uint8Array | null {
  if (!key || key === "all" || !s.answer) return null;
  const m = maskOfKey(s.answer, s.view.groups ?? [], key, s.view.rerun);
  if (!m) return null;
  const setOf = s.view.mode === "runs" ? cols.get("#set")?.values : null;
  const out = new Uint8Array(n);
  for (let r = 0; r < n; r++) out[r] = m[setOf ? setOf[r] : index ? index[r] : r] ? 1 : 0;
  return out;
}

/** A column to choose (ColumnSearch): its role and range beside its name. */
export interface ColumnChoice { name: string; role: Role | "derived"; min?: number; max?: number }

/** Columns to choose one from (ColumnSearch): the active ones of these roles (and the new columns),
 *  each with its role and range. */
export function columnChoices(s: Study, roles: Role[], derived = true): ColumnChoice[] {
  const removed = new Set(s.question.removed);
  return [
    ...s.columns.filter((c) => roles.includes(c.role) && !removed.has(c.name)).map((c) => ({ name: c.name, role: c.role, min: c.min, max: c.max })),
    ...(derived ? s.question.derived.filter((d) => !isNewHold(s, d.name)).map((d) => ({ name: d.name, role: "derived" as const })) : []),
    ...(roles.includes("hold") ? newHoldColumns(s).map((c) => ({ name: c.name, role: "hold" as const })) : []),
  ];
}

// the e2e tests read the axes on screen (the parallel plot is a canvas)
(window as unknown as { __svAxes: unknown }).__svAxes = () => { const st = useSweeps.getState(); const s = st.studies[st.active]; return s ? shownAxes(s) : []; };

/** Cells that are no numbers wait for an answer (components/sweeps/NotNumbersNote.tsx); answered, they are said at the side as long as they are there. */
export const asksOfText = (s: Study): boolean => { const cells = s.summary.notNumbers ?? []; return cells.length > 0 && s.view.notNumbersOk !== JSON.stringify(cells); };
