/* IV4 (owner, 2026-12-17): "Links act on work" - Link plots / Link operations do the same on the TICKED files only
   (ws.linkSet: recording ids; absent = every open file). peersOf, linkMade (new signals), withEditPeers (edits) and the
   time axis's linked files ask inLinkSet. A file that comes into the set - opened, ticked, added to a joined
   recording - while the plots show signals it also has, is offered them (Add / Always; *Always* is a setting): the
   existing *Copy the work* in overlay mode (sameWork.ts), so its edits and made signals come too, one Undo. The
   analyses keep their own file selectors: nothing here changes them. */
import type { RunInfo } from "./api";
import { translate } from "./i18n";
import type { Workspace } from "./store/model";
import { useApp } from "./store/state";
import { listRecordings, recordingOf } from "./recordings";

/** Is this run (a file, a joined recording or one of its files) in the link set? Absent set: every file is. */
export function inLinkSet(runs: RunInfo[], set: string[] | undefined, runId: string): boolean {
  if (!set) return true;
  if (set.includes(runId)) return true;
  const rec = recordingOf(runs, runId);
  if (rec && set.includes(rec)) return true;
  const g = runs.find((r) => r.id === (rec ?? runId));
  return g?.format === "group" && (g.group?.members ?? []).some((m) => set.includes(m));     // joined after it was ticked
}
/** The same, with the app's own runs and workspace. */
export const linked = (runId: string) => { const st = useApp.getState(); return inLinkSet(st.runs, st.ws.linkSet, runId); };

/** The recordings ticked now (every one when the set is absent). */
export function linkedRecordings(runs: RunInfo[], ws: Workspace): string[] {
  return listRecordings(runs).filter((r) => inLinkSet(runs, ws.linkSet, r.id)).map((r) => r.id);
}

/** Set the link set (one Undo); every recording ticked = absent (new files then link by themselves, as before). The
 *  recordings that came into it are offered the plots' signals. */
export function setLinkSet(ids: string[]) {
  const st = useApp.getState();
  const all = listRecordings(st.runs).map((r) => r.id);
  const before = linkedRecordings(st.runs, st.ws);
  const every = all.every((id) => ids.includes(id));
  st.commit((ws) => { if (every) delete ws.linkSet; else ws.linkSet = all.filter((id) => ids.includes(id)); return ws; });
  for (const id of ids) if (!before.includes(id)) void offerNewFile(id);
}

/** The list to tick (Linked files…): every recording, the ticked ones checked. */
export function chooseLinkSet() {
  const st = useApp.getState();
  const tr = (k: Parameters<typeof translate>[1]) => translate(st.lang, k);
  useApp.setState({ pickFiles: { title: tr("lsTitle"), lead: tr("lsLead"), ok: tr("lsApply"), min: 0,
    items: listRecordings(st.runs).map((r) => ({ id: r.id, label: `${r.tag ? `${r.tag} · ` : ""}${r.label}` })),
    checked: linkedRecordings(st.runs, st.ws), run: setLinkSet } });
}

/** The data lines of another linked recording in the plots whose names the file `to` has too, by the file they come
 *  from: the file with the most is the one whose work is copied (its made signals come with it). */
export function plotsFor(runs: RunInfo[], ws: Workspace, to: string): { from: string; n: number } | null {
  const toRec = recordingOf(runs, to);
  const names = new Set(runs.find((r) => r.id === to)?.signals.map((s) => s.name) ?? []);
  const count = new Map<string, Set<string>>();
  for (const t of ws.tabs) for (const p of t.plots) for (const s of p.signals) {
    const rid = s.sig.slice(0, s.sig.indexOf("/")), name = s.sig.slice(s.sig.indexOf("/") + 1);
    if (rid === "derived" || recordingOf(runs, rid) === toRec || !names.has(name) || !inLinkSet(runs, ws.linkSet, rid)) continue;
    if (p.signals.some((x) => x.sig === `${to}/${name}`)) continue;            // there already
    count.set(rid, (count.get(rid) ?? new Set()).add(name));
  }
  let best: { from: string; n: number } | null = null;
  for (const [from, set] of count) if (!best || set.size > best.n) best = { from, n: set.size };
  return best;
}

/** A file came into the link set (opened, ticked, joined): with Link plots on and plots showing signals it has, offer
 *  them (Add / Always) - or add them at once when *Always* is set. */
export async function offerNewFile(to: string) {
  const st = useApp.getState();
  if (!st.linkRuns) return;
  const fileIds = st.runs.find((r) => r.id === to)?.format === "group" ? st.runs.find((r) => r.id === to)!.group!.members : [to];
  for (const f of fileIds) {
    const hit = plotsFor(st.runs, st.ws, f);
    if (!hit) continue;
    const L = st.lang;
    const name = st.runs.find((r) => r.id === f)?.name ?? f;
    // outside an explicit link set: nothing is done unasked, but the user is told why and links it with one click
    if (!inLinkSet(st.runs, st.ws.linkSet, f)) {
      st.toast({ kind: "info", key: `ls-new-${f}`, ms: 20000, text: translate(L, "lsNotLinked", { n: hit.n, name }),
        action: { label: translate(L, "lsLinkAdd", { n: hit.n }), run: () => { void linkAndAdd(hit.from, f); } } });
      continue;
    }
    if (st.addNewFiles) { await addToPlots(hit.from, f); continue; }
    st.toast({ kind: "info", key: `ls-new-${f}`, ms: 20000, text: translate(L, "lsNewOffer", { n: hit.n, name }),
      action: { label: translate(L, "lsAdd"), run: () => { void addToPlots(hit.from, f); } },
      action2: { label: translate(L, "lsAlways"), run: () => { useApp.setState({ addNewFiles: true }); void addToPlots(hit.from, f); } } });
  }
}

/** The plots' signals of `from` for `to` too: Copy the work in overlay mode (its edits and made signals come with them). */
async function addToPlots(from: string, to: string): Promise<boolean> {
  const { copyWork } = await import("./sameWork");
  try {
    const r = await copyWork(from, { run: to }, { edits: true, derived: true, plots: "overlay" });
    if (r) useApp.getState().toast({ kind: "info", key: `ls-new-${to}`, text: translate(useApp.getState().lang, "lsAdded", { n: r.plots }) });
    return !!r;
  } catch (e) {
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
    return false;
  }
}

/** *Link it and add its N signals*: the file (its recording) into the link set and the plots' signals for it - one Undo. */
export async function linkAndAdd(from: string, to: string) {
  const rev = useApp.getState().wsRev;
  await addToPlots(from, to);
  const st = useApp.getState();
  const rec = recordingOf(st.runs, to) ?? to;
  st.commit((ws) => { if (ws.linkSet && !ws.linkSet.includes(rec)) ws.linkSet = [...ws.linkSet, rec]; return ws; },
    { join: st.wsRev !== rev });                                    // with the plots' step when there was one
}
