/* E2: a save never drops what another program wrote since the file was read - the page's half of svcore/study_merge.py
   (the same rules and the same cases, tests/fixtures/sweeps/study_merge.json): the page merges when it sees the file
   changed, while the user goes on typing. Three copies of one study: `base` (as it was read), `mine` (as it is here) and
   `theirs` (the file now). A setting changed on one side is kept; on both, it is a conflict, and the save asks. Tables go
   by their id and shared parameters by their name; a goal, a parameter's values, the changes to the next round's runs are
   taken whole. Rounds are the file's: only the engine writes them. Pure functions. */
import type { Study } from "./studyTypes";

export const ROUND_CHOICES = ["not_counted", "by_number", "left_out", "gone_on_without"] as const;
export type RoundChoice = (typeof ROUND_CHOICES)[number];

type Dict = Record<string, unknown>;
type Path = string[];
const KEYED: Record<string, string> = { tables: "id", ready_tables: "id", shared: "name" };
const isDict = (v: unknown): v is Dict => !!v && typeof v === "object" && !Array.isArray(v);
const none = (v: unknown): boolean => v === undefined || v === null;

/** Equal as JSON (no key and a key with null are the same). */
export function same(a: unknown, b: unknown): boolean {
  if (a === b || (none(a) && none(b))) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, i) => same(x, b[i]));
  if (isDict(a) && isDict(b)) return Object.keys({ ...a, ...b }).every((k) => same(a[k], b[k]));
  return false;
}

/** What the user said of a goal: the scales the engine measured (lo, hi, and expr made from them) are not an edit. */
const goal = (o: unknown): unknown => (isDict(o) && Array.isArray(o.terms) && o.terms.length && (!o.made || o.made === o.expr)
  ? [...(o.terms as Dict[]).map((t) => [t.column, t.direction, t.weight, t.expr]), ...(o.front ? ["front"] : [])] : o);
/** `target_goal` is written by the engine for the target typed: not an edit. */
const stop = (o: unknown): unknown => { if (!isDict(o)) return o; const { target_goal: _t, ...rest } = o; void _t; return rest; };

/** The keys taken whole, with what counts as a change of them; null: merged key by key. */
function whole(p: Path): ((v: unknown) => unknown) | null {
  const at = p.join("\u0000");
  if (p.length === 3 && p[0] === "tables" && p[2] === "objective") return goal;
  if (at === "next\u0000stop") return stop;
  if (["options", "table_doubles", "workspace", "next\u0000edited_runs", "start\u0000pick", "next\u0000pick", "next\u0000around"].includes(at) || (p.length === 3 && p[0] === "search" && p[1] === "params")) return (v) => v;
  return null;
}

function by(key: string, v: unknown): Dict | null {
  if (none(v)) return {};
  if (!Array.isArray(v) || !v.every((x) => isDict(x) && x[key])) return null;
  const out = Object.fromEntries((v as Dict[]).map((x) => [String(x[key]), x]));
  return Object.keys(out).length === v.length ? out : null;
}

/** The order of the side that changed it, the other's new names after. */
function order(b: string[], m: string[], t: string[]): string[] {
  const moved = !same(m.filter((k) => b.includes(k)), b.filter((k) => m.includes(k)));
  const [first, second] = moved ? [m, t] : [t, m];
  return [...first, ...second.filter((k) => !first.includes(k))];
}

class Merge {
  conflicts: Path[] = [];
  private prefer: "mine" | "theirs";
  constructor(prefer: "mine" | "theirs") { this.prefer = prefer; }

  value(b: unknown, m: unknown, t: unknown, p: Path): unknown {
    const w = whole(p), eq = (x: unknown, y: unknown) => (w ? same(w(x), w(y)) : same(x, y));
    if (same(m, t) || eq(m, b)) return t;
    if (eq(t, b)) return m;
    if (!w) {
      const last = p[p.length - 1];
      if (last === "column_order" && Array.isArray(m) && Array.isArray(t)) return [...m, ...t.filter((c) => !m.includes(c))];
      if (p.length === 1 && last === "tables_not_counted" && [b, m, t].every((v) => none(v) || Array.isArray(v))) {      // table by table, as the rounds
        const [B, X, T] = [b, m, t].map((v) => (v ?? []) as unknown[]);
        return [...T.filter((x) => !B.includes(x) || X.includes(x)), ...X.filter((x) => !B.includes(x) && !T.includes(x))];
      }
      const key = p.length === 1 ? KEYED[last] : undefined;
      const [B, M, T] = key ? [by(key, b), by(key, m), by(key, t)] : [null, null, null];
      if (B && M && T) { const o = order(Object.keys(B), Object.keys(M), Object.keys(T)), out = this.keys(B, M, T, p, o); return o.filter((k) => k in out).map((k) => out[k]); }
      if (isDict(m) && isDict(t)) return this.keys(isDict(b) ? b : {}, m, t, p, [...Object.keys(t), ...Object.keys(m).filter((k) => !(k in t))]);
    }
    if (p.join(".") === "next.edited_runs" && none(t)) return t;       // its round was sent meanwhile: they were that round's only
    if (p[0] !== "workspace") this.conflicts.push(p);                  // the page's own view of the study: nothing to ask
    return this.prefer === "mine" ? m : t;
  }

  keys(b: Dict, m: Dict, t: Dict, p: Path, names: string[]): Dict {
    const out: Dict = {};
    for (const k of names) { const v = this.value(b[k], m[k], t[k], [...p, k]); if (v !== undefined) out[k] = v; }
    return out;
  }
}

const rounds = (v: unknown): number[] => (Array.isArray(v) ? v.filter((x): x is number => typeof x === "number") : []);

/** The study with both sides' changes, and the keys changed on both (`prefer`: whose value those have). */
export function mergeStudy(base: Study, mine: Study, theirs: Study, prefer: "mine" | "theirs" = "mine"): { study: Study; conflicts: Path[] } {
  if (same(mine, base) || same(mine, theirs)) return { study: theirs, conflicts: [] };
  const M = new Merge(prefer), skip: string[] = ["history", ...ROUND_CHOICES];
  const settings = (d: Study): Dict => Object.fromEntries(Object.entries(d).filter(([k]) => !skip.includes(k)));
  const [b, m, t] = [settings(base), settings(mine), settings(theirs)];
  const got = M.keys(b, m, t, [], [...Object.keys(t), ...Object.keys(m).filter((k) => !(k in t))]);
  const there = (theirs.history ?? []).map((r) => r.round);
  // in the file's own order of keys, so a study with nothing left to save reads as the saved one
  const out: Dict = {};
  for (const k of [...Object.keys(theirs), ...Object.keys(got)]) {
    if (k in got) out[k] = got[k];
    else if (k === "history") out.history = theirs.history;
  }
  for (const c of ROUND_CHOICES) {
    const [B, X, T] = [rounds(base[c]), rounds(mine[c]), rounds(theirs[c])];
    const v = [...new Set([...T, ...X.filter((k) => !B.includes(k))])].filter((k) => there.includes(k) && !(B.includes(k) && !X.includes(k)));
    if (v.length) out[c] = v.sort((x, y) => x - y);
  }
  return { study: out as unknown as Study, conflicts: M.conflicts };
}

/** `theirs`, with the keys in question as they were in `base`: the study to compare the next save with, so what was
 *  changed on both sides is still asked about there. */
export function baseFor(theirs: Study, base: Study, conflicts: Path[]): Study {
  if (!conflicts.length) return theirs;
  const out = structuredClone(theirs) as unknown as Dict;
  for (const p of conflicts) {
    let to: unknown = out, from: unknown = base;
    const step = (at: unknown, k: string, i: number): unknown => (Array.isArray(at) ? at.find((x) => isDict(x) && String(x[KEYED[p[i - 1]]]) === k) : isDict(at) ? at[k] : undefined);
    p.slice(0, -1).forEach((k, i) => { to = step(to, k, i); from = step(from, k, i); });
    const last = p[p.length - 1];
    if (!isDict(to)) continue;
    if (isDict(from) && from[last] !== undefined) to[last] = structuredClone(from[last]);
    else delete to[last];
  }
  return out as unknown as Study;
}

/** What the user set in a study: without its rounds, the engine's own marks and the page's view of it. */
function userPart(s: Study): unknown {
  const { history: _h, workspace: _w, recordings: _r, why_different: _y, numbers_used: _n, ...rest } = s;          // (its recordings and answers are its runs' too)
  void _h; void _w; void _r; void _y; void _n;
  return { ...rest, tables: s.tables.map((t) => ({ ...t, objective: goal(t.objective) })), next: { ...(s.next ?? {}), stop: stop(s.next?.stop), edited_runs: null } };
}
export const settingsDiffer = (a: Study, b: Study): boolean => !same(userPart(a), userPart(b));

/** The keys changed on both sides in the words of the screen, each once (`tr`: the area's translate). */
export function conflictWords(t: (k: never, v?: Record<string, string | number>) => string, study: Study, keys: string[]): string[] {
  const say = (k: string, v?: Record<string, string | number>) => t(k as never, v);
  const of = (id: string) => (study.tables.length > 1 ? ` (${study.tables.find((x) => x.id === id)?.name || id})` : "");
  return [...new Set(keys.map((key) => {
    const p = key.split(".");
    if (p[0] === "tables") return (p[2] === "objective" || p[2] === "aggregate" ? say("smgGoal") : p[2] === "constraints" || p[2] === "drop" ? say("smgLimits") : say("smgTable")) + of(p[1] ?? "");
    if (p[0] === "search" && p[1] === "params" && p[2]) return say("smgValues", { name: p.slice(2).join(".") });
    if (p[0] === "shared" && p[1]) return say("smgValues", { name: p[1] });
    if (p[0] === "search") return say("smgConditions");
    if (p[0] === "start") return say("smgStart");
    if (p[0] === "next") return say(p[1] === "stop" ? "smgStop" : p[1] === "edited_runs" ? "smgRuns" : "smgNext");
    return say(p[0] === "launcher" ? "smgCommand" : p[0] === "options" ? "smgOptions" : p[0] === "monte_carlo" ? "smgMonteCarlo" : p[0] === "name" ? "smgName" : "smgOther");
  }))];
}
