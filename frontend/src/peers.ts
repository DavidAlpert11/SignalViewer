/* Q87: "the same signal in another file" - one definition for everything that links files:
   - a data signal's peer is the signal with the same name in another open data file;
   - a derived signal's peer is a derived signal made by the same operation with the same parameters
     from the peers of its sources, all in one other file (derivative(Speed) of run_a <-> of run_b).
   Used by Link plots (add / remove in every file), Link operations (an edit or a new signal made on
   one file is made on the others) and Add a run with the same work. */
import { api, type RunInfo, type SignalInfo, type SignalTransform } from "./api";
import { translate } from "./i18n";
import type { PlotSignal, Workspace } from "./store/model";
import { colorLines, newPlotSignal, sameSignalKey } from "./store/selectors";
import { useApp } from "./store/state";
import { copyBase, listRecordings, pinnedOf, recordingOf, type Recording } from "./recordings";
import { inLinkSet } from "./linkSet";
import { hasRule } from "./operations";
import { linkBegins, linkedTo, MADE_KEY, sayLinked } from "./madeMessage";

export const DERIVED = "derived";
const runOf = (id: string) => id.slice(0, id.indexOf("/"));
const nameOf = (id: string) => id.slice(id.indexOf("/") + 1);
const dataRuns = (runs: RunInfo[]) => runs.filter((r) => r.format !== DERIVED);
const derivedRun = (runs: RunInfo[]) => runs.find((r) => r.format === DERIVED);
const sigOf = (runs: RunInfo[], id: string): SignalInfo | undefined => runs.find((r) => r.id === runOf(id))?.signals.find((s) => s.id === id);

// The parameters the backend writes into every NEW recipe when they are not given (app/store.py
// add_derived): C3 `nan`, C2b `hold`, 26.A3 `sampling`, `holes`. A request without them and the stored recipe
// with them are the same signal (Link operations, "the same again" reusing a signal).
const under = (op: string | undefined, rule: string) => (op === "expr" ? rule !== "sampling" : hasRule(op, rule));     // (a formula is no card's)
const withDefaults = (op: string | undefined, p: Record<string, unknown>): Record<string, unknown> => ({
  holes: true,
  ...(under(op, "nan") ? { nan: "propagate" } : {}),
  ...(under(op, "hold") ? { hold: true } : {}),
  ...(under(op, "sampling") ? { sampling: "time" } : {}),
  ...p,
});

/** a derived signal's identity apart from its sources: the operation and its parameters (not the label) */
const opKey = (op?: string, params?: Record<string, unknown>, ignore: string[] = []) => {
  const { text: _text, ...all } = withDefaults(op, params ?? {});
  const rest = Object.fromEntries(Object.entries(all).filter(([k]) => !ignore.includes(k)));
  return `${op}|${JSON.stringify(Object.keys(rest).sort().map((k) => [k, rest[k]]))}`;
};

/** The data file a signal comes from (a derived signal: the one file all its sources come from), or null. */
export function homeRun(runs: RunInfo[], id: string, depth = 0): string | null {
  if (runOf(id) !== DERIVED) return runOf(id);
  const s = sigOf(runs, id);
  if (!s?.sources?.length || depth > 20) return null;
  const pin = pinnedOf(s);
  const free = s.sources.filter((_x, i) => !pin.has(i));                 // the pinned ones say nothing
  if (!free.length) return null;
  const homes = new Set(free.map((x) => homeRun(runs, x, depth + 1)));
  return homes.size === 1 ? [...homes][0] : null;
}

/** The derived signal made by `op` / `params` from exactly `sources`, if there is one. `ignore`: parameters
 *  that do not change the values (L8: a relation's "group" - its name - so the same choice is reused). */
export function findDerived(runs: RunInfo[], op: string, params: Record<string, unknown> | undefined, sources: string[], ignore: string[] = []): string | null {
  // what the backend writes of itself into a new recipe (an angle's turn, a rate's hour: _angles_of) is no difference where the
  // request did not speak of it: the same signal was made again
  const quiet = [...ignore, ...["angle", "wrap", "per"].filter((x) => params?.[x] === undefined)];
  const k = opKey(op, params, quiet);
  const hit = derivedRun(runs)?.signals.find((s) => opKey(s.op, s.params, quiet) === k
    && s.sources?.length === sources.length && s.sources.every((x, i) => x === sources[i]));
  return hit?.id ?? null;
}

/** `id` (of one file) in the file `to`: the same name, or the peer derived signal; null when there is none. */
export function mapTo(runs: RunInfo[], id: string, to: string, depth = 0): string | null {
  if (runOf(id) !== DERIVED) {
    const name = nameOf(id);
    return runs.find((r) => r.id === to)?.signals.some((s) => s.name === name) ? `${to}/${name}` : null;
  }
  const s = sigOf(runs, id);
  if (!s?.sources || !s.op || depth > 20) return null;
  const pin = pinnedOf(s);
  const src = s.sources.map((x, i) => (pin.has(i) ? x : mapTo(runs, x, to, depth + 1)));
  return src.every(Boolean) ? findDerived(runs, s.op, s.params, src as string[]) : null;
}

/** The same signal in every OTHER open data file that has it - IV4: of the link set only (linkSet.ts), and none when
 *  its own file is outside the set. Used by the links alone (Add the same signal from ▸ is sameIn's, any recording). */
export function peersOf(runs: RunInfo[], id: string): string[] {
  const home = homeRun(runs, id);
  const set = useApp.getState().ws.linkSet;
  if (!home || !inLinkSet(runs, set, home)) return [];
  return dataRuns(runs).filter((r) => r.id !== home && inLinkSet(runs, set, r.id)).map((r) => mapTo(runs, id, r.id)).filter((x): x is string => !!x && x !== id);
}

/** Link operations: the signals to edit = these plus their peers (IV1: a derived signal's too - its copies). */
export function withEditPeers(ids: string[]): string[] {
  const st = useApp.getState();
  if (!st.linkEdits) return ids;
  return Array.from(new Set(ids.flatMap((id) => [id, ...peersOf(st.runs, id)])));
}

/** How many more signals a linked edit of `ids` reaches (for the dialogs' note). */
export const linkedExtra = (ids: string[]) => withEditPeers(ids).length - new Set(ids).size;

/** The stored name of a derived signal's copy for another file: "name (run_b)" - the file's name replaces another
 *  file's when the name already ends with one (a copy of a copy). IV3: what a person reads is the label
 *  (derivedLabel.ts: the name without the file, then the recording's tag); this name stays for formulas and sessions. */
export function peerName(runs: RunInfo[], name: string, to: string): string {
  return `${copyBase(runs, name)} (${runs.find((r) => r.id === to)?.name ?? to})`;
}

/** Make the derived signal `id` again in file `to` (its derived sources first), unless it exists.
 *  `made` maps an original derived id to its copy (filled as it goes). Returns the copy, or null when
 *  `to` lacks a source. */
export async function copyDerived(id: string, to: string, made: Map<string, string> = new Map(), depth = 0): Promise<string | null> {
  if (runOf(id) !== DERIVED) return mapTo(useApp.getState().runs, id, to);
  if (made.has(id)) return made.get(id)!;
  const runs = useApp.getState().runs;
  const s = sigOf(runs, id);
  if (!s?.sources || !s.op || depth > 20) return null;
  const src: string[] = [];
  const pin = pinnedOf(s);
  for (const [i, x] of s.sources.entries()) {
    if (pin.has(i)) { src.push(x); continue; }                            // kept: that file's, whatever the copy
    const m = runOf(x) === DERIVED ? await copyDerived(x, to, made, depth + 1) : mapTo(useApp.getState().runs, x, to);
    if (!m) return null;
    src.push(m);
  }
  const now = useApp.getState().runs;
  const have = findDerived(now, s.op, s.params, src);
  if (have) { made.set(id, have); return have; }
  const r = await api.createDerived(s.op, src, s.params ?? {}, peerName(now, s.name, to));
  useApp.setState({ runs: r.runs });
  // IV1: its edit in place (steps on top of the recipe) too - the copy is the same signal for that file
  if (s.transform) useApp.setState({ runs: (await api.setTransformSpecs({ [r.id]: s.transform })).runs });
  made.set(id, r.id);
  return r.id;
}

/** Link operations: a new derived signal `id` is made for every other file too. With Link plots
 *  the copies join every plot the original is in. Returns how many were made (said in "Made X": madeMessage.ts);
 *  `announce: false` leaves the message to the caller (one for a whole batch - see linkMade). */
export async function linkNewDerived(id: string, announce = true): Promise<number> {
  return linkMade([id], announce);
}

/** IV3: Link operations for signals made together (a quick operation's result, a vector's components): each made for
 *  every other file, the copies into the plots beside their originals as ONE Undo step, one message. */
export async function linkMade(ids: string[], announce = true): Promise<number> {
  const st = useApp.getState();
  linkBegins(ids);
  if (!st.linkEdits) return 0;
  const set = st.ws.linkSet;                                         // IV4: the ticked files only, from a ticked one
  const n = await makeFor(ids.filter((id) => { const h = homeRun(st.runs, id); return !!h && inLinkSet(st.runs, set, h); }),
    listRecordings(st.runs).filter((r) => inLinkSet(st.runs, set, r.id)).map((r) => r.id), false, linkedTo);
  if (announce && n) sayLinked(ids);
  return n;
}

/** IV3: make the derived signals `ids` again for the recordings `to` (Make also for ▸, Link operations; a joined
 *  recording is one target - its own run, never its files one by one): those a recording lacks,
 *  made there (copyDerived: their derived sources too); with Link plots the copies join the plots of their originals
 *  (one Undo). Returns how many were made. */
export async function makeFor(ids: string[], to: string[], announce = true, each?: (id: string, to: string) => void): Promise<number> {
  const beside = new Map<string, string[]>();
  let n = 0;
  try {
    for (const id of ids) {
      const home = homeRun(useApp.getState().runs, id);
      if (!home) continue;
      const homeRec = recordingOf(useApp.getState().runs, home);
      for (const rid of to) {
        if (recordingOf(useApp.getState().runs, rid) === homeRec || mapTo(useApp.getState().runs, id, rid)) continue;   // its own, or there already
        const c = await copyDerived(id, rid);
        if (c) { beside.set(id, [...(beside.get(id) ?? []), c]); n++; each?.(id, rid); }
      }
    }
  } catch (e) {
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
  }
  if (beside.size && useApp.getState().linkRuns) addBeside(beside);
  if (announce) announceLinked(n);
  return n;
}

/** IV3: the recordings a made signal can be made for (Make also for ▸): every other one, with whether it is there
 *  already and whether that recording has its sources. */
export function alsoTargets(runs: RunInfo[], id: string): { rec: Recording; has: boolean; can: boolean }[] {
  const home = homeRun(runs, id);
  if (!home) return [];
  const homeRec = recordingOf(runs, home);
  return listRecordings(runs).filter((r) => r.id !== homeRec)
    .map((rec) => { const has = !!mapTo(runs, id, rec.id); return { rec, has, can: has || canMake(runs, id, rec.id) }; });
}
/** DRV-1: the other files made signals can be made for: each with whether one of them is missing there and can be made. */
export interface OtherFile { rec: Recording; need: boolean; can: boolean }
export function otherFiles(runs: RunInfo[], ids: string[]): OtherFile[] {
  const out = new Map<string, OtherFile>();
  for (const id of ids) for (const x of alsoTargets(runs, id)) {
    const e = out.get(x.rec.id) ?? { rec: x.rec, need: false, can: false };
    if (!x.has) { e.need = true; e.can ||= x.can; }
    out.set(x.rec.id, e);
  }
  return [...out.values()];
}
/** The files where these can be made and are not yet. */
export const openFor = (runs: RunInfo[], ids: string[]): string[] => otherFiles(runs, ids).filter((x) => x.need && x.can).map((x) => x.rec.id);

/** DRV-1: a change on a signal itself, for the same signal of another file: could it be made there - every {Name} it reads is in that file
 *  (on a made signal {Name} is another made one, of this file: never carried). */
export function canCarry(runs: RunInfo[], tf: SignalTransform | null | undefined, to: string): boolean {
  const own = runOf(to);
  return [...String(tf?.expr ?? "").matchAll(/\{([^{}]+)\}/g)].every(([, x]) => x.trim().startsWith("@") || own !== DERIVED && !!sigOf(runs, `${own}/${x.trim()}`));
}
/** The same signals in every other recording (the made ones: their copies), where `ok`, and in how many files; those of `ids` left out. */
export function sameElsewhere(runs: RunInfo[], ids: string[], ok: (there: SignalInfo, of: string) => boolean = () => true): { ids: string[]; files: string[]; of: Map<string, string> } {
  const of = new Map<string, string>(), files = new Set<string>();
  for (const id of ids) for (const x of alsoTargets(runs, id)) {
    const there = x.has ? mapTo(runs, id, x.rec.id) : null, s = there && !ids.includes(there) && !of.has(there) ? sigOf(runs, there) : undefined;
    if (s && ok(s, id)) { of.set(s.id, id); files.add(x.rec.id); }
  }
  return { ids: [...of.keys()], files: [...files], of };
}

/** Could `id` be made in file `to`: every free source there, a derived one made there or makeable. */
function canMake(runs: RunInfo[], id: string, to: string, depth = 0): boolean {
  if (runOf(id) !== DERIVED) return !!mapTo(runs, id, to);
  const s = sigOf(runs, id);
  if (!s?.sources || !s.op || depth > 20) return false;
  const pin = pinnedOf(s);
  return s.sources.every((x, i) => pin.has(i) || !!mapTo(runs, x, to) || canMake(runs, x, to, depth + 1));
}

/** IV3: a made signal with the signals made together with it (a vector's components: one group of one file) - what
 *  Make also for makes, so a file gets the whole result. */
export function madeTogether(runs: RunInfo[], id: string): string[] {
  const s = sigOf(runs, id);
  const g = typeof s?.params?.group === "string" ? s.params.group : "";
  if (!g) return [id];
  const home = homeRun(runs, id);
  return (derivedRun(runs)?.signals ?? []).filter((x) => x.params?.group === g && homeRun(runs, x.id) === home).map((x) => x.id);
}

export function announceLinked(n: number) {
  if (n) useApp.getState().toast({ kind: "info", key: MADE_KEY, text: translate(useApp.getState().lang, "linkedMade", { n }) });
}

/** Put each map entry's copies into every plot that shows its original (one undo step). */
function addBeside(copies: Map<string, string[]>) {
  const st = useApp.getState();
  const shown = (sig: string) => st.ws.tabs.some((t) => t.plots.some((p) => p.signals.some((s) => s.sig === sig)));
  if (![...copies.keys()].some(shown)) return;
  st.commit((ws) => {
    for (const t of ws.tabs) for (const p of t.plots) {
      let changed = false;
      for (const [beside, ids] of copies) {
        const src = p.signals.find((s) => s.sig === beside);
        if (!src) continue;
        for (const id of ids) if (!p.signals.some((s) => s.sig === id)) { p.signals.push(newSignalLike(src, id, ws)); changed = true; }
      }
      if (changed) colorLines(p, useApp.getState().runs, ws);
    }
    return ws;
  });
}

// the copy keeps how the original is drawn (width, axis, state lane...) but gets its own colour (MR1: the colour rule's -
// call colorLines on the plot after adding it)
export function newSignalLike(src: PlotSignal, id: string, ws: Workspace): PlotSignal {
  const fresh = newPlotSignal(id, ws);
  const { colorSet: _c, autoStyle: _a, ...look } = src;
  return { ...look, sig: id, color: fresh.color, label: undefined };
}

/** Q91: signals made from `from` together with another file whose intent is not recorded (made
 *  before 1.13, or a formula whose names fell in two files): no file of their own, but a source -
 *  not pinned - of `from`. Copy the work asks about each of them. */
export function crossFileOf(runs: RunInfo[], from: string): SignalInfo[] {
  return (derivedRun(runs)?.signals ?? []).filter((d) => {
    if (homeRun(runs, d.id) !== null || !d.sources) return false;
    const pin = pinnedOf(d);
    return d.sources.some((x, i) => !pin.has(i) && homeRun(runs, x) === from);
  });
}

/** ANB F13: `id` in the recording `rec` - its peer (the same name; a derived signal's peer: peersOf's rule), else the
 *  signal there with the same name apart from its unit (sameSignalKey: "Roll" for "Roll [deg]"); null when it has none. */
export function sameIn(runs: RunInfo[], id: string, rec: Recording): string | null {
  for (const rid of rec.runIds) { const m = mapTo(runs, id, rid); if (m) return m; }
  if (runOf(id) === DERIVED) return null;
  const key = sameSignalKey(id);
  for (const rid of rec.runIds) {
    const hit = runs.find((r) => r.id === rid)?.signals.find((x) => sameSignalKey(x.id) === key);
    if (hit) return hit.id;
  }
  return null;
}

/** ANB F13: *Add the same signal from ▸* - each other open recording that has at least one of `ids`, with the pairs
 *  [line, the same signal there] it would add (lines already of that recording, or already in `have`, are left out). */
export function sameFrom(runs: RunInfo[], ids: string[], have: string[] = []): { rec: Recording; pairs: [string, string][] }[] {
  return listRecordings(runs).map((rec) => ({ rec, pairs: ids.flatMap((id): [string, string][] => {
    const home = homeRun(runs, id);
    if (home && recordingOf(runs, home) === rec.id) return [];
    const m = sameIn(runs, id, rec);
    return m && m !== id && !have.includes(m) ? [[id, m]] : [];
  }) })).filter((x) => x.pairs.length);
}
