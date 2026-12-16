/* RG3 (owner, 2026-12-16): several files that are really one recording - a simulation written as one file per part
   (the 6-DOF, the navigation, the control...) - joined into one. The groups live in the workspace (Undo, sessions:
   ws.recordingGroups); the backend makes each a recording whose signals are its files' (no copy) and is told the
   whole list whenever it changes (PUT /api/groups is idempotent - Undo, Redo and a restored session are one path).
   After files open, the ones that look like one recording are offered (never joined by themselves). */
import { api, type RunInfo } from "./api";
import { useApp } from "./store";
import type { RecordingGroup } from "./store/model";
import { translate } from "./i18n";
import { forgetRuns } from "./runGone";
import { joinName } from "./recordings";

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

/** Keep the backend's groups equal to the workspace's (the first call starts it). */
export function watchGroups() {
  if (started) return;
  started = true;
  let last = useApp.getState().ws.recordingGroups;
  useApp.subscribe((s) => { if (s.ws.recordingGroups !== last) { last = s.ws.recordingGroups; void pushGroups(); } });
}

const newId = () => "g" + Math.random().toString(16).slice(2, 10);

/** Join these files into one recording (one Undo). Returns its id. */
export function joinRuns(members: string[], name: string): string | null {
  return joinAll([{ ids: members, name }])[0] ?? null;
}

/** RG12: several sets joined at once - each its own recording, all in one Undo (the offer's Join). Returns their ids. */
export function joinAll(sets: { ids: string[]; name: string }[]): string[] {
  const ok = sets.filter((g) => g.ids.length >= 2);
  if (!ok.length) return [];
  const ids = ok.map(() => newId());
  useApp.getState().commit((ws) => {
    let groups = ws.recordingGroups ?? [];
    ok.forEach((g, k) => {
      // a file is in one joined recording at most: it leaves the one it was in
      groups = groups.map((x) => ({ ...x, members: x.members.filter((m) => !g.ids.includes(m)) })).filter((x) => x.members.length >= 2);
      groups = [...groups, { id: ids[k], name: g.name.trim() || "recording", members: g.ids }];
    });
    ws.recordingGroups = groups;
    return ws;
  });
  return ids;
}

/** The joined recording taken apart again (its files stay open). */
export function splitGroup(id: string) {
  useApp.getState().commit((ws) => {
    const rest = (ws.recordingGroups ?? []).filter((g) => g.id !== id);
    ws.recordingGroups = rest.length ? rest : undefined;
    return ws;
  });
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

/** After files open: the files that look like one recording, offered in a toast with Join (each set its own group). */
export async function offerGroups() {
  const st = useApp.getState();
  if (st.runs.filter((r) => r.format !== "derived" && r.format !== "group").length < 2) return;
  let found: Awaited<ReturnType<typeof api.groupsSuggest>>;
  try { found = await api.groupsSuggest(); } catch { return; }
  const sets = found.groups.filter((g) => !g.ids.some((x) => groupOf(x)));
  if (!sets.length) return;
  // MR6: once the offer goes (dismissed, or its time is up), a *Join?* chip stays on these files' rows
  useApp.setState({ joinHints: sets.map((g) => ({ ids: g.ids, name: g.name, labels: g.labels })) });
  const L = useApp.getState().lang;
  const text = sets.length === 1
    ? translate(L, "rgOffer", { n: sets[0].ids.length, name: sets[0].name, parts: sets[0].labels.join(", ") })
    : translate(L, "rgOfferMany", { k: sets.length, names: sets.map((g) => g.name).join(", ") });
  useApp.getState().toast({ kind: "info", text, key: "rg-offer", ms: 20000, action: { label: translate(L, "rgJoin"), run: () => {
    joinAll(sets);                                       // one Undo takes the Join back
    useApp.getState().toast({ kind: "info", key: "rg-offer", text: translate(L, "rgJoined", { n: sets.length }) });
  } }, action2: { label: translate(L, "rgChoose"), run: () => useApp.setState({ joinFor: "" }) } });
}

export interface JoinSet { ids: string[]; name: string; labels: string[] }
/** MR: open files that look like one recording but are not joined (only sets touching `among` - run ids - when given). */
export async function joinCandidates(among?: string[]): Promise<JoinSet[]> {
  let found: Awaited<ReturnType<typeof api.groupsSuggest>>;
  try { found = await api.groupsSuggest(); } catch { return []; }
  return found.groups.filter((g) => !g.ids.some((x) => groupOf(x)) && (!among || g.ids.some((x) => among.includes(x))))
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
