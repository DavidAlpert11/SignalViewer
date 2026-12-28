/* MR5 (owner, 2026-12-16): several state rows at once in BOTH strips - the overview strip (*The run at a glance*,
   ws.overviewRows, rows by signal NAME) and the tab's states strip (RP10, tab.sharedStates, lanes by signal id).
   He added two phase signals and got one row: the strip's + was a menu that closes after one pick (a second row
   meant opening it again, and nothing said so), the tab strip's + offered only signals with text values (a numeric
   phase - a few whole numbers, is_discrete - was not there), and a selection dragged from the signal list carried one
   signal. Now the picker takes several ticks, a dragged selection and Ctrl+K add all of it, each in one commit (one
   Undo), and a signal that cannot be a row says why in a toast instead of vanishing. */
import { api, type RunInfo, type SignalInfo } from "./api";
import { actions, activeTab, fileMark, sameSignalKey, signalName, useApp, type StripRow, type Workspace } from "./store";
import { translate, type TKey } from "./i18n";
import { homeRecording, listRecordings, recordingOf, recordingsOf } from "./recordings";
import { getPrefValue, setPref } from "./prefs";

export type StripKind = "overview" | "tab";
/** How a signal can be a state row: text values, a few whole numbers, or not known yet (a wide file is described
 *  without reading every column - asked on demand); null: it cannot. */
export type RowKind = "text" | "number" | "unknown" | null;
/** a named condition in a pick list (the overview strip only) */
export const COND = "cond:";

export const rowKey = (r: StripRow) => (r.kind === "state" ? `s:${r.name}` : `c:${r.id}`);

export function rowKind(ws: Pick<Workspace, "stateNames">, s: SignalInfo): RowKind {
  if (s.labels) return "text";                                 // texts are always states
  const said = ws.stateNames?.[s.name];
  if (said === false) return null;
  if (s.discrete === true || said === true) return "number";
  if (s.discrete == null && !s.id.startsWith("derived/")) return "unknown";
  return null;
}

/** The signals that can be rows, texts first, then the numeric phases (each in the files' order). */
export function stateChoices(ws: Pick<Workspace, "stateNames">, sigs: SignalInfo[]): { sig: SignalInfo; kind: "text" | "number" }[] {
  const out = sigs.map((sig) => ({ sig, kind: rowKind(ws, sig) }));
  return [...out.filter((x) => x.kind === "text"), ...out.filter((x) => x.kind === "number")] as { sig: SignalInfo; kind: "text" | "number" }[];
}

/* The overview strip's rows as it shows them: with no rows of the user's it shows the file's phase signal (an answer
   of the server) - the strip tells this module, so an add from elsewhere (Ctrl+K, a drop) keeps that row. */
let overviewNow: { rid: string | null; rows: StripRow[] } = { rid: null, rows: [] };
export function setOverviewNow(rid: string | null, rows: StripRow[]) { overviewNow = { rid, rows }; }
/** the file the overview strip shows (its own choice when it is on screen, else the first recording) */
export function overviewRun(runs: RunInfo[]): RunInfo | undefined {
  return runs.find((r) => r.id === overviewNow.rid && r.format !== "derived")
    ?? runs.find((r) => r.id === listRecordings(runs)[0]?.id);
}
export function overviewRowsNow(ws: Workspace): StripRow[] { return ws.overviewRows ?? overviewNow.rows; }
/** MRp: the rows the strip shows by itself before an add - with the strip folded away it has not asked the server
 *  for the file's phase signal, so it is asked here (the automatic row stays when a row is added). */
async function overviewBase(ws: Workspace): Promise<StripRow[]> {
  if (ws.overviewRows || overviewNow.rows.length) return overviewRowsNow(ws);
  const run = overviewRun(useApp.getState().runs);
  if (!run) return [];
  try {
    const ph = (await api.overview(run.id, [])).phaseSignal;
    return ph ? [{ kind: "state", name: ph }] : [];
  } catch { return []; }
}

/* WA (1.58.0): *Show B instead of A* on ONE plot left the tab's lane in it on A's mode while its lines (and the overview
   strip, which follows the active plot) were B's - two different "Mode" rows, nothing saying whose. The rule now: a lane
   drawn inside a plot shows the recording of that plot's lines; the tab's band shows the tab's own lanes; and wherever
   the lines beside a lane come from more than one recording, the lane's name carries its recording's tag. */
/** The tab's lane as drawn inside a plot: the same signal (by name, sameSignalKey) of the one recording the plot's
 *  lines come from; the lane as it is when they come from none or several, or that recording has no such signal. */
export function laneInPlot(runs: RunInfo[], lane: string, plotSigs: string[]): string {
  const own = recordingsOf(runs, plotSigs);
  const from = recordingOf(runs, lane);
  if (own.length !== 1 || !from || from === own[0]) return lane;
  const rec = listRecordings(runs).find((r) => r.id === own[0]);
  const key = sameSignalKey(lane);
  for (const rid of rec?.runIds ?? []) for (const s of runs.find((r) => r.id === rid)?.signals ?? []) if (sameSignalKey(s.id) === key) return s.id;
  return lane;
}
/** A lane's name: with its recording's tag when the lines beside it (and the lane) come from more than one recording. */
export function laneName(runs: RunInfo[], lane: string, beside: string[]): string {
  const name = signalName(runs, lane, false);
  const tag = fileMark(runs, lane)?.tag;
  return tag && new Set([...beside, lane].map((x) => homeRecording(runs, x)).filter(Boolean)).size > 1 ? `${name} · ${tag}` : name;
}

/** The runs whose states the tab strip offers: one per recording (a joined recording, not its files again). */
export function tabStripRuns(runs: RunInfo[]): RunInfo[] {
  const ids = new Set(listRecordings(runs).map((r) => r.id));
  return runs.filter((r) => ids.has(r.id));
}

/** What is on a strip now (keys: overview rows by rowKey, tab lanes by signal id). */
export function stripHas(strip: StripKind, ws: Workspace): Set<string> {
  if (strip === "overview") return new Set(overviewRowsNow(ws).map(rowKey));
  return new Set([...(ws.globalStates ?? []), ...(activeTab(ws).sharedStates ?? [])]);
}
const keyFor = (strip: StripKind, id: string) => (strip === "tab" ? id
  : id.startsWith(COND) ? `c:${id.slice(COND.length)}` : `s:${id.slice(id.indexOf("/") + 1)}`);

/** Split picked ids (signal ids, or COND + a condition's id) into what can be added and why the rest cannot -
 *  `ask` reads on demand whether a signal of unknown kind is a state. */
export async function sortPicks(strip: StripKind, ids: string[], ask: (id: string) => Promise<boolean> = askDiscrete) {
  const st = useApp.getState();
  const sigs = new Map(st.runs.flatMap((r) => r.signals.map((s) => [s.id, s] as const)));
  const has = stripHas(strip, st.ws);
  const ok: string[] = [], not: string[] = [], gone: string[] = [], have: string[] = [], condTab: string[] = [];
  const seen = new Set<string>();
  for (const id of ids) {
    const k = keyFor(strip, id);
    if (seen.has(k)) continue;
    seen.add(k);
    if (id.startsWith(COND)) {
      if (!(st.ws.conditions ?? []).some((c) => c.id === id.slice(COND.length))) gone.push(id);
      else if (strip === "tab") condTab.push(id);
      else if (has.has(k)) have.push(id); else ok.push(id);
      continue;
    }
    const s = sigs.get(id);
    if (!s) { gone.push(id); continue; }
    const kind = rowKind(st.ws, s);
    const can = kind === "text" || kind === "number" || (kind === "unknown" && await ask(id));
    if (!can) not.push(id);
    else if (has.has(k)) have.push(id);
    else ok.push(id);
  }
  return { ok, not, gone, have, condTab };
}
async function askDiscrete(id: string): Promise<boolean> {
  try { return (await api.discrete(id)).discrete; } catch { return false; }
}

/** Add these as rows of a strip - a row for each that can be one, all in ONE commit (one Undo); the others are named
 *  in a toast with the reason. Returns how many rows were added. */
export async function addStateRows(strip: StripKind, ids: string[]): Promise<number> {
  const { ok, not, gone, have, condTab } = await sortPicks(strip, ids);
  const st = useApp.getState();
  if (ok.length) {
    if (strip === "tab") actions.addTabLanes(ok);
    else {
      const base = await overviewBase(st.ws);
      const add: StripRow[] = ok.map((id) => (id.startsWith(COND) ? { kind: "cond", id: id.slice(COND.length) }
        : { kind: "state", name: id.slice(id.indexOf("/") + 1) }));
      const keys = new Set(base.map(rowKey));
      useApp.getState().commit((w) => { w.overviewRows = [...base, ...add.filter((r) => !keys.has(rowKey(r)))]; return w; });
      if (useApp.getState().ovHidden ?? getPrefValue<boolean>("overviewOff")) {     // the row added is shown: the strip unfolds
        setPref("overviewOff", false);
        useApp.setState({ ovHidden: false });
      }
    }
  }
  const why = whyText(st.lang, { not, gone, have, condTab });
  if (why) st.toast({ kind: ok.length ? "info" : "error", key: "mrs-why", text: why, ms: 9000 });
  return ok.length;
}

/** The toast's words: each group of refused picks named, with its reason. */
export function whyText(lang: "en" | "he", g: { not: string[]; gone: string[]; have: string[]; condTab: string[] }): string {
  const st = useApp.getState();
  const name = (id: string) => (id.startsWith(COND)
    ? st.ws.conditions?.find((c) => c.id === id.slice(COND.length))?.name ?? id.slice(COND.length)
    : signalName(st.runs, id, false) || id.slice(id.indexOf("/") + 1));
  const list = (ids: string[]) => ids.slice(0, 4).map(name).join(", ") + (ids.length > 4 ? ` (+${ids.length - 4})` : "");
  const parts: [TKey, string[]][] = [["mrsNotState", g.not], ["mrsGone", g.gone], ["mrsHave", g.have], ["mrsCondOnlyOverview", g.condTab]];
  return parts.filter(([, ids]) => ids.length).map(([k, ids]) => translate(lang, k, { names: list(ids) })).join(" ");
}

/** A drop of signals from the list: the whole selection when the dragged signal is one of it. */
export function droppedIds(id: string): string[] {
  const sel = useApp.getState().listSel;
  return sel.length > 1 && sel.includes(id) ? sel : [id];
}

/** Ctrl+K: the signals selected in the list go onto the strip; with none selected, its picker opens. */
export function stripCommand(strip: StripKind) {
  const sel = useApp.getState().listSel;
  if (sel.length) { useApp.setState({ listSelUsed: true }); void addStateRows(strip, sel); }
  else useApp.setState({ stripPick: strip });
}
