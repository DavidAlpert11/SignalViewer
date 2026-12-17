/* RG3 (owner, 2026-12-16): several files that are really one recording - a simulation written as one file per part
   (the 6-DOF, the navigation, the control...) - joined into one. The groups live in the workspace (Undo, sessions:
   ws.recordingGroups); the backend makes each a recording whose signals are its files' (no copy) and is told the
   whole list whenever it changes (PUT /api/groups is idempotent - Undo, Redo and a restored session are one path).
   After files open, the ones that look like one recording are offered (never joined by themselves). */
import { api, type RunInfo } from "./api";
import { colorLinesQuietly, useApp } from "./store";
import type { RecordingGroup } from "./store/model";
import { translate } from "./i18n";
import { forgetRuns } from "./runGone";
import { joinName } from "./recordings";
import { offerNewFile } from "./linkSet";
import { openWhereTheyParted } from "./compareRuns";

let started = false;
let sent: string | null = null;

const listOf = () => (useApp.getState().ws.recordingGroups ?? []).map((g) => ({ id: g.id, name: g.name, members: g.members }));

/** Tell the backend the workspace's groups now (and take the runs it answers). */
export async function pushGroups(force = false): Promise<RunInfo[] | null> {
  const list = listOf();
  const key = JSON.stringify(list);
  if (key === sent && !force) return null;
  sent = key;
  try {
    const r = await api.putGroups(list);
    if (sent === key) {
      const before = new Set(useApp.getState().runs.map((x) => x.id));
      const now = new Set(r.runs.map((x) => x.id));
      forgetRuns([...before].filter((x) => !now.has(x)));
      useApp.setState({ runs: r.runs, dataVersion: useApp.getState().dataVersion + 1 });
    }
    return r.runs;
  } catch { sent = null; return null; /* the server is busy: sent again on the next change */ }
}

let queue: Promise<unknown> = Promise.resolve();
/** The last join / split asked for (true: the groups changed) - what a caller awaits before it reads the workspace. */
export let joined: Promise<boolean> = Promise.resolve(false);

/** FX2: the groups changed by the user (join, split), as LY4 moves a recording: the backend first - it renumbers the
 *  recordings (store._renumber: A, B, C in the palette's colours 1, 2, 3) - then ONE commit with the groups and every
 *  tab's plots recoloured by the rule (a colour chosen by hand stays, keepsColour). One Undo brings back the files,
 *  their tags and the lines' colours together (Undo / Redo restore the workspace and watchGroups tells the backend).
 *  Changes run one after another, each on the groups the one before left. True when the groups changed. */
function changeGroups(edit: (groups: RecordingGroup[]) => RecordingGroup[]): Promise<boolean> {
  const step = queue.then(async () => {
    const groups = edit(useApp.getState().ws.recordingGroups ?? []);
    const list = groups.map((g) => ({ id: g.id, name: g.name, members: g.members }));
    const key = JSON.stringify(list);
    if (key === JSON.stringify(listOf())) return false;
    sent = key;                                        // the commit below is not sent again by watchGroups
    let runs: RunInfo[];
    try { runs = (await api.putGroups(list)).runs; } catch (e) {
      sent = null;
      useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
      return false;
    }
    const now = new Set(runs.map((x) => x.id));
    forgetRuns(useApp.getState().runs.map((x) => x.id).filter((x) => !now.has(x)));
    useApp.setState({ runs, dataVersion: useApp.getState().dataVersion + 1 });
    useApp.getState().commit((ws) => {
      ws.recordingGroups = groups.length ? groups : undefined;
      // silently: the join / split is the user's own act (a plot whose two files became one recording is coloured by
      // signal again - no "the plot now colours by..." notice beside the join's)
      for (const t of ws.tabs) for (const p of t.plots) colorLinesQuietly(p, runs, ws);
      return ws;
    });
    return true;
  });
  queue = step.catch(() => false);
  return step;
}

/** Keep the backend's groups equal to the workspace's (the first call starts it). */
export function watchGroups() {
  if (started) return;
  started = true;
  let last = useApp.getState().ws.recordingGroups;
  useApp.subscribe((s) => { if (s.ws.recordingGroups !== last) { last = s.ws.recordingGroups; void pushGroups(); } });
}

const newId = () => "g" + Math.random().toString(16).slice(2, 10);

/** Join these files into one recording (one Undo, once the backend answered). Returns its id. */
export function joinRuns(members: string[], name: string): string | null {
  return joinAll([{ ids: members, name }])[0] ?? null;
}

/** RG12: several sets joined at once - each its own recording, all in one Undo (the offer's Join). Returns their ids
 *  at once; the workspace has them when the backend answered (`joined`, FX2). */
export function joinAll(sets: { ids: string[]; name: string }[]): string[] {
  const ok = sets.filter((g) => g.ids.length >= 2);
  if (!ok.length) return [];
  const ids = ok.map(() => newId());
  joined = changeGroups((before) => {
    let groups = before;
    ok.forEach((g, k) => {
      // a file is in one joined recording at most: it leaves the one it was in
      groups = groups.map((x) => ({ ...x, members: x.members.filter((m) => !g.ids.includes(m)) })).filter((x) => x.members.length >= 2);
      groups = [...groups, { id: ids[k], name: g.name.trim() || "recording", members: g.ids }];
    });
    return groups;
  });
  return ids;
}

/** The joined recording taken apart again (its files stay open; one Undo, once the backend answered). */
export function splitGroup(id: string): Promise<boolean> {
  joined = changeGroups((before) => before.filter((g) => g.id !== id));
  return joined;
}

export function renameGroup(id: string, name: string) {
  useApp.getState().commit((ws) => {
    ws.recordingGroups = (ws.recordingGroups ?? []).map((g): RecordingGroup => (g.id === id ? { ...g, name } : g));
    return ws;
  });
}

/** The joined recording a file is in (none: null). */
export function groupOf(runId: string): RecordingGroup | null {
  return (useApp.getState().ws.recordingGroups ?? []).find((g) => g.members.includes(runId)) ?? null;
}

/** After files open: the files that look like one recording, offered - IV4: as a question (askJoin). */
export async function offerGroups() {
  const st = useApp.getState();
  if (st.runs.filter((r) => r.format !== "derived" && r.format !== "group").length < 2) return;
  let found: Awaited<ReturnType<typeof api.groupsSuggest>>;
  try { found = await api.groupsSuggest(); } catch { return; }
  const sets = found.groups.filter((g) => !g.ids.some((x) => groupOf(x)) && !refused(g.ids));
  if (!sets.length) return;
  // MR6: once the offer goes (dismissed, or its time is up), a *Join?* chip stays on these files' rows
  useApp.setState({ joinHints: sets.map((g) => ({ ids: g.ids, name: g.name, labels: g.labels })) });
  askJoin(sets);
}

/* IV4 (owner, 2026-12-17): "Join is for files that are one recording; two runs of one system need no join to be
   compared." Every Join offer (the message, the *Join?* chip, the hints in What changed and Which recordings) asks:
   *One recording, in parts* opens the Join dialog with the set's files ticked (to untick before joining); *Runs of one
   system* joins nothing, stops offering these files and says how to compare them. The likelier answer comes first;
   the user always decides. */
const keyOf = (ids: string[]) => [...ids].sort().join("|");
const refused = (ids: string[]) => (useApp.getState().ws.notJoined ?? []).includes(keyOf(ids));

/** Do these files look like runs of one system rather than parts of one recording? Parts carry different signals
 *  (the backend offers only files that share few names) or follow one another in time; runs share their names and
 *  start together. Only the order of the two answers follows it. */
export function looksLikeRuns(runs: RunInfo[], ids: string[]): boolean {
  const fs = ids.map((id) => runs.find((r) => r.id === id)).filter((r): r is RunInfo => !!r);
  if (fs.length < 2) return false;
  const [a, b] = fs;
  const na = new Set(a.signals.map((s) => s.name)), nb = b.signals.map((s) => s.name);
  const shared = nb.filter((n) => na.has(n)).length / Math.max(1, Math.min(na.size, nb.length));
  const span = Math.max(a.end - a.start, b.end - b.start, 1e-9);
  const together = Math.abs(a.start - b.start) < 0.05 * span && Math.abs(a.end - b.end) < 0.2 * span;
  return shared >= 0.5 && together;
}

/** The Join question for these sets. One set: *In parts* opens the Join dialog with its files ticked. Several sets
 *  (RG12): *In parts* joins each (one Undo; a file is taken out again by *Remove this file from the recording*),
 *  *Runs* answers for every set. */
export function askJoin(sets: { ids: string[]; name: string; labels?: string[] }[]) {
  const st = useApp.getState();
  const L = st.lang;
  const set = sets[0];
  if (!set) return;
  const parts = { label: translate(L, sets.length > 1 ? "rgAskPartsEach" : "rgAskParts"), run: () => {
    if (sets.length === 1) { useApp.setState({ joinFor: set.ids[0] }); return; }
    joinAll(sets);
    useApp.getState().toast({ kind: "info", key: "rg-offer", text: translate(L, "rgJoined", { n: sets.length }) });
  } };
  const runs = { label: translate(L, "rgAskRuns"), run: () => notOneRecording(sets.map((g) => g.ids)) };
  const labels = set.labels?.length ? set.labels : set.ids.map((id) => st.runs.find((r) => r.id === id)?.name ?? id);
  const text = sets.length === 1 ? translate(L, "rgAsk", { n: set.ids.length, name: set.name, parts: labels.join(", ") })
    : translate(L, "rgAskMany", { k: sets.length, names: sets.map((g) => g.name).join(", ") });
  const [first, second] = looksLikeRuns(st.runs, set.ids) ? [runs, parts] : [parts, runs];
  // the toast draws action2 before action: the likelier answer first
  st.toast({ kind: "info", text, key: "rg-offer", cls: "rg-ask", ms: 30000, action2: first, action: second });
}

/** *Runs of one system*: nothing joined, these sets of files not offered again (saved with the session), and the way to compare
 *  them (the first set's). */
export function notOneRecording(sets: string[][]) {
  const st = useApp.getState();
  const keys = sets.map(keyOf);
  // kept in the workspace (the session remembers the answer; one Undo asks again)
  st.commit((ws) => { const had = ws.notJoined ?? []; ws.notJoined = [...had, ...keys.filter((k) => !had.includes(k))]; return ws; });
  useApp.setState({ joinHints: st.joinHints.filter((h) => !keys.includes(keyOf(h.ids))) });
  const ids = sets[0];
  st.toast({ kind: "info", key: "rg-offer", text: translate(st.lang, "rgRunsSaid"), ms: 15000,
    action: { label: translate(st.lang, "rgCompareParted"), run: () => openWhereTheyParted([ids[0]], ids.slice(1)) } });
}

/** A joined recording without one of its files (the file stays open; one Undo). Fewer than two left: taken apart. */
export function leaveRecording(fileId: string): Promise<boolean> {
  joined = changeGroups((before) => before.map((g) => ({ ...g, members: g.members.filter((m) => m !== fileId) })).filter((g) => g.members.length >= 2));
  return joined;
}

/** More files into a joined recording (one Undo; a file leaves the recording it was in). The files that came in are
 *  offered the plots' signals (IV4). */
export async function addToRecording(groupId: string, files: string[]): Promise<boolean> {
  joined = changeGroups((before) => before.map((g) => (g.id === groupId ? g : { ...g, members: g.members.filter((m) => !files.includes(m)) }))
    .map((g) => (g.id === groupId ? { ...g, members: [...g.members, ...files.filter((f) => !g.members.includes(f))] } : g))
    .filter((g) => g.members.length >= 2));
  const ok = await joined;
  if (ok) for (const f of files) void offerNewFile(f);
  return ok;
}

/** *Add a file to the recording…*: the open files not in it, to tick. */
export function chooseFilesFor(groupId: string) {
  const st = useApp.getState();
  const g = (st.ws.recordingGroups ?? []).find((x) => x.id === groupId);
  if (!g) return;
  const files = st.runs.filter((r) => r.format !== "derived" && r.format !== "group" && !g.members.includes(r.id));
  st.set({ pickFiles: { title: translate(st.lang, "rgAddTitle", { name: g.name }), ok: translate(st.lang, "rgAddGo"), checked: [],
    items: files.map((r) => ({ id: r.id, label: r.name, note: groupOf(r.id) ? translate(st.lang, "rgIn", { name: groupOf(r.id)!.name }) : undefined })),
    run: (ids) => { void addToRecording(groupId, ids); } } });
}

export interface JoinSet { ids: string[]; name: string; labels: string[] }
/** MR: open files that look like one recording but are not joined (only sets touching `among` - run ids - when given). */
export async function joinCandidates(among?: string[]): Promise<JoinSet[]> {
  let found: Awaited<ReturnType<typeof api.groupsSuggest>>;
  try { found = await api.groupsSuggest(); } catch { return []; }
  return found.groups.filter((g) => !g.ids.some((x) => groupOf(x)) && !refused(g.ids) && (!among || g.ids.some((x) => among.includes(x))))
    .map((g) => ({ ids: g.ids, name: g.name, labels: g.labels }));
}
/** MR: the Join offer's one click - join these sets (one Undo) and say so. The joined recording is in `runs` once the
 *  backend answers (pushGroups): re-read listRecordings when `runs` changes. */
export function joinOffered(sets: JoinSet[]): string[] {
  const ids = joinAll(sets);
  if (ids.length) useApp.getState().toast({ kind: "info", key: "rg-offer", text: translate(useApp.getState().lang, "rgJoined", { n: ids.length }) });
  return ids;
}

// W5 (MR6): joining made visible - files selected in the file list, the *Join?* chip, Ctrl+K
/** Join the files selected by hand into one recording (one Undo) - the offer's name when it named exactly these files,
 *  else what their names share. Groups and made signals in the list are left out; fewer than two files: says how. */
export async function joinFiles(ids: string[]): Promise<string[]> {
  const st = useApp.getState();
  const files = st.runs.filter((r) => ids.includes(r.id) && r.format !== "derived" && r.format !== "group");
  if (files.length < 2) {
    st.toast({ kind: "info", key: "rg-offer", text: translate(st.lang, "mrjNeedTwo") });
    return [];
  }
  const fids = files.map((r) => r.id);
  const offer = (await joinCandidates(fids)).find((g) => g.ids.length === fids.length && g.ids.every((x) => fids.includes(x)));
  useApp.setState({ fileSel: [] });
  return joinOffered([{ ids: fids, name: offer?.name ?? joinName(files.map((r) => r.name)), labels: offer?.labels ?? files.map((r) => r.name) }]);
}
/** Ctrl+K: the files selected in the list joined; with fewer than two selected, the Join dialog (tick them there). */
export function joinCommand() {
  const sel = useApp.getState().fileSel;
  if (sel.length >= 2) void joinFiles(sel);
  else useApp.setState({ joinFor: "" });
}
