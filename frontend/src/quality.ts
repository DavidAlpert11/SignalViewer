/* 26.U7: a per-signal data-quality summary when a file opens - missing values, gaps, repeated or
   backwards time stamps, rate changes (svcore/quality.py). Checked in the background after opening;
   a file with something to say gets one note (with "Show"), a badge on its name in the file list, and
   its signals a mark; the dialog lists every signal. */
import { worthANotice } from "./clockWorth";
import { api, type RunOverview, type RunQuality, type SignalQuality } from "./api";
import { momentText } from "./moment";
import { actions, activeTab, fileLabel, useApp } from "./store";
import { fmtNum, translate, type TKey } from "./i18n";

const KINDS = ["missing", "gaps", "duplicates", "backwards", "rateChanges", "frozen"] as const;

/** Check the files just opened; announce those with something to say. */
export async function checkQuality(runIds: string[]) {
  const found: string[] = [];
  for (const id of runIds) {
    // LM-1: a link's recording a few seconds old is all "gaps" and "missing values" - it is judged when the link
    // stops (link.ts / mavlink.ts call this again), not while it is being written
    if (beingRecorded(id)) continue;
    try {
      const q = await api.runQuality(id);
      const clock = useApp.getState().runs.find((r) => r.id === id)?.report?.clock;
      if (!useApp.getState().runs.some((r) => r.id === id)) continue;         // closed meanwhile
      useApp.setState((s) => ({ quality: { ...s.quality, [id]: q } }));
      // (a frozen sensor is in the line over the plots and in Checks: no note of its own over the first look)
      // (a clock that starts again has its own notice, with the way on: its repeated times are not said beside it)
      if (clock && worthANotice(clock)) continue;
      if (q.withIssues && (!q.count?.frozen || q.signals.some((s) => s.issues.some((k) => k !== "frozen")))) found.push(id);
    } catch { /* not checkable (closed, a derived run) */ }
  }
  const st = useApp.getState();
  // US-1: one door - the note opens the Checks panel on that file (its Findings), where a card goes to the place
  const show = (id: string) => ({ label: translate(st.lang, "dqShow"), run: () => useApp.setState({ panel: "log", panelChosen: true, checksRun: id }) });
  if (found.length === 1) {
    const id = found[0], q = st.quality[id];
    st.toast({ kind: "info", text: translate(st.lang, q.withIssues === 1 ? "dqNoteOne" : "dqNote", { name: fileLabel(st.runs, id), n: q.withIssues, of: q.checked, what: kindsText(q, st.lang) }),
      action: show(id) });
  } else if (found.length > 1) {
    // UAT: an example of 15 files opened under five notes, one per file - one note says it, the file list marks them
    const names = found.slice(0, 3).map((id) => fileLabel(st.runs, id)).join(", ") + (found.length > 3 ? ", …" : "");
    st.toast({ kind: "info", text: translate(st.lang, "dqNoteFiles", { n: found.length, names }), action: show(found[0]) });
  }
}

/** Is this run the file a connected link is recording to right now? */
export function beingRecorded(runId: string): boolean {
  const st = useApp.getState();
  const path = st.runs.find((r) => r.id === runId)?.path;
  return !!path && ((!!st.rawlink?.running && st.rawlink.path === path) || (!!st.mavlink?.running && st.mavlink.path === path));
}

/** A link stopped: its recording is whole now - read what is left of it and judge its quality. */
export function checkRecording(path: string | undefined) {
  const id = useApp.getState().runs.find((r) => r.path === path)?.id;
  if (id) window.setTimeout(() => { void checkQuality([id]); }, 1500);      // (after live mode's next read of the file)
}

/** "gaps (3), missing values (2)" - the kinds of problem and how many signals have each. */
export function kindsText(q: RunQuality, lang: "en" | "he"): string {
  return KINDS.filter((k) => q.count[k]).map((k) => `${translate(lang, `dq_${k}` as TKey)} (${q.count[k]})`).join(", ");
}

/** One signal's problems in words (its tooltip, the dialog's rows). */
export function signalLines(s: SignalQuality, lang: "en" | "he"): string[] {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const n = (x: number, d = 3) => fmtNum(x, lang, d);
  const out: string[] = [];
  if (s.missing) out.push(s.allMissing ? t("dqAllMissing") : t("dqMissing", { n: s.missing.toLocaleString(), pct: n(s.missingPct) }));
  if (s.gaps) out.push(t("dqGaps", { n: s.gaps, s: n(s.gapTime), at: momentText(s.firstGap ?? 0, lang, 5) }));
  if (s.duplicates) out.push(t("dqDuplicates", { n: s.duplicates.toLocaleString() }));
  if (s.backwards) out.push(t("dqBackwards", { n: s.backwards.toLocaleString() }));
  for (const c of s.rateChanges) out.push(t("dqRate", { at: momentText(c.t, lang, 5), from: n(c.from), to: n(c.to) }));
  for (const f of s.frozen ?? []) out.push(t(f.period ? "dqRepeats" : f.end ? "dqFrozeEnd" : "dqFroze", { at: momentText(f.a, lang, 5), to: momentText(f.b, lang, 5), v: n(f.value, 4) }));
  return out;
}

/** NC-7: the automatic flags as events - several signals that do one thing at one moment are one finding to read, with
 *  the strongest first (svcore/overview.py `together`). `skip`: flags said elsewhere (gapsSaid). */
export interface FlagEvent { f: RunOverview["flags"][0]; with: string[] }
export function flagEvents(flags: RunOverview["flags"] | null | undefined, skip?: Set<number>): FlagEvent[] {
  const out: (FlagEvent & { id?: number })[] = [];
  (flags ?? []).forEach((f, k) => {
    if (skip?.has(k)) return;
    const e = f.event === undefined ? undefined : out.find((x) => x.id === f.event);
    if (e) e.with.push(f.signal);
    else out.push({ f, with: [], id: f.event });
  });
  return out;
}

/* US-1: one card per cause, not one per signal. A stretch of rows missing from a file is the same thing in every
   column: signals that say exactly the same about their data are one finding, with their names. */
export interface Cause { lines: string[]; names: string[]; kinds: string[];
  /** where it is first seen (the file's own time), when the check knows a place */
  at: number | null; end: number | null }
/** The first place a signal's data-quality finding is at (a gap, else a rate change), in the file's own time. */
export function placeOf(s: SignalQuality): { at: number | null; end: number | null } {
  if (s.gaps && s.firstGap != null) return { at: s.firstGap, end: s.gaps === 1 ? s.firstGap + s.gapTime : null };
  return { at: s.rateChanges[0]?.t ?? null, end: null };
}
export function qualityCauses(q: RunQuality | undefined, lang: "en" | "he"): Cause[] {
  const by = new Map<string, Cause>();
  for (const s of q?.signals ?? []) {
    const kinds = s.issues.filter((k) => k !== "frozen");             // (a flag of the recording: a card of its own)
    if (!kinds.length) continue;
    const lines = signalLines({ ...s, frozen: [] }, lang), key = lines.join("\n");
    const c = by.get(key);
    if (c) c.names.push(s.name);
    else by.set(key, { lines, names: [s.name], kinds, ...placeOf(s) });
  }
  return [...by.values()];
}
/** The automatic gap flags (the recording's own time base) that a data-quality cause already says - one hole in the
 *  rows is one finding, not a card per signal and a flag. `offset`: the file's time shift (flags are in shown time). */
export function gapsSaid(causes: Cause[], flags: RunOverview["flags"] | null | undefined, offset = 0): Set<number> {
  const out = new Set<number>();
  (flags ?? []).forEach((f, k) => {
    if (f.kind !== "gap") return;
    const tol = Math.max(1e-6, Math.abs(f.b - f.a) * 1e-3);
    if (causes.some((c) => c.kinds.includes("gaps") && c.at !== null && Math.abs(c.at + offset - f.a) <= tol)) out.add(k);
  });
  return out;
}
/** "Speed, RPM, Temp +2" / "all 5 signals" - whose finding it is. */
export function causeNames(c: Cause, checked: number, lang: "en" | "he"): string {
  if (c.names.length > 1 && c.names.length === checked) return translate(lang, "dqCauseAll", { n: checked });
  return c.names.slice(0, 3).join(", ") + (c.names.length > 3 ? ` +${c.names.length - 3}` : "");
}

/* US-1: two cursors the user placed stay where they are when a finding is gone to (nobody asked to move them); a
   pair a finding itself put (a gap's two edges) is not the user's - the next finding replaces it. */
let placed: { t1: number | null; t2: number | null } | null = null;
/** The user's own pair of cursors, to put back after a finding's zoom - null when there is none. */
export function userPair() {
  const c = useApp.getState().cursor;
  if (!c.on || !c.dual || c.t2 === null) return null;
  return placed && placed.t1 === c.t1 && placed.t2 === c.t2 ? null : c;
}
/** After a finding's zoom: the user's pair back, or the finding's own cursors remembered as such. */
export function settleCursors(keep: ReturnType<typeof userPair>) {
  if (keep) { useApp.setState({ cursor: keep }); return; }
  const c = useApp.getState().cursor;
  placed = { t1: c.t1, t2: c.t2 };
}

/** US-1: go to where a finding is - every plot of the tab zoomed there and the cursor on it (a stretch: one on each
 *  edge); its signal joins the active plot when the tab does not show it. `a` null: no place is known (missing
 *  values) - the signal is shown. */
export function goToFinding(a: number | null, b: number | null, sig?: string) {
  const st = useApp.getState();
  if (sig && !activeTab(st.ws).plots.some((p) => p.signals.some((x) => x.sig === sig))) actions.addSignalLinked(sig);
  // in a plot of the step's fold (Tab.fold): the others are drawn too
  const tab = activeTab(useApp.getState().ws);
  if (sig && tab.fold && !tab.plots.slice(0, tab.fold).some((p) => p.signals.some((x) => x.sig === sig))) actions.setFold(tab.id, undefined);
  if (a === null) return;
  const keep = userPair();
  actions.showSpan(a, b !== null && b > a ? b : a);
  settleCursors(keep);
}
