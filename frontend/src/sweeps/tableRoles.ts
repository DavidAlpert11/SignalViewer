/* A3: what each column of a study's table is, from the study as it is now - on opening the table and after every edit of
   the study (studyStore.ts applyStudyTable). A column the study names has the study's word; one it does not name is, in a
   study whose runs are made here, an output when it holds numbers and nothing when it holds text (a program's own status
   or file name is not a parameter: a text column split each set in two); the app's own columns are never an input. */
import type { Role as AreaRole } from "./api";
import { namesIn } from "./colRef";
import { mcOf, numberColumns } from "./setup";
import { optionColumns, ownedColumns } from "./options";
import { areaRoles } from "./studyRoles";
import type { Role as StudyRole, Study, StudyTable } from "./studyTypes";

interface Col { name: string; kind: string; role: AreaRole }

/** the columns the app writes into a round's table beside the inputs and the results */
const OWN = new Set(["matched", "state", "program_run_id", "program_run_index", "program_state"]);
const isOwn = (c: string) => OWN.has(c) || c.endsWith("_returned");

/** The study runs its program (its tables are its own rounds), so a column it does not name came from the program. */
export const runsHere = (s: Study): boolean => !!s.history?.length || !!s.launcher?.submit?.length;

/** {the study's name: the table's} of the renamed columns. The final table has the study's names (rule K); a round's own
 *  file, and a final table made before, the program's. */
export function ownNames(spec: StudyTable, columns: string[]): Record<string, string> {
  const have = new Set(columns);
  return Object.fromEntries(Object.entries(spec.rename ?? {}).map(([o, common]) => [common, have.has(common) && !have.has(o) ? common : o]));
}

/** The inputs of the study, under the names this table has them by; and those it no longer varies (`gone`). */
export function namedRoles(s: Study, spec: StudyTable, columns: string[]): { named: Record<string, StudyRole>; gone: Set<string> } {
  const own = ownNames(spec, columns);
  const scen = Object.keys({ ...(s.start?.scenarios?.[spec.id] ?? {}), ...(s.start?.ranges?.[spec.id] ?? {}), ...(s.demo?.scenarios?.[spec.id] ?? {}) });
  const varied = (s.shared?.length ? s.shared.map((x) => x.name) : Object.keys(s.search?.params ?? {}));
  const common: Record<string, StudyRole> = {
    ...Object.fromEntries([...optionColumns(s.options), ...ownedColumns(s.options), ...varied].map((c) => [c, "shared" as const])),
    ...Object.fromEntries(scen.map((c) => [c, "scenario" as const])),
  };
  // the table's own word - but an input of the study is an input, whatever an earlier guess said (exe.md 2)
  for (const [c, r] of Object.entries(spec.roles ?? {})) if (!(c in common) || r === "local" || r === "scenario") common[c] = r;
  const mc = mcOf(s);
  if (mc) common[mc.column] = "mc_seed";
  const named = Object.fromEntries(Object.entries(common).map(([c, r]) => [own[c] ?? c, r]));
  const gone = new Set<string>();
  for (const r of s.history ?? []) {
    const p = r.proposals.find((x) => x.table === spec.id);          // a round's runs have the same inputs: one is enough
    for (const sent of Object.keys(p?.values ?? {})) {
      const c = own[spec.rename?.[sent] ?? sent] ?? sent;
      if (!(c in named)) gone.add(c);
    }
  }
  return { named, gone };
}

export function studyTableRoles(s: Study, spec: StudyTable, columns: Col[]): Record<string, AreaRole> {
  const { named, gone } = namedRoles(s, spec, columns.map((c) => c.name));
  const was = Object.fromEntries(columns.map((c) => [c.name, c.role]));
  const program = runsHere(s), numbers = numberColumns(s), saysOutputs = Object.values(spec.roles ?? {}).includes("output");
  // what the goal and the limits read is a result, also while no run has a value for it (a round stopped at once)
  const own = ownNames(spec, columns.map((c) => c.name)), asked = new Set([spec.objective?.expr ?? "", ...(spec.constraints ?? [])].flatMap(namesIn).map((c) => own[c] ?? c));
  const rest: Record<string, AreaRole> = {};
  for (const c of columns) {
    if (c.name in named) continue;
    if (c.name === "run_id" || (program && c.name === "round") || numbers.includes(c.name.toLowerCase())) rest[c.name] = "id";      // never a role of its own
    else if (program && (isOwn(c.name) || gone.has(c.name) || c.kind !== "number")) rest[c.name] = "ignore";
    else if (program && asked.has(c.name)) rest[c.name] = "output";
    // SF1: Send runs names what varies and the scenarios, never the outputs - then every other number is an output
    else if (c.kind === "number" && (program || !saysOutputs) && (c.role === "param" || c.role === "hold")) rest[c.name] = "output";
  }
  const all = { ...areaRoles(named, was), ...rest };
  return Object.fromEntries(columns.map((c) => [c.name, all[c.name] ?? c.role]));
}

/** The table on screen is this study's own (its rounds): its columns, goal and limits are edited in the study's editor
 *  (PlanColumns), the same before round 1 and after it. A ready table, or a second system's, keeps its own screen. */
export const ownTable = <T extends { studyTable?: string }>(s: Study | null, t: T | undefined): T | null =>
  (s && t?.studyTable && t.studyTable === s.tables[0]?.id && runsHere(s) ? t : null);

/** The columns of that table the study does not name: its program wrote them, and nobody said what they are. */
export function alsoWritten(s: Study, t: { studyTable?: string; columns: Col[]; question: { removed: string[]; derived: { name: string }[] } }, named: string[]): string[] {
  const rename = s.tables.find((x) => x.id === t.studyTable)?.rename ?? {}, gone = new Set([...named, ...t.question.removed, ...t.question.derived.map((d) => d.name)]);
  return t.columns.filter((c) => c.role === "output" && !isOwn(c.name) && !gone.has(rename[c.name] ?? c.name)).map((c) => rename[c.name] ?? c.name);
}
