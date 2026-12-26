/* NC2-B: Undo and Redo for made signals. A made signal lives on the server, the plots in the workspace: Undo of a delete
   gave the chip back over an empty plot - its signal was gone for good, and one more Undo left a second ghost. A step of
   the history that deleted or renamed made signals carries how to take it back there and how to do it again; and after any
   step, a made signal the workspace shows and the server does not have is made again from its last known recipe.
   One queue: two quick presses of Ctrl+Z are done one after the other. */
import { api, type RunInfo, type SignalTransform } from "./api";
import { useApp } from "./store";
import { wsSteps } from "./store/slices/workspace";
import type { Workspace } from "./store/model";

type Sig = RunInfo["signals"][number];
interface Step { back: () => Promise<unknown>; again: () => Promise<unknown> }
const steps = new WeakMap<Workspace, Step>();
/** the last recipe of every made signal seen: id -> how it is made */
const known = new Map<string, Sig>();

let queue: Promise<unknown> = Promise.resolve();
/** Server work on made signals, in the order asked. */
export function inTurn<T>(f: () => Promise<T>): Promise<T> {
  const p = queue.then(f, f);
  queue = p.catch(() => undefined);
  return p;
}
export const madeSettled = (): Promise<unknown> => queue;

/** A change of the workspace that goes with one on the server; a history step even when no plot shows the signal. */
export function commitWithMade(fn: (ws: Workspace) => Workspace, step: Step) {
  useApp.getState().commit(fn, { force: true });
  steps.set(useApp.getState().ws, step);
}

const madeNow = () => useApp.getState().runs.find((r) => r.format === "derived")?.signals ?? [];
export const refreshMade = async (runs?: RunInfo[]) =>
  useApp.setState({ runs: runs ?? await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1 });
export const recipeOf = (s: Sig) => ({ name: s.name, op: s.op!, sources: s.sources!, params: s.params });

/** The made signals the workspace shows. */
function shown(ws: Workspace): Set<string> {
  const out = new Set<string>();
  const put = (x: unknown) => { if (typeof x === "string" && x.startsWith("derived/")) out.add(x); };
  for (const t of ws.tabs) {
    (t.sharedStates ?? []).forEach(put);
    for (const p of t.plots) { p.signals.forEach((s) => put(s.sig)); put(p.xSignal); (p.objects ?? []).forEach((o) => Object.values(o).forEach(put)); }
  }
  (ws.globalStates ?? []).forEach(put);
  return out;
}
/** What the workspace shows and the server lost, made again with what it is made from. */
async function bringMissing() {
  const st = useApp.getState();
  const have = new Set(madeNow().map((s) => s.id)), files = new Set(st.runs.map((r) => r.id)), need: Sig[] = [];
  const visit = (id: string, depth = 0) => {
    const s = known.get(id);
    if (have.has(id) || !s || depth > 20 || need.some((x) => x.id === id)) return;
    (s.sources ?? []).filter((x) => x.startsWith("derived/")).forEach((x) => visit(x, depth + 1));
    if ((s.sources ?? []).every((x) => x.startsWith("derived/") || files.has(x.slice(0, x.indexOf("/"))))) need.push(s);
  };
  shown(st.ws).forEach((id) => visit(id));
  if (!need.length) return;
  await api.restoreDerived(need.map(recipeOf));
  const edits: Record<string, SignalTransform> = Object.fromEntries(need.filter((s) => s.transform).map((s) => [s.id, s.transform!]));
  if (Object.keys(edits).length) await api.setTransformSpecs(edits);
  await refreshMade();
}

useApp.subscribe?.((s, p) => {                    // (?.: a test may stand in for the store)
  if (s.runs === p.runs) return;
  for (const x of s.runs.find((r) => r.format === "derived")?.signals ?? []) if (x.op && x.sources?.length) known.set(x.id, x);
});
wsSteps.moved = (from, to, undo) => {
  const step = undo ? steps.get(from)?.back : steps.get(to)?.again;
  if (step) void inTurn(step).catch((e) => useApp.getState().toast({ kind: "error", text: (e as Error).message }));
  void inTurn(bringMissing).catch(() => undefined);
};
