/* W14 / W15 / W17 / W18: the study file's part of the Sweeps area - the study being edited (Set up, Together),
   its answer, the next runs, the launcher, the loop, the demo. C4: it lives in the area's one store
   (`useSweeps().common`, state.ts) and its edits are steps of the area's one Undo; `useStudyPanel` is a view
   on it for the panels. The study is the file: editing changes the copy, Save writes the file; the backend
   is asked with the copy as it is now (unsaved edits included), relative paths read against the saved file's
   folder. */
import { marked } from "../i18n/drawn";
import { pollWait } from "./pollWait";
import { refusedWords } from "./farWords";
import { changes, chosenEntry, withEntry } from "./journal";
import { studyTables, emptyCommon, recipeFiles, reread, registerCounts, registerInHand, registerSetupHistory, lastIsOpen, savedHere, SETUP_KEY, useSweeps, type Part, type StudyPanelState } from "./state";
import { isOwn, keptOf, onStudy, putKept, studyLabel, type KeptStudy } from "./keptStudies";
import { registerStudyInHand } from "./api";
import { studyApi, type Rounds } from "./studyApi";
import { changedNames, renamed } from "./renamed";
import { goalToStudy, studyToGoal } from "./studyRoles";
import { ownNames, studyTableRoles } from "./tableRoles";
import { baseFor, mergeStudy, ROUND_CHOICES, same, settingsDiffer, type RoundChoice } from "./studyMerge";
import { materialize, upgradeQuestion } from "./model";
import { asObjective, scaled, termsOf } from "./objective";
import { goalUnder, mcQuestion, mcWriteBack, newSetupStudy, setMonteCarlo, setupFromResults } from "./setup";
import { notify, notifyError } from "./notify";
import { askedNew, flowAsked, goFlow, goFlowAfter, stepNow } from "./goFlow";
import { PLAN_PARTS } from "./flow";
import { useApp } from "../store";
import { translate, type TFn } from "../i18n";
import { registerWork, workChanged } from "../unsaved";
import { registerPlace } from "../homePlace";
import { studyPlace } from "./program";
import { STUDY_EXT, fileKind } from "./studyFile";
import type { DemoProgress, LauncherSubmitResult, LoopMore, LoopProgress, NextRunsResult, StartedOver, Study, StudyReq, StudyTable } from "./studyTypes";
import { prune, type OptionNode } from "./options";

import { lookAt } from "./looking";

export type { StudyPanelState };

const get = (): StudyPanelState => useSweeps.getState().common;
const set = (p: Partial<StudyPanelState>) => useSweeps.setState((st) => ({ common: { ...st.common, ...p } }));
const EMPTY = emptyCommon();
const SETUP_DEPTH = 50;

/** The study file's state, read like a store of its own (a selector, `getState`, `setState`). */
export const useStudyPanel = Object.assign(
  <T = StudyPanelState>(sel?: (s: StudyPanelState) => T): T => useSweeps((st) => (sel ? sel(st.common) : (st.common as unknown as T))),
  { getState: get, setState: set },
);

/** What the backend is asked with: the panel's copy, read against the saved file's folder. */
export const reqOf = (s = get()): StudyReq => (s.study ? { study: s.study, study_path: s.path || undefined } : { study_path: s.path });

/** Rule L: the choices of what is counted, as they are here - saved or not - go with every question asked of a table of the
 *  study, so a tick is in the numbers at once. */
registerStudyInHand(() => { const s = get(); return s.open && !s.demo && s.path && s.study ? { path: s.path, study: s.study } : null; });
registerCounts((t) => {
  const s = get();
  if (!s.open || s.demo || !s.path || !t.studyTable || !s.study?.history?.length) return null;
  const c = s.study;
  return { path: s.path, table: t.studyTable, not_counted: roundChoice(c, "not_counted"), left_out: roundChoice(c, "left_out"),
    gone_on_without: roundChoice(c, "gone_on_without"), tables_not_counted: c.tables_not_counted ?? [], rename: c.tables.find((x) => x.id === t.studyTable)?.rename ?? {} };
});
const countsKey = (s: Study | null): string => JSON.stringify([s?.not_counted, s?.left_out, s?.gone_on_without, s?.tables_not_counted]);

let seq = 0;
/** the table shown when a study was opened - shown again when it turns out to be the study's own (adoptTables) */
let shownBefore = "";
/** A5: which study is open, counted: an answer that comes back for one closed or replaced since is dropped (a new study
 *  showed the progress, the tables and the counts of the one before). */
let doc = 0;
const isDoc = (d: number): boolean => d === doc;

/** SF-1b: the study in hand as it is put aside, or as the autosave keeps it; null when there is none (a demo's rounds are
 *  in its own folder) or nothing was typed in it. */
function handOf(keep = ""): KeptStudy | null {
  const s = get(), st = useSweeps.getState();
  if (!s.study || s.demo) return null;
  const own = st.studies.filter((t) => t.tableId !== keep && isOwn(s.study!, t)), unsaved = isUnsaved(s);
  if (!s.path && !own.length && same(s.study, newSetupStudy(""))) return null;
  // the rounds of a study with a file are the file's: read again on the way back
  const bare = (x: Study): Study => { if (!s.path) return x; const { history: _h, ...rest } = x; void _h; return rest as Study; };
  const at = before && (before.always || st.part === "new" || st.part === "") ? before : { part: st.part, tableId: st.studies[st.active]?.tableId ?? "" };
  return { id: "", name: studyLabel(s.study, s.path), path: s.path, study: bare(s.study), unsaved,
    ...(s.path && unsaved && s.saved ? { saved: JSON.stringify(bare(JSON.parse(s.saved) as Study)) } : {}),
    ...(s.fromTemplate ? { fromTemplate: s.fromTemplate } : {}), ...(s.example ? { example: s.example } : {}),
    studies: own.map(savedHere), active: Math.max(0, own.findIndex((t) => t.tableId === at.tableId)), part: at.part };
}
registerInHand(() => { const k = handOf(); return k && { ...k, studies: [] }; });     // its tables are the autosave's own list

/** where the user was in the study before the screen went to choose or read another one */
let before: { part: Part; tableId: string; always: boolean } | null = null;
const markPlace = (always: boolean) => { const st = useSweeps.getState(); if (st.part !== "new") before = { part: st.part, tableId: st.studies[st.active]?.tableId ?? "", always }; };

let keptN = 0;
/** The study in hand waits (rule I.3): it is never lost, asked about or half kept. An example only when it was changed. */
function keepInHand(keep = ""): void {
  const k = handOf(keep), s = get();
  before = null;
  if (!k || (s.example && !isUnsaved(s) && (s.study?.history?.length ?? 0) === s.example.rounds)) return;
  const { kept, dropped } = putKept(useSweeps.getState().kept, { ...k, id: `${Date.now()}-${++keptN}` });
  useSweeps.setState({ kept });
  dropped.forEach(sayDropped);
}
/** One waiting study too many: the oldest left the list, unsaved - said, with the way to keep it as a file. */
function sayDropped(k: KeptStudy): void {
  useApp.getState().toast({ kind: "error", key: `sw-dropped-${k.id}`, ms: 10 * 60000, text: tr("kpDropped", { name: k.name || tr("wsUntitled") }),
    action: { label: tr("kpDroppedSave"), run: async () => {
      const { pickPath } = await import("../store");
      const p = await pickPath({ mode: "save", title: tr("cpSaveTitle"), exts: [STUDY_EXT], defaultName: (k.name || "study") + STUDY_EXT });
      if (p) await studyApi.save(p, k.study, { template: k.fromTemplate }).then(() => notify(tr("savedTo" as never, { path: p })), notifyError);
      else sayDropped(k);
    } } });
}

/** The study in hand put aside and its place left empty - before something opens that is no study file. */
export function putAside(): void {
  if (!get().open) return;
  keepInHand();
  const own = get().study;
  closePanel();
  for (;;) {
    const i = useSweeps.getState().studies.findIndex((t) => t.studyTable || (own && isOwn(own, t)));
    if (i < 0) break;
    useSweeps.getState().close(i);
  }
}
/** File ▾ *Close the study*: one with changes not saved waits, as when another takes its place. */
export function closeStudy(): void {
  if (isUnsaved()) keepInHand();
  closePanel();
}
/** *Back to my study*: what is in hand now waits (an example: only when it was changed), and that one is as it was left. */
export async function backTo(id: string): Promise<void> {
  await lastIsOpen();
  const k = useSweeps.getState().kept.find((x) => x.id === id);
  if (!k) return;
  useSweeps.setState((st) => ({ kept: st.kept.filter((x) => x.id !== id) }));
  keepInHand();
  useApp.setState({ sweepCase: null, demoGuide: null });
  await bringBack(k);
}
export const forgetKept = (id: string): void => useSweeps.setState((st) => ({ kept: st.kept.filter((x) => x.id !== id) }));

/** A study that waited (or the last run's), as it was: what was typed is typed and unsaved still; what its file got
 *  meanwhile (a round that went on, another program) is taken in. `reopening`: its tables are open already. */
export async function bringBack(k: KeptStudy, reopening = false): Promise<void> {
  const about = { ...(k.fromTemplate ? { fromTemplate: k.fromTemplate } : {}), ...(k.example ? { example: k.example } : {}) };
  const my = begin(k.path ? { path: k.path, busy: true, ...about } : { study: k.study, saved: "", ...about }, { aside: false, close: !reopening });
  if (k.path) {
    try {
      const { path, study, stamp, typos } = await studyApi.open(k.path);
      if (!isDoc(my)) return;
      set({ path, study: k.study, saved: k.saved ?? JSON.stringify(k.study), typos, busy: false, seenAt: Date.now() / 1000 });
      takeFile(study, stamp);
      watch();
    } catch (e) {
      if (!isDoc(my)) return;
      // its file is gone or cannot be read: what is kept is here, to be saved again
      set({ path: "", study: k.study, saved: "", busy: false });
      notify(tr("kpNoFile", { path: k.path, why: (e as Error).message }), "error");
    }
  }
  for (const x of k.studies) {
    const st = useSweeps.getState(), open = st.studies.findIndex((t) => !!x.path && t.path === x.path);
    if (open < 0) await st.open(x.path, x);
    else useSweeps.setState({ studies: st.studies.map((t, i) => (i === open ? { ...t, studyTable: x.studyTable } : t)) });
    if (!isDoc(my)) return;
  }
  // each table goes on from what the study said when it was left: a role set on it by hand stays
  useSweeps.getState().studies.forEach((t, i) => {
    const spec = k.study.tables.find((x) => x.id === t.studyTable);
    if (!t.studyTable || !spec) return;
    taken.set(t.tableId, { roles: studyTableRoles(k.study, spec, t.columns), goal: goalKey(k.study, lookedFor(k.study, spec)) });
    if (writeTable(i, t.studyTable)) stale.add(t.tableId);
  });
  const shown = k.studies[k.active], at = shown ? useSweeps.getState().studies.findIndex((t) => t.path === shown.path && t.studyTable === shown.studyTable) : -1;
  if (at >= 0) useSweeps.setState({ active: at });
  if (!reopening || k.unsaved) useSweeps.setState({ part: k.part === "new" ? "" : k.part });
  answerStale();
  void evaluate();
  void refreshLoop().then(async () => {
    if (!isDoc(my)) return;
    if (onStudy(useSweeps.getState())) await showItsRuns(my);
    if (isDoc(my) && get().loopProgress?.running) pollLoop();
  });
}

/** Another study takes the place of the open one, which is put aside whole: nothing of it stays here - its timers, its
 *  progress, its answer, its steps of Undo and its own tables (`keep`: a table that stays, by its tableId). */
function begin(p: Partial<StudyPanelState>, { keep = "", aside = true, close = true }: { keep?: string; aside?: boolean; close?: boolean } = {}): number {
  const was = get(), again = !!p.path && p.path === was.path;
  if (aside && (!again || isUnsaved(was))) keepInHand(keep);
  fileStamp = "";
  doc++; seq++; progressAsk++; landed = "";
  for (const x of [loopPoll, polling, demoPoll, watching]) window.clearTimeout(x);
  watching = 0;
  if (!again && close) for (;;) {
    const i = useSweeps.getState().studies.findIndex((t) => t.tableId !== keep && (t.studyTable || (was.study && isOwn(was.study, t))));
    if (i < 0) break;
    useSweeps.getState().close(i);
  }
  const at = keep ? useSweeps.getState().studies.findIndex((t) => t.tableId === keep) : -1;
  if (at >= 0) useSweeps.setState({ active: at });
  // A5: a table opened alone stays open and is not this study's: none is shown until the study has one
  else if (close && !again) { shownBefore = useSweeps.getState().studies[useSweeps.getState().active]?.tableId ?? shownBefore; useSweeps.setState({ active: -1 }); }
  useApp.getState().toasts.filter((x) => x.key === "sv-round-in").forEach((x) => useApp.getState().dismiss(x.id));
  useSweeps.setState((st) => ({ common: { ...EMPTY, open: true, ...p }, undoOrder: st.undoOrder.filter((k) => k !== SETUP_KEY), redoOrder: st.redoOrder.filter((k) => k !== SETUP_KEY) }));
  return doc;
}

/** The ranked answer for the study as it is now (a second ask drops the first's answer). */
/** A study run from the app before its first result: its tables are its own rounds' files and none of them has a run yet -
 *  nothing to rank (asking the server only gave a 400 on every edit of a new study: the student's review, N4). */
export const noRunsYet = (st: Study): boolean =>
  !st.history?.some((r) => r.proposals.some((p) => p.state !== "pending" && p.state !== "submitted")) && !st.ready_tables?.length && st.tables.every((t) => t.paths.length > 0 && t.paths.every((x) => /round_/.test(x)));

async function evaluate(): Promise<void> {
  const s = get();
  if (!s.study || s.demo) return;
  if (noRunsYet(s.study)) { set({ result: null, busy: false, error: "" }); return; }
  const my = ++seq;
  set({ busy: true, error: "" });
  try {
    const r = await studyApi.common(reqOf());
    if (my === seq) set({ result: r, busy: false });
  } catch (e) { if (my === seq) set({ busy: false, error: (e as Error).message, result: null }); }
}

/** `example`: opened from the app's own examples - it is put aside only when it was changed. */
export async function openStudyFile(path: string, demo = false, example = false): Promise<void> {
  const waits = demo ? undefined : keptOf(useSweeps.getState().kept, path);
  if (waits && example && !waits.unsaved) forgetKept(waits.id);                       // an example is written fresh: its round 1 again
  else if (waits && path !== get().path) { await backTo(waits.id); return; }     // it waits here with what was typed in it
  const my = begin({ demo, path, busy: true });
  try {
    const { path: p, study, stamp, typos } = await studyApi.open(path);
    if (!isDoc(my)) return;
    fileStamp = stamp ?? "";
    set({ path: p, study, saved: JSON.stringify(study), typos, busy: false, seenAt: Date.now() / 1000, ...(example ? { example: { rounds: study.history?.length ?? 0 } } : {}) });
    if (demo) {
      const progress = await studyApi.demoProgress(p);
      if (isDoc(my)) set({ demoProgress: progress });
      return;
    }
    watch();
    await adoptTables();
    await evaluate(); await refreshLoop();
    if (!isDoc(my)) return;
    if (get().loopProgress?.running) pollLoop();
    await showItsRuns(my);
  } catch (e) { if (isDoc(my)) set({ busy: false, error: (e as Error).message }); }
}

/** A study with finished rounds opens with its table (it said "no table open" until a button was pressed): the step the
 *  user is on stays. Several systems have their own view together. */
async function showItsRuns(my: number): Promise<void> {
  try { await itsRuns(my); } catch { /* its table cannot be made (a round's files are gone): Data and Results say so, with the button */ }
}
async function itsRuns(my: number): Promise<void> {
  const s = get(), st = useSweeps.getState();
  // (told by the rounds themselves: the file of their progress may be missing - J25)
  if (!s.study || !s.path || s.study.tables.length !== 1 || !(s.loopProgress?.points.length || s.study.history?.some((r) => r.proposals.some((x) => x.state === "done"))) || st.studies.some((t) => t.studyTable)) return;
  const was = flowAsked().n;
  const { path } = await studyApi.wholeTable(s.path, s.study.tables[0].id);
  if (!isDoc(my)) return;
  const at = stepNow();
  await showStudyFile(path, s.study.tables[0].id, true);
  const now = flowAsked();
  // Run and Columns are the study's with a table or without; a step clicked meanwhile wins
  if (!isDoc(my)) return;
  if (now.n !== was && now.part === "new") useSweeps.setState({ part: "new" });
  else goFlow(now.n !== was && now.to ? now.to : at);
}

/** Tables open since the last start that are this study's own (its rounds' files, its one table) are its again: which
 *  table of the study they are is not kept with them, and they stayed as they were whatever the study said. */
async function adoptTables(): Promise<void> {
  const my = doc, path = get().path;
  if (!path || !useSweeps.getState().studies.some((t) => !t.studyTable && t.path)) return;
  try {
    const { tables } = await studyApi.tables(path);
    if (!isDoc(my)) return;
    const norm = (p: string) => p.replace(/\\/g, "/").toLowerCase();
    useSweeps.getState().studies.forEach((t, i) => {
      const of = !t.studyTable && t.path ? tables.find((x) => [x.whole ?? "", ...x.rounds.flatMap((r) => r.files.map((f) => f.path))].some((f) => f && norm(f) === norm(t.path))) : undefined;
      if (of) applyStudyTable(i, of.id);
    });
    const st = useSweeps.getState(), own = st.studies.map((t, i) => ({ t, i })).filter((x) => x.t.studyTable);
    if (st.active < 0 && own.length) { useSweeps.setState({ active: (own.find((x) => x.t.tableId === shownBefore) ?? own[0]).i }); useSweeps.getState().evaluate(); }
  } catch { /* its tables cannot be listed: they stay tables opened alone */ }
}

/** The study in hand on screen (its tab): its table, or - none open - the study itself. */
export function showStudyTab(): void {
  const st = useSweeps.getState(), s = get().study;
  const at = st.studies.findIndex((_, i) => onStudy({ ...st, active: i }));
  useSweeps.setState({ active: at, part: at >= 0 ? "table" : s?.history?.length ? "data" : "setup" });
  if (at < 0) void showItsRuns(doc);
}

/** *New study* (C6): the choice between *I have results* and *Start from nothing*. */
export function chooseNewStudy(): void { markPlace(false); askedNew(); useSweeps.setState({ part: "new" }); }

/** *Start from nothing*: a study of one system, typed in Set up. */
export function startFromNothing(): void {
  begin({ study: newSetupStudy(""), saved: "" });
  useSweeps.setState({ part: "setup" });
}

/** A study made elsewhere (a pasted line read, *Build it with me*), not saved yet: its columns and goal come next. */
export function startFromStudy(study: Study, fromTemplate?: string): void {
  begin({ study, saved: "", ...(fromTemplate ? { fromTemplate } : {}) });
  useSweeps.setState({ part: "setup" });
}

/** EV7 *From a template*: a new study (no file yet) from a study template - its Columns, Goal, how it runs and how
 *  the next round is chosen; the scripts it runs are written beside it when it is saved. */
export async function startFromTemplate(path: string): Promise<void> {
  const { study } = await studyApi.startTemplate(path);
  begin({ study, saved: "", fromTemplate: path });
  useSweeps.setState({ part: "setup" });
}

/** EV7: File ▾ *Save the study as a template…* - the study without its rounds, the scripts beside its file kept in it. */
export async function saveStudyTemplate(name: string): Promise<string> {
  const s = get();
  if (!s.study) return "";
  return (await studyApi.saveTemplate(name, s.study, s.path || undefined)).path;
}

/** *I have results*: the table opens (its results at once) and the study's Set up is filled from its columns.
 *  false: it did not open (said) - the study in hand stays, nothing is made of the table it had. */
export async function haveResults(path: string): Promise<boolean> {
  const were = new Set(useSweeps.getState().studies.map((s) => s.tableId));
  markPlace(true);                                   // opening the table moves the screen: the study waits where it was
  try {
    await useSweeps.getState().open(path);
    if (useSweeps.getState().studies.every((s) => were.has(s.tableId))) return false;
    if (await setupFromOpenTable()) useSweeps.setState({ part: "table" });
    return true;
  } finally { before = null; }
}

/** What a table of the study has from it now, by the area's tableId: its columns' roles, and the goal's words. */
const taken = new Map<string, { roles: Record<string, string>; goal: string }>();
const goalKey = (study: Study, spec: StudyTable): string => JSON.stringify([spec.rename, spec.constraints, spec.objective, spec.aggregate, spec.drop, spec.assume, study.assumed, study.prefer, study.options, mcQuestion(study)]);
let applying = false;                    // the study is written into its tables: that is no edit of theirs
const stale = new Set<string>();         // tables changed by the study while another one is shown: answered when shown

/** C11: a file of one of the study's tables (a round's results) opened in the four steps reads as that table - its
 *  columns' roles (the study names them by their common name: `rename` undone) and its goal. Part of opening, not
 *  an edit (no Undo step); the answer follows. */
export function applyStudyTable(index: number, tableId: string): void {
  const st = useSweeps.getState(), t = st.studies[index];
  if (!t || !get().study?.tables.some((x) => x.id === tableId)) return;
  taken.delete(t.tableId);
  writeTable(index, tableId);
  if (useSweeps.getState().active === index) useSweeps.getState().refreshSummary();     // Columns' counts follow the roles
  useSweeps.getState().evaluate();
}

/** The table's goal as it is gone by: with several tables no whole front is looked for, whatever its file says (svcore/objective.py front_of). */
export const lookedFor = (study: Study, t: StudyTable): StudyTable => {
  if (study.tables.length < 2 || !t.objective?.front) return t;
  const { front: _front, ...objective } = t.objective;
  return { ...t, objective };
};

/** The study written into an open table of it; true when that changed the table. A3: after an edit of the study only
 *  what the edit changed is written - a role set on the table by hand, a goal only the table can say, stay. */
function writeTable(index: number, tableId: string): boolean {
  const study = get().study, own = study?.tables.find((x) => x.id === tableId), spec = study && own && lookedFor(study, own);
  const st = useSweeps.getState(), t = st.studies[index];
  if (!study || !spec || !t) return false;
  const last = taken.get(t.tableId);
  const roles = studyTableRoles(study, spec, t.columns), said = goalKey(study, spec);
  const columns = t.columns.map((c) => (roles[c.name] !== c.role && last?.roles[c.name] !== roles[c.name] ? { ...c, role: roles[c.name] } : c));
  taken.set(t.tableId, { roles, goal: said });
  let question = t.question;
  if (last?.goal !== said) {
    const back = ownNames(spec, t.columns.map((c) => c.name));
    const values = Object.fromEntries(t.columns.filter((c) => c.values?.length).map((c) => [c.name, c.values!]));
    const { question: asked } = studyToGoal(goalUnder(spec, back), t.question, values);     // MS-1: under the table's own names
    // SX3: the study's design choices, on the columns this table has (a table alone keeps its own)
    const have = new Set(t.columns.map((c) => c.name));
    const options = study.options ? prune(study.options, (c) => have.has(c)) : last ? undefined : asked.options;
    question = { ...asked, options };
    if (!options) delete question.options;
    // MC: the statistic is the study's (one value: Goal sets it, followTableGoals writes it back)
    const mcq = mcQuestion(study);
    if (mcq) question.monteCarlo = mcq; else delete question.monteCarlo;
    // TR9: the study table's working assumptions, on the columns this table has (none named: the table keeps its own)
    const assume = spec.assume ? spec.assume.filter((c) => have.has(c)) : last ? [] : asked.assume;
    if (assume?.length) question.assume = assume; else delete question.assume;
    // T3: the value an assumption is judged at, the value preferred - the study's as it is now, saved or not (an empty
    // `assumed` says that none is, over what the file still has)
    const mine = (o: Record<string, number | string> | undefined) => Object.fromEntries(Object.entries(o ?? {}).map(([c, v]) => [back[c] ?? c, v] as const).filter(([c]) => have.has(c)));
    if (study.assumed || last) question.assumed = mine(study.assumed); else delete question.assumed;
    if (study.prefer) question.prefer = mine(study.prefer); else delete question.prefer;
    remember(t.tableId, question, { constraints: spec.constraints, objective: own!.objective, aggregate: spec.aggregate, drop: spec.drop });
    if (JSON.stringify(question) === JSON.stringify(t.question)) question = t.question;
  }
  const changed = question !== t.question || columns.some((c, i) => c !== t.columns[i]);
  if (!changed && t.studyTable === tableId) return false;
  applying = true;
  // (what was changed in the study is a line of the journal as what is changed on the table; the first time it is only read)
  const alike = Object.fromEntries(Object.entries(question).map(([k, v]) => { const was = t.question[k as keyof typeof question]; return [k, JSON.stringify(was) === JSON.stringify(v) ? was : v]; })) as unknown as typeof question;
  const log = (x: typeof t) => (last ? changes(x, { ...x, columns: changed ? columns : x.columns, question: alike }).reduce(withEntry, x.log) : x.log);
  try { useSweeps.setState({ studies: useSweeps.getState().studies.map((x, i) => (i === index ? { ...x, log: log(x), columns: changed ? columns : x.columns, question, studyTable: tableId } : x)) }); }
  finally { applying = false; }
  return changed;
}

/** A3: every edit of the study - its columns, goal, limits, an Undo, a change another program made - is in its open
 *  tables at once, and they are answered again (they took the study once, on opening, and showed the old goal until
 *  opened again). The columns of a table read again are named by the study too. */
function followStudyEdits(st: ReturnType<typeof useSweeps.getState>, prev: ReturnType<typeof useSweeps.getState>): void {
  if (st.active !== prev.active || st.part !== prev.part) answerStale();
  if (applying || !st.common.study) return;
  const edited = st.common.study !== prev.common.study;
  if (edited && st.common.path === prev.common.path && chosenKey(prev.common.study) !== chosenKey(st.common.study) && prev.common.study) sayChoice(st.common.study);
  const recount = edited && countsKey(st.common.study) !== countsKey(prev.common.study);
  const names = (t: { columns: { name: string }[] }) => t.columns.map((c) => c.name).join("\u0000");
  st.studies.forEach((t, i) => {
    if (!t.studyTable || !taken.has(t.tableId)) return;
    const was = prev.studies.find((x) => x.tableId === t.tableId);
    if (!edited && (!was || was.columns === t.columns || names(was) === names(t))) return;
    if (edited && st.common.path === prev.common.path && renameOf(st.common.study, t.studyTable) !== renameOf(prev.common.study, t.studyTable)) {
      if (!namedAs.has(t.tableId)) namedAs.set(t.tableId, specOf(prev.common.study, t.studyTable)?.rename ?? {});
      followRename(t.tableId, t.studyTable);              // (asked of its new names once the table has them)
      return;
    }
    if (t.tableId === askedBy) { const spec = st.common.study!.tables.find((x) => x.id === t.studyTable); if (spec) taken.set(t.tableId, { ...taken.get(t.tableId)!, goal: goalKey(st.common.study!, spec) }); return; }
    if (writeTable(i, t.studyTable) || recount) stale.add(t.tableId);
  });
  answerStale();
}
const specOf = (s: Study | null, id: string) => s?.tables.find((x) => x.id === id);
const renameOf = (s: Study | null, id: string): string => JSON.stringify(specOf(s, id)?.rename ?? {});
/** the study in hand, when its file does not say the same */
const inHandNow = (): Study | undefined => (isUnsaved() && get().study ? get().study! : undefined);
/** the names an open table's columns have, while a rename is on its way to it */
const namedAs = new Map<string, Record<string, string>>();
let renaming: Promise<unknown> = Promise.resolve();
studyTables.reload = (t) => (t.studyTable && taken.has(t.tableId) && specOf(get().study, t.studyTable) && get().path && !get().demo ? readInTurn(t.tableId, t.studyTable, true) : null);
/** A rename, and its Undo, reach the open table at once: its rows written again under the study's names, saved or not - Data and Results said
 *  the old name until the next round, and an Undone rename left the table with a name nothing asked for (its input vanished). */
function followRename(tableId: string, id: string): void { void readInTurn(tableId, id, false).catch(notifyError); }
/** The open table of the study read again - ONE way, one at a time: written under the names the study has now, read, and taken with the names that
 *  changed since. Two readers at once (a rename followed, and a round's rows coming in) each put their own names over the other's: the ticks were lost,
 *  or the old name came back. again: also when no name changed (a round came back). */
function readInTurn(tableId: string, id: string, again: boolean): Promise<void> {
  const my = doc;
  const turn = renaming.catch(() => undefined).then(async () => {
    const study = get().study;
    if (!isDoc(my) || !study || !get().path) return;
    const now = specOf(study, id)?.rename ?? {}, was = namedAs.get(tableId) ?? (again ? now : null);
    if (!was) return;
    const to = changedNames(was, now);
    if (again || Object.keys(to).length) {
      await studyApi.wholeTable(get().path, id, study);
      const r = await reread(tableId);
      if (!isDoc(my)) return;
      applying = true;
      try { useSweeps.setState((x) => ({ studies: x.studies.map((y) => (y.tableId === tableId ? renamed(y, r, to) : y)) })); } finally { applying = false; }
      if (renameOf(study, id) !== renameOf(get().study, id)) { namedAs.set(tableId, now); return; }          // (renamed again meanwhile: that one follows)
    }
    const i = useSweeps.getState().studies.findIndex((x) => x.tableId === tableId);
    if (i < 0) return;
    namedAs.delete(tableId);
    writeTable(i, id);
    stale.add(tableId);
    answerStale();
  });
  renaming = turn;
  return turn;
}
/** The decision, a line of the journal too: what was chosen and why - or that it was taken back. */
const chosenKey = (s: Study | null): string => JSON.stringify((s as { chosen?: { set?: unknown; why?: string } } | null)?.chosen ?? null, (k, v) => (["when", "best", "goal"].includes(k) ? undefined : v));
function sayChoice(s: Study): void {
  const e = chosenEntry((s as { chosen?: { set: Record<string, string | number>; why?: string } }).chosen);
  applying = true;
  try { useSweeps.setState((x) => ({ studies: x.studies.map((y) => (y.studyTable && taken.has(y.tableId) ? { ...y, log: withEntry(y.log, e) } : y)) })); }
  finally { applying = false; }
}
function answerStale(): void {
  const st = useSweeps.getState(), t = st.studies[st.active];
  if (!t || !stale.delete(t.tableId)) return;
  st.refreshSummary();
  st.evaluate();
}
let askedBy = "";                        // the table whose own edit is being written into the study

/** A file of the study's tables (a round's results) shown in the Data step: the open table read from it, or opened
 *  now as that study table (its roles and goal, C11). The navigator's rounds and the first results (SF1). */
/** `stay`: it opens by itself - the step the person is on stays, not for a moment another. */
async function showStudyFile(file: string, table?: string, stay = false): Promise<void> {
  const my = doc, st = useSweeps.getState();
  const i = st.studies.findIndex((s) => s.path === file || s.tables.some((tb) => recipeFiles(tb.recipe).includes(file)));
  if (i < 0) {
    await st.open(file, undefined, table, stay);
    if (table && !isDoc(my)) return;                       // the person is in another study by now
    if (table) applyStudyTable(useSweeps.getState().active, table);
  }
  useSweeps.setState({ active: i < 0 ? useSweeps.getState().active : i, part: "table" });
  if (!stay) useSweeps.getState().setView({ step: "raw" });
}

/** EV0f: a system's one table (every round's runs, a `round` column) shown in the Data step - written again from its
 *  files first, so the rounds that came back since are in it. `round`: the plot shows that round's runs (looking only:
 *  what is computed is the strip's). */
export async function showStudyTable(table: string, round?: number): Promise<void> {
  const my = doc;
  const { path } = await studyApi.wholeTable(get().path, table, inHandNow());
  if (!isDoc(my)) return;
  const st = useSweeps.getState();
  const i = st.studies.findIndex((s) => s.path === path);
  if (i >= 0) { useSweeps.setState({ active: i }); await st.reload(); }        // open already: its rows as they are now
  await showStudyFile(path, table);
  if (round === undefined || !isDoc(my)) return;
  const now = useSweeps.getState();
  lookAt(now.studies[now.active].tableId, { round });
  now.setView({ mode: "runs" });
}

/** A table of the study that was there before any round, shown as it is on the disk (several files of it: as one). */
export async function showReadyTable(table: string): Promise<void> {
  const files = (await studyApi.tables(get().path)).tables.find((x) => x.id === table)?.rounds.flatMap((r) => r.files.filter((f) => f.rows)) ?? [];
  if (files.length === 1) await showStudyFile(files[0].path, table); else await showStudyTable(table);
}

/** EV8: a round came back - a system's one table open in the area follows it (written again from its files, the
 *  shown one read again; one open in another tab says it changed - its banner's Refresh reads it). */
export async function followWholeTables(): Promise<void> {
  const s = get();
  if (!s.study || !s.path || !useSweeps.getState().studies.length) return;
  for (const tb of s.study.tables) {
    const { path } = await studyApi.wholeTable(s.path, tb.id, inHandNow());
    const st = useSweeps.getState(), cur = st.studies[st.active];
    if (cur?.path === path) await st.reload();
    else if (st.studies.some((x) => x.path === path))
      useSweeps.setState((x) => ({ studies: x.studies.map((y) => (y.path === path ? { ...y, changed: true } : y)) }));
  }
}

/** a notice with a way on (*Show in Results*): long enough to read and reach, then gone by itself */
const ROUND_IN_MS = 12000;
/** A value being typed: the screen does not change under it. */
const typing = (): boolean => /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName ?? "") && !document.activeElement?.matches("[type=checkbox], [type=radio]");
let brought = "";                          // the round whose end brought the person to Results: he is not brought twice (its last files may still land)
const roundOfNow = (k: number): string => `${doc}|${get().path}|${k}`;
/** Every round ends in Results by itself (SF, the owner, 2026-12-23; SR11 before it): a round came back and no more are
 *  coming - who waits on Run or Results sees every round's runs in Results at once. Who went to another step meanwhile,
 *  or is typing the next round's values, gets a notice with *Show in Results*; so does everyone while more rounds come. */
async function laterResultsIn(running: boolean, asked: number, came: boolean, gained: boolean): Promise<void> {
  const s = get(), last = s.loopProgress?.last;
  if (!last || !(last.back || gained) || !came || !s.study || !useSweeps.getState().studies.length) return;
  const one = s.study.tables.length === 1;
  const show = async () => { const go = goFlowAfter("results"); await showStudyTable(s.study!.tables[0].id); go(); };
  const waiting = (stepNow() === "next" || stepNow() === "results") && onStudy(useSweeps.getState()) && !typing();
  if (!running && brought === roundOfNow(last.round) && stepNow() === "next") return;      // (he has seen it, and went back to Run)
  if (!running && one && waiting && flowAsked().n === asked) {         // a step clicked since the round came back wins
    // (another table is open and none of the study's is: its own is opened first - Results stood empty under "shown in Results")
    brought = roundOfNow(last.round);
    if (useSweeps.getState().active < 0) { await show(); if (stepNow() === "results") sayRound(true); return; }
    goFlow("results");                                                   // (at once: the table was read with this round already - a jump after a wait took a person who had gone on to Run back)
    sayRound(true);
  } else if (one) sayRound(false, () => { void show().catch(notifyError); });
}
/** THE notice of a round's end, made of the round as it is when it is said (loop.last_said): all of it came back, or how many of how many - never that it came
 *  back when it was stopped, and nothing when nothing did. shown: Results is on the screen; else a way there. */
function sayRound(shown: boolean, show?: () => void): void {
  const last = get().loopProgress?.last, lang = useApp.getState().lang;
  if (!last?.back) return;
  const whole = last.back === last.sent, a = { k: last.round, back: last.back, sent: last.sent };
  const text = translate(lang, shown ? (whole ? "lpRoundInShown" : "lpRoundPartShown") : whole ? "lpRoundIn" : "lpRoundPart", a);
  if (shown) notify(text);
  else useApp.getState().toast({ kind: "info", text, key: "sv-round-in", ms: ROUND_IN_MS, action: { label: translate(lang, "lpShowResults"), run: () => show?.() } });
}

/** How many runs of the study have their result, of every round. */
const resultsOf = (s: Study | null | undefined): number => (s?.history ?? []).reduce((n, r) => n + r.proposals.filter((x) => x.state === "done").length, 0);

/** SF1: round 1 sent from Run - when it finishes with no table open, its table opens, in Results. */
async function firstResultsIn(): Promise<void> {
  // (nothing came back from any round: nothing to open. The last one alone says nothing of those before it)
  if (useSweeps.getState().studies.length || !get().loopProgress?.points.length || (get().loopProgress?.last?.back === 0 && !resultsOf(get().study))) return;
  const my = doc;
  const r = await studyApi.tables(get().path);
  if (!isDoc(my)) return;
  for (const ft of r.tables) for (const rd of ft.rounds) {
    const f = rd.files.find((x) => x.rows);
    if (!f) continue;
    const part = useSweeps.getState().part;
    const first = useSweeps.getState().studies.length === 0;          // a study's first results: shown at once
    const was = flowAsked().n, typed = typing();
    markSeen(rd.files.map((x) => x.mtime));                          // shown: not "new" in the navigator
    await showStudyTable(ft.id);                                     // EV0f: the system's one table, with `round`
    if (!isDoc(my)) return;
    const now = flowAsked();
    // a step clicked while it was read: where that click went stays (not put back to where the round started)
    const back = now.n !== was ? now.part ?? part : part;
    // on Run, or a step with nothing in it yet (EV0b), the round's table is shown; elsewhere - and on Run too, when he pressed it meanwhile - the user stays where they are
    if ((back === "setup" || !PLAN_PARTS.includes(back)) && !(first && back === "run" && !typed && now.n === was)) useSweeps.setState({ part: back });
    const onResults = useSweeps.getState().part === "table";
    if (onResults) useSweeps.getState().setView({ step: "results" });
    if (onResults) brought = roundOfNow(get().loopProgress?.last?.round ?? 0);
    sayRound(onResults, () => goFlow("results"));
    return;
  }
}

/** C11: a study table's file open in the four steps is that table - its goal changed there (an edit, or that edit's
 *  Undo / Redo) is written into the study file's table, so Together's ranking follows. No step of its own: the
 *  table's one step undoes both (C4's one order). What the study cannot hold stays the table's own (`goalToStudy`). */
const asRead = new Map<string, { question: string; goal: Partial<StudyTable> }[]>();   // by the area's tableId, the last ones
const readAs = (tableId: string, question: unknown) => { const q = JSON.stringify(question); return asRead.get(tableId)?.find((x) => x.question === q); };
/** The study's own words for a question it was read as: an Undo back to it puts them back, not a rewrite of them. */
function remember(tableId: string, question: unknown, goal: Partial<StudyTable>): void {
  const q = JSON.stringify(question);
  asRead.set(tableId, [{ question: q, goal }, ...(asRead.get(tableId) ?? []).filter((x) => x.question !== q)].slice(0, 20));
}
function followTableGoals(st: ReturnType<typeof useSweeps.getState>, prev: ReturnType<typeof useSweeps.getState>): void {
  const study = st.common.study;
  if (applying || !study || st.studies === prev.studies) return;
  let source = "";
  let tables = study.tables;
  let options: { tree?: OptionNode } | null = null;
  let judging: ReturnType<typeof mcWriteBack> = null;      // MC: the Goal step's statistic (and chance) are the study's
  for (const t of st.studies) {
    const was = prev.studies.find((x) => x.tableId === t.tableId);
    if (!t.studyTable || !was || was.studyTable !== t.studyTable || was.question === t.question) continue;   // just opened: as read
    const values = Object.fromEntries(t.columns.filter((c) => c.values?.length).map((c) => [c.name, c.values!]));
    source = t.tableId;
    const read = readAs(t.tableId, t.question);
    // back to the goal as it was read (an Undo): the study table's own words again, not a rewrite of them
    // MS-1: the table says its own column names, the study the common ones (`rename`)
    const names = study.tables.find((x) => x.id === t.studyTable)?.rename ?? {};
    const patch = read ? read.goal
      : goalUnder(Object.fromEntries(Object.entries(goalToStudy(t.question, values).patch).filter(([, v]) => v !== undefined)) as Partial<StudyTable>, names);
    // TR9: a working assumption chosen in the table's Columns is the study table's too (the field goes when none is left)
    const assume = JSON.stringify(was.question.assume ?? []) !== JSON.stringify(t.question.assume ?? []) ? t.question.assume ?? [] : null;
    tables = tables.map((x) => {
      if (x.id !== t.studyTable) return x;
      const next = { ...x, ...patch };
      if (assume) { if (assume.length) next.assume = assume; else delete next.assume; }
      return next;
    });
    if (JSON.stringify(was.question.options) !== JSON.stringify(t.question.options)) options = { tree: t.question.options };
    const back = mcWriteBack(study, was.question.monteCarlo, t.question.monteCarlo);
    if (back) judging = back;
  }
  const sameTables = tables === study.tables || JSON.stringify(tables) === JSON.stringify(study.tables);
  if (sameTables && !options && !judging) return;
  let next: Study = { ...study, tables };
  if (options) { if (options.tree) next.options = options.tree; else delete next.options; }    // SX3: one tree per study
  if (judging) next = setMonteCarlo(structuredClone(next), judging);
  askedBy = source;
  try { set({ study: next }); } finally { askedBy = ""; }
  void evaluate();
  void progressOfEdit();          // MS-1: the goal changed in the middle of the rounds - Next runs says so at once
}
useSweeps.subscribe(followTableGoals);

/** SM-E17: the scales the loop measured (kept in the study file at a round's start) are the open table's too, so its
 *  score and the loop's are one number. Not an edit: no Undo step; the table is only answered again. */
function followScales(st: ReturnType<typeof useSweeps.getState>, prev: ReturnType<typeof useSweeps.getState>): void {
  const tables = st.common.study?.tables;
  if (!tables || (tables === prev.common.study?.tables && st.studies.length === prev.studies.length)) return;
  const studies = st.studies.map((x) => {
    const ts = x.studyTable ? termsOf(tables.find((y) => y.id === x.studyTable)?.objective) : [];
    const g = x.question.goals[x.question.active];
    if (!ts.length || !g || g.optimize.length !== ts.length) return x;
    if (!ts.every((a, i) => scaled(a) && a.column === g.optimize[i].column && a.direction === g.optimize[i].direction && a.weight === g.optimize[i].weight)) return x;
    if (ts.every((a, i) => a.lo === g.optimize[i].lo && a.hi === g.optimize[i].hi)) return x;
    const question = materialize({ ...x.question, goals: x.question.goals.map((y) => (y === g ? { ...g, optimize: ts.map(asObjective) } : y)) });
    const read = readAs(x.tableId, x.question);
    if (read) remember(x.tableId, question, read.goal);
    return { ...x, question };
  });
  if (studies.every((x, i) => x === st.studies[i])) return;
  useSweeps.setState({ studies });
  useSweeps.getState().evaluate();
}
useSweeps.subscribe(followScales);
useSweeps.subscribe(followStudyEdits);

/** The study's Set up filled from the table on screen (I have results; the navigator's Set up for a table opened
 *  on its own, C7). False when no table is open. */
export async function setupFromOpenTable(): Promise<boolean> {
  const st = useSweeps.getState(), t = st.studies[st.active];
  if (!t) return false;
  const roles = Object.fromEntries(t.columns.map((c) => [c.name, c.role]));
  const guess = await studyApi.fromTable(t.tableId, roles);
  const { patch } = goalToStudy(upgradeQuestion(t.question));
  const name = t.name.replace(/\.[^.]+$/, "");
  begin({ study: setupFromResults(guess, t.path, name, patch), saved: "", guess }, { keep: t.tableId });
  return true;
}

/** One edit of the study: a step of the area's one Undo; the answer asked again. */
export function editStudy(f: (s: Study) => Study): void {
  const s = get();
  if (!s.study) return;
  const next = f(structuredClone(s.study));
  if (JSON.stringify(next) === JSON.stringify(s.study)) return;
  const study = s.study;
  useSweeps.setState((st) => ({ common: { ...st.common, study: next, past: [...st.common.past.slice(-(SETUP_DEPTH - 1)), study], future: [] },
    undoOrder: [...st.undoOrder, SETUP_KEY], redoOrder: [] }));
  void evaluate();
  void progressOfEdit();
}

/** A choice about a round (not counted, taken by its run numbers, left out, gone on without): one Undo step. They are
 *  kept beside the rounds, never in them - only the engine writes a round (svcore/study.py round_choice). */
export function setRoundChoice(key: RoundChoice, round: number, on: boolean): void {
  editStudy((s) => {
    const v = new Set(roundChoice(s, key));
    if (on) v.add(round); else v.delete(round);
    if (v.size) s[key] = [...v].sort((a, b) => a - b); else delete s[key];
    return s;
  });
}
export const roundChoice = (s: Study | null, key: RoundChoice): number[] => (Array.isArray(s?.[key]) ? (s[key] as number[]) : []);
/** FIN-1 C6: a round's note, a run's star: one Undo step each, beside the rounds as the choices are. */
export function setRoundNote(round: number, text: string): void {
  editStudy((s) => {
    const now = { ...s.round_notes }, v = text.trim();
    if (v) now[round] = v; else delete now[round];
    if (Object.keys(now).length) s.round_notes = now; else delete s.round_notes;
    return s;
  });
}
export const starredOf = (s: Study | null, round: number): number[] => { const v = s?.starred?.[round]; return Array.isArray(v) ? v : []; };
export function setStar(round: number, run: number, on: boolean): void {
  editStudy((s) => {
    const was = starredOf(s, round).filter((n) => n !== run), runs = on ? [...was, run].sort((a, b) => a - b) : was;
    const now = { ...s.starred };
    if (runs.length) now[round] = runs; else delete now[round];
    if (Object.keys(now).length) s.starred = now; else delete s.starred;
    return s;
  });
}
export const setNotCounted = (round: number, on: boolean): void => setRoundChoice("not_counted", round, on);
export const setByNumber = (round: number, on: boolean): void => setRoundChoice("by_number", round, on);
export const setLeftOut = (round: number, on: boolean): void => setRoundChoice("left_out", round, on);
export const setGoneOnWithout = (round: number, on: boolean): void => setRoundChoice("gone_on_without", round, on);

/** A step's study with the rounds of now: a round that ran is not an edit, so no Undo takes it away; a choice about a
 *  round that is gone goes with it. */
function withRounds(step: Study, now: Study): Study {
  const out = { ...step };
  if (now.history) out.history = now.history; else delete out.history;
  const there = new Set((now.history ?? []).map((r) => r.round));
  for (const k of ROUND_CHOICES) {
    const v = roundChoice(out, k).filter((x) => there.has(x));
    if (v.length) out[k] = v; else delete out[k];
  }
  return out;
}
/** The study file's own step back / again - the area's Undo / Redo call them in their order (state.ts). */
function undoSetup(): boolean {
  const s = get();
  if (!s.past.length || !s.study) return false;
  set({ study: withRounds(s.past[s.past.length - 1], s.study), past: s.past.slice(0, -1), future: [s.study, ...s.future] });
  void evaluate();
  void progressOfEdit();
  return true;
}
function redoSetup(): boolean {
  const s = get();
  if (!s.future.length || !s.study) return false;
  set({ study: withRounds(s.future[0], s.study), future: s.future.slice(1), past: [...s.past, s.study] });
  void evaluate();
  void progressOfEdit();
  return true;
}
registerSetupHistory({ undo: undoSetup, redo: redoSetup });
/** The area's one Undo / Redo (kept by these names for the panels and the palette). */
export const undoStudy = (): void => useSweeps.getState().undo();
export const redoStudy = (): void => useSweeps.getState().redo();

/** The study's file as it is now, taken in: what another program (a round that ended, the command line, an agent) wrote
 *  is here, and what was typed since the last save stays typed and unsaved. The steps of Undo have it too, so no Undo
 *  takes it back out. Changed on both sides: what is here stays, and the save asks (E2). */
function takeFile(theirs: Study, stamp?: string): { settings: boolean } {
  const s = get();
  if (stamp !== undefined) fileStamp = stamp;
  if (!s.study || !s.saved) { set({ study: theirs, saved: JSON.stringify(theirs) }); return { settings: false }; }
  const base = JSON.parse(s.saved) as Study;
  const { study, conflicts } = mergeStudy(base, s.study, theirs);
  const step = (x: Study) => mergeStudy(base, x, theirs).study;
  set({ study: JSON.stringify(study) === JSON.stringify(s.study) ? s.study : study, saved: JSON.stringify(baseFor(theirs, base, conflicts)),
    past: s.past.map(step), future: s.future.map(step) });
  return { settings: settingsDiffer(base, theirs) };
}

/** E2: a file another program changed is seen by itself (as an open table's is). Not while a round runs here - its end
 *  is read by the loop's own poll. */
let fileStamp = "", watching = 0;
const WATCH_MS = 2500;
function watch(): void {
  window.clearTimeout(watching);
  const my = doc;
  watching = window.setTimeout(async () => {
    try { await lookAtFile(); } catch { /* the server is away: looked at again */ }
    if (isDoc(my)) watch();
  }, WATCH_MS);
}
export async function lookAtFile(): Promise<void> {
  const s = get(), my = doc;
  if (!s.path || s.demo || !s.study || !fileStamp || saving || s.loopProgress?.running) return;
  const was = fileStamp;
  const { changed } = await studyApi.changed(s.path, was);
  // saved, sent or read here meanwhile: that is what changed
  const moved = () => !isDoc(my) || saving || fileStamp !== was || get().path !== s.path;
  if (!changed || moved()) return;
  const { study, stamp } = await studyApi.open(s.path);
  if (moved()) return;
  const rounds = JSON.stringify(study.history ?? []) !== JSON.stringify(get().study?.history ?? []);
  const { settings } = takeFile(study, stamp);
  if (settings) notify(tr("lpChangedOutside"));
  if (settings || rounds) void evaluate();
  await refreshLoop();
  if (isDoc(my) && get().loopProgress?.running) pollLoop();
  if (rounds && isDoc(my)) await followWholeTables().catch(() => { /* the table stays as shown; Refresh reads it */ });
}

/** The study written to its file. What another program changed there since is kept; a setting changed on both sides is
 *  asked about (`ask`: its keys; "mine" / "theirs", null: not saved - then "" comes back). */
let saving = false;
export async function saveStudyAs(path: string, ask?: (keys: string[]) => Promise<"mine" | "theirs" | null>, itself = true, rounds?: Rounds): Promise<string> {
  const s = get(), my = doc;
  if (!s.study) return "";
  const sent = s.study, base = path === s.path && s.saved ? (JSON.parse(s.saved) as Study) : undefined;
  // *Save as*: the server takes the progress points (and, as asked, the rounds) along
  const was = s.path && path !== s.path && !s.demo ? s.path : undefined;
  saving = true;
  try {
    let r = await studyApi.save(path, sent, { template: s.fromTemplate, base, was, rounds });
    if (r.conflicts?.length && !r.saved) {
      const prefer = ask ? await ask(r.conflicts) : "mine";
      if (!prefer) return "";
      r = await studyApi.save(path, sent, { template: s.fromTemplate, base, prefer, was, rounds });
    }
    if (r.kept) notify(tr("cpKeptOld", { path: r.kept }));
    if (!isDoc(my)) return r.path;
    fileStamp = r.stamp ?? "";
    const now = get(), file = r.study ?? sent;
    // typed while it was written: still typed, and unsaved
    const step = (x: Study) => (base ? mergeStudy(sent, x, file).study : x);
    set({ path: r.path, study: mergeStudy(sent, now.study ?? sent, file).study, saved: JSON.stringify(file), past: now.past.map(step), future: now.future.map(step),
      seenAt: now.seenAt ?? Date.now() / 1000, fromTemplate: undefined, savedAt: Date.now(), savedItself: itself });
    if (r.study && settingsDiffer(sent, now.study ?? sent)) void evaluate();
    if (was) { void evaluate(); void refreshLoop(); }
    if (was && rounds && rounds !== "leave") await tablesOfNewPlace(rounds === "take");
    watch();
    return r.path;
  } finally { saving = false; }
}

/** After *Save as* into another folder: the open tables of the study are the old folder's files - closed, and when the rounds came along
 *  the study's table is read from here, on the step the person is on. */
async function tablesOfNewPlace(took: boolean): Promise<void> {
  const own = useSweeps.getState().studies.filter((t) => t.studyTable).map((t) => t.tableId);
  if (!own.length) return;
  const go = goFlowAfter(stepNow()), first = get().study?.tables[0]?.id;
  for (const id of own) { const i = useSweeps.getState().studies.findIndex((t) => t.tableId === id); if (i >= 0) useSweeps.getState().close(i); }
  if (took && first) await showStudyTable(first);
  go();
}

/** N, O: the tables from outside and the choice for double rows are read by the engine from the study's file. They are
 *  written there at once - they alone: what else was typed stays typed and unsaved - and the study's table is made again. So
 *  an Undo of an added table takes it out of the file too. */
const TABLE_KEYS = ["ready_tables", "table_doubles"] as const;
const tablesKey = (s: Study | null): string => JSON.stringify(TABLE_KEYS.map((k) => s?.[k] ?? null));
let writing = 0;
async function writeTables(): Promise<void> {
  const s = get(), my = doc;
  if (!s.path || s.demo || !s.study?.history?.length || !s.saved || s.loopProgress?.running) return;
  const base = JSON.parse(s.saved) as Study;
  if (tablesKey(base) === tablesKey(s.study)) return;
  if (saving) { writing = window.setTimeout(() => { void writeTables().catch(notifyError); }, 200); return; }
  const next: Study = { ...base };
  for (const k of TABLE_KEYS) { const v = s.study[k]; if (v === undefined) delete next[k]; else (next as unknown as Record<string, unknown>)[k] = v; }
  saving = true;
  try {
    const r = await studyApi.save(s.path, next, { base, prefer: "mine" });
    if (!isDoc(my)) return;
    fileStamp = r.stamp ?? "";
    const file = r.study ?? next, now = get().study;
    set({ saved: JSON.stringify(file), study: now ? mergeStudy(next, now, file).study : now });
  } finally { saving = false; }
  await followWholeTables();
}
useSweeps.subscribe((st, prev) => {
  if (st.common.study === prev.common.study || !st.common.study || tablesKey(st.common.study) === tablesKey(prev.common.study) && st.common.loopProgress === prev.common.loopProgress) return;
  window.clearTimeout(writing);
  writing = window.setTimeout(() => { void writeTables().catch(notifyError); }, 30);
});
/** What is still being written of them (the strip says *reading* meanwhile). */
export const tablesPending = (s = get()): boolean => !!s.path && !s.demo && !!s.saved && !!s.study?.history?.length && tablesKey(JSON.parse(s.saved) as Study) !== tablesKey(s.study);

/** B7: *Count by number* / *Leave out* for a round whose rows did not match (null: neither) - written by the server into the
 *  study's file (the round's table is made again with it), then read. The study must be saved. */
export async function chooseUnmatched(round: number, choice: "by_number" | "left_out" | null): Promise<void> {
  const my = doc, path = get().path;
  await studyApi.unmatched(path, round, choice);
  const { study, stamp } = await studyApi.open(path);          // written for the user: no "another program changed it"
  if (!isDoc(my)) return;
  takeFile(study, stamp);
  await followWholeTables();
  await refreshLoop();
}

/** A round's failed runs sent again, followed to their end here: then the study's table is made again with what came. */
export async function rerunRound(round: number): Promise<number> { const my = doc; return followed(await studyApi.rerunFailed(get().path, round), my); }
/** *Run the N that are missing*: of these rounds, each run that has no result, once. */
export async function runLost(rounds: number[], table?: string): Promise<number> { const my = doc; return followed(await studyApi.runLost(get().path, rounds, table), my); }
function followed({ again }: { again: number }, my: typeof doc): number {
  void (async () => {
    do { await new Promise((r) => window.setTimeout(r, pollWait(answerTook))); if (!isDoc(my)) return; await refreshLoop(); } while (isDoc(my) && get().loopProgress?.running);
    if (!isDoc(my)) return;
    await lookAtFile();
    await followWholeTables();
    await refreshLoop();
  })().catch(notifyError);
  return again;
}

/** A round's files opened: what they hold is seen - only rounds written later stay *new*. */
export function markSeen(mtimes: (number | null)[]): void {
  const m = Math.max(get().seenAt ?? 0, ...mtimes.map((x) => x ?? 0));
  if (m > 0) set({ seenAt: m });
}

export const isUnsaved = (s = get()): boolean => !!s.study && JSON.stringify(s.study) !== s.saved;

/** W15: the next runs (written into the round's folder and the study's history - the study must be saved). */
export async function suggestNext(shown?: string): Promise<NextRunsResult> {
  const my = doc;
  const r = await studyApi.nextRuns({ ...reqOf(), write: true, as_shown: true, ...(shown ? { shown } : {}) });
  // the history the backend wrote is the study now (opened again, so a later Save keeps it)
  const { study, stamp } = await studyApi.open(get().path);
  if (isDoc(my)) { takeFile(study, stamp); set({ next: r }); await refreshLoop(); }        // (which round is next, and what is written, are said by it)
  return r;
}

/** W17: the exact command (nothing run), then - confirmed - the round sent; the runs' states polled. */
export async function launcherCommand(round?: number): Promise<LauncherSubmitResult> {
  const r = await studyApi.submit(get().path, false, undefined, round);
  set({ submit: r });
  return r;
}
export async function sendToLauncher(clean?: boolean, round?: number): Promise<void> {
  if (!landed) landed = cameBack(get().loopProgress);
  const r = await studyApi.submit(get().path, true, clean, round);
  set({ submit: r });
  pollLoop();                                                    // followed to its end as a round of the loop is: its point, its table, Results
  await pollStatus(round);
}
let polling = 0;
async function pollStatus(round?: number): Promise<void> {
  window.clearTimeout(polling);
  const my = doc;
  try {
    const st = await studyApi.status(get().path, true, round);
    if (!isDoc(my)) return;
    set({ status: st });
    if (!st.finished && !st.timed_out) polling = window.setTimeout(() => { void pollStatus(round); }, 1500);
    else void evaluate();
  } catch (e) { if (isDoc(my)) set({ error: (e as Error).message }); }
}

/** W18: the demo's buttons; its progress polled while it runs. */
let demoPoll = 0;
export async function demoAction(action: "next" | "run" | "reset" | "stop"): Promise<void> {
  set({ error: "" });
  try {
    const p = await studyApi.demoStep(get().path, action);
    set({ demoProgress: p });
    if (action !== "reset") pollDemo();
    else if (p.started_over?.moved_to) notify(tr("lpStartedOverTo", { path: marked`\u2066${p.started_over.moved_to}\u2069` }));
  } catch (e) { set({ error: (e as Error).message }); }
}
function pollDemo(): void {
  window.clearTimeout(demoPoll);
  const my = doc;
  demoPoll = window.setTimeout(async () => {
    try {
      const p: DemoProgress = await studyApi.demoProgress(get().path);
      if (!isDoc(my)) return;
      set({ demoProgress: p });
      if (p.running) pollDemo();
    } catch (e) { set({ error: (e as Error).message }); }
  }, 400);
}

/** The loop (any study with a launcher command): Next round / Run until converged / Stop / Reset, polled while
 *  it runs; the answer and the study (its history) follow each finished round. */
let loopPoll = 0;
/** The rounds with results that are on the screen already, while a run is followed (-1: none is). Counted from before the
 *  round was sent: the file's own watch or an edit asks for the progress too, and a quick round is over by the first
 *  answer - compared with the progress last seen, its results were never brought in. */
let landed = "";
/** What came back so far, as one word: the rounds with a point and the runs that are done - a round gone on with has no new point
 *  and new results all the same (U7). */
const cameBack = (p: LoopProgress | null | undefined): string => `${p?.points.length ?? 0}/${p?.points.at(-1)?.runs ?? 0}`;
const doneNow = (p: LoopProgress | null | undefined): number => p?.last?.back ?? 0;
const doneOf = (x: string): number => Number(x.split("/")[1] ?? 0);
/** true: the server took it. */
export async function loopAction(action: "next" | "run" | "stop" | "stop_now" | "go_on" | "reset", clean?: boolean, more?: LoopMore): Promise<boolean> {
  set({ error: "" });
  const my = doc;
  try {
    if ((action === "next" || action === "run") && (isUnsaved() || !get().path)) throw new Error("save");
    if (!landed && (action === "next" || action === "run")) landed = cameBack(get().loopProgress);
    const p = await studyApi.loop(get().path, action, clean, more);
    if (!isDoc(my)) return true;
    answered = ++asks;                    // (what was asked before the press knows nothing of it)
    set({ loopProgress: p });
    if (action !== "reset") pollLoop();
    return true;
  } catch (e) {
    if ((e as Error).message === "save") throw e;
    if (!isDoc(my)) return false;
    landed = "";
    // E2: refused because another program runs it - who and which round, and its rounds followed here
    await refreshLoop();
    const by = get().loopProgress?.runner;
    if (!isDoc(my)) return false;
    set({ error: by ? runnerSaid(by) : refusedWords(tr, e as Error) });
    if (by) pollLoop();
    return false;
  }
}
/** Who runs the study now, in a sentence. */
const runnerSaid = (r: NonNullable<LoopProgress["runner"]>): string => tr(r.round ? "lpRunnerRound" : "lpRunner",
  { who: tr(r.by === "cli" ? "lpRunnerCli" : "lpRunnerApp"), k: r.round ?? 0, host: r.host ?? "", since: (r.since ?? "").slice(11, 16) });

/** Round 1 again (the owner, 2026-12-14): the rounds forgotten, their folders moved aside into old_<date> (kept, not
 *  read); the study opened again without its history. Returns where each thing went. */
export async function startOver(): Promise<StartedOver | undefined> {
  const my = doc;
  const r = await studyApi.loop(get().path, "start_over");
  const { study, stamp } = await studyApi.open(get().path);
  if (!isDoc(my)) return r.started_over;
  takeFile(study, stamp);
  answered = ++asks;                      // (what was asked before the press knows nothing of it)
  set({ loopProgress: r, next: null, submit: null, status: null, error: "", result: null });
  // the forgotten rounds' table is no longer the study's: Results, Data and Columns must not go on with its star
  const st = useSweeps.getState();
  for (let i = st.studies.length - 1; i >= 0; i--) if (st.studies[i].studyTable) useSweeps.getState().close(i);
  void evaluate();
  return r.started_over;
}
export async function refreshLoop(): Promise<void> {
  if (!get().path || get().demo) return;
  const my = doc;
  if (!watching && get().study && fileStamp) watch();         // a study put back (Clear all's Undo): its file is followed again
  try {
    const p = await askProgress(get().path);
    if (!isDoc(my) || !p) return;
    // the file's own; what is not saved in it yet (a study back from waiting: gone on without a value) is said as it is here, as Results do
    if (!p.running && isUnsaved() && get().study?.history?.length) {
      const now = await studyApi.loopProgressNow(get().path, get().study!).catch(() => p);
      if (isDoc(my) && !get().loopProgress?.running) set({ loopProgress: now });
    } else set({ loopProgress: p });
    // whoever asked: results still on their way are asked for again till they are in - "still looking (4 s)" stood there for good after a crash
    if (!p.running && p.arriving) pollLoop(LATE_MS);
  } catch { /* a study never run: nothing to show */ }
}
/** MS-1: the study was edited (or an edit undone) while it has rounds - the loop's progress for the study as it is
 *  now, unsaved: the goal changed, a column added or renamed... is said on Next runs at once. Not while a round runs
 *  (the poll reads the saved file); the last answer asked for wins. */
let progressAsk = 0;
async function progressOfEdit(): Promise<void> {
  const s = get();
  if (!s.path || s.demo || !s.study || !s.study.history?.length || s.loopProgress?.running) return;
  const mine = ++progressAsk;
  try {
    const p = await studyApi.loopProgressNow(s.path, s.study);
    if (mine === progressAsk && !get().loopProgress?.running && get().path === s.path) set({ loopProgress: p });
  } catch { /* the study cannot be read as it is: Together says why */ }
}
let missed = 0, missedSaid = "", cameSince = false;
const MISSES_SAID = 3;
const LATE_MS = 3000;
let roundError = "";                      // what was said of the last round: gone when it is no longer so
let answerTook = 0;                       // ms the last progress answer took (pollWait)
let asks = 0, answered = 0;               // the questions sent, and the newest one whose answer is on the screen
/** The loop's progress, timed. null: a later question (the poll's, a press's) was answered before this one - what it says is over. */
async function askProgress(path: string): Promise<LoopProgress | null> {
  const t0 = performance.now(), mine = ++asks;
  const p = await studyApi.loopProgress(path);
  if (mine < answered) return null;
  answered = mine;
  answerTook = performance.now() - t0;
  return p;
}
function pollLoop(pause = 0): void {
  window.clearTimeout(loopPoll);
  if (!landed) landed = cameBack(get().loopProgress);
  const my = doc;
  loopPoll = window.setTimeout(async () => {
    try {
      const soFar = get().loopProgress?.so_far?.at, doneWas = doneNow(get().loopProgress);
      const p = await askProgress(get().path);
      if (!isDoc(my)) return;
      if (!p) { pollLoop(); return; }
      const before = landed;
      landed = p.running ? cameBack(p) : "";
      const more = cameBack(p) !== before, late = pause > 0, ended = !p.running && !late;
      // the round's point is seen a moment before its end: its last rows are in the table only at the end - read again then, and Results opens then
      const came = doneOf(cameBack(p)) > doneOf(before) || (ended && cameSince);
      cameSince = !ended && (came || cameSince);
      set({ loopProgress: p });
      // U5: the table was made again with what came so far: the one open here follows it
      if (p.running && !more && p.so_far && p.so_far.at !== soFar) void followWholeTables().catch(() => { /* it stays as shown */ });
      // (a round just sent is in the file and not here yet: its command, its folder and its runs are asked by the study)
      const behind = p.round > (get().study?.history?.at(-1)?.round ?? 0);
      if (more || !p.running || behind) {
        // a round finished: its results are in the ranking now. What was typed while it ran stays (takeFile); a round
        // nothing came back from adds no point, but it was sent
        const asked = flowAsked().n;
        const { study, stamp } = await studyApi.open(get().path);
        if (!isDoc(my)) return;
        const had = resultsOf(get().study);
        takeFile(study, stamp);
        const gained = resultsOf(get().study) > had;                       // (of a round before the last, too: several were over before this was asked)
        if (more || ended || (late && (doneNow(p) !== doneWas || !p.arriving))) {      // (nor looked for any more: what did not come back is said now)
          void evaluate();
          // its first table opens in Results; with another table open already, it comes in as a later round's does
          if (!useSweeps.getState().studies.length) void firstResultsIn().catch(notifyError);
          else void followWholeTables().catch(() => { /* the table stays as shown; Refresh reads it */ })
            .then(() => (isDoc(my) ? laterResultsIn(p.running || late, asked, came || (late && doneNow(p) > doneWas), gained) : undefined)).catch(notifyError);
        }
        if (!p.running && isUnsaved()) void progressOfEdit();
      }
      if (get().away) set({ away: false });
      if (p.running) pollLoop();
      // it ended, and results of it may still be on their way: looked at again by itself, till they are in or it is late enough
      else if (p.arriving) pollLoop(LATE_MS);
      if (!p.running) set({ error: p.error || (get().error === roundError ? "" : get().error) });
      roundError = p.error;
      if (missed >= MISSES_SAID && get().error === missedSaid) set({ error: "" });
      missed = 0;
    } catch (e) {
      // one answer missed is not the end of the round: asked again, and said only when it goes on
      if (!isDoc(my)) return;
      if (++missed >= MISSES_SAID) set({ error: (missedSaid = (e as Error).message), away: true });
      // (its end not seen yet, or its results still looked for: asked again)
      if (get().loopProgress?.running !== false) pollLoop();
      else if (get().loopProgress?.arriving) pollLoop(LATE_MS);
    }
  }, missed && !pause ? Math.min(600 * 2 ** missed, 10000) : Math.max(pause, pollWait(answerTook)));
}

export function closePanel(): void {
  doc++; seq++; landed = "";
  for (const x of [loopPoll, polling, demoPoll, watching]) window.clearTimeout(x);
  watching = 0;
  if (useSweeps.getState().active < 0) useSweeps.setState({ active: 0 });
  set({ ...EMPTY });
}

// the file dialogs open beside the study, or beside the table that is worked on
registerPlace("sweeps", () => {
  const s = get(), st = useSweeps.getState(), of = (p: string) => p.replace(/[\\/][^\\/]*$/, "");
  if (s.open && !s.demo) return s.path ? of(s.path) : (s.study && studyPlace(s.study).folder) || null;
  const t = st.studies[st.active];
  return t?.path ? of(t.path) : null;
});

// W14: what the e2e tests wait on
(window as unknown as { __svStudy: unknown }).__svStudy = { state: () => get(), edit: editStudy };

/* COH-7: the study file is the Sweeps area's own unsaved work - the tables are autosaved (state.ts), the study file
   is not. It counts while it needs a file of its own (opened from one, or more than one table / a Set up): the top
   row shows its name with the unsaved dot, and closing the window asks, as for the session. */
export const studyNeedsFile = (s = get()): boolean =>
  !!s.study && !s.demo && (!!s.path || fileKind(s.study, useSweeps.getState().studies.length) === "svstudy");
export function studyFileName(s = get()): string {
  const base = s.path ? s.path.replace(/\\/g, "/").split("/").pop()! : "";
  return (base.toLowerCase().endsWith(STUDY_EXT) ? base.slice(0, -STUDY_EXT.length) : base) || s.study?.name || "";
}
const tr: TFn = (k, v) => translate(useApp.getState().lang, k, v);
registerWork({
  dirty: () => studyNeedsFile() && isUnsaved(),
  what: () => tr("swStudyUnsaved", { name: studyFileName() || tr("wsUntitled") }),
  save: async () => (await import("../components/sweeps/StudyPanel")).saveStudyDialog(tr, false, true),
});
useSweeps.subscribe((st, prev) => { if (st.common !== prev.common || st.studies.length !== prev.studies.length) workChanged(); });
