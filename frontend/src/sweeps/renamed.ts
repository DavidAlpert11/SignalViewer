/* A column of the study renamed (or the rename undone): the open table follows at once - its columns, what is asked of it and what is
   looked at, under the new name. The rows are the same ones: nothing is guessed anew, no role is asked for again. */
import { renameNames } from "./colRef";
import type { SweepOpened } from "./api";
import type { SavedStudy, Study, StudyColumn } from "./state";

type Names = Record<string, string>;
/** What the program calls a column -> what it is called now, before and after: the names that changed. */
export function changedNames(was: Names = {}, now: Names = {}): Names {
  const out: Names = {};
  for (const own of new Set([...Object.keys(was), ...Object.keys(now)])) { const a = was[own] ?? own, b = now[own] ?? own; if (a !== b) out[a] = b; }
  return out;
}

/** Every place that says a name: a word of its own, a key, a combination's id (`mass=3|angle=5`). */
function walk<T>(x: T, to: Names): T {
  if (typeof x === "string") return (to[x] ?? (x.includes("=") ? x.split("|").map((p) => { const i = p.indexOf("="), n = to[p.slice(0, i)]; return i > 0 && n ? n + p.slice(i) : p; }).join("|") : x)) as T;
  if (Array.isArray(x)) return (typeof x[0] === "number" ? x : x.map((y) => walk(y, to))) as T;
  if (x && typeof x === "object" && !ArrayBuffer.isView(x)) return Object.fromEntries(Object.entries(x).map(([k, v]) => [to[k] ?? k, walk(v, to)])) as T;
  return x;
}

/** A study saved when the second column of one name was "force.1": under the names the file's columns have now ("force (column 7)"). */
export function savedNow(saved: SavedStudy, r: SweepOpened): SavedStudy {
  const have = new Set(r.columns.map((c) => c.name)), was = new Set(saved.columns.map((c) => c.name));
  const to = Object.fromEntries(Object.entries(r.was ?? {}).filter(([a, b]) => was.has(a) && !have.has(a) && have.has(b)));
  if (!Object.keys(to).length) return saved;
  const q = saved.question, say = (x: string) => renameNames(x, to);
  return { ...saved, columns: walk(saved.columns, to), view: walk(saved.view, to), question: { ...walk(q, to), ...(q.derived ? { derived: q.derived.map((d) => ("expr" in d ? { ...d, expr: say(d.expr) } : walk(d, to))) } : {}), ...(q.rowFilter ? { rowFilter: say(q.rowFilter) } : {}) } };
}

/** The table read again, with its columns' new names. */
export function renamed(s: Study, r: SweepOpened, names: Names): Study {
  const have = new Set(r.columns.map((c) => c.name)), to = Object.fromEntries(Object.entries(names).filter(([a, b]) => have.has(b) && !have.has(a)));
  const back = Object.fromEntries(Object.entries(to).map(([a, b]) => [b, a])), old = new Map(s.columns.map((c) => [c.name, c]));
  const columns: StudyColumn[] = r.columns.map((c) => { const o = old.get(back[c.name] ?? c.name); return { ...c, guessRole: c.role, guessScale: c.scale, role: o?.role ?? c.role, scale: o?.scale ?? c.scale }; });
  const q = s.question, say = (x: string) => renameNames(x, to);
  const question = { ...walk({ ...q, derived: [], rowFilter: undefined, cells: undefined }, to), derived: q.derived.map((d) => ("expr" in d ? { ...d, expr: say(d.expr) } : walk(d, to))), ...(q.rowFilter ? { rowFilter: say(q.rowFilter) } : {}), ...(q.cells ? { cells: walk(q.cells, to) } : {}) };
  if (!q.rowFilter) delete question.rowFilter;
  if (!q.cells) delete question.cells;
  return { ...s, columns, question, view: walk(s.view, to), rows: r.rows, head: r.head, seconds: r.seconds, changed: false };
}
