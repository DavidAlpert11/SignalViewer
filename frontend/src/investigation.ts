/* Investigation step 6: findings (notes with a status and the view they were found in), the journal
   of steps recorded as they happen, and the report's investigation sections built from them. */
import { api } from "./api";
import { clockTicks } from "./components/chartUtil";
import { translate, type TKey } from "./i18n";
import { activeTab, onTimeAxis, fileLabel, rangeKey, uid, useApp, type FindingStatus, type JournalStep, type SavedView, type StepKind, type CursorState, type Workspace } from "./store";
import { forgetPlotsBeside, pageOnScreen, showPlotsBeside } from "./components/rail";
import type { RunInfo } from "./api";
import { card } from "./operations";
import { canPart, type PartedCase } from "./parted";
import type { WcSettings } from "./investigationKinds";

/** What is on screen now (to bring it back later). */
function captureView(): SavedView {
  const st = useApp.getState();
  const tab = activeTab(st.ws);
  const ranges: Record<string, [number, number]> = {};
  for (const p of tab.plots) { const k = rangeKey(tab, p); const r = st.ranges[k]; if (r) ranges[k] = [r[0], r[1]]; }
  return { tab: tab.id, ranges, t1: st.cursor.on ? st.cursor.t1 : null, t2: st.cursor.on && st.cursor.dual ? st.cursor.t2 : null };
}
export function restoreView(v: SavedView) {
  const st = useApp.getState();
  if (st.ws.tabs.some((t) => t.id === v.tab)) useApp.setState({ ws: { ...st.ws, activeTab: v.tab } });
  useApp.setState({ ranges: { ...useApp.getState().ranges, ...v.ranges },
    cursor: { ...st.cursor, on: v.t1 !== null, dual: v.t2 !== null, t1: v.t1, t2: v.t2, active: 1 } });
}

/** "What changed?" around a span (IV6: with a case's settings when it is opened again - WhatChanged.tsx starts from
 *  them; else its defaults). The answer becomes a case (cases.ts caseAnswered); `caseId`: that case is reopened. */
export function openWhatChanged(span: { a: number; b: number }, o: { init?: WcSettings; caseId?: string } = {}) {
  forgetPlotsBeside("investigate");          // a new answer to read: on the whole stage again (rail.ts)
  useApp.setState({ panel: "investigate", whatChanged: { ...span, ...(o.init ? { init: o.init } : {}) }, parted: null,
    caseOpen: o.caseId ?? null, caseFresh: null, wcAsk: useApp.getState().wcAsk + 1 });
}

/** *Why did this jump here?*: the picture of it, in the plots' place (WhyHere.tsx). `at`: a moment pointed at on the line - the stretch round it is a
 *  thirtieth of the view on each side; without it, the stretch between the cursors. Nothing else changes: leaving it, the plots, the cursors and the panel are as they were. */
export function openWhyHere(about: string, q: { span: { a: number; b: number } } | { at: number; view: number }) {
  const half = "view" in q ? Math.max(q.view / 30, 1e-9) : 0;
  const span = "span" in q ? q.span : { a: q.at - half, b: q.at + half };
  const st = useApp.getState();
  if (pageOnScreen(st)) { showPlotsBeside(); if (pageOnScreen(useApp.getState())) useApp.setState({ panel: "data" }); }          // (asked from a page: it gives way, as to the plots)
  useApp.setState({ why: { ...span, about, ...("at" in q ? { at: q.at } : {}) } });
}

/** IV5: What changed's mode *where two runs parted*, with these settings (parted.ts; compareRuns.ts opens it with its
 *  defaults or with A and B named); IV6: `caseId` - that case is reopened. */
export function openParted(c: PartedCase, caseId?: string) {
  forgetPlotsBeside("investigate");
  useApp.setState({ panel: "investigate", parted: c, whatChanged: null, changeMarks: null, caseOpen: caseId ?? null, caseFresh: null,
    wcAsk: useApp.getState().wcAsk + 1 });
}

/** IV5: the head's one *What changed?* (CLAUDE.md: a control in one place) opens What changed, whose two modes are
 *  chosen inside it: the span between the cursors when there is a new one, else where two runs parted when two runs are
 *  open and it is not shown; greyed only when neither can run - with what to do first. */
export function askReady(s: Parameters<typeof whatChangedReady>[0] & { parted: PartedCase | null; runs: RunInfo[] }):
  { span: { a: number; b: number } } | { parted: true } | { why: TKey } {
  const r = whatChangedReady(s);
  if ("span" in r || r.why === "wcWhyShown" || r.why === "wcWhyNoFiles") return r;
  if (s.parted) return { why: "pvWhyShown" };
  return canPart(s.runs) ? { parted: true } : r;
}

/** IV2: the Investigate panel's one *What changed?* - the span between the two cursors, or why it cannot run (what to
 *  do first): no file, no time plot on the tab (the cursors are times), no two cursors, or that span already shown. */
export function whatChangedReady(s: { cursor: CursorState; whatChanged: { a: number; b: number } | null; ws: Workspace; runs: { format: string }[] }):
  { span: { a: number; b: number } } | { why: TKey } {
  if (!s.runs.some((r) => r.format !== "derived")) return { why: "wcWhyNoFiles" };
  if (!activeTab(s.ws).plots.some(onTimeAxis)) return { why: "wcWhyNotTime" };
  const c = s.cursor;
  if (!c.on || !c.dual || c.t1 === null || c.t2 === null || c.t1 === c.t2) return { why: "wcWhyCursors" };
  const span = { a: Math.min(c.t1, c.t2), b: Math.max(c.t1, c.t2) };
  if (s.whatChanged && s.whatChanged.a === span.a && s.whatChanged.b === span.b) return { why: "wcWhyShown" };
  return { span };
}

/** Add a step to the journal (no undo step: it is a record, not an edit). */
export function record(text: string, withView = true, kind?: StepKind, caseId?: string) {
  const st = useApp.getState();
  const step: JournalStep = { id: uid("j"), at: Date.now(), text, include: true, ...(kind ? { kind } : {}), ...(withView ? { view: captureView() } : {}),
    ...(caseId ? { caseId } : {}) };
  useApp.setState({ journal: [...st.journal, step].slice(-200) });
}

/** A note's status: the first time it becomes a finding, the view it was found in is kept with it. */
export function setFindingStatus(id: string, status: FindingStatus | "") {
  const st = useApp.getState();
  const n = st.ws.notes?.find((x) => x.id === id);
  if (!n) return;
  const view = n.view ?? (status ? captureView() : undefined);
  st.commit((ws) => {
    ws.notes = (ws.notes ?? []).map((x) => (x.id === id ? { ...x, status: status || undefined, ...(view ? { view } : {}) } : x));
    return ws;
  });
  if (status) record(translate(st.lang, "jFinding", { text: n.text, status: translate(st.lang, `fs_${status}` as TKey) }), true, "finding");
}

/** Parameters as a reader writes them - `window=5, kind=mean` - not as JSON (review C11). */
export const nameValues = (p: Record<string, unknown>) => Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== "")
  .map(([k, v]) => `${k}=${typeof v === "object" ? (Array.isArray(v) ? v.join(" ") : JSON.stringify(v)) : String(v)}`).join(", ");

/** US-1: a made signal's parameters as the report prints them - only those its operation reads. The Create panel
 *  sends its whole form with every operation (a subtraction carried cutoff=10, gain=1, expr=x * 8, f1=1, rad=false…),
 *  and the backend adds its defaults (hold, nan, sampling): neither says how THIS signal was made. What an
 *  operation reads is on its card; one without a card (a frame, Python) keeps everything. */
const FORM = ["seconds", "cutoff", "alignment", "gain", "bias", "expr", "shift", "f1", "f2", "rad"];
const DEFAULTS: Record<string, unknown> = { hold: true, nan: "propagate", sampling: "time", holes: true, alignment: "linear" };
export function recipeParams(op: string | undefined, p: Record<string, unknown>): Record<string, unknown> {
  const c = card(op);
  const reads = op === "expr" ? ["expr"] : c && [...c.options.map((o) => o.key), ...(c.takes === "one" ? [] : ["alignment"])];
  return Object.fromEntries(Object.entries(p).filter(([k, v]) => DEFAULTS[k] !== v && (!reads || !FORM.includes(k) || reads.includes(k))));
}

/** a clock's time as one, on the app's own formatter (the first tick has the date: the third is asked) */
const atClock = (t: number) => clockTicks([t, t + 0.1, t], "s")?.[2] ?? null;
const when = (t: number, t2?: number) => atClock(t) ? `${atClock(t)}${t2 !== undefined ? ` – ${atClock(t2)}` : ""}` : (t2 !== undefined ? `${t.toPrecision(6)} – ${t2.toPrecision(6)} s` : `${t.toPrecision(6)} s`);
const ORDER: Record<string, number> = { open: 0, fault: 1, explained: 2 };

/** The report's investigation: findings, rejected hypotheses, analysis steps, conditions per run,
 *  and how to reproduce it all. Empty parts are left out. */
export async function investigationSections(lang: "en" | "he") {
  const st = useApp.getState();
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const notes = st.ws.notes ?? [];
  const files = st.runs.filter((r) => r.format !== "derived");
  const out: { title: string; text?: string; items?: string[]; table?: { head: string[]; rows: string[][] } }[] = [];
  const found = notes.filter((n) => n.status && n.status !== "rejected").sort((a, b) => (ORDER[a.status!] - ORDER[b.status!]) || a.t - b.t);
  if (found.length) out.push({ title: t("rFindings"), table: { head: [t("rWhen"), t("rWhat"), t("rStatus")],
    rows: found.map((n) => [when(n.t, n.t2), n.text, t(`fs_${n.status}` as TKey)]) } });
  const rejected = notes.filter((n) => n.status === "rejected");
  if (rejected.length) out.push({ title: t("rRejected"), text: t("rRejectedText"), items: rejected.map((n) => `${when(n.t, n.t2)}: ${n.text}`) });
  const steps = st.journal.filter((j) => j.include);
  if (steps.length) out.push({ title: t("rSteps"), items: steps.map((j) => j.text) });
  const conds = st.ws.conditions ?? [];
  if (conds.length) out.push({ title: t("conditions"), table: {
    head: [t("condName"), t("condWhen"), ...files.map((f) => fileLabel(st.runs, f.id))],
    rows: conds.map((c) => [c.name, c.combine ? c.combine.ids.map((id) => conds.find((x) => x.id === id)?.name ?? "?").join(c.combine.op === "and" ? " ∧ " : " ∨ ") : c.text,
      ...files.map((f) => { const r = st.condResults[c.id]?.[f.id]; return r?.missing?.length || r?.error ? "–" : String(r?.count ?? 0); })]) } });
  // how to reproduce: what was opened, how it was read, and everything that was computed or changed
  let version = "";
  try { version = (await api.diagnostics()).version; } catch { /* offline */ }
  const items: string[] = [];
  for (const f of files) {
    const s = f.importSettings ?? {};
    const extra = [s.time_column ? `${t("taColumn")}: ${s.time_column}` : "", s.time_scale ? `× ${s.time_scale}` : "", f.timeOffset ? `${t("taOffset")}: ${f.timeOffset} s` : ""].filter(Boolean).join(", ");
    // review C11: a report sent outside does not carry this computer's folders - the file's name, its samples and when
    // it was saved say which file it is; the full path only when chosen in Settings
    const d = f.fileTime ? new Date(f.fileTime * 1000) : null, two = (n: number) => String(n).padStart(2, "0");
    const at = d ? `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}` : "–";
    const label = fileLabel(st.runs, f.id);
    const which = st.reportPaths ? `${label}: ${f.path}`
      : `${label === f.name ? "" : `${label}: `}${t("rFileLine", { name: f.name, n: f.samples.toLocaleString("en-US"), when: at })}`;
    items.push(`${which}${extra ? ` (${extra})` : ""}`);
  }
  for (const c of conds.filter((x) => !x.combine)) {
    items.push(`${c.name}: ${c.text}${c.exit ? `; ${t("condExit")} ${c.exit}` : ""}${c.minDur ? `; ≥ ${c.minDur} s` : ""}${c.mergeGap ? `; ${t("condMergeGap")} ${c.mergeGap}` : ""}`);
  }
  for (const s of st.runs.find((r) => r.format === "derived")?.signals ?? []) items.push(`${s.name} = ${s.op ?? ""}(${(s.sources ?? []).join(", ")}) ${s.params ? nameValues(recipeParams(s.op, s.params)) : ""}`.trim());
  for (const f of files) for (const s of f.signals) if (s.transform) items.push(`ƒ ${s.name}: ${nameValues(s.transform as unknown as Record<string, unknown>)}`);
  if (version) items.push(`Signal Viewer ${version}`);
  if (items.length) out.push({ title: t("rReproduce"), items });
  return out;
}
