/* TR19 (owner, 2026-12-07): one operation on paired signals at once - 3 chosen as A and 3 as B (or the same names in
   two files, or two prefixes: IMU.x/y/z and IMU2.x/y/z) -> A_i - B_i for every pair, named by the pair, one group, one
   Undo. The pairing (by order, or by matching names) is here, with no screen, so it is tested alone (pairs.test.ts);
   the Create-signals panel and the signal menus use it. */
import { api, type RunInfo } from "./api";
import { freeGroup } from "./frames";
import { actions, useApp } from "./store";

export type PairBy = "order" | "names";
export interface Pairing { pairs: [string, string][]; left: string[] }

/** A signal's name without its file and unit, lower case ("run/IMU.AccX [m/s²]" -> "imu.accx"). */
const bare = (name: string) => name.replace(/\s*\[[^\]]*\]$/, "").trim().toLowerCase();
/** Its last part ("imu.accx" -> "accx", "gps_vel_n" stays): what tells x from y from z. */
export const leafOf = (name: string) => { const b = bare(name); return b.slice(b.lastIndexOf(".") + 1); };
/** Its group: the name before the last dot ("IMU.AccX" -> "IMU"), "" for a flat name. */
export const prefixOf = (name: string) => { const b = name.replace(/\s*\[[^\]]*\]$/, "").trim(); return b.includes(".") ? b.slice(0, b.lastIndexOf(".")) : ""; };

/** A with B: by order (1st with 1st - the shorter list sets how many), or by names - the same name first, then the
 *  same last part (x with x) - each B used once. `left`: the signals without a partner. */
export function pairSignals(A: string[], B: string[], by: PairBy, nameOf: (id: string) => string): Pairing {
  if (by === "order") {
    const n = Math.min(A.length, B.length);
    return { pairs: A.slice(0, n).map((a, i) => [a, B[i]]), left: [...A.slice(n), ...B.slice(n)] };
  }
  const free = new Set(B.filter((b) => !A.includes(b)));
  const pairs: [string, string][] = [];
  const left: string[] = [];
  const take = (a: string, key: (id: string) => string) => {
    const k = key(a);
    const b = [...free].find((x) => key(x) === k);
    if (b === undefined) return false;
    free.delete(b);
    pairs.push([a, b]);
    return true;
  };
  let rest = A.filter((a) => !take(a, (id) => bare(nameOf(id))));
  // MT6: one difference that pairs ALL the rest (vx / vx1, nav.vel_n / nav2.vel_n) - before the last part, which would
  // pair vx with nothing; one rule for every pair, never a guess per pair
  const rule = rest.length >= 2 ? diffRule(rest, [...free], nameOf) : null;
  if (rule) {
    for (const [a, b] of rule) { free.delete(b); pairs.push([a, b]); }
    rest = [];
  }
  // the same last part only where it is one of a kind on both sides (two "x" in A would be a guess)
  const count = (ids: string[]) => ids.reduce((m, id) => m.set(leafOf(nameOf(id)), (m.get(leafOf(nameOf(id))) ?? 0) + 1), new Map<string, number>());
  const ca = count(rest), cb = count([...free]);
  for (const a of rest) {
    const k = leafOf(nameOf(a));
    if (ca.get(k) === 1 && cb.get(k) === 1 && take(a, (id) => leafOf(nameOf(id)))) continue;
    left.push(a);
  }
  // A's order is the pairs' order (x, y, z as chosen)
  pairs.sort((p, q) => A.indexOf(p[0]) - A.indexOf(q[0]));
  return { pairs, left: [...left, ...free] };
}

/* ---- MT6 (owner, 2026-12-08: "vx, vy, vz minus vx1, vy1, vz1 without choosing each pair") ------------------------ */

/** Where two names differ: what is left of each once their common start and end are taken away ("vx" / "vx1" ->
 *  ["", "1"], "nav.vel_n" / "nav2.vel_n" -> ["", "2"]). */
export function nameDiff(a: string, b: string): [string, string] {
  const x = a.replace(/\s*\[[^\]]*\]$/, ""), y = b.replace(/\s*\[[^\]]*\]$/, "");
  let i = 0;
  while (i < x.length && i < y.length && x[i] === y[i]) i++;
  let j = 0;
  while (j < x.length - i && j < y.length - i && x[x.length - 1 - j] === y[y.length - 1 - j]) j++;
  return [x.slice(i, x.length - j), y.slice(i, y.length - j)];
}
/** One difference that pairs every A with a B (each B once): the rule, as the pairs in A's order - or null when no one
 *  difference covers them all (then nothing is guessed). */
export function diffRule(A: string[], B: string[], nameOf: (id: string) => string): [string, string][] | null {
  if (A.length < 2 || B.length < A.length) return null;
  const keys = new Map<string, [string, string][]>();
  for (const a of A) for (const b of B) {
    if (a === b) continue;
    const [da, db] = nameDiff(nameOf(a), nameOf(b));
    if (da === db) continue;
    const k = `${da}\u0000${db}`;
    let l = keys.get(k);
    if (!l) keys.set(k, (l = []));
    l.push([a, b]);
  }
  for (const l of keys.values()) {
    const as = new Set(l.map((p) => p[0])), bs = new Set(l.map((p) => p[1]));
    if (l.length === A.length && as.size === A.length && bs.size === A.length) return A.map((a) => l.find((p) => p[0] === a)!);
  }
  return null;
}
/** A selection's names as a pattern: their common start and end around a * ("vx, vy, vz" -> "v*"). */
export function namePattern(names: string[]): string {
  const ns = names.map((n) => n.replace(/\s*\[[^\]]*\]$/, ""));
  if (ns.length === 1) return ns[0];
  let pre = ns[0];
  for (const n of ns) while (!n.startsWith(pre)) pre = pre.slice(0, -1);
  let suf = ns[0].slice(pre.length);
  for (const n of ns) while (!n.slice(pre.length).endsWith(suf)) suf = suf.slice(1);
  return `${pre}*${suf}`;
}
export type PairHow = "names" | "diff" | "order";
/** MT6: how a selection of several signals pairs up by itself - two files or two prefixes (same names), else one name
 *  difference that pairs them all (vx / vx1 - whichever order they were chosen in), else - an even count chosen as
 *  two runs (Shift: the first three, then Shift again: the other three) - the first half with the second, by order.
 *  `members`: what each pair is called (x, y, z: what varies inside the pattern). Null when there is no such split. */
export function selectionPairs(ids: string[], runs: RunInfo[]): { pairs: [string, string][]; label: [string, string]; how: PairHow; members?: string[] } | null {
  const uniq = [...new Set(ids)];
  if (uniq.length < 4 || uniq.length % 2) return null;
  const nameOf = signalName(runs);
  const split = splitSelection(uniq, runs);
  if (split) return { pairs: pairSignals(split.A, split.B, "names", nameOf).pairs, label: split.label, how: "names" };
  // the first chosen is on the A side: try the rule from the half it is in
  const first = uniq[0];
  const tried = new Set<string>();
  for (const x of uniq.slice(1)) {
    const k = nameDiff(nameOf(first), nameOf(x)).join("\u0000");
    if (tried.has(k)) continue;
    tried.add(k);
    // the A side: every signal with a partner under this difference
    const A = uniq.filter((a) => uniq.some((b) => b !== a && nameDiff(nameOf(a), nameOf(b)).join("\u0000") === k));
    if (A.length * 2 !== uniq.length) continue;
    const r = diffRule(A, uniq.filter((b) => !A.includes(b)), nameOf);
    if (r) return { pairs: r, how: "diff", ...pairSides(r, runs) };
  }
  const h = uniq.length / 2, pairs = uniq.slice(0, h).map((a, i) => [a, uniq[h + i]] as [string, string]);
  return { pairs, how: "order", ...pairSides(pairs, runs) };
}
/** MT6: the two sides' names of these pairs - a file or a prefix each (sideNames), else their names' patterns
 *  ("v*" / "v*1") with each pair called by what varies (x, y, z). */
export function pairSides(pairs: [string, string][], runs: RunInfo[]): { label: [string, string]; members?: string[] } {
  const A = pairs.map((p) => p[0]), B = pairs.map((p) => p[1]);
  const named = sideNames(A, B, runs);
  if (named[0] !== named[1] && !(named[0] === "A" && named[1] === "B")) return { label: named };
  const nameOf = signalName(runs);
  const label: [string, string] = [namePattern(A.map(nameOf)), namePattern(B.map(nameOf))];
  const [pre, suf] = label[0].split("*");
  if (suf === undefined) return { label };
  const m = A.map((a) => nameOf(a).replace(/\s*\[[^\]]*\]$/, "").slice(pre.length, nameOf(a).replace(/\s*\[[^\]]*\]$/, "").length - suf.length));
  return m.every(Boolean) && new Set(m).size === m.length ? { label, members: m } : { label };
}

/** A selection that is two sides already: the signals of exactly two files, or of exactly two groups (prefixes) of
 *  one file - A the first, B the second - when every one of them pairs by name. Else null. */
export function splitSelection(ids: string[], runs: RunInfo[]): { A: string[]; B: string[]; label: [string, string] } | null {
  if (ids.length < 4 || ids.length % 2) return null;
  const nameOf = signalName(runs);
  const runOf = (id: string) => id.slice(0, id.indexOf("/"));
  const two = (key: (id: string) => string, label: (k: string) => string) => {
    const keys = [...new Set(ids.map(key))];
    if (keys.length !== 2) return null;
    const A = ids.filter((id) => key(id) === keys[0]), B = ids.filter((id) => key(id) === keys[1]);
    if (A.length !== B.length) return null;
    return pairSignals(A, B, "names", nameOf).left.length ? null : { A, B, label: [label(keys[0]), label(keys[1])] as [string, string] };
  };
  const runName = (rid: string) => fileLabel(runs, rid);
  return two(runOf, runName) ?? two((id) => runOf(id) + "/" + prefixOf(nameOf(id)), (k) => k.slice(k.indexOf("/") + 1) || runName(k.slice(0, k.indexOf("/"))));
}

/** A file's name for a group: without its extension ("flight_a.csv" -> "flight_a"). */
const fileLabel = (runs: RunInfo[], rid: string) => (runs.find((r) => r.id === rid)?.name ?? rid).replace(/\.[A-Za-z0-9]{1,6}$/, "");

export const signalName = (runs: RunInfo[]) => (id: string) =>
  runs.find((r) => id.startsWith(r.id + "/"))?.signals.find((s) => s.id === id)?.name ?? id.slice(id.indexOf("/") + 1);

const SYMBOL: Record<string, string> = { sub: "−", add: "+", mul: "×", div: "÷", absdiff: "|−|" };

/** The group's name ("IMU − IMU2", "flight_a − flight_b") and each member's (its A's last part, else "x_y"). */
export function pairNames(pairs: [string, string][], op: string, sides: [string, string], nameOf: (id: string) => string): { group: string; members: string[] } {
  const group = `${sides[0] || "A"} ${SYMBOL[op] ?? op} ${sides[1] || "B"}`.replace(/\//g, "∕").replace(/\./g, "·");
  const raw = pairs.map(([a, b]) => {
    const la = nameOf(a).replace(/\s*\[[^\]]*\]$/, "").split(".").pop()!, lb = nameOf(b).replace(/\s*\[[^\]]*\]$/, "").split(".").pop()!;
    return (la.toLowerCase() === lb.toLowerCase() ? la : `${la}_${lb}`).replace(/\//g, "∕");
  });
  // two pairs with one name (x from two groups): numbered
  const members = raw.map((m, i) => (raw.indexOf(m) !== i || raw.lastIndexOf(m) !== i ? `${m}_${i + 1}` : m));
  return { group, members };
}

/** The sides' names for a group: what the chosen signals of each side share (a file, a prefix), else A / B. */
export function sideNames(A: string[], B: string[], runs: RunInfo[]): [string, string] {
  const nameOf = signalName(runs);
  const one = (ids: string[]) => {
    const pre = [...new Set(ids.map((id) => prefixOf(nameOf(id))))];
    if (pre.length === 1 && pre[0]) return pre[0];
    const rid = [...new Set(ids.map((id) => id.slice(0, id.indexOf("/"))))];
    return rid.length === 1 ? fileLabel(runs, rid[0]) : "";
  };
  let [a, b] = [one(A), one(B)];
  if (a && a === b) {                          // the same prefix in two files: the files tell them apart
    const rn = (ids: string[]) => { const r = [...new Set(ids.map((id) => id.slice(0, id.indexOf("/"))))]; return r.length === 1 ? fileLabel(runs, r[0]) : ""; };
    [a, b] = [rn(A) || "A", rn(B) || "B"];
  }
  return [a || "A", b || "B"];
}

/** Make A_i op B_i for every pair as one group "<group>.<member>"; all or nothing (one made fails: the others are
 *  removed), then into the active plot as one Undo step. Returns the new signals' ids. */
export async function createPairGroup(op: string, pairs: [string, string][], sides: [string, string], params: Record<string, unknown> = {},
  group?: string, addToPlot = true, members?: string[]): Promise<string[]> {
  const runs = useApp.getState().runs;
  const nameOf = signalName(runs);
  const names = pairNames(pairs, op, sides, nameOf);
  if (members?.length === pairs.length) names.members = members.map((m) => m.replace(/\//g, "∕"));   // MT6: x, y, z of v* − v*1
  const g = freeGroup((group?.trim() || names.group.replace(/\*/g, "")).replace(/\//g, "∕"), runs, names.members);   // MT6: v* − v*1 -> v − v1
  const made: string[] = [];
  try {
    for (const [i, [a, b]] of pairs.entries()) {
      const r = await api.createDerived(op, [a, b], { ...params, group: g }, `${g}.${names.members[i]}`);
      useApp.setState({ runs: r.runs });
      made.push(r.id);
    }
  } catch (e) {
    for (const id of made) await api.deleteDerived(id.slice("derived/".length)).catch(() => {});
    if (made.length) useApp.setState({ runs: await api.listRuns() });
    throw e;
  }
  if (addToPlot && made.length) actions.addSignals(made);
  return made;
}

/** One signal made of the chosen ones (A − B of two, their magnitude, their RMS) into the active plot. */
async function makeOne(op: string, ids: string[]): Promise<void> {
  const r = await api.createDerived(op, ids, {});
  useApp.setState({ runs: r.runs, listSelUsed: true });
  actions.addSignal(r.id);
}

/** The operations a selection of several signals offers at once (the signal menus' Create signal ▸, Ctrl+K): two -
 *  A − B; two or more - the magnitude and the RMS across them; two files' or two prefixes' same names - A_i − B_i for
 *  every pair (one group, one Undo). `t` the words in the user's language. */
export function selectionOps(ids: string[], t: (k: "selDiff" | "selNorm" | "selRms" | "selPairs" | "selPairsAdd" | "selPairsMore" | "selByOrder", p?: Record<string, string | number>) => string)
  : { id: string; label: string; run: () => void }[] {
  const uniq = [...new Set(ids)];
  if (uniq.length < 2) return [];
  const runs = useApp.getState().runs;
  const nameOf = signalName(runs);
  const fail = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
  const go = (f: () => Promise<unknown>) => () => { f().catch(fail); };
  const out = [];
  if (uniq.length === 2) out.push({ id: "selDiff", label: t("selDiff", { a: nameOf(uniq[0]), b: nameOf(uniq[1]) }), run: go(() => makeOne("sub", uniq)) });
  // MT6: the pairs - same names in two files / prefixes, one name difference (vx / vx1), or two runs chosen in order
  const sp = selectionPairs(uniq, runs);
  if (sp) {
    const { pairs, label, how, members } = sp;
    const p = { a: label[0], b: label[1], n: pairs.length };
    const tail = how === "order" ? ` ${t("selByOrder")}` : "";
    const make = (op: string) => go(async () => { await createPairGroup(op, pairs, label, {}, undefined, true, members); useApp.setState({ listSelUsed: true }); });
    out.push({ id: "selPairs", label: t("selPairs", p) + tail, run: make("sub") },
      { id: "selPairsAdd", label: t("selPairsAdd", p) + tail, run: make("add") },
      { id: "selPairsMore", label: t("selPairsMore", p), run: () => useApp.setState({ analysisPairSeed: { A: pairs.map((x) => x[0]), B: pairs.map((x) => x[1]), by: how === "order" ? "order" : "names" }, panel: "analysis" }) });
  }
  out.push({ id: "selNorm", label: t("selNorm", { n: uniq.length }), run: go(() => makeOne("norm", uniq)) },
    { id: "selRms", label: t("selRms", { n: uniq.length }), run: go(() => makeOne("rmsof", uniq)) });
  return out;
}
