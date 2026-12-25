/* Rules L, N, O for ready tables (no rounds): the tables of a study as one, a chip each - put together as they are added
   (the rows one under the other, a column says which table), compared with each other unless the user asks for one pool. The
   merge is today's (state.ts mergeTables, /api/sweep/combine): made anew from the tables when one comes, goes, or the
   choice for double rows changes; the files never change. */
import { stem } from "./stripText";
import { asOption } from "./columnRoles";
import { removeOption } from "./options";
import type { MergeSpec, TableRecipe } from "./api";
import { sweepApi } from "./api";
import { useSweeps, type Study, type StudyTable } from "./state";
import { notifyError } from "./notify";
import { translate } from "../i18n";
import { useApp } from "../store";

export { SOURCE } from "./naming";
import { SOURCE } from "./naming";
const current = (): Study | undefined => { const st = useSweeps.getState(); return st.studies[st.active]; };
const recipeOf = (tb?: StudyTable) => (tb && "merge" in tb.recipe ? (tb.recipe as Extract<TableRecipe, { merge: unknown }>).merge : null);

/** The table on screen when it is several put one under the other with the column that says which: its merge. */
export const togetherOf = (s: Study) => { const m = recipeOf(s.tables[s.use]); return m && m.how === "concat" && m.source ? m : null; };
/** Which of the tables put together a combination is from ("": one table): no input of anybody's, but the best is of one of them. */
export function tableOf(s: Study, set: number): string {
  const src = togetherOf(s)?.source, c = src ? s.answer?.sets.find((x) => x.name === src) : undefined;
  return c ? stem(String(c.labels?.[c.values[set]] ?? "")) : "";
}
/** The tables an answer is of, by name: what is not counted is no part of it. */
export const countedOf = (s: Study): string[] => { const off = new Set(s.question.sourcesNotCounted ?? []); return (togetherOf(s)?.names ?? s.sources).filter((x) => !off.has(x)); };
const notCountedOf = (s: Study): string[] => (togetherOf(s)?.names ?? []).filter((x) => s.question.sourcesNotCounted?.includes(x));
/** ... and in a report: "design_A + design_C", never "merged (3 tables)". */
export const namedOf = (s: Study): string => (togetherOf(s) ? countedOf(s).map(stem).join(" + ") : s.name);
/** What a page of it is headed by and its file is called: the name it was saved by, then the tables that are counted. */
export const headedOf = (s: Study): string => [...new Set([s.savedAs ? stem(s.savedAs) : "", stem(namedOf(s))])].filter(Boolean).join(" · ");
export const leftOutTables = (s: Study): string => notCountedOf(s).map(stem).join(", ");
/** The tables read from files that are in it, by their names in the source column. */
const partsOf = (s: Study): StudyTable[] => { const m = togetherOf(s); return s.tables.filter((x) => !x.merged && (!m || m.names.includes(x.name))); };
/** Compared with each other (each answered at its own best), or one pool of runs. */
export const compared = (s: Study): boolean => { const m = togetherOf(s), c = s.columns.find((x) => x.name === m?.source); return !!c && c.role === "param" && !s.question.removed.includes(c.name); };

/** The chosen values and the scenarios (also those not used: other winds are never double rows). */
const keysOf = (s: Study, source: string): string[] =>
  s.columns.filter((c) => c.name !== source && (["param", "hold"].includes(c.role) || ["param", "hold"].includes(c.guessRole))).map((c) => c.name);

/** Made anew from these tables; the one of before goes. */
async function remake(parts: StudyTable[], change: Partial<MergeSpec> = {}): Promise<void> {
  const s = current();
  if (!s) return;
  const old = togetherOf(s) ? s.tables[s.use] : null, was = togetherOf(s), source = was?.source || SOURCE;
  const names = parts.map((x) => x.name);
  const keep = was?.doubles?.keep ?? "apart";
  const doubles = change.doubles ?? { keys: keysOf(s, source), keep: Array.isArray(keep) && keep.some((k) => !names.includes(k)) ? "both" as const : keep };
  // the design choice of the tables is of those there are now: made again with the new table (state.ts comparedBySource)
  if (was && s.question.options?.column === source && was.names.join("\n") !== names.join("\n")) useSweeps.getState().setQuestion({ options: removeOption(s.question.options, source) });
  await useSweeps.getState().mergeTables(parts.map((x) => x.id), { names, how: "concat", keys: [], source, dedupe: was?.dedupe ?? false, ...change, doubles });
  const now = current();
  const left = now?.question.sourcesNotCounted?.filter((x) => names.includes(x));
  if (now && left && left.length !== now.question.sourcesNotCounted!.length) useSweeps.getState().setQuestion({ sourcesNotCounted: left });
  if (old && now) { const i = now.tables.findIndex((x) => x.id === old.id); if (i >= 0) useSweeps.getState().closeTable(i); }
}

/** Every table read from a file put together (after several were opened at once); false: they share no column. */
export async function joinAll(): Promise<boolean> {
  const s = current();
  const parts = s?.tables.filter((x) => !x.merged) ?? [];
  if (!s || parts.length < 2) return false;
  // put together before, and one of them worked on since: back to it
  const at = s.tables.findIndex((x) => { const m = recipeOf(x); return !!m && m.how === "concat" && !!m.source && parts.every((y) => m.names.includes(y.name)); });
  if (at >= 0) { useSweeps.getState().useTable(at); useSweeps.getState().setShown(at); return true; }
  const have = parts.map((x) => new Set(x.opened.columns.map((c) => c.name)));
  if (!parts[0].opened.columns.some((c) => have.every((h) => h.has(c.name)))) return false;
  await remake(parts);
  return true;
}

/** + Table with no rounds: the files read and joined at once. One that cannot be read is said; the others come in. */
export async function addReady(paths: string[]): Promise<void> {
  const before = current(), had = before ? partsOf(before).map((x) => x.id) : [];
  if (!before) return;
  const added: string[] = [];
  for (const p of paths) {
    try { await useSweeps.getState().addTable(p); const s = current(); if (s) added.push(s.tables[s.use].id); } catch (e) { notifyError(e); }
  }
  const s = current();
  if (!s || !added.length) return;
  // the table of before was left for the one just read: back to it, so that it is what is made anew
  const together = s.tables.findIndex((x) => x.merged && before.tables[before.use]?.id === x.id);
  if (together >= 0) useSweeps.getState().useTable(together);
  const now = current()!;
  await remake(now.tables.filter((x) => had.includes(x.id) || added.includes(x.id)));
}

/** *Take out*: the table goes from the study; the notice's Undo reads it again. */
export async function takeOut(name: string): Promise<void> {
  const s = current();
  const tb = s && partsOf(s).find((x) => x.name === name);
  if (!s || !tb) return;
  const rest = partsOf(s).filter((x) => x.id !== tb.id), together = s.tables[s.use];
  if (rest.length > 1) await remake(rest);
  else if (rest.length === 1) {
    useSweeps.getState().useTable(s.tables.findIndex((x) => x.id === rest[0].id));
    const n = current()!, i = n.tables.findIndex((x) => x.id === together.id);
    if (n.question.sourcesNotCounted?.length) useSweeps.getState().setQuestion({ sourcesNotCounted: [] });
    if (togetherOf(s) && i >= 0) useSweeps.getState().closeTable(i);
  }
  const n = current()!, i = n.tables.findIndex((x) => x.id === tb.id);
  if (i >= 0) useSweeps.getState().closeTable(i);
  const path = "path" in tb.recipe ? tb.recipe.path : "", tr = (k: "nvRemoved" | "undo", v?: Record<string, string>) => translate(useApp.getState().lang, k, v);
  useApp.getState().toast({ kind: "info", text: tr("nvRemoved", { n: name }), action: path ? { label: tr("undo"), run: () => { void addReady([path]).catch(notifyError); } } : undefined });
}

/** Compared with each other, or one pool of runs (then a run in two of them counts by rule O). */
export async function setCompared(on: boolean): Promise<void> {
  const s = current(), m = s && togetherOf(s);
  if (!s || !m) return;
  const st = useSweeps.getState(), values = s.columns.find((c) => c.name === m.source)?.values ?? m.names;
  st.setRole(m.source, on ? "param" : "ignore");
  const { options: tree, ...rest } = current()!.question;
  const next = on ? asOption(tree, m.source, values) : removeOption(tree, m.source);
  if (next || tree) st.setQuestion({ ...rest, options: next });
  await remake(partsOf(s), { doubles: { keys: keysOf(s, m.source), keep: on ? "apart" : "both" } });
}
/** O3: a combination that two tables ran with other results - both, or the tables in the order they win; O5: equal rows once. */
export async function keepDoubles(keep: "both" | string[] | undefined, once?: boolean): Promise<void> {
  const s = current(), m = s && togetherOf(s);
  if (!s || !m) return;
  await remake(partsOf(s), { ...(once !== undefined ? { dedupe: once } : {}), doubles: { keys: keysOf(s, m.source), keep: keep ?? m.doubles?.keep ?? "apart" } });
}
/** What there is to say of double rows among them (the counted ones), whatever is chosen. */
export function askDoubles(s: Study) {
  const m = togetherOf(s), off = s.question.sourcesNotCounted ?? [], parts = partsOf(s).filter((x) => !off.includes(x.name));
  if (!m || parts.length < 2) return Promise.resolve(null);
  return sweepApi.combinePreview(parts.map((x) => x.id), { names: parts.map((x) => x.name), how: "concat", keys: [], source: m.source, dedupe: m.dedupe,
    doubles: { keys: keysOf(s, m.source), keep: Array.isArray(m.doubles?.keep) ? m.doubles.keep.filter((k) => !off.includes(k)) : m.doubles?.keep ?? "apart" } }).then((r) => r.doubles);
}
