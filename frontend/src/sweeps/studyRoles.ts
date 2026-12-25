/* C3: one vocabulary for a study (plan §4.4). The Sweeps area names a column's part by what it is on one
   table (param / hold / output / id / recording / ignore); the study file (svcore/study.py) by what it is
   across systems (shared / local / scenario / output / ignore). These map both ways, and the Goal step
   (a Question) writes a study table's `constraints` / `objective` / `aggregate` / `drop` - the one editor.
   What the study's engine cannot express (k of n combinations, robust to, several goals...) stays
   the table's own and is listed as *this table only*. Pure functions: Vitest checks them on the examples. */
import type { Role as AreaRole } from "./api";
import type { Condition, Derived, Question } from "./model";
import { emptyQuestion, materialize, newGoal, OPS, upgradeQuestion } from "./model";
import { asObjective, objectiveOf, termsOf, type Term } from "./objective";
import type { Role as StudyRole, StudyTable } from "./studyTypes";

/** A column's study role from its area role. A parameter is *shared* unless the study has two systems or more
 *  and the column is not one of the shared ones (then it is this system's own: *local*). */
function toStudyRole(r: AreaRole, opts: { shared?: boolean } = {}): StudyRole {
  if (r === "param") return opts.shared === false ? "local" : "shared";
  if (r === "hold") return "scenario";
  if (r === "output") return "output";
  if (r === "mc_seed") return "mc_seed";        // MC: its samples judged together (an "ignore" would keep one of them)
  return "ignore";
}

/** A column's area role from its study role; `was` keeps a finer area role the study has no word for (id,
 *  recording - both "ignore" in the study). */
function toAreaRole(r: StudyRole, was?: AreaRole): AreaRole {
  if (r === "shared" || r === "local") return "param";
  if (r === "scenario") return "hold";
  if (r === "output") return "output";
  if (r === "mc_seed") return "mc_seed";
  return was === "id" || was === "recording" ? was : "ignore";
}

export function studyRoles(area: Record<string, AreaRole>, shared?: string[]): Record<string, StudyRole> {
  const out: Record<string, StudyRole> = {};
  for (const [c, r] of Object.entries(area)) out[c] = toStudyRole(r, { shared: shared ? shared.includes(c) : true });
  return out;
}

export function areaRoles(study: Record<string, StudyRole>, was: Record<string, AreaRole> = {}): Record<string, AreaRole> {
  const out: Record<string, AreaRole> = { ...was };
  for (const [c, r] of Object.entries(study)) out[c] = toAreaRole(r, was[c]);
  return out;
}

// ------------------------------------------------------------------ the Goal step <-> the study table

/** What of a question the study cannot hold - shown as *this table only* in the Goal step. */
type TableOnly = "atLeast" | "only" | "in" | "where" | "setColumn" | "name" | "or" | "rankBy"
  | "aggregate" | "robust" | "split" | "exclude" | "goals";

interface GoalWrite {
  /** the study table's fields the question writes */
  patch: Pick<StudyTable, "constraints" | "objective" | "aggregate" | "drop">;
  /** what stayed the table's own (each kind once, in the order met) */
  tableOnly: TableOnly[];
  /** the active goal's conditions that were written (indices), the rest are this table's only */
  written: number[];
}

const IDENT = /^[A-Za-z_][A-Za-z0-9_]*$/;
const num = (v: number) => (Number.isInteger(v) ? String(v) : String(+v.toPrecision(12)));


/** The Goal step's question as the study table holds it. `values` are each scenario column's values (to
 *  write the kept ones as the ones left out). */
export function goalToStudy(question: Question, values: Record<string, (string | number)[]> = {}): GoalWrite {
  const q = materialize(question);
  const only: TableOnly[] = [];
  const say = (k: TableOnly) => { if (!only.includes(k)) only.push(k); };
  const rows = new Map<string, Derived>(q.derived.filter((d) => d.kind === "row").map((d) => [d.name, d]));
  const sets = new Set(q.derived.filter((d) => d.kind === "set").map((d) => d.name));
  // a column as the study's expressions read it (svcore/sweep/derived.py: names are identifiers); a per-set
  // column or a name that is not an identifier cannot be written
  const term = (c: string): string | null => {
    if (sets.has(c)) { say("setColumn"); return null; }
    const d = rows.get(c);
    if (d && d.kind === "row") return `(${d.expr})`;
    if (!IDENT.test(c)) { say("name"); return null; }
    return c;
  };
  const parts: string[] = [];
  const written: number[] = [];
  q.conditions.forEach((c, i) => {
    if (c.mode === "atLeast" || c.mode === "share") return say("atLeast");
    if (c.mode === "only") return say("only");
    if (c.in) return say("in");
    if (c.where && Object.keys(c.where).length) return say("where");
    const t = term(c.column);
    if (t === null) return;
    parts.push(`${t} ${c.op} ${num(c.value)}`);
    written.push(i);
  });
  let constraints = parts;
  if (q.combine === "or" && q.conditions.length > 1) {
    // the study's constraints all hold together; "any of them" fits only when every one was written
    if (written.length === q.conditions.length) constraints = [parts.map((p) => `(${p})`).join(" or ")];
    else { say("or"); constraints = []; written.length = 0; }
  }
  let objective: StudyTable["objective"] = { expr: "", sense: "min" };
  let aggregate: StudyTable["aggregate"] = "worst";
  if (q.goal) {
    const t = term(q.goal.column);
    if (t !== null) {
      objective = { expr: t.startsWith("(") ? t.slice(1, -1) : t, sense: q.goal.direction };
      aggregate = q.goal.judge ?? "worst";          // SX5: the goal's judge is the study's aggregate
    }
  }
  if (q.objectives.length >= 2) {
    // SM-E17: with their weights, one number per run - what the study's next rounds go by
    const terms = q.objectives.flatMap((o): Term[] => {
      const t = term(o.column);
      return t === null ? [] : [{ column: o.column, direction: o.direction, weight: o.weight, ...(o.lo !== undefined && o.hi !== undefined ? { lo: o.lo, hi: o.hi } : {}),
        ...(t.startsWith("(") ? { expr: t } : {}) }];
    });
    objective = objectiveOf(terms);
    if (terms.length) aggregate = q.goal?.judge ?? "worst";
  }
  if (q.rankBy === "pareto") say("rankBy");
  if (q.robust && Object.keys(q.robust).length) say("robust");
  if (q.split) say("split");
  if (q.exclude.length) say("exclude");
  if (q.goals.length > 1) say("goals");
  const drop: Record<string, (string | number)[]> = {};
  for (const [c, kept] of Object.entries(q.holdValues)) {
    if (!kept?.length || !values[c]) continue;
    const out = values[c].filter((v) => !kept.some((k) => String(k) === String(v)));
    if (out.length) drop[c] = out;
  }
  return { patch: { constraints, objective, aggregate, drop }, tableOnly: only, written };
}

/** One condition read back from a constraint: `column op number` (also with the sides swapped). */
function parseCondition(part: string): Condition | null {
  const p = part.trim().replace(/^\((.*)\)$/, "$1").trim();
  const name = String.raw`([A-Za-z_][A-Za-z0-9_]*)`;
  const n = String.raw`(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)`;
  const op = String.raw`(>=|<=|==|!=|>|<)`;
  let m = new RegExp(`^${name}\\s*${op}\\s*${n}$`).exec(p);
  if (m) return { column: m[1], op: m[2] as Condition["op"], value: +m[3], mode: "all" };
  m = new RegExp(`^${n}\\s*${op}\\s*${name}$`).exec(p);
  if (m) {
    const flip: Record<string, Condition["op"]> = { ">=": "<=", "<=": ">=", ">": "<", "<": ">", "==": "==", "!=": "!=" };
    return { column: m[3], op: flip[m[2]], value: +m[1], mode: "all" };
  }
  return null;
}

/** A constraint split at its top-level `and` (as the engine reports each part). */
export function splitAnd(expr: string): string[] {
  const out: string[] = [];
  let depth = 0, start = 0;
  for (let i = 0; i < expr.length; i++) {
    const ch = expr[i];
    if (ch === "(") depth++;
    else if (ch === ")") depth--;
    else if (depth === 0 && expr.startsWith(" and ", i)) {
      out.push(expr.slice(start, i).trim());
      start = i + 5;
      i += 4;
    }
  }
  out.push(expr.slice(start).trim());
  return out.filter(Boolean);
}

interface GoalRead {
  question: Question;
  /** constraints the Goal step cannot show as conditions (kept in the study as they are) */
  unread: string[];
}

/** A study table's goal as the Goal step shows it. `base` keeps the table's own parts (this table only);
 *  `values`: each scenario column's values (to turn the ones left out into the kept ones). */
export function studyToGoal(t: Pick<StudyTable, "constraints" | "objective" | "aggregate" | "drop">, base?: Question,
  values: Record<string, (string | number)[]> = {}): GoalRead {
  const q = base ? upgradeQuestion(structuredClone(base)) : emptyQuestion();
  const unread: string[] = [];
  const conditions: Condition[] = [];
  // a new column of the table is written into the study as its formula: read back as that column
  const formula = new Map(q.derived.flatMap((d): [string, string][] => (d.kind === "row" ? [[d.expr.trim(), d.name]] : [])));
  const read = (part: string): Condition | null => {
    const m = /^\((.*)\)\s*(>=|<=|==|!=|>|<)\s*(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)$/.exec(part.trim()), name = m && formula.get(m[1].trim());
    return name ? { column: name, op: m[2] as Condition["op"], value: +m[3], mode: "all" } : parseCondition(part);
  };
  // "any of them", as goalToStudy writes it: one constraint, "(a) or (b)"
  const only = t.constraints?.length === 1 && /^\(.*\) or \(.*\)$/.test(t.constraints[0]) ? t.constraints[0].slice(1, -1).split(") or (").map(read) : [];
  const any = only.length > 1 && only.every((x) => x !== null);
  if (any) conditions.push(...only as Condition[]);
  for (const c of any ? [] : t.constraints ?? []) {
    for (const part of splitAnd(c)) {
      const cond = read(part);
      if (cond && OPS.includes(cond.op)) conditions.push(cond);
      else unread.push(part);
    }
  }
  const expr = (t.objective?.expr ?? "").trim();
  const sense = t.objective?.sense ?? "min";
  let derived = q.derived;
  let goalCol = "";
  const terms = termsOf(t.objective);
  for (const x of terms) if (x.expr && !derived.some((d) => d.name === x.column)) derived = [...derived, { name: x.column, kind: "row", expr: x.expr.replace(/^\((.*)\)$/s, "$1") }];
  if (expr && !terms.length) {
    if (IDENT.test(expr)) goalCol = expr;
    else if (formula.has(expr)) goalCol = formula.get(expr)!;
    else {
      goalCol = "objective";
      derived = [...derived.filter((d) => d.name !== goalCol), { name: goalCol, kind: "row", expr }];
    }
  }
  const g = q.goals[q.active] ?? newGoal("1");
  // the table's own parts of the goal stay (k of n, among values, where ...); the written ones are replaced
  const sets = new Set(q.derived.filter((d) => d.kind === "set").map((d) => d.name));
  const rows = new Set(formula.values());
  const unsaid = (c: string) => sets.has(c) || (!rows.has(c) && !IDENT.test(c));          // the study has no words for it
  const own = g.conditions.filter((c) => c.mode !== "all" || c.in || (c.where && Object.keys(c.where).length) || unsaid(c.column));
  // a further goal the study could have written and did not was taken back there (U3): only what it has no words for stays the table's own
  const rest = g.optimize.slice(1).filter((o) => unsaid(o.column));
  const optimize = terms.length ? terms.map(asObjective) : goalCol ? [{ column: goalCol, direction: sense, weight: 1 }, ...rest] : g.optimize.length && unsaid(g.optimize[0].column) ? [g.optimize[0], ...rest] : rest;
  const goals = q.goals.slice();
  // SX5: the study's aggregate is the goal's judge (worst: none written - as before)
  const judge = t.aggregate && t.aggregate !== "worst" ? t.aggregate : undefined;
  goals[q.active] = { ...g, conditions: [...conditions, ...own], combine: any ? "or" : "and", optimize, judge };
  if (!judge) delete goals[q.active].judge;
  const holdValues = { ...q.holdValues };
  for (const [c, out] of Object.entries(t.drop ?? {})) {
    if (!values[c]) continue;
    holdValues[c] = values[c].filter((v) => !out.some((o) => String(o) === String(v)));
  }
  for (const c of Object.keys(holdValues)) if (!(c in (t.drop ?? {})) && values[c]) delete holdValues[c];
  const question = materialize({ ...q, goals, derived, holdValues });
  return { question, unread };
}
