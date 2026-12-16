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
  const st = useApp.getState();
  if (members.length < 2) return null;
  const id = newId();
  st.commit((ws) => {
    // a file is in one joined recording at most: it leaves the one it was in
    const rest = (ws.recordingGroups ?? []).map((g) => ({ ...g, members: g.members.filter((m) => !members.includes(m)) })).filter((g) => g.members.length >= 2);
    ws.recordingGroups = [...rest, { id, name: name.trim() || "recording", members }];
    return ws;
  });
  return id;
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
  const L = useApp.getState().lang;
  const text = sets.length === 1
    ? translate(L, "rgOffer", { n: sets[0].ids.length, name: sets[0].name, parts: sets[0].labels.join(", ") })
    : translate(L, "rgOfferMany", { k: sets.length, names: sets.map((g) => g.name).join(", ") });
  useApp.getState().toast({ kind: "info", text, key: "rg-offer", ms: 20000, action: { label: translate(L, "rgJoin"), run: () => {
    for (const g of sets) joinRuns(g.ids, g.name);
    useApp.getState().toast({ kind: "info", key: "rg-offer", text: translate(L, "rgJoined", { n: sets.length }) });
  } }, action2: { label: translate(L, "rgChoose"), run: () => useApp.setState({ joinFor: "" }) } });
}
