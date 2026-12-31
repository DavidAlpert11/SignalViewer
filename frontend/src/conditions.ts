/* Named conditions (investigation spec, step 2): kept in the session (ws.conditions), looked for in
   every open file by the server (svcore/conditions.py), drawn on the time plots (TimeChart) and
   listed in the Investigate panel. Combined conditions ("and" / "or") are worked out here from
   their parts' stretches. */
import { api } from "./api";
import { translate } from "./i18n";
import { actions, colorLines, nameColour, styledSignal, uid, useApp, type Condition, type CondResult } from "./store";
import type { KeptShape } from "./store/model";
import { record } from "./investigation";

/** A small fixed palette: conditions never take the signals' colours. */
const COND_COLORS = ["#D4A72C", "#B392F0", "#2DA44E", "#E16F24", "#1F6FEB", "#BF3989"];

type Iv = [number, number][];
export function intersect(a: Iv, b: Iv): Iv {
  const out: Iv = [];
  let i = 0, j = 0;
  while (i < a.length && j < b.length) {
    const lo = Math.max(a[i][0], b[j][0]), hi = Math.min(a[i][1], b[j][1]);
    if (lo <= hi) out.push([lo, hi]);
    if (a[i][1] < b[j][1]) i++; else j++;
  }
  return out;
}
export function union(a: Iv, b: Iv): Iv {
  const all = [...a, ...b].sort((x, y) => x[0] - y[0]);
  const out: Iv = [];
  for (const iv of all) {
    if (out.length && iv[0] <= out[out.length - 1][1]) out[out.length - 1][1] = Math.max(out[out.length - 1][1], iv[1]);
    else out.push([iv[0], iv[1]]);
  }
  return out;
}
const summary = (iv: Iv): CondResult => ({ intervals: iv, count: iv.length, total: iv.reduce((s, [a, b]) => s + b - a, 0) });

function combined(c: Condition, res: Record<string, Record<string, CondResult>>): Record<string, CondResult> {
  const parts = (c.combine?.ids ?? []).map((id) => res[id]).filter(Boolean);
  if (!parts.length) return {};
  const out: Record<string, CondResult> = {};
  for (const rid of Object.keys(parts[0])) {
    const ivs = parts.map((p) => p[rid]);
    const missing = ivs.flatMap((r) => r?.missing ?? []);
    const err = ivs.find((r) => r?.error)?.error;
    if (missing.length || err || ivs.some((r) => !r)) { out[rid] = { missing: [...new Set(missing)], ...(err ? { error: err } : {}) }; continue; }
    const iv = ivs.map((r) => r!.intervals ?? []).reduce((acc, x) => (c.combine!.op === "and" ? intersect(acc, x) : union(acc, x)));
    out[rid] = summary(iv);
  }
  return out;
}

/** The kept shapes these conditions look for (`like({x}, "name")`): they go wherever the condition goes. */
export function shapesOf(texts: string[], shapes: Record<string, KeptShape> | undefined): { shapes?: Record<string, KeptShape> } {
  const named = texts.flatMap((x) => [...x.matchAll(/\blike\([^"]*"([^"]*)"\)/g)].map((m) => m[1]));
  const used = Object.entries(shapes ?? {}).filter(([n]) => named.includes(n));
  return used.length ? { shapes: Object.fromEntries(used) } : {};
}

const sameShape = (a: KeptShape, b: KeptShape) => a.dt === b.dt && a.r === b.r && a.unit === b.unit && a.v.join() === b.v.join();

/** Shapes that arrive with conditions (a template, My conditions) into the session. One whose name another shape has is
 *  renamed, with its like() and the condition named after it: an arriving condition never looks for somebody else's. */
export function adoptShapes<T extends { name: string; text: string; exit?: string }>(
  ws: { shapes?: Record<string, KeptShape> }, shapes: Record<string, KeptShape> | undefined, conds: T[]): T[] {
  let out = conds;
  for (const [name, shape] of Object.entries(shapes ?? {})) {
    let to = name;
    for (let k = 2; ws.shapes?.[to] && !sameShape(ws.shapes[to], shape); k++) to = `${name} ${k}`;
    ws.shapes = { ...ws.shapes, [to]: shape };
    if (to === name) continue;
    const again = (text: string) => text.replace(/(\blike\([^"]*")([^"]*)(?="\))/g, (m, head: string, n: string) => (n === name ? head + to : m));
    out = out.map((c) => ({ ...c, name: c.name === name ? to : c.name, text: again(c.text), ...(c.exit ? { exit: again(c.exit) } : {}) }));
  }
  return out;
}

/** Look for one condition the way it is written now (the editor's preview uses this too). */
export async function evaluateOne(c: Pick<Condition, "text" | "exit" | "minDur" | "mergeGap">): Promise<Record<string, CondResult>> {
  return (await api.evalCondition(c.text, { exit: c.exit, minDur: c.minDur, mergeGap: c.mergeGap, shapes: useApp.getState().ws.shapes })).results;
}

let pending = 0;
/** Every condition of the session, again (files, data or conditions changed). */
export async function evaluateAll() {
  const my = ++pending;
  const conds = useApp.getState().ws.conditions ?? [];
  const res: Record<string, Record<string, CondResult>> = {};
  for (const c of conds.filter((x) => !x.combine)) {
    // UAT2: no file open (Clear everything between closing the files and the new start) - nothing to ask the server
    // (it answered 400: "no signal named Roll")
    if (!useApp.getState().runs.some((r) => r.format !== "derived")) { useApp.setState({ condResults: {} }); return; }
    try { res[c.id] = await evaluateOne(c); } catch (e) { res[c.id] = { "": { error: String((e as Error).message) } }; }
    if (my !== pending) return;                      // a newer round started
  }
  for (const c of conds.filter((x) => x.combine)) res[c.id] = combined(c, res);
  useApp.setState({ condResults: res });
}

/** The stretches of a condition across the files open now, in time order (with their file). */
function occurrences(id: string): { rid: string; a: number; b: number }[] {
  const r = useApp.getState().condResults[id] ?? {};
  return Object.entries(r).flatMap(([rid, x]) => (x.intervals ?? []).map(([a, b]) => ({ rid, a, b }))).sort((p, q) => p.a - q.a);
}

/** Zoom to the next (dir 1) or previous (-1) stretch of the condition after the current view. */
export function stepOccurrence(id: string, dir: 1 | -1) {
  const all = occurrences(id);
  if (!all.length) return;
  const st = useApp.getState();
  const mid = st.cursor.on && st.cursor.t1 !== null ? st.cursor.t1 : -Infinity;
  const k = dir > 0 ? all.findIndex((o) => o.a > mid + 1e-9) : findLast(all, (o) => o.a < mid - 1e-9);
  const o = all[k < 0 ? (dir > 0 ? 0 : all.length - 1) : k];
  const pad = Math.max((o.b - o.a) * 0.5, 0.5);
  actions.showSpan(o.a - pad, o.b + pad);
  useApp.setState({ condFocus: id, cursor: { ...useApp.getState().cursor, on: true, dual: true, t1: o.a, t2: o.b, active: 1 } });
}
function findLast<T>(a: T[], f: (x: T) => boolean): number {
  for (let i = a.length - 1; i >= 0; i--) if (f(a[i])) return i;
  return -1;
}

function nextColor(conds: Condition[]): string {
  const used = new Set(conds.map((c) => c.color));
  return COND_COLORS.find((c) => !used.has(c)) ?? COND_COLORS[conds.length % COND_COLORS.length];
}
/** Add or change a condition (one undo step), then look for it. */
export function saveCondition(c: Omit<Condition, "id" | "color" | "visible"> & Partial<Condition>, opts?: { join?: boolean }) {
  useApp.getState().commit((ws) => {
    const list = ws.conditions ?? [];
    const i = c.id ? list.findIndex((x) => x.id === c.id) : -1;
    const given = Object.fromEntries(Object.entries(c).filter(([, v]) => v !== undefined));   // a copy: new id, colour
    const full: Condition = { visible: true, color: nextColor(list), id: uid("c"), ...(i >= 0 ? list[i] : {}), ...given } as Condition;
    ws.conditions = i >= 0 ? list.map((x, k) => (k === i ? full : x)) : [...list, full];
    return ws;
  }, opts);
  const saved = useApp.getState().ws.conditions?.find((x) => x.name === c.name && (c.id ? x.id === c.id : true));
  void evaluateAll();
  // the journal: what was asked and how many stretches it found (its own look - evaluateAll rounds
  // can be overtaken by newer ones)
  if (saved && !saved.combine) {
    void evaluateOne(saved).then((r) => {
      const n = Object.values(r).reduce((s, x) => s + (x.count ?? 0), 0);
      record(translate(useApp.getState().lang, n === 1 ? "jConditionOne" : "jCondition", { name: saved.name, text: saved.text, n }), false, "condition");
    }).catch(() => {});
  }
}
export function updateCondition(id: string, patch: Partial<Condition>) {
  useApp.getState().commit((ws) => {
    ws.conditions = (ws.conditions ?? []).map((x) => (x.id === id ? { ...x, ...patch } : x));
    return ws;
  });
}
/** Conditions combined from this one (they would lose a part). */
export function usedBy(id: string): Condition[] {
  return (useApp.getState().ws.conditions ?? []).filter((c) => c.combine?.ids.includes(id));
}
export function deleteCondition(id: string) {
  const st = useApp.getState();
  const name = st.ws.conditions?.find((c) => c.id === id)?.name ?? "";
  let unused: string[] = [];                                  // shapes nobody looks for any more: their names are free
  st.commit((ws) => {
    const gone = new Set((ws.conditions ?? []).filter((c) => c.id === id || c.combine?.ids.includes(id)).map((c) => c.id));
    const texts = (list: Condition[]) => list.flatMap((c) => [c.text, c.exit ?? ""]);
    const had = shapesOf(texts((ws.conditions ?? []).filter((c) => gone.has(c.id))), ws.shapes).shapes ?? {};
    const still = shapesOf(texts((ws.conditions ?? []).filter((c) => !gone.has(c.id))), ws.shapes).shapes ?? {};
    unused = Object.keys(had).filter((n) => !(n in still));
    if (unused.length) ws.shapes = Object.fromEntries(Object.entries(ws.shapes ?? {}).filter(([n]) => !unused.includes(n)));
    ws.conditions = (ws.conditions ?? []).filter((c) => !gone.has(c.id));
    if (ws.overviewRows) ws.overviewRows = ws.overviewRows.filter((r) => r.kind !== "cond" || !gone.has(r.id));   // its strip row goes too
    return ws;
  });
  if (st.condFocus === id) useApp.setState({ condFocus: null });
  st.toast({ kind: "info", text: translate(st.lang, "condDeleted", { name }), action: { label: translate(st.lang, "undo"), run: () => { useApp.getState().undo(); void evaluateAll(); } } });
  for (const shape of unused) void offerTakeOut(shape);
}

/** A kept check's condition was deleted: the checks file beside the recordings still has it - said, with the way out. */
async function offerTakeOut(name: string) {
  const files = useApp.getState().runs.filter((r) => r.format !== "derived");
  const have: { id: string; file: string }[] = [];
  for (const r of files) {
    try {
      const got = await api.putBeside(r.id, { kind: "like", drop: name, dry: true });
      for (const file of got.files ?? []) if (!have.some((h) => h.file === file)) have.push({ id: r.id, file });
    } catch { /* a file with no folder of its own (dragged in) has no checks file */ }
  }
  if (!have.length) return;
  const st = useApp.getState();
  st.toast({ kind: "info", text: translate(st.lang, "condStillChecked", { name, file: have.map((h) => h.file).join(", ") }),
    action: { label: translate(st.lang, "condTakeOut"), run: () => { for (const id of new Set(have.map((h) => h.id))) void api.putBeside(id, { kind: "like", drop: name }).catch(() => {}); } } });
}
export function combineConditions(a: Condition, b: Condition, op: "and" | "or") {
  saveCondition({ name: `${a.name} ${op === "and" ? "∧" : "∨"} ${b.name}`, text: "", combine: { op, ids: [a.id, b.id] } });
}

/** The intervals of a condition by file (for the occurrence tools). */
export function intervalsByRun(id: string): Record<string, [number, number][]> {
  const r = useApp.getState().condResults[id] ?? {};
  return Object.fromEntries(Object.entries(r).filter(([, x]) => x.intervals?.length).map(([rid, x]) => [rid, x.intervals!]));
}

/** The signals a condition reads (what its result reports a range for), in every file. */
export function condSignals(id: string): string[] {
  const r = useApp.getState().condResults[id] ?? {};
  return [...new Set(Object.values(r).flatMap((x) => Object.keys(x.ranges ?? {})))];
}

/** Investigation step 3: a new tab with the condition's stretches of this signal on top of each
 *  other (an "occ" plot), one colour per file. */
export function overlayInNewTab(id: string, name: string) {
  const st = useApp.getState();
  const cond = st.ws.conditions?.find((c) => c.id === id);
  const runsWith = Object.keys(intervalsByRun(id)).filter((rid) => st.runs.find((r) => r.id === rid)?.signals.some((s) => s.name === name));
  if (!cond || !runsWith.length) return;
  st.commit((ws) => {
    const p = { id: uid("p"), title: `${cond.name} · ${name}`, mode: "occ" as const,
      occ: { cond: id, align: "start" as const, pad: 0.5 },
      signals: runsWith.map((rid) => styledSignal(`${rid}/${name}`, nameColour(ws, `${rid}/${name}`))) };
    colorLines(p, useApp.getState().runs, ws);       // MR2: one colour per recording - each its own, as everywhere
    const tab = { id: uid("t"), name: cond.name, rows: 1, cols: 1, plots: [p], active: 0, linkX: false };
    ws.tabs.push(tab);
    ws.activeTab = tab.id;
    return ws;
  });
}
