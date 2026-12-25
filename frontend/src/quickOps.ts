/* MR10 (owner, 2026-12-16): quick operations on the signals selected (Ctrl+click legend chips or file-list rows) - at
   the top of their right-click, one click each. They are the existing operations of Create signals (api.createDerived:
   the same ops, the same rule for different sample times - the first signal's samples, the others read between theirs)
   and its Pairs (pairs.ts createPairGroup), preset; everything else stays in *Create signal ▸* / *Create signals…*.
   The planning (which items, their names) has no screen and is tested alone (quickOps.test.ts). */
import { api, type RunInfo } from "./api";
import { translate } from "./i18n";
import { actions, useApp, type MenuItem } from "./store";
import { copyBase, homeRecording, listRecordings } from "./recordings";
import { createPairGroup, signalName } from "./pairs";
import { announceMade } from "./derivedOps";
import { linkMade } from "./peers";
import type * as VectorOps from "./vectorOps";
import { pairOpItems } from "./pairOps";
import { fitRows } from "./menuRows";

export const TWO_OPS = [["sub", false], ["sub", true], ["add", false], ["mul", false], ["div", false], ["absdiff", false]] as const;
const SYM: Record<string, string> = { sub: "−", add: "+", mul: "×", div: "÷" };
const MANY_OPS = [["sum", "mroSum"], ["mean", "mroMean"], ["norm", "selNorm"], ["rmsof", "selRms"]] as const;

/** "A − B" for an operation on two labels (`swap`: B − A). */
/* FINB: the vector / quaternion / rotation operations (vectorOps.ts, vectorSets.ts) are not in the start-up bundle - loaded
   on idle after the start (and by any caller that awaits loadVectorOps); a menu opened before that gets its vector rows
   the moment the chunk arrives (quickOpItems). */
let vectorOps: typeof VectorOps | null = null;
export const loadVectorOps = (): Promise<void> => import("./vectorOps").then((m) => { vectorOps = m; });
{
  const w = globalThis as unknown as { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => void };
  const go = () => { loadVectorOps().catch(() => { /* again at the next menu */ }); };
  if (w.requestIdleCallback) w.requestIdleCallback(go, { timeout: 3000 }); else setTimeout(go, 1500);
}

/** The error angle where two quaternions are held against each other number by number (vectorOps.ts) */
export const quatAngleItem = (ids: string[]): MenuItem[] => vectorOps?.quatAngleItem(ids) ?? [];
export const quatAngles = (pairs: [string, string][]): (() => Promise<void>) | null => {
  const ops = vectorOps, sets = ops ? pairs.map((p) => ops.quatPair(p)).filter((x) => x !== null) : [];
  return ops && sets.length ? () => ops.plotErrorAngles(sets) : null;
};

export function twoLabel(op: string, a: string, b: string, swap = false): string {
  const [x, y] = swap ? [b, a] : [a, b];
  return op === "absdiff" ? `|${x} − ${y}|` : `${x} ${SYM[op]} ${y}`;
}

/** A signal's name; a made signal's copy for another file without that file (IV3: "x (run_b.csv)" is the same signal
 *  as "x" of file A - they pair across recordings by name). */
const madeName = (runs: RunInfo[]) => { const nm = signalName(runs); return (id: string) => (id.startsWith("derived/") ? copyBase(runs, nm(id)) : nm(id)); };

/** What each signal is called in the items and the results: its name without the unit, with its recording's tag when
 *  the selection spans two or more recordings ("Roll·A"). A dot would read as a group: shown as "·". */
export function quickLabels(ids: string[], runs: RunInfo[]): Map<string, string> {
  const nameOf = madeName(runs);
  const recs = new Map(listRecordings(runs).map((r) => [r.id, r]));
  const recOf = new Map(ids.map((id) => [id, homeRecording(runs, id)]));     // IV1: a made signal's too
  const tagged = new Set(recOf.values()).size > 1;
  return new Map(ids.map((id) => {
    const bare = nameOf(id).replace(/\s*\[[^\]]*\]$/, "").trim();
    const tag = tagged ? recs.get(recOf.get(id) ?? "")?.tag : "";
    return [id, tag ? `${bare}·${tag}` : bare];
  }));
}

/** The same signals from two or more recordings: each recording's signals in the order of the first one's names, when
 *  every recording has each name once and nothing else. Null otherwise. */
export function acrossRecordings(ids: string[], runs: RunInfo[]): { recs: { id: string; label: string; sigs: string[] }[]; names: string[] } | null {
  const nameOf = madeName(runs);
  const bare = (id: string) => nameOf(id).replace(/\s*\[[^\]]*\]$/, "").trim().toLowerCase();
  const order = listRecordings(runs);
  const by = new Map<string, string[]>();
  for (const id of ids) {
    const r = homeRecording(runs, id);
    if (!r) return null;                                   // a made signal of two recordings belongs to none
    by.set(r, [...(by.get(r) ?? []), id]);
  }
  if (by.size < 2) return null;
  const recs = order.filter((r) => by.has(r.id));
  const first = by.get(recs[0].id)!;
  const names = first.map(bare);
  if (new Set(names).size !== names.length) return null;
  const out = recs.map((r) => {
    const sigs = by.get(r.id)!;
    if (sigs.length !== names.length) return null;
    const lined = names.map((n) => sigs.find((s) => bare(s) === n));
    return lined.every(Boolean) ? { id: r.id, label: r.tag || r.label, sigs: lined as string[] } : null;
  });
  return out.every(Boolean) ? { recs: out as { id: string; label: string; sigs: string[] }[], names: first.map(nameOf) } : null;
}

const fix = (s: string) => s.replace(/\//g, "∕").replace(/\./g, "·");
const fail = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) });

/** One signal made from the sources, named, into the plot - one Undo (the plot); the message's Undo deletes it. */
async function makeOne(op: string, sources: string[], name: string | undefined, plotId?: string) {
  const r = await api.createDerived(op, sources, {}, name, "auto");
  useApp.setState({ runs: r.runs, listSelUsed: true });
  actions.addSignal(r.id, plotId);
  announceMade([r.id]);
  await linkMade([r.id]);                         // IV3: Link operations - the other files too
}

/** Pair groups (A_i op B_i, one group per entry) made together and put into the plot as ONE Undo step. */
async function makePairs(groups: { pairs: [string, string][]; sides: [string, string]; group: string; members?: string[] }[], plotId?: string) {
  const made: string[] = [];
  for (const g of groups) made.push(...await createPairGroup("sub", g.pairs, g.sides, {}, g.group, false, g.members));
  if (made.length) actions.addSignals(made, plotId);
  useApp.setState({ listSelUsed: true });
  announceMade(made);
  await linkMade(made);                           // IV3: one message for the batch
}

/** The quick operations a selection offers (none for fewer than two): the first items of the signal menus, then a
 *  separator. Results go into `plotId` (default: the active plot). `room` (DS2): the rows the menu has for them - the
 *  rest in *More with these ▸*. Each item names its command in the registry (commands.ts: sel-*, vec-*). */
export function quickOpItems(sel: string[], plotId?: string, room?: number): MenuItem[] {
  const ids = Array.from(new Set(sel));
  if (ids.length < 2) return [];
  const st = useApp.getState();
  const L = st.lang;
  const tr = (k: Parameters<typeof translate>[1], p?: Record<string, string | number>) => translate(L, k, p);
  const runs = st.runs;
  const lab = quickLabels(ids, runs);
  const go = (f: () => Promise<unknown>) => () => { f().catch(fail); };
  const out: MenuItem[] = [{ label: tr("mroHead", { n: ids.length }), run: () => {}, heading: true }];
  // ANC: triples, quaternions, rotation matrices by their names - their operations first (vectorOps.ts)
  if (vectorOps) out.push(...vectorOps.vectorOpItems(ids, plotId));
  else {
    // FINB: opened before the chunk arrived - the rows join the open menu (under this heading) as soon as it is there
    const head = out[0];
    void loadVectorOps().then(() => {
      const add = vectorOps?.vectorOpItems(ids, plotId) ?? [];
      const m = useApp.getState().menu;
      const at = m ? m.items.indexOf(head) : -1;
      if (add.length && m && at >= 0) useApp.setState({ menu: { ...m, items: [...m.items.slice(0, at + 1), ...add, ...m.items.slice(at + 1)] } });
    }).catch(() => { /* again at the next menu */ });
  }
  if (ids.length === 2) {
    const [a, b] = ids, la = lab.get(a)!, lb = lab.get(b)!;
    out.push(...quatAngleItem(ids));
    for (const [op, swap] of TWO_OPS) {
      const text = twoLabel(op, la, lb, swap);
      out.push({ cmd: `sel-${op}${swap ? "-ba" : ""}`, label: text, run: go(() => makeOne(op, swap ? [b, a] : [a, b], fix(text), plotId)) });
    }
    out.push(...pairOpItems(a, b, plotId));   // ANC C4 / C5: delay and correlation, frequency response A -> B
  } else {
    const n = ids.length;
    const list = ids.map((id) => lab.get(id)!).join(", ");
    for (const [op, key] of MANY_OPS) {
      const sym = op === "norm" ? `‖${list}‖` : `${op === "rmsof" ? "rms" : op}(${list})`;
      out.push({ cmd: `sel-${op === "rmsof" ? "rms" : op}`, label: tr(key, { n }), run: go(() => makeOne(op, ids, sym.length <= 60 ? fix(sym) : undefined, plotId)) });
    }
    // the baseline: the first chosen, or any other one
    out.push({ cmd: "sel-difffrom", label: tr("mroDiffFrom"), run: () => {}, items: ids.map((base, i) => ({
      label: i === 0 ? tr("mroFirst", { b: lab.get(base)! }) : lab.get(base)!,
      run: go(() => {
        const others = ids.filter((x) => x !== base);
        return makePairs([{ pairs: others.map((x) => [x, base] as [string, string]), sides: [tr("mroEach"), lab.get(base)!],
          group: fix(`Δ ${lab.get(base)!}`), members: others.map((x) => fix(lab.get(x)!)) }], plotId);
      }),
    })) });
  }
  // the same signals from two or more recordings: the Pairs operation, preset (n = 1 is A − B above)
  const ac = acrossRecordings(ids, runs);
  if (ac && ac.names.length > 1) {
    const [A, ...rest] = ac.recs;
    const members = ac.names.map((nm) => fix(nm.replace(/\s*\[[^\]]*\]$/, "").trim()));
    if (ac.recs.length === 2) out.push({ cmd: "sel-pairs", label: tr("selPairs", { a: A.label, b: rest[0].label, n: ac.names.length }),
      run: go(() => makePairs([{ pairs: A.sigs.map((s, i) => [s, rest[0].sigs[i]] as [string, string]), sides: [A.label, rest[0].label],
        group: fix(`${A.label} − ${rest[0].label}`), members }], plotId)) });
    out.push({ cmd: "sel-diffrec", label: tr("mroDiffFromRec", { a: A.label, n: rest.length * ac.names.length }),
      run: go(() => makePairs(rest.map((R) => ({ pairs: R.sigs.map((s, i) => [s, A.sigs[i]] as [string, string]), sides: [R.label, A.label] as [string, string],
        group: fix(`${R.label} − ${A.label}`), members })), plotId)) });
  }
  out.push({ label: "", run: () => {}, sep: true });
  return room === undefined ? out
    : [...fitRows(out.slice(0, -1), Math.max(2, room), { cmd: "sel-ops", label: tr("mnMoreOps"), run: () => {} }), out[out.length - 1]];
}

/** The time base of a signal made by an operation on several signals, for its tooltip: the samples of the first one
 *  (svcore/analysis.py _held_base), and how the others were read. "" for anything else. */
export function gridNote(sigId: string, runs: RunInfo[], lang: Parameters<typeof translate>[0]): string {
  if (!sigId.startsWith("derived/")) return "";
  const s = runs.find((r) => r.format === "derived")?.signals.find((x) => x.id === sigId);
  if (!s?.sources || s.sources.length < 2 || !GRID_OPS.has(s.op ?? "")) return "";
  const ip = s.quality?.interpolated;
  return translate(lang, "mroGrid", { name: signalName(runs)(s.sources[0]) })
    + (ip ? ` ${translate(lang, ip.method === "nearest" ? "mroGridNearest" : "mroGridLinear")}` : "");
}
const GRID_OPS = new Set(["sub", "add", "mul", "div", "absdiff", "sum", "mean", "min", "max", "norm", "rmsof", "vector"]);
