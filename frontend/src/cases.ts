/* IV6: investigation cases - the model with no screen (cases.test.ts). A case (store/model.ts `Case`) is one question
   asked of the data, kept in the workspace (`ws.cases`, through commit, saved with the session): its kind
   (investigationKinds.ts), its settings, the files it read (ids and names), a snapshot of its answer, the user's notes,
   conclusion and status.

   When a case is made or changed (owner's rule: one Undo per user action, nothing unsaved for a re-ask):
   - an answer to a NEW question makes a case: one commit, one Undo step, the work is unsaved (there is something new
     to keep);
   - the case just made, untouched since (`caseFresh`), follows the question while the user shapes it (another scope,
     another B): changed in place - in the same Undo step while nothing else was changed in between - not a case per try;
   - an answer to a question a case already holds (opened again, or the same span asked again) writes NOTHING: no Undo
     step, nothing unsaved. Its answer is compared with the snapshot (`snapshotDiff`), and the difference is shown;
     *Keep this answer* replaces the snapshot (one Undo step) - the snapshot never changes by itself. */
import { api, type RunInfo } from "./api";
import { translate, type TKey } from "./i18n";
import { kindOf, type CaseKind, type CaseTemplate } from "./investigationKinds";
import { listRecordings } from "./recordings";
import { askRecordings } from "./whichRecordings";
import { actions, uid, useApp, type Case, type CaseFile, type CaseSnapshot, type CaseTop, type MenuItem } from "./store";
import { showPlotsBeside } from "./components/rail";

/* ------------------------------------------------------------------ what differs from the snapshot */
/** How an answer differs from a case's snapshot - each part beyond the times' uncertainty, never a vague "changed". */
export interface CaseDiff {
  /** the first signal is another one (not a tie within the uncertainty); now null: nothing changed / parted now */
  first?: { was: string; now: string | null };
  /** two of the first signals came in the other order (each time beyond the other's uncertainty) */
  order?: [string, string];
  /** a signal's time moved beyond its uncertainty (u: the larger of the two) */
  moved: { name: string; was: number; now: number; u: number }[];
  /** among the first then, not found now / among the first now, not found then */
  gone: string[]; added: string[];
  /** how many changed / parted in all, when that differs */
  n?: { was: number; now: number };
}
/** A case's answer of this showing: what came back and how it differs from the snapshot (null: the same). */
export interface CaseCheck { now: CaseSnapshot; diff: CaseDiff | null }

/** how many of the first signals are compared: a short list's tail swaps with the next one on a hair */
export const DIFF_TOP = 5;
const tol = (t: number, ...u: (number | undefined)[]) => Math.max(...u.map((x) => x ?? 0), 1e-9 * Math.max(1, Math.abs(t)));

/** What differs between the snapshot and a new answer (null: nothing beyond the uncertainty). */
export function snapshotDiff(was: CaseSnapshot, now: CaseSnapshot): CaseDiff | null {
  const at = new Map(now.top.map((x) => [x.name, x]));
  const then = new Map(was.top.map((x) => [x.name, x]));
  const head = was.top.slice(0, DIFF_TOP);
  const d: CaseDiff = { moved: [], gone: [], added: [] };
  const w0 = was.top[0], n0 = now.top[0];
  if (w0 && (!n0 || n0.name !== w0.name)) {
    // the old first still first within its uncertainty (a tie with the new first): not another first
    const w = at.get(w0.name);
    if (!n0 || !w || w.t - n0.t > tol(w.t, w.u, n0.u)) d.first = { was: w0.name, now: n0?.name ?? null };
  }
  for (const x of head) {
    const y = at.get(x.name);
    if (!y) { d.gone.push(x.name); continue; }
    const u = tol(x.t, x.u, y.u);
    if (Math.abs(y.t - x.t) > u) d.moved.push({ name: x.name, was: x.t, now: y.t, u: Math.max(x.u ?? 0, y.u ?? 0) });
  }
  for (const y of now.top.slice(0, DIFF_TOP)) if (!then.has(y.name)) d.added.push(y.name);
  const both = head.filter((x) => at.has(x.name));
  outer: for (let i = 0; i < both.length; i++) for (let j = i + 1; j < both.length; j++) {
    const p = both[i], q = both[j], P = at.get(p.name)!, Q = at.get(q.name)!;
    const before = q.t - p.t > tol(p.t, p.u, q.u), after = P.t - Q.t > tol(P.t, P.u, Q.u);
    if (before && after) { d.order = [p.name, q.name]; break outer; }
  }
  if (was.n !== now.n) d.n = { was: was.n, now: now.n };
  return d.first || d.order || d.moved.length || d.gone.length || d.added.length || d.n ? d : null;
}

/** The first signals of an answer, earliest first (the snapshot's list). */
export const topOf = (xs: CaseTop[], n = 10): CaseTop[] => [...xs].sort((p, q) => p.t - q.t).slice(0, n);

/* ------------------------------------------------------------------ the files a case read */
/** the files named by run ids, with their names as they are open now */
export function filesOf(ids: string[], runs: RunInfo[]): CaseFile[] {
  return [...new Set(ids)].map((id) => ({ id, name: runs.find((r) => r.id === id)?.name ?? id }));
}
/** the case's files that are not open now (the same id AND name: another session's file may carry the same id) */
export const missingFiles = (c: Case, runs: RunInfo[]): CaseFile[] =>
  c.files.filter((f) => !runs.some((r) => r.id === f.id && r.name === f.name));

/* ------------------------------------------------------------------ an answer comes in */
const say = (key: TKey, p?: Record<string, string | number>, kind: "info" | "error" = "info") =>
  useApp.getState().toast({ kind, text: translate(useApp.getState().lang, key, p) });

/** An answer of a kind's view (WhatChanged.tsx, WhereParted.tsx) for these settings: the case it belongs to - the
 *  same question's case (compared with its snapshot, nothing written), the fresh case changed in place, or a new
 *  one. Returns the case's id (the journal's line links to it); null for an unknown kind. */
export function caseAnswered(kindId: string, settings: object, snap: CaseSnapshot): string | null {
  const kind = kindOf(kindId);
  if (!kind) return null;
  const st = useApp.getState();
  const s = kind.settings(settings as Record<string, unknown>), key = kind.key(s);
  const cases = st.ws.cases ?? [];
  const same = cases.find((c) => c.kind === kindId && kind.key(kind.settings(c.settings)) === key);
  if (same) {
    const check: CaseCheck = { now: snap, diff: same.snapshot ? snapshotDiff(same.snapshot, snap) : null };
    useApp.setState({ caseOpen: same.id, caseDiff: { ...st.caseDiff, [same.id]: check },
      ...(st.caseFresh && st.caseFresh.id !== same.id ? { caseFresh: null } : {}) });
    return same.id;
  }
  const files = filesOf(kind.runIds(s), st.runs);
  const name = kind.title(s, st.runs, st.lang);
  const fresh = st.caseFresh && st.caseOpen === st.caseFresh.id ? cases.find((c) => c.id === st.caseFresh!.id) : undefined;
  if (fresh && st.caseFresh) {
    st.commit((ws) => {
      ws.cases = (ws.cases ?? []).map((c) => (c.id === fresh.id ? { ...c, name, settings: s as Record<string, unknown>, files, snapshot: snap } : c));
      return ws;
    }, { join: useApp.getState().wsRev === st.caseFresh.rev });
    const rest = { ...useApp.getState().caseDiff };
    delete rest[fresh.id];
    useApp.setState({ caseFresh: { id: fresh.id, rev: useApp.getState().wsRev }, caseDiff: rest });
    return fresh.id;
  }
  const c: Case = { id: uid("case"), kind: kindId, name, at: Date.now(), settings: s as Record<string, unknown>, files, snapshot: snap };
  st.commit((ws) => { ws.cases = [...(ws.cases ?? []), c]; return ws; });
  useApp.setState({ caseOpen: c.id, caseFresh: { id: c.id, rev: useApp.getState().wsRev } });
  return c.id;
}

/* ------------------------------------------------------------------ the user's actions on a case */
const caseById = (id: string) => (useApp.getState().ws.cases ?? []).find((c) => c.id === id);
/** a user's change to the case: one Undo step; it is no longer fresh (the next question makes a case of its own) */
export function editCase(id: string, patch: Partial<Pick<Case, "name" | "notes" | "conclusion" | "status" | "snapshot">>) {
  const st = useApp.getState();
  if (!caseById(id)) return;
  st.commit((ws) => {
    ws.cases = (ws.cases ?? []).map((c) => {
      if (c.id !== id) return c;
      const n = { ...c, ...patch };
      for (const k of ["notes", "conclusion", "status"] as const) if (!n[k] || (k === "status" && n[k] === "open")) delete n[k];
      return n;
    });
    return ws;
  });
  if (useApp.getState().caseFresh?.id === id) useApp.setState({ caseFresh: null });
}

export function deleteCase(id: string) {
  const st = useApp.getState();
  st.commit((ws) => { ws.cases = (ws.cases ?? []).filter((c) => c.id !== id); return ws; });
  const rest = { ...st.caseDiff };
  delete rest[id];
  useApp.setState({ caseDiff: rest, ...(st.caseOpen === id ? { caseOpen: null } : {}), ...(st.caseFresh?.id === id ? { caseFresh: null } : {}) });
}

/** *Keep this answer*: the case's snapshot becomes this showing's answer (one Undo step). */
export function keepAnswer(id: string) {
  const ch = useApp.getState().caseDiff[id];
  if (!ch) return;
  editCase(id, { snapshot: ch.now });
  useApp.setState({ caseDiff: { ...useApp.getState().caseDiff, [id]: { now: ch.now, diff: null } } });
}

/** Open a case: its kind's view with its settings, run again on the data as it is now. Its files not open: nothing
 *  runs - the row says which and offers *Which recordings?* (runCaseOn). */
export function openCase(id: string) {
  const c = caseById(id);
  if (!c) return;
  const kind = kindOf(c.kind);
  if (!kind) { say("csUnknownKind", { kind: c.kind }); return; }
  if (missingFiles(c, useApp.getState().runs).length) { useApp.setState({ panel: "investigate", caseOpen: id, caseFresh: null }); return; }
  kind.open(kind.settings(c.settings), id);
}

/** *Show in the plots*: the span / event under the cursors on the tab shown, the plots beside the answer. */
export function showCaseInPlots(id: string) {
  const c = caseById(id);
  const kind = c && kindOf(c.kind);
  const p = c && kind ? kind.place(kind.settings(c.settings), c) : null;
  if (!c || !p) { say("csNoPlace"); return; }
  showPlotsBeside();
  actions.showSpan(p.t1, p.t2 ?? p.t1);
}

/** The report part of a case: the text written between [[ ]] (IV7b puts it into the report). */
export function caseRef(c: Case, runs: RunInfo[]): string | null {
  const kind = kindOf(c.kind);
  return kind ? kind.reportRef(kind.settings(c.settings), c, runs) : null;
}

/* ------------------------------------------------------------------ templates: the settings without the data */
/** A case as a template (My investigations). */
export function templateOf(c: Case): CaseTemplate | null {
  const kind = kindOf(c.kind);
  return kind ? { name: c.name, kind: c.kind, settings: kind.template(kind.settings(c.settings)) } : null;
}

/** The recordings a template runs on: as many as it needs - exactly that many open: those, in order; more: asked
 *  (*Which recordings?*, the existing dialog). Each as its run ids. null: cancelled or too few. */
export async function picksFor(kind: CaseKind<object>, tpl: Record<string, unknown>): Promise<string[][] | null> {
  const need = kind.needs(tpl);
  const recs = listRecordings(useApp.getState().runs);
  if (recs.length < need) { say(need === 1 ? "csNeedOne" : "csNeedN", { n: need }); return null; }
  const chosen = recs.length === need ? recs.map((r) => r.id) : (await askRecordings())?.recordings;
  if (!chosen) return null;
  if (chosen.length < need) { say("csNeedN", { n: need }); return null; }
  const now = listRecordings(useApp.getState().runs);
  const picks = chosen.slice(0, need).map((id) => now.find((r) => r.id === id)?.runIds ?? []);
  return picks.every((p) => p.length) ? picks : null;
}

/** Run a template (or a case whose files are not open) on recordings open now: a new question, so a new case. */
export async function runTemplate(t: CaseTemplate) {
  const kind = kindOf(t.kind);
  if (!kind) { say("csUnknownKind", { kind: t.kind }); return; }
  const picks = await picksFor(kind, t.settings);
  if (picks) kind.open(kind.apply(t.settings, picks));
}
/** *Which recordings?*: the case's question on other recordings. */
export function runCaseOn(id: string) {
  const c = caseById(id), t = c && templateOf(c);
  if (t) void runTemplate(t);
}

export async function saveTemplate(id: string) {
  const c = caseById(id), t = c && templateOf(c);
  if (!t) return;
  try {
    const have = (await api.myInvestigations()).templates;
    await api.putMyInvestigations([...have.filter((h) => !(h.name === t.name && h.kind === t.kind)), t]);
    say("csTplSaved", { name: t.name });
  } catch (e) { useApp.getState().toast({ kind: "error", text: e instanceof Error ? e.message : String(e) }); }
}

/** The menu of the case list's *My investigations*: each template runs on recordings open now; each can be removed. */
export async function templatesMenu(): Promise<MenuItem[]> {
  const L = useApp.getState().lang;
  const tr = (k: TKey, p?: Record<string, string | number>) => translate(L, k, p);
  let mine: CaseTemplate[] = [];
  try { mine = (await api.myInvestigations()).templates; } catch { /* an unreadable library: offered empty */ }
  const known = mine.filter((t) => kindOf(t.kind));
  if (!known.length) return [{ label: tr("csTplEmpty"), run: () => {}, disabled: true }];
  const remove = async (t: CaseTemplate) => {
    try { await api.putMyInvestigations(mine.filter((x) => x !== t)); say("csTplRemoved", { name: t.name }); }
    catch (e) { useApp.getState().toast({ kind: "error", text: e instanceof Error ? e.message : String(e) }); }
  };
  return [
    { label: tr("csTplRun"), run: () => {}, heading: true },
    ...known.map((t) => ({ label: `${t.name}  ·  ${tr(kindOf(t.kind)!.label)}`, run: () => { void runTemplate(t); } })),
    { label: "", run: () => {}, sep: true },
    { label: tr("csTplRemove"), run: () => {}, items: known.map((t) => ({ label: t.name, run: () => { void remove(t); } })) },
  ];
}

/** Ctrl+K: the Investigate panel at its cases; `mine`: and My investigations' menu open at its button. */
export function showCases(mine = false) {
  useApp.setState({ panel: "investigate", panelChosen: true });
  window.setTimeout(() => {
    const el = document.querySelector<HTMLElement>(".cs-list");
    el?.scrollIntoView({ block: "nearest" });
    if (!mine) return;
    const b = document.querySelector<HTMLElement>(".cs-mine")?.getBoundingClientRect();
    void templatesMenu().then((items) => useApp.setState({ menu: { x: b ? b.left : 200, y: b ? b.bottom : 200, items } }));
  }, 50);
}
