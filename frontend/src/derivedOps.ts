/* Signals made in Create signals, managed where they are listed (owner, 2026-11-03: a made signal
   could be removed only in the Create panel). One place for both the signal list and the panel:
   delete (with what was made from it, asked first; one Undo puts all of it back), rename (the
   plots and the signals made from it follow). Changing how one is made: Create signals, filled in (fxActions.ts). */
import { api, type RunInfo } from "./api";
import { activeTab, plotNumber, signalName, useApp } from "./store";
import { translate } from "./i18n";
import { commitWithMade, inTurn, madeSettled, recipeOf, refreshMade } from "./madeHistory";
import { confirmAsk, prompt } from "./components/Overlays";
import { confirmTick } from "./confirmTick";
import { forgetMade, linkedTo, sayLinked, sayMade, type More } from "./madeMessage";
import { makeFor, openFor, sameElsewhere } from "./peers";
import type { Workspace } from "./store/model";

type Sig = RunInfo["signals"][number];
const tr = (k: Parameters<typeof translate>[1], v?: Record<string, string | number>) => translate(useApp.getState().lang, k, v);
/** DRV-1: a signal in a message - its short name and its file's tag. */
const named = (id: string) => signalName(useApp.getState().runs, id);
const madeSignals = (): Sig[] => useApp.getState().runs.find((r) => r.format === "derived")?.signals ?? [];

/** IV1: the signals a step on `s` names - {Name}: of its own file (on a made signal: another made signal),
 *  {@<run id>:Name}: of that file (as the backend reads them, app/store.py _ref_id). */
export function stepReads(s: Sig): string[] {
  const own = s.id.slice(0, s.id.indexOf("/"));
  return [...String(s.transform?.expr ?? "").matchAll(/\{([^{}]+)\}/g)].map(([, raw]) => {
    const tk = raw.trim(), at = tk.indexOf(":");
    return tk.startsWith("@") && at > 0 ? `${tk.slice(1, at)}/${tk.slice(at + 1)}` : `${own}/${tk}`;
  });
}

/** The chosen made signals and every one made from them - by its recipe or (IV1) by a step on it that names one - in
 *  the order they were made; `stepsOn`: a file's signals whose step names one of them (the signal stays, its step goes). */
export function dependentsOf(runs: RunInfo[], ids: string[]): { made: Sig[]; stepsOn: Sig[] } {
  const all = runs.find((r) => r.format === "derived")?.signals ?? [];
  const doomed = new Set(ids.filter((id) => id.startsWith("derived/")));
  const reads = (d: Sig) => [...(d.sources ?? []), ...stepReads(d)];
  for (let grew = true; grew;) {
    grew = false;
    for (const d of all) if (!doomed.has(d.id) && reads(d).some((x) => doomed.has(x))) { doomed.add(d.id); grew = true; }
  }
  const stepsOn = runs.filter((r) => r.format !== "derived").flatMap((r) => r.signals)
    .filter((x) => x.transform && stepReads(x).some((y) => doomed.has(y)));
  return { made: all.filter((d) => doomed.has(d.id)), stepsOn };
}
const withDependents = (ids: string[]): Sig[] => dependentsOf(useApp.getState().runs, ids).made;

/** Every reference to a signal in the workspace, wherever it is kept (plots, X, objects, lanes,
 *  groups...): a walk over the plain data, so a new place that keeps signal ids needs nothing here. */
function mapRefs(ws: Workspace, f: (id: string) => string | null): Workspace {
  const walk = (v: unknown): unknown => {
    if (typeof v === "string") return v.startsWith("derived/") ? f(v) ?? v : v;
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)]));
    return v;
  };
  return walk(ws) as Workspace;
}

/** NC2-G: "in plot 6" - where the new signal went, when there are several plots it could have gone to */
function whereDrawn(ids: string[]): string[] {
  const tab = activeTab(useApp.getState().ws), plots = tab.plots, at = plots.filter((p) => p.signals.some((s) => ids.includes(s.sig))).map((p) => plotNumber(tab, p));
  return plots.length > 1 && at.length === 1 ? [tr("dsInPlot", { n: at[0] })] : [];
}

/** "Made X" with an Undo that deletes what was just made and takes it out of the plots (a made signal lives on the server,
 *  so the workspace undo alone would leave it in the list). What the other files got is in the same message (madeMessage.ts). */
export function announceMade(ids: string[]) {
  const made = withDependents(ids);
  if (!made.length) return;
  const all = made.map((s) => s.id);
  sayMade(all, [made.length === 1 ? tr("dsMade", { name: named(made[0].id) }) : tr("dsMadeN", { n: made.length }), ...whereDrawn(all)],
    () => { void deleteMadeSignals(all, false, true); }, offered(all));
}
/** DRV-1 (owner, 2026-12-27: "now I want to apply it to the rest"): with Link operations off, made in the other files at a press. */
function offered(ids: string[]): More | undefined {
  const st = useApp.getState(), to = st.linkEdits ? [] : openFor(st.runs, ids);
  return to.length ? { files: to.length, run: () => { void makeFor(ids, to, linkedTo).then((n) => { if (n) sayLinked(ids); }); } } : undefined;
}

/** DRV-1 (5): the same made signals in the other files (their copies) and in how many files they are. */
const copiesOf = (ids: string[]) => sameElsewhere(useApp.getState().runs, ids.filter((id) => id.startsWith("derived/")));

/** Every made signal deleted: asked, by name and count (one press took 41 away, 2026-12-25); its Undo as of any other delete. */
export const deleteAllDerived = () => deleteMadeSignals(madeSignals().map((s) => s.id), true);

/** Delete made signals with what was made from them. DRV-1 (5): their copies in other files are offered, never taken by
 *  themselves - a box in the question, not ticked. `undo` (the message's Undo of what was just made): one press, so nothing is asked
 *  for the copies alone; the message that follows says they stay and offers them by the same rule. */
export async function deleteMadeSignals(ids: string[], all = false, undo = false) {
  const st = useApp.getState();
  let { made: doomed, stepsOn } = dependentsOf(st.runs, ids);
  if (!doomed.length) return;
  const extra = doomed.filter((d) => !ids.includes(d.id)), copies = all ? { ids: [], files: [] } : copiesOf(doomed.map((d) => d.id));
  const names = (xs: Sig[]) => xs.slice(0, 6).map((d) => `\u2068${named(d.id)}\u2069`).join(", ") + (xs.length > 6 ? "…" : "");
  const ask = [...(all ? [tr("dsDeleteAllAsk", { n: doomed.length, names: names(doomed) })] : []), ...(extra.length ? [tr("dsDeleteAlso", { n: extra.length, names: names(extra) })] : []),
    ...(stepsOn.length ? [tr("dsStepsAlso", { n: stepsOn.length, names: names(stepsOn) })] : [])];
  if (copies.ids.length && (ask.length || !undo)) {
    const every = dependentsOf(st.runs, [...ids, ...copies.ids]), one = new Set([...doomed.map((d) => d.id), ...copies.ids]);
    const more = every.made.filter((d) => !one.has(d.id)), steps = every.stepsOn.filter((x) => !stepsOn.includes(x));
    const note = [...(more.length ? [tr("dsDeleteAlso", { n: more.length, names: names(more) })] : []), ...(steps.length ? [tr("dsStepsAlso", { n: steps.length, names: names(steps) })] : [])].join("\n");
    const got = await confirmTick(tr("dsDeleteTitle"), [tr("dsDeleteThese", { names: names(doomed.filter((d) => ids.includes(d.id))) }), ...ask].join("\n"), tr("dsDeleteN", { n: doomed.length }),
      { label: tr(copies.files.length === 1 ? "dsInOther" : "dsInOthers", { n: copies.files.length }), okLabel: tr("dsDeleteN", { n: every.made.length }), ...(note ? { note } : {}) });
    if (got === null) return;
    if (got) ({ made: doomed, stepsOn } = every);
  } else if (ask.length && !(await confirmAsk(tr("dsDeleteTitle"), ask.join("\n"), tr("dsDeleteN", { n: doomed.length }), true))) return;
  const gone = new Set(doomed.map((d) => d.id));
  forgetMade(gone);
  const first = named(doomed[0].id);                       // (read before it is gone)
  const items = doomed.map(recipeOf), order = madeSignals().map((s) => s.name);
  // IV1: back with them - their own steps, and the steps on a file's signals that name them (removed below)
  const edits = Object.fromEntries([...doomed, ...stepsOn].filter((s) => s.transform).map((s) => [s.id, s.transform!]));
  const remove = async () => {
    if (stepsOn.length) await api.setTransformSpecs(Object.fromEntries(stepsOn.map((s) => [s.id, null]))).catch(() => {});
    for (const s of [...doomed].reverse()) await api.deleteDerived(s.name).catch(() => {});   // the last made first
    await refreshMade();
  };
  const back = async () => {
    await api.restoreDerived(items, order);
    if (Object.keys(edits).length) await api.setTransformSpecs(edits);
    await refreshMade();
  };
  commitWithMade((ws) => {
    for (const t of ws.tabs) {
      t.sharedStates = (t.sharedStates ?? []).filter((id) => !gone.has(id));
      for (const p of t.plots) {
        p.signals = p.signals.filter((s) => !gone.has(s.sig));
        if (p.xSignal && gone.has(p.xSignal)) p.xSignal = null;
        // (an object keeps its place without the angle that went: a name left behind would bring the signal back)
        p.objects = (p.objects ?? []).filter((o) => !gone.has(o.lat) && !gone.has(o.lon))
          .map((o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, typeof v === "string" && gone.has(v) ? null : v])) as unknown as typeof o);
      }
    }
    ws.globalStates = (ws.globalStates ?? []).filter((id) => !gone.has(id));
    ws.sigGroups = (ws.sigGroups ?? []).map((g) => ({ ...g, sigs: g.sigs.filter((id) => !gone.has(id)) }));
    return ws;
  }, { back, again: remove });
  useApp.setState({ listSel: useApp.getState().listSel.filter((id) => !gone.has(id)) });
  await inTurn(remove);
  // (an Undo is one press: what stays in the other files is said, and offered)
  const stay = undo ? copies.ids.filter((id) => !gone.has(id)) : [], said = all ? tr("derivedAllDeleted", { n: doomed.length }) : doomed.length === 1 ? tr("dsDeletedOne", { name: first }) : tr("dsDeletedN", { n: doomed.length });
  st.toast({ kind: "info", undoesWs: true,
    text: stay.length ? `${said} ${tr(copies.files.length === 1 ? "dsStaysOne" : "dsStays", { n: copies.files.length })}` : said,
    ...(stay.length ? { ms: 15000, action2: { label: tr(copies.files.length === 1 ? "dsDeleteThere" : "dsDeleteThereN", { n: copies.files.length }), run: () => { void deleteMadeSignals(stay, false, true); } } } : {}),
    action: { label: tr("undo"), run: async () => { useApp.getState().undo(); await madeSettled(); } } });
}

export async function renameMadeSignal(id: string) {
  const s = madeSignals().find((x) => x.id === id);
  if (!s) return;
  const v = await prompt(tr("dsRename"), tr("dsRenameLabel"), s.name);
  if (v === null || !v.trim() || v.trim() === s.name) return;
  try {
    const r = await api.renameDerived(s.name, v.trim());
    const st = useApp.getState(), name = r.id.slice("derived/".length);
    commitWithMade((ws) => mapRefs(ws, (x) => (x === id ? r.id : null)), {
      back: async () => refreshMade((await api.renameDerived(name, s.name)).runs), again: async () => refreshMade((await api.renameDerived(s.name, name)).runs) });
    useApp.setState({ listSel: st.listSel.map((x) => (x === id ? r.id : x)) });
    await refreshMade(r.runs);
  } catch (e) { useApp.getState().toast({ kind: "error", text: (e as Error).message }); }
}

