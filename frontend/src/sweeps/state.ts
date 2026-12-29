/* The Sweeps area's own store - apart from the Recordings workspace (`useApp().ws`): nothing here
   goes into sessions, templates, undo or the Recordings autosave (areas.ts, step 3).

   A study = one open table: its columns (role and scale - guessed, then the user's), the question
   (must hold across, goal, conditions, new columns), how it is shown (the view) and the answer.
   Every change to the roles or the question asks the server again (debounced); a change to the
   view only redraws. */
import { heldOf } from "./coverage";
import { PLAN_PARTS, flowGo, flowStep, type FlowAt, type FlowStep } from "./flow";
import { columnsOf, landed, named } from "./heldSets";
import { freeColor, freeze, fromBrush, groupMask, setIds, upgradeGroups, type Group } from "./groups";
import { create } from "zustand";
import { getPrefValue } from "../prefs";
import { sweepApi, type Role, type Scale, type SweepOpened, type TableRecipe } from "./api";
import { notify, notifyError } from "./notify";
import { translate } from "../i18n";
import { joined, nameIn } from "../i18n/drawn";
import { useApp } from "../store";
import { decodeCol, whereMeasured } from "./decode";
import { filterParts, runsTabAsk } from "./tabs";
import { emptyQuestion, emptyView, materialize, newGoal, normCenter, upgradeQuestion, type Answer, type Condition, type Filter, type GoalVariant, type LogEntry, type Question, type View } from "./model";
import { changes, entry, withEntry, withIteration } from "./journal";
import { isOwn, onStudy, putKept, type KeptStudy } from "./keptStudies";
import { AXES_OFF_KEPT, ORDER_DEPTH, SETUP_KEY, SHUT, UNDO_DEPTH, UNDO_MERGE_MS, UNDO_SAME_ACTION_MS, applySnap, changedKind, drawOf, emptyCommon, emptyHistory, fits, formulaColumns, memoryKey, onTable, recipeFiles, remember, savedHere, savedOf, setupHistory, snapOf, tableKey, wireQuestion, nextAxes, readsBack, tablesRead } from "./studyState";
import { savedNow } from "./renamed";
import { closedOf, fromFiles, hasWork, putClosed, withoutClosed } from "./closedTables";
import { FILE_NOTICE } from "./refused";
import { isLost, onLostTable } from "./stillOpen";
import type { Part, SavedStudy, Study, StudyColumn, SweepsState, TemplateResult } from "./studyState";
export * from "./studyState";

// the store's own clocks: the debounce, the answers on their way (an older one is dropped)
let timer = 0;
// the last evaluate asked for, per table: an older answer is dropped, an answer for a table that is no longer the
// active one still lands on its own study (else that study stays `evaluating` - the spinner, idle() - for ever)
const evalSeq = new Map<string, number>();
let seq = 0;
let reading: Promise<void> | null = null;           // a step back that reads a file again: the next step waits for it
let runsSeq = 0;           // the last refreshRuns asked for (an older answer is dropped)
const reopened = new Set<string>();
export const samePath = (a: string, b: string): boolean => !!a && a.replace(/\\/g, "/") === b.replace(/\\/g, "/");
/** The app was started again under the open page: the table made again under its id, of what it was opened of. why: what is said when it cannot be. */
async function reopen(id: string, why: unknown): Promise<void> {
  const tb = useSweeps.getState().studies.flatMap((s) => s.tables).find((x) => x.id === id);
  if (!tb || !("path" in tb.recipe || "merge" in tb.recipe)) throw why;
  await sweepApi.reopen(id, tb.recipe as TableRecipe, tb.name);
}
onLostTable((id) => reopen(id, new Error(id)));
/** A table read again from its files, also after the app was started again. */
export async function reread(id: string): Promise<SweepOpened> {
  try { return await sweepApi.reload(id); } catch (e) {
    if (!isLost(e)) throw e;
    await reopen(id, e);
    return sweepApi.reload(id);
  }
}
/** How the open table of the study in hand is read again (studyStore.ts readInTurn); null: a table by itself. */
export const studyTables: { reload: (t: Study) => Promise<void> | null } = { reload: () => null };
let runsPending = false;   // ... and still on its way (the e2e tests wait for it: __svSweeps.idle)
let tabSeq = 0, tabPending = false;   // the same for refreshRunsTab (FT9)
let askPending = false;      // W11: an evaluate asked for, still in its debounce

/** TR9: the question with `column` among the working assumptions or not (the field goes when none is left). */
function withAssume(q: Question, column: string, on: boolean): Question {
  const had = q.assume ?? [];
  if (had.includes(column) === on) return q;
  const assume = on ? [...had, column] : had.filter((x) => x !== column);
  const n: Question = { ...q, assume };
  if (!assume.length) delete n.assume;
  return n;
}

/** What a person closed, by its key in the one Undo's order: the studies whole (their own steps, their answers), each where it stood. */
const shut = new Map<string, { studies: { s: Study; at: number }[]; active: number; part: Part; also?: { back: () => void; again: () => void } }>();
let shutN = 0;

export const useSweeps = create<SweepsState>((set, get) => {
  /** Close (true) or bring back what one step closed; false: there is nothing of it to do. */
  const stepShut = (key: string, close: boolean): boolean => {
    const x = shut.get(key);
    if (!x) return false;
    if (close) {
      for (const y of x.studies) { const i = get().studies.findIndex((s) => s.tableId === y.s.tableId); if (i >= 0) { y.s = get().studies[i]; get().close(i); } }
      x.also?.again();
      return true;
    }
    // (opened again from its file since: that one is it)
    const back = x.studies.filter((y) => !get().studies.some((s) => s.tableId === y.s.tableId || !y.s.studyTable && !s.studyTable && samePath(s.path, y.s.path)));
    if (!back.length && !x.also) return false;
    x.also?.back();
    set((st) => {
      const studies = [...st.studies];
      for (const y of back) studies.splice(Math.min(y.at, studies.length), 0, { ...y.s, evaluating: false });
      return { studies, active: Math.max(0, Math.min(x.active, studies.length - 1)), part: x.part, closed: back.reduce((l, y) => withoutClosed(l, y.s.path), st.closed) };
    });
    if (back.length) { refreshSummary(); get().evaluate(); }
    return true;
  };
  /** Change the active study. A change to its roles, question or what is shown is one undo step
   *  (consecutive changes of the same kind within UNDO_MERGE_MS are one) and goes into the journal
   *  (`as`: the action's own line instead of what changed); `track: false` is for what the app does
   *  by itself (answers, summaries, a re-read file). */
  const patch = (f: (s: Study) => Study, track = true, as?: LogEntry) => set((st) => {
    let step: "" | "new" | "merged" = "";
    const studies = st.studies.map((s, i) => {
      if (i !== st.active) return s;
      let n = f(s);
      if (!track || n === s) return n;
      const kind = changedKind(s, n);
      if (!kind) return n;
      // the journal: this action as one line (`as`), or what changed
      n = { ...n, log: (as ? [as] : changes(s, n)).reduce(withEntry, n.log) };
      const h = s.history, now = Date.now();
      // one step: the same kind of change again soon, or a second change made by the same action
      // - and only when no step was made elsewhere in between (the one Undo's order)
      const same = h.past.length > 0 && st.undoOrder[st.undoOrder.length - 1] === tableKey(s)
        && ((kind === h.kind && now - h.at < UNDO_MERGE_MS) || now - h.at < UNDO_SAME_ACTION_MS);
      step = same ? "merged" : "new";
      const past = same ? h.past : [...h.past, snapOf(s)].slice(-UNDO_DEPTH);
      return { ...n, history: { past, future: [], kind, at: now } };
    });
    if (!step) return { studies };
    const key = tableKey(studies[st.active]);
    return { studies, redoOrder: [], undoOrder: step === "new" ? [...st.undoOrder, key].slice(-ORDER_DEPTH) : st.undoOrder };
  });
  const forget = (x: Study): Study => ({ ...x, history: emptyHistory() });
  /** the active table's own step back / again (the one Undo's order picks the table). A step that read a file otherwise reads it so again first: the
   *  files are read, then the step is put back whole; when one cannot be read nothing changes, and it is said (`failed` puts the order back). */
  const stepTable = (back: boolean, failed: () => void) => {
    const s = get().studies[get().active], steps = back ? s?.history.past : s?.history.future, snap = steps?.[steps.length - 1];
    if (!s || !snap) return;
    const put = (now?: Map<string, SweepOpened>) => {
      set((st) => ({ studies: st.studies.map((y) => {
        if (y.tableId !== s.tableId) return y;
        const kept = snapOf(y), n = applySnap(now ? tablesRead(y, now) : y, snap), { past, future } = y.history;
        remember(n);
        return { ...n, history: back ? { past: past.slice(0, -1), future: [...future, kept], kind: "", at: 0 } : { past: [...past, kept], future: future.slice(0, -1), kind: "", at: 0 } };
      }) }));
      refreshSummary();
      get().evaluate();
    };
    const again = readsBack(s, snap);
    if (!again.length) { put(); return; }
    reading = (async () => {
      const now = new Map<string, SweepOpened>();
      for (const x of again) now.set(x.id, await sweepApi.readAs(x.id, x.path, x.read));
      put(now);
    })().catch((e) => { failed(); notifyError(e); }).finally(() => { reading = null; });
  };
  const ask = () => { window.clearTimeout(timer); askPending = true; timer = window.setTimeout(() => { askPending = false; get().evaluate(); }, 200); };
  const readBy = (s?: Study) => (s ? [...s.question.conditions.map((c) => `${c.column} ${s.tables?.some((x) => x.opened?.notNumbers) ? `${c.op} ${c.value}` : ""}`), ...s.question.objectives.map((o) => o.column), s.question.goal?.column ?? ""].join("\n") : "");
  const patchQ = (f: (q: Question) => Question) => {
    const was = readBy(get().studies[get().active]);
    patch((s) => ({ ...s, question: f(s.question) })); ask();
    if (readBy(get().studies[get().active]) !== was) refreshSummary();       // (which rows have no result is by the columns that are read)
  };
  /** change the active goal; the question's goal, conditions and objectives follow it */
  const patchG = (f: (g: GoalVariant) => GoalVariant) => patchQ((q) => {
    const goals = q.goals.map((g, i) => (i === q.active ? f(g) : g));
    return materialize({ ...q, goals });
  });
  const patchV = (f: (v: View) => View, again = false) => { patch((s) => ({ ...s, view: named(f(s.view), s.view, s.answer) })); if (again) ask(); };
  const refreshSummary = () => {
    const s = get().studies[get().active];
    if (!s) return;
    const w = wireQuestion(s);
    // SF-1: a run has no result when an output the goal or a limit reads is empty - not any column of the table
    const need = [...new Set([...s.question.conditions.map((c) => c.column), ...s.question.objectives.map((o) => o.column), ...(s.question.goal ? [s.question.goal.column] : [])])];
    sweepApi.summary(s.tableId, w.roles, s.question.holdValues, { need, ...(s.summary.notNumbers || s.tables.some((x) => x.opened?.notNumbers) ? { judged: { goal: w.goal, objectives: w.objectives, conditions: w.conditions, derived: w.derived } } : {}), ...(w.cells || w.rowFilter ? { cells: w.cells, rowFilter: w.rowFilter, derived: w.derived } : {}) })
      .then((summary) => patch((x) => (x.tableId === s.tableId ? { ...x, summary } : x), false))
      .catch((e) => set({ error: (e as Error).message }));
  };
  /** a table the server opened, as a new study: the user's remembered roles, or a saved study's */
  const add = (r: SweepOpened, kept?: SavedStudy, extra?: Partial<Study>, stay = false) => {
    const saved = kept && savedNow(kept, r);
    const mem = getPrefValue<Record<string, { role: Role; scale: Scale }>>(memoryKey(r.columns)) ?? {};
    const from = saved ? Object.fromEntries(saved.columns.map((c) => [c.name, c])) : mem;
    const columns: StudyColumn[] = r.columns.map((c) => ({ ...c, guessRole: c.role, guessScale: c.scale,
      role: from[c.name]?.role ?? c.role, scale: from[c.name]?.scale ?? c.scale }));
    const study: Study = { tableId: r.id, path: r.path, name: r.name, rows: r.rows, seconds: r.seconds, columns,
      head: r.head, summary: r.summary,
      question: saved ? upgradeQuestion(saved.question) : emptyQuestion(),
      view: saved ? { ...emptyView(), ...saved.view, pinned: null, groups: upgradeGroups(saved.view.groups) } : emptyView(),
      answer: null, evaluating: false, evalError: "", changed: false, offer: null,
      sources: r.path ? [r.path.split(/[\\/]/).pop()!] : [r.name], merged: [], history: emptyHistory(),
      // a saved study goes on with its journal; a table opened now starts one
      // a saved study goes on with its journal; a table opened now starts an empty one (opening it
      // is not a step of the analysis: Where it comes from names the tables)
      log: saved?.log ?? [], iterations: saved?.iterations ?? [],
      ...(saved?.name ? { savedAs: saved.name } : {}),
      ...(saved?.studyTable ? { studyTable: saved.studyTable } : {}),
      ...(saved?.file ? { file: saved.file } : {}),
      tables: [{ id: r.id, name: r.name, recipe: r.recipe ?? (r.path ? { path: r.path } : {}), opened: r, merged: !!r.recipe && "merge" in r.recipe }],
      use: 0, shown: 0, picked: [], ...extra };
    // the table always opens; with no parameter column yet, the columns come first - say which they are
    if (!columns.some((c) => c.role === "param")) study.view = { ...study.view, left: "columns" };
    // a study's table opens by itself while the person is on another step (Columns, Run): it opens on that step - for a moment on Data, the page
    // was built anew and what was being typed on it was gone
    if (stay) {
      const now = get(), shown = now.studies[now.active]?.view;
      const at = { common: now.common.open, systems: now.common.study?.tables.length ?? 0 };
      const step = flowStep({ ...at, part: now.part, table: shown ? { step: shown.step, center: shown.center } : null });
      study.view = { ...study.view, ...flowGo({ ...at, part: "table", table: { step: study.view.step, center: study.view.center } }, step)?.view };
    }
    if (!saved) study.offer = get().templates.find((t) => fits(t, columns))?.name ?? null;
    set((st) => ({ studies: [...st.studies, study], active: st.studies.length, busy: false, closed: study.studyTable ? st.closed : withoutClosed(st.closed, r.path) }));
    if (Object.keys(from).length) refreshSummary();
    get().evaluate();
  };
  /** SF-1: a table that joins the study (added, or made of others) is the one worked on - it was only shown, and the
   *  steps after it went on answering for the first table */
  const workOn = (tb: Study["tables"][number], also: (s: Study) => Study = (s) => s) => {
    patch((s) => { const tables = [...s.tables, tb], i = tables.length - 1; return onTable(also({ ...s, tables, shown: i }), i); }, false);
    refreshSummary();
    get().evaluate();
  };
  /** open a table as a new study (and merge what a saved study merged); throws what went wrong */
  const openOne = async (path: string, saved?: SavedStudy, studyTable?: string, stay = false) => {
    if (!get().templates.length) await get().loadTemplates();
    if (saved?.tables?.length) {
      // a study saved with its tables (2026-11-02): each made again from its recipe, the one in use last
      const [first, ...rest] = saved.tables;
      add(await sweepApi.build(first.recipe, first.name), saved);
      for (const x of rest) {
        const r = await sweepApi.build(x.recipe, x.name);
        patch((s) => ({ ...s, tables: [...s.tables, { id: r.id, name: x.name, recipe: x.recipe, opened: r, merged: "merge" in x.recipe }] }), false);
      }
      const use = Math.max(0, Math.min((saved.use ?? 0), saved.tables.length - 1));
      if (use) {
        patch((s) => onTable({ ...s, shown: use }, use, Object.fromEntries(saved.columns.map((c) => [c.name, c]))), false);
        refreshSummary();
        get().evaluate();
      }
      await keptByRun(saved);
      return;
    }
    const of = get().common.path;
    const r = await sweepApi.open(path);
    // a study's own table read while the person went to another study: not that one's (it opened in it, and the page moved to it)
    if (studyTable && !get().restoring && get().common.path !== of) { set({ busy: false }); return false; }
    add(r, saved, studyTable ? { studyTable } : undefined, stay);      // (the study's own from its first moment on screen)
    for (const m of saved?.merged ?? []) await get().merge(m.path, m.prefer);
    await keptByRun(saved);
  };
  /** An older file kept an edit of a single run by its row: from now on by the run that is there - and it is said (backend by_values.py). */
  const keptByRun = async (saved?: SavedStudy) => {
    const s = get().studies[get().active], q = s?.question;
    if (!saved || !q) return;
    const cells = (q.cells ?? []).filter((c) => !c.run), out = q.exclude.filter((r) => !q.excludeRuns?.[r]);
    if (!cells.length && !out.length) return;
    const { runs } = await sweepApi.runsAt(s.tableId, [...cells.map((c) => c.row), ...out]);
    patch((x) => (x.tableId !== s.tableId ? x : { ...x, question: { ...x.question,
      ...(cells.length ? { cells: (x.question.cells ?? []).map((c) => (!c.run && runs[c.row] ? { ...c, run: runs[c.row], old: true } : c)) } : {}),
      ...(out.length ? { excludeRuns: { ...x.question.excludeRuns, ...Object.fromEntries(out.filter((r) => runs[r]).map((r) => [r, runs[r]])) }, excludeOld: true } : {}) } }), false);
    get().evaluate();
  };
  return {
    studies: [],
    common: emptyCommon(),
    kept: [],
    closed: [],
    part: "",
    undoOrder: [],
    redoOrder: [],
    active: 0,
    busy: false,
    error: "",

    open: async (path, saved, studyTable, stay) => {
      // the same file again: its tab, with the goal, the limits and the decision it has - never a second one beside it that has none
      const there = saved || studyTable ? -1 : get().studies.findIndex((s) => !s.studyTable && samePath(s.path, path));
      if (there >= 0) {
        set({ active: there, error: "" });
        if (get().part === "new" || PLAN_PARTS.includes(get().part) || (get().part && !onStudy(get()))) set({ part: get().common.open ? "table" : "" });
        const lang = useApp.getState().lang;
        notify(translate(lang, "swAlreadyOpen", { name: get().studies[there].name }), "info", undefined, FILE_NOTICE);
        refreshSummary();
        get().evaluate();
        void get().checkChanged();
        return;
      }
      set({ busy: true, error: "" });
      // a table opened from the New study choice or Set up is shown (C6)
      // (J1: or while the study in hand is on a part of its own - Run, together: the tab is this table's)
      try {
        // what was set on this file before its tab was closed, or before the app was: it is the file's
        if (!saved && !studyTable) { await lastRun().catch(() => null); }
        const left = saved || studyTable ? undefined : closedOf(get().closed, path);
        if ((await openOne(path, saved ?? left, studyTable, stay)) === false) return;
        if (left) {
          const lang = useApp.getState().lang;
          useApp.getState().toast({ kind: "info", key: FILE_NOTICE, ms: 12000, text: translate(lang, "swBackAsLeft", { name: get().studies[get().active].name }), action: { label: translate(lang, "swStartOver"), run: () => get().resetStudy() } });
        }
        if (get().part === "new" || PLAN_PARTS.includes(get().part) || (get().part && !onStudy(get()))) set({ part: get().common.open ? "table" : "" });
      } catch (e) { set({ busy: false, error: (e as Error).message }); notify((e as Error).message, "error", undefined, FILE_NOTICE); }   // seen wherever the user is, not only on the welcome card
    },
    templatesOpen: false,
    readAsOpen: false,
    pasteOpen: false,
    tryAsked: false,
    exportOpen: false,
    goalMore: false, columnsPart: null, goodOpen: null,
    emptyHidden: {},
    setEmptyHidden: (tableId, hidden) => set({ emptyHidden: { ...get().emptyHidden, [tableId]: hidden } }),
    restoring: false,
    reopenLast: async () => {
      // TR8: studies already opened this start (by hand, an example) are this start's work - the area mounted again
      // (back from another area or the report) is not a reload; opening the autosave then doubled every study
      if (restoreStarted || restored) return [];
      restoreStarted = true;
      const failed: { name: string; why: string }[] = [];
      let step: FlowStep | undefined;
      set({ restoring: true, busy: true });
      let over = () => {};
      reopening = new Promise<void>((r) => { over = r; });
      try {
        const { doc, damaged } = await lastRun();
        step = doc?.step;
        if (damaged) failed.push({ name: damaged, why: "damaged" });
        for (const s of doc?.studies ?? []) {
          try { await openOne(s.path, s); }
          catch (e) { failed.push({ name: s.path, why: (e as Error).message }); set({ busy: false }); }
        }
        if (doc && get().studies.length) set({ active: Math.max(0, Math.min(doc.active ?? 0, get().studies.length - 1)) });
        // SF-1b: the study in hand as it was, what was typed and not saved included - with no file too
        if (doc?.draft) await (await import("./studyStore")).bringBack({ ...doc.draft, studies: [] }, true);
        else if (doc?.studyFile) await (await import("./studyStore")).openStudyFile(doc.studyFile);
      } catch { /* no autosave: start empty */ }
      // the studies opened again are not changes to undo
      set((st) => ({ restoring: false, busy: false, studies: st.studies.map((x) => ({ ...x, history: emptyHistory() })) }));
      restored = true;
      // where one was: the study is there now, and its step
      if (step) { const m = await import("./goFlow"); m.goFlow(step); }
      over();
      return failed;
    },
    openRows: async (name, columns, rows) => {
      set({ busy: true, error: "" });
      try { add(await sweepApi.openRows(name, columns, rows), undefined, { recordings: true, view: { ...emptyView(), mode: "runs" } }); }   // a row is a recording: a line each
      catch (e) { set({ busy: false, error: (e as Error).message }); }
    },
    saved: () => { const s = get().studies[get().active]; return s ? savedOf(s) : null; },
    merge: async (path, prefer) => {
      const s = get().studies[get().active];
      const keys = s.columns.filter((c) => c.role === "param" || c.role === "hold").map((c) => c.name);
      const r = await sweepApi.merge(s.tableId, path, keys, prefer);
      const byName = new Map(s.columns.map((c) => [c.name, c]));
      const columns: StudyColumn[] = r.columns.map((c) => {
        const old = byName.get(c.name);
        return { ...c, guessRole: c.role, guessScale: c.scale, role: old?.role ?? c.role, scale: old?.scale ?? c.scale };
      });
      // the sets are numbered anew: what undo kept points at other sets
      patch((x) => (x.tableId !== s.tableId ? x : forget({ ...x, columns, rows: r.rows, head: r.head, sources: r.sources,
        merged: [...x.merged, { path, prefer }], view: { ...x.view, scope: { key: "", steps: [] }, pinned: null },
        tables: x.tables.map((tb, j) => (j !== x.use || !("path" in tb.recipe) ? tb
          : { ...tb, opened: { ...tb.opened, ...r }, recipe: { path: tb.recipe.path, merged: [...(tb.recipe.merged ?? []), { path, keys, prefer }] } })),
        log: withEntry(x.log, entry("merge", { name: path, added: r.added, replaced: r.replaced })) })), false);
      refreshSummary();
      get().evaluate();
      return { added: r.added, replaced: r.replaced };
    },
    unmerge: async (i) => {
      const s = get().studies[get().active];
      const m = s.merged[i - 1];
      if (!m) return;
      const r = await sweepApi.unmerge(s.tableId, m.path);
      const byName = new Map(s.columns.map((c) => [c.name, c]));
      const columns: StudyColumn[] = r.columns.map((c) => {
        const old = byName.get(c.name);
        return { ...c, guessRole: c.role, guessScale: c.scale, role: old?.role ?? c.role, scale: old?.scale ?? c.scale };
      });
      patch((x) => (x.tableId !== s.tableId ? x : forget({ ...x, columns, rows: r.rows, head: r.head, sources: r.sources,
        merged: x.merged.filter((_, j) => j !== i - 1), view: { ...x.view, scope: { key: "", steps: [] }, pinned: null },
        tables: x.tables.map((tb, j) => (j !== x.use || !("path" in tb.recipe) ? tb
          : { ...tb, opened: { ...tb.opened, ...r }, recipe: { path: tb.recipe.path, merged: (tb.recipe.merged ?? []).filter((mm) => mm.path !== m.path) } })),
        log: withEntry(x.log, entry("unmerge", { name: m.path })), iterations: x.iterations.filter((it) => it.n <= x.merged.length) })), false);
      refreshSummary();
      get().evaluate();
    },
    addTable: async (path) => {
      const r = await sweepApi.open(path);
      workOn({ id: r.id, name: r.name, recipe: r.recipe ?? { path: r.path }, opened: r, merged: false });
    },
    mergeTables: async (ids, spec) => {
      const s = get().studies[get().active];
      // by its tables' names, in any language: "design_A + design_B + design_C"; the same ones put together again: (2)
      const of = ids.map((id) => s.tables.find((x) => x.id === id)?.name.replace(/\.[a-z0-9]{2,8}$/i, "") ?? ""), short = of.length <= 3 ? of.join(" + ") : `${of[0]} + ${of.length - 1}`;
      const same = s.tables.filter((x) => x.name === short || x.name.startsWith(`${short} (`)).length, name = same ? `${short} (${same + 1})` : short;
      const r = await sweepApi.combine(ids, spec, name);
      if (get().studies[get().active]?.tableId !== s.tableId) return;
      workOn({ id: r.id, name: r.name, recipe: r.recipe ?? {}, opened: r, merged: true },
        (x) => ({ ...x, picked: [], log: withEntry(x.log, entry("merge", { name: spec.names.join(" + "), added: r.rows, replaced: 0 })) }));
    },
    closeTable: (i) => {
      const s = get().studies[get().active];
      const tb = s?.tables[i];
      if (!tb) return;
      if (s.tables.length === 1) { void get().closeTabs([get().active]); return; }
      sweepApi.drop(tb.id).catch(() => { /* already gone */ });
      const left = { ...s, tables: s.tables.filter((_, j) => j !== i), picked: s.picked.filter((x) => x !== tb.id) };
      const fix = (k: number) => (k > i ? k - 1 : k === i ? 0 : k);
      const firstFile = left.tables.find((x) => "path" in x.recipe && x.recipe.path);
      const next: Study = { ...left, shown: fix(s.shown), use: fix(s.use),
        // the study's own file is the first one still in it (the follow / save checks)
        path: i === 0 ? (firstFile && "path" in firstFile.recipe ? firstFile.recipe.path : "") : s.path,
        merged: i === 0 ? [] : s.merged };
      patch(() => (i === s.use ? onTable(next, next.use) : next), false);
      if (i === s.use) { refreshSummary(); get().evaluate(); }
    },
    useTable: (i) => {
      const s = get().studies[get().active];
      if (!s || i === s.use || !s.tables[i]) return;
      patch((x) => onTable(x, i), false);
      refreshSummary();
      get().evaluate();
    },
    setShown: (i) => patch((x) => ({ ...x, shown: i }), false),
    setPicked: (ids) => patch((x) => ({ ...x, picked: ids }), false),
    setSplit: (column) => {
      patchV((v) => ({ ...v, splitValue: null }));
      patchQ((q) => { const n = { ...q }; if (column) n.split = column; else delete n.split; return n; });
    },
    setAcross: (spec) => patch((x) => {
      const question = { ...x.question };
      if (spec) question.across = spec; else delete question.across;
      return { ...x, question };
    }),
    setSplitValue: (value) => patchV((v) => ({ ...v, splitValue: value, scope: { key: "", steps: [] }, pinned: null }), true),
    seeInGoal: (names) => patch((x) => ({ ...x, goalSeen: [...new Set([...(x.goalSeen ?? []), ...names])] }), false),
    setLimits: (cols, p, outputs) => {
      // one change of the goal: every column's at least / at most (null clears it) and what to optimize
      const simple = (c: Condition) => c.mode === "all" && !c.where && !c.in && (c.op === ">=" || c.op === "<=");
      patchG((g) => {
        let conditions = g.conditions;
        const put = (col: string, op: ">=" | "<=", v: number | null | undefined) => {
          if (v === undefined) return;
          const i = conditions.findIndex((c) => simple(c) && c.column === col && c.op === op);
          if (v === null) { if (i >= 0) conditions = conditions.filter((_, j) => j !== i); return; }
          conditions = i >= 0 ? conditions.map((c, j) => (j === i ? { ...c, value: v } : c)) : [...conditions, { column: col, op, value: v, mode: "all" }];
        };
        let optimize = g.optimize;
        for (const col of cols) {
          put(col, ">=", p.atLeast); put(col, "<=", p.atMost);
          if (p.optimize !== undefined && outputs.includes(col)) {
            optimize = optimize.filter((o) => o.column !== col);
            if (p.optimize) optimize = [...optimize, { column: col, direction: p.optimize, weight: 1 }];
          }
        }
        return { ...g, conditions, optimize };
      });
      get().seeInGoal(cols);
    },
    rawViews: {},
    rawAsk: null,
    setRawView: (id, v) => set((st) => ({ rawViews: { ...st.rawViews, [id]: v } })),
    zooms: {},
    setZoom: (key, z) => set((st) => ({ zooms: { ...st.zooms, [key]: z } })),
    narrow: (kind, sets, key) => patchV((v) => ({ ...v, filters: {}, filterTab: {}, pinned: null,
      scope: { key, steps: [...(v.scope.key === key ? v.scope.steps : []), { kind, sets }] } })),
    journal: (kind, args) => patch((x) => ({ ...x, log: withEntry(x.log, entry(kind, args)) }), false),
    hideJournalLine: (at, hidden) => patch((x) => ({ ...x, log: x.log.map((e) => (e.at === at ? { ...e, hidden } : e)) }), false),
    resetStudy: () => {
      patch((s) => ({ ...s, question: emptyQuestion(), view: emptyView(), columns: s.columns.map((c) => ({ ...c, role: c.guessRole, scale: c.guessScale })) }), true, entry("reset"));
      refreshSummary();
      get().evaluate();
    },
    restore: (all) => patchV((v) => ({ ...v, scope: { ...v.scope, steps: all ? [] : v.scope.steps.slice(0, -1) } })),
    reload: async () => {
      const s = get().studies[get().active];
      if (!s) return;
      try {
        const own = studyTables.reload(s);           // a study's: under the names the study has now, in its turn
        if (own) { await own; return; }
        const r = await reread(s.tableId);
        // the roles stay the user's; new columns get their guess
        const byName = new Map(s.columns.map((c) => [c.name, c]));
        const columns: StudyColumn[] = r.columns.map((c) => {
          const old = byName.get(c.name);
          return { ...c, guessRole: c.role, guessScale: c.scale, role: old?.role ?? c.role, scale: old?.scale ?? c.scale };
        });
        patch((x) => (x.tableId !== s.tableId ? x : { ...x, columns, rows: r.rows, head: r.head, seconds: r.seconds, changed: false }), false);
        refreshSummary();
        get().evaluate();
      } catch (e) { set({ error: (e as Error).message }); }
    },
    readAs: async (file, read, table = "", add = false) => {
      const s = get().studies[get().active];
      if (!s) return;
      const own = s.tables[s.use].recipe, part = "merge" in own && table ? own.merge.parts[own.merge.names.indexOf(table)] : own;
      const path = file || (part ? recipeFiles(part)[0] : "");
      // every table of the study this file is in: by itself, and joined with others
      const mine = s.tables.filter((tb) => recipeFiles(tb.recipe).includes(path)), now = new Map<string, SweepOpened>();
      for (const tb of mine) now.set(tb.id, await sweepApi.readAs(tb.id, path, read, "", add));
      patch((x) => (x.tableId !== s.tableId ? x : tablesRead(x, now)));
      refreshSummary();
      get().evaluate();
    },
    checkChanged: async () => {
      const s = get().studies[get().active];
      if (!s || !s.path) return;
      try {
        const r = await sweepApi.changed(s.tableId);
        if (!r.changed) return;
        if (s.view.follow) await get().reload();
        else if (!s.changed) patch((x) => (x.tableId === s.tableId ? { ...x, changed: true } : x), false);
      } catch { /* the table was dropped on the server: nothing to follow */ }
    },

    templates: [],
    loadTemplates: async () => { try { set({ templates: (await sweepApi.templates()).templates }); } catch { /* none */ } },
    saveTemplate: async (name) => {
      const s = get().studies[get().active];
      if (!s) return;
      // what belongs to this table's runs stays out: the open set, filters, re-runs, keep / exclude
      // (by set number), next runs' answer; their choices (what to explore, the kinds) are kept
      const { pinned: _p, filters: _f, rerun: _r, scope: _s, splitValue: _v, next, ...rest } = s.view;
      void _p; void _f; void _r; void _s; void _v;
      const view = { ...rest, ...(next ? { next: { focus: next.focus, kinds: next.kinds, budget: next.budget, split: next.split, shares: next.shares } } : {}) };
      // every value of each condition, as known now: a value new to the template is then kept (not dropped)
      const holdAll = Object.fromEntries(s.columns.filter((c) => c.role === "hold" && c.values).map((c) => [c.name, c.values!]));
      const r = await sweepApi.saveTemplate(name, { columns: s.columns.map((c) => ({ name: c.name, role: c.role, scale: c.scale })),
        question: { ...s.question, exclude: [], cells: undefined, holdAll }, view });   // fixed values belong to their table
      set({ templates: r.templates });
      patch((x) => ({ ...x, offer: null }), false);
    },
    applyTemplate: (name) => {
      const t = get().templates.find((x) => x.name === name);
      if (!t) return null;
      const roles = new Map(t.columns.map((c) => [c.name, c]));
      let res: TemplateResult | null = null;
      patch((s) => {
        const columns = s.columns.map((c) => { const r = roles.get(c.name); return r ? { ...c, role: r.role, scale: r.scale } : c; });
        const have = new Set(columns.map((c) => c.name));
        const raw = t.question as Partial<Question> & { holdAll?: Record<string, (string | number)[]> };
        const q = { ...upgradeQuestion(raw), exclude: [] };
        // new columns whose formula reads a column this table lacks are not made (and said)
        const skippedFormulas: TemplateResult["skippedFormulas"] = [];
        const madeNames = new Set<string>();
        const derived = q.derived.filter((d) => {
          const reads = d.kind === "row" ? formulaColumns(d.expr) : [d.column];
          const missing = reads.find((c) => !have.has(c) && !madeNames.has(c));
          if (missing) { skippedFormulas.push({ name: d.name, missing }); return false; }
          madeNames.add(d.name);
          return true;
        });
        const ok = (c: string) => have.has(c) || madeNames.has(c);
        let skippedLimits = 0;
        const goals = q.goals.map((g) => {
          const conditions = g.conditions.filter((c) => ok(c.column)), optimize = g.optimize.filter((o) => ok(o.column));
          skippedLimits += g.conditions.length - conditions.length + g.optimize.length - optimize.length;
          return { ...g, conditions, optimize };
        });
        // a condition's kept values: those saved that are here, and the values new to the template
        const holdValues: Question["holdValues"] = {};
        for (const [k, kept] of Object.entries(q.holdValues)) {
          const col = columns.find((c) => c.name === k);
          if (!col || !kept.length) continue;
          const now = col.values ?? [], known = new Set((raw.holdAll?.[k] ?? kept).map(String)), keep = new Set(kept.map(String));
          const next = now.filter((v) => keep.has(String(v)) || !known.has(String(v)));
          holdValues[k] = next.length === now.length ? [] : next;
        }
        const splitGone = !!q.split && !columns.some((c) => c.name === q.split && c.role === "hold");
        if (splitGone) delete q.split;
        const question: Question = materialize({ ...q, derived, goals,
          removed: q.removed.filter((c) => have.has(c)), holdValues,
          // TR9: the working assumptions go to the next table by name (those it has)
          ...(q.assume ? { assume: q.assume.filter((c) => have.has(c)) } : {}),
          robust: q.robust && Object.fromEntries(Object.entries(q.robust).filter(([k]) => have.has(k))) });
        const newColumns = columns.filter((c) => !roles.has(c.name)).map((c) => c.name);
        res = { matched: columns.length - newColumns.length, of: columns.length, newColumns, skippedFormulas, skippedLimits, splitSkipped: splitGone ? raw.split : undefined };
        const n = { ...s, columns, question, view: { ...emptyView(), ...(t.view as Partial<View>), pinned: null, filters: {}, rerun: [] }, offer: null, toCheck: newColumns };
        remember(n);
        return n;
      }, true, entry("template", { name }));
      refreshSummary();
      get().evaluate();
      return res;
    },
    importTemplate: async (path) => {
      const r = await sweepApi.importTemplate(path);
      set({ templates: r.templates });
      return r.name;
    },
    deleteTemplate: async (name) => { set({ templates: (await sweepApi.deleteTemplate(name)).templates }); },

    undo: () => {
      if (reading) { void reading.then(() => get().undo()); return; }
      // the newest step: the study file's, or a table's (that table shown first); steps of tables closed since are skipped
      const order = [...get().undoOrder];
      for (let key = order.pop(); key !== undefined; key = order.pop()) {
        if (key === SETUP_KEY) {
          if (!setupHistory.undo()) continue;
        } else if (key.startsWith(SHUT)) {
          if (!stepShut(key, false)) continue;
        } else {
          const i = get().studies.findIndex((x) => tableKey(x) === key && x.history.past.length > 0);
          if (i < 0) continue;
          if (i !== get().active) set({ active: i });
          stepTable(true, () => set((st) => ({ undoOrder: [...st.undoOrder, key!], redoOrder: st.redoOrder.slice(0, -1) })));
        }
        set((st) => ({ undoOrder: order, redoOrder: [...st.redoOrder, key!].slice(-ORDER_DEPTH) }));
        return;
      }
      set({ undoOrder: [] });
    },
    redo: () => {
      if (reading) { void reading.then(() => get().redo()); return; }
      const order = [...get().redoOrder];
      for (let key = order.pop(); key !== undefined; key = order.pop()) {
        if (key === SETUP_KEY) {
          if (!setupHistory.redo()) continue;
        } else if (key.startsWith(SHUT)) {
          if (!stepShut(key, true)) continue;
        } else {
          const i = get().studies.findIndex((x) => tableKey(x) === key && x.history.future.length > 0);
          if (i < 0) continue;
          if (i !== get().active) set({ active: i });
          stepTable(false, () => set((st) => ({ redoOrder: [...st.redoOrder, key!], undoOrder: st.undoOrder.slice(0, -1) })));
        }
        set((st) => ({ redoOrder: order, undoOrder: [...st.undoOrder, key!].slice(-ORDER_DEPTH) }));
        return;
      }
      set({ redoOrder: [] });
    },

    close: (i) => {
      const s = get().studies[i], again = !!s && fromFiles(s);
      // (rows with no file stay with the server: Undo has nothing else to bring them back from)
      if (again) for (const tb of s.tables) sweepApi.drop(tb.id).catch(() => { /* already gone */ });
      set((st) => ({ ...(again && !s.studyTable ? { closed: putClosed(st.closed, savedOf(s)) } : {}), studies: st.studies.filter((_, j) => j !== i), active: st.active < 0 ? st.active : Math.max(0, Math.min(st.active > i ? st.active - 1 : st.active, st.studies.length - 2)) }));
    },

    closeTabs: async (which, quiet, also) => {
      const now = get(), lang = useApp.getState().lang, own = which.map((at) => ({ s: now.studies[at], at })).filter((x) => x.s);
      const lost = own.filter(({ s }) => !s.studyTable && !fromFiles(s) && hasWork(savedOf(s)));
      if (lost.length) {
        const { confirmAsk } = await import("../components/Overlays");
        if (!(await confirmAsk(translate(lang, "swCloseLosesTitle", { name: lost[0].s.name }), translate(lang, "swCloseLoses", { names: joined(lost.map((x) => nameIn(x.s.name)), ", ") }), translate(lang, "swCloseLosesOk"), true))) return false;
      }
      const key = `${SHUT}${++shutN}`;
      shut.set(key, { studies: own, active: now.active, part: now.part, also });
      for (const { s } of own) { const i = get().studies.findIndex((x) => x.tableId === s.tableId); if (i >= 0) get().close(i); }
      also?.again();
      set((st) => ({ redoOrder: [], undoOrder: [...st.undoOrder, key].slice(-ORDER_DEPTH) }));
      const kept = own.filter(({ s }) => !s.studyTable && fromFiles(s) && hasWork(savedOf(s)));
      if (!quiet && kept.length) useApp.getState().toast({ kind: "info", key: FILE_NOTICE, ms: 8000, text: translate(lang, "swClosedKept", { name: kept[0].s.name }),
        action: { label: translate(lang, "undo"), run: () => { if (get().undoOrder.includes(key) && stepShut(key, false)) set((st) => ({ undoOrder: st.undoOrder.filter((x) => x !== key), redoOrder: [...st.redoOrder, key] })); } } });
      return true;
    },

    setRole: (column, role) => {
      patch((s) => { const n = { ...s, columns: s.columns.map((c) => (c.name === column ? { ...c, role } : c)),
        toCheck: s.toCheck?.filter((x) => x !== column), question: withAssume(s.question, column, role === "hold" && !!s.question.assume?.includes(column)) };
      remember(n); return n; });
      refreshSummary();
      ask();
    },
    setAssume: (column, on) => {
      patch((s) => { const n = { ...s, columns: on ? s.columns.map((c) => (c.name === column ? { ...c, role: "hold" as const } : c)) : s.columns,
        toCheck: s.toCheck?.filter((x) => x !== column), question: withAssume(s.question, column, on) };
      remember(n); return n; });
      refreshSummary();
      ask();
    },
    setScale: (column, scale) => patch((s) => {
      if (!s.columns.some((c) => c.name === column)) return { ...s, view: { ...s.view, scales: { ...s.view.scales, [column]: scale } } };
      if (s.view.scales[column]) { const scales = { ...s.view.scales }; delete scales[column]; s = { ...s, view: { ...s.view, scales } }; }
      const n = { ...s, columns: s.columns.map((c) => (c.name === column ? { ...c, scale } : c)) };
      remember(n);
      return n;
    }),
    resetRoles: () => {
      patch((s) => { const n = { ...s, columns: s.columns.map((c) => ({ ...c, role: c.guessRole, scale: c.guessScale })) }; remember(n); return n; });
      refreshSummary();
      ask();
    },

    setQuestion: (p) => {
      patchQ((q) => {
        const n = { ...q, ...p };
        if (p.goal !== undefined || p.objectives !== undefined) {
          const g = n.goals[n.active];
          const optimize = p.objectives !== undefined && p.objectives.length ? p.objectives
            : n.goal ? [{ ...n.goal, weight: 1 }, ...g.optimize.slice(1)] : g.optimize.slice(1);
          n.goals = n.goals.map((x, i) => (i === n.active ? { ...x, optimize } : x));
        }
        return materialize(n);
      });
      if (p.goal) patchV((v) => ({ ...v, colorBy: v.colorBy ?? "#holds" }));
    },
    setHoldValues: (column, values) => { patchQ((q) => ({ ...q, holdValues: { ...q.holdValues, [column]: values } })); refreshSummary(); },
    addCondition: (c) => patchG((g) => ({ ...g, conditions: [...g.conditions, c] })),
    updateCondition: (i, p) => patchG((g) => ({ ...g, conditions: g.conditions.map((c, j) => (j === i ? { ...c, ...p } : c)) })),
    removeCondition: (i) => patchG((g) => ({ ...g, conditions: g.conditions.filter((_, j) => j !== i) })),
    updateGoal: (p) => patchG((g) => ({ ...g, ...p })),
    addGoal: (copy) => patchQ((q) => {
      const g = copy ? { ...q.goals[q.active], conditions: q.goals[q.active].conditions.map((c) => ({ ...c })) } : newGoal("");
      const goals = [...q.goals, { ...g, name: `${q.goals.length + 1}` }];
      return materialize({ ...q, goals, active: goals.length - 1 });
    }),
    removeGoal: (i) => patchQ((q) => {
      if (q.goals.length < 2) return materialize({ ...q, goals: [newGoal("1")], active: 0 });
      const goals = q.goals.filter((_, j) => j !== i);
      return materialize({ ...q, goals, active: Math.min(q.active === i ? 0 : q.active > i ? q.active - 1 : q.active, goals.length - 1) });
    }),
    setActiveGoal: (i) => patchQ((q) => materialize({ ...q, active: i })),
    setRemoved: (columns) => patchQ((q) => ({ ...q, removed: columns })),
    editTable: (patch) => { patchQ((q) => ({ ...q, ...patch })); refreshSummary(); },
    setRobust: (column, tol) => patchQ((q) => {
      const robust = { ...(q.robust ?? {}) };
      if (tol) robust[column] = tol; else delete robust[column];
      return { ...q, robust };
    }),
    addDerived: (d) => { patchQ((q) => ({ ...q, derived: [...q.derived, d] })); patchV((v) => ({ ...v, axes: [...v.axes, d.name] })); },
    removeDerived: (i) => patchQ((q) => ({ ...q, derived: q.derived.filter((_, j) => j !== i) })),
    replaceDerived: (i, d) => {
      const old = get().studies[get().active]?.question.derived[i];
      patchQ((q) => ({ ...q, derived: q.derived.map((x, j) => (j === i ? d : x)) }));
      // a renamed column keeps its axis
      if (old && old.name !== d.name) patchV((v) => ({ ...v, axes: v.axes.map((a) => (a === old.name ? d.name : a)) }));
    },

    // Parameter sets <-> All runs (owner, 2026-11-13: big tables got stuck): the answer in hand serves both -
    // asked again only for the runs it does not have yet (the question unchanged, its sets are the same)
    setView: (p) => {
      const s = get().studies[get().active];
      // leaving Run (a table's own view of it): the step stays where it was found
      const run = p.center !== undefined && normCenter(p.center) !== "next" && !!s && normCenter(s.view.center) === "next" ? { runStep: true } : {};
      patchV((v) => ({ ...v, ...run, ...p }));
      // a click, not typing: asked at once (ask() waits 200 ms for the next key)
      if (p.mode === "runs" && s && !s.answer?.runs) { window.clearTimeout(timer); askPending = false; get().evaluate(); }
    },
    saveGroup: (frozen, name) => {
      const s = get().studies[get().active];
      if (!s?.answer) return;
      const gs = s.view.groups ?? [];
      // a live rule over the sets: the filters per set (those made in All runs make a frozen group: saveBrushGroup)
      const p = filterParts(s);
      const g = fromBrush({ ...p.both, ...p.sets }, s.answer, name, gs, frozen);
      // the new group shows at once: colour by group, and the brush it came from is cleared
      patchV((v) => ({ ...v, groups: [...gs, g], colorBy: "#group", filters: {}, filterTab: {} }), false);
    },
    addFrozenGroup: (name, mask, source = "user") => {
      const s = get().studies[get().active];
      if (!s?.answer) return;
      const gs = s.view.groups ?? [];
      const g: Group = { id: `g${Date.now().toString(36)}${gs.length}`, name, color: freeColor(gs), source, frozen: true, ids: freeze(mask, setIds(s.answer)) };
      patchV((v) => ({ ...v, groups: [...gs, g], colorBy: "#group" }), false);
    },
    addIdsGroup: (name, ids) => {
      const s = get().studies[get().active];
      if (!s) return;
      patchV((v) => {
        const gs = v.groups ?? [];
        // the same name again: replaced (the values' groups made once more)
        const rest = gs.filter((g) => g.name !== name);
        const g: Group = { id: `g${Date.now().toString(36)}${gs.length}`, name, color: freeColor(rest), source: "user", frozen: true, ids };
        return { ...v, groups: [...rest, g], colorBy: "#group" };
      }, false);
    },
    toggleRerun: (set) => {
      const s = get().studies[get().active];
      if (!s?.answer) return;
      const sv = s.view.splitValue, col = s.question.split;
      if (sv === undefined || sv === null || !col) {
        const on = s.view.rerun.includes(set);
        patchV((v) => ({ ...v, rerun: on ? v.rerun.filter((x) => x !== set) : [...v.rerun, set] }), false);
        return;
      }
      // for one value of the split condition: the set's parameters and the value, kept apart
      const id = setIds(s.answer)[set];
      const list = s.view.rerunSplit ?? [];
      const at = list.findIndex((r) => r.id === id && r.value === sv);
      if (at >= 0) { patchV((v) => ({ ...v, rerunSplit: list.filter((_, j) => j !== at) }), false); return; }
      const params = Object.fromEntries(s.answer.sets.filter((c) => c.group === "param").map((c) => {
        const x = c.values[set];
        return [c.name, c.kind === "cat" ? (c.labels?.[x] ?? null) : Number.isFinite(x) ? x : null];
      }));
      patchV((v) => ({ ...v, rerunSplit: [...list, { id, column: col, value: sv, params }] }), false);
    },
    editGroup: (id, p) => {
      const s = get().studies[get().active];
      if (!s?.answer) return;
      const a = s.answer;
      patchV((v) => ({ ...v, groups: (v.groups ?? []).map((g) => {
        if (g.id !== id) return g;
        // freezing a live group keeps the sets it has now
        if (p.frozen && !g.frozen) return { ...g, ...p, frozen: true, rule: undefined, ids: freeze(groupMask(g, a), setIds(a)) };
        return { ...g, ...p };
      }) }), false);
    },
    removeGroup: (id) => patchV((v) => ({ ...v, groups: (v.groups ?? []).filter((g) => g.id !== id),
      activeGroup: v.activeGroup === id ? undefined : v.activeGroup }), false),
    setFilter: (column, f) => patchV((v) => {
      const filters = { ...v.filters }, filterTab = { ...v.filterTab };
      // FT9: the tab it was made in (sweeps/tabs.ts)
      if (f) { filters[column] = f; filterTab[column] = v.mode; } else { delete filters[column]; delete filterTab[column]; }
      return { ...v, filters, filterTab };
    }),
    moveAxis: (from, to) => patchV((v) => {
      const axes = [...v.axes];
      const [a] = axes.splice(from, 1);
      axes.splice(Math.max(0, Math.min(axes.length, to)), 0, a);
      return { ...v, axes };
    }),
    toggleAxis: (column, on) => get().setAxes(on ? [...(get().studies[get().active]?.view.axes ?? []).filter((a) => a !== column), column]
      : (get().studies[get().active]?.view.axes ?? []).filter((a) => a !== column)),
    setAxes: (axes) => patchV((v) => {
      const off = v.axes.filter((a) => !axes.includes(a));
      return { ...v, axes, axesOff: [...off, ...(v.axesOff ?? []).filter((a) => !axes.includes(a) && !off.includes(a))].slice(0, AXES_OFF_KEPT) };
    }),

    refreshSummary: () => refreshSummary(),
    evaluate: () => {
      const s = get().studies[get().active];
      if (!s) return;
      const my = ++seq;
      evalSeq.set(s.tableId, my);
      // no parameter column: the server would answer 400 - say what to do instead of asking it
      if (!s.columns.some((c) => c.role === "param" && !s.question.removed.includes(c.name))) {
        const why = translate(useApp.getState().lang, "swChooseParams");
        set((st) => ({ studies: st.studies.map((x) => (x.tableId === s.tableId ? { ...x, answer: null, evaluating: false, evalError: why } : x)) }));
        return;
      }
      patch((x) => ({ ...x, evaluating: true }), false);
      const onItsTable = (f: (x: Study) => Study) => set((st) => ({ studies: st.studies.map((x) => (x.tableId === s.tableId ? f(x) : x)) }));
      const draw = s.view.mode === "runs" ? drawOf(s) : undefined, wire = wireQuestion(s);
      sweepApi.evaluate(s.tableId, wire, s.view.mode === "runs", draw, "answer").then((w) => {
        if (evalSeq.get(s.tableId) !== my) return;
        const answer: Answer = { asked: s.question, wire: JSON.stringify(wire), counts: w.counts, conditions: w.conditions, seconds: w.seconds, newHolds: w.newHolds, dist: w.dist, monteCarlo: w.monteCarlo, missed: w.missed, leftOut: w.leftOut, warnings: w.warnings, computed_on: w.computed_on,
          sets: whereMeasured(w.sets.map((c) => decodeCol(c)), !!w.counts.where),
          runs: w.runs && { ...w.runs, columns: w.runs.columns.map((c) => decodeCol(c, "run")), selKey: draw?.key } };
        // the iteration (the tables merged so far) with this answer: how many hold, the best goal
        const rank = answer.sets.find((c) => c.name === "#rank")?.values, goalCol = answer.sets.find((c) => c.name === "#goal")?.values;
        let best: number | null = null;
        if (goalCol && answer.counts.where) { const star = answer.counts.star; best = star === null || star === undefined ? null : goalCol[star]; }          // (as the headline)
        else if (rank && goalCol) { let r0 = Infinity; for (let i = 0; i < rank.length; i++) if (rank[i] < r0) { r0 = rank[i]; best = goalCol[i]; } }
        onItsTable((x) => ({ ...x, answer, evaluating: false, evalError: "",
          // one value of a split condition is not an iteration of the study
          iterations: x.view.splitValue !== undefined && x.view.splitValue !== null ? x.iterations : withIteration(x.iterations, x, heldOf({ ...x, answer }), answer.counts.sets, best),
          view: { ...landed(x.view, x.answer, answer), axes: nextAxes(x.view.axes, x.answer, answer, s.question) } }));
      }).catch((e) => {
        if (evalSeq.get(s.tableId) !== my) return;
        // (the app was started again under this page: its table is made again, once, and asked again)
        if (isLost(e) && !reopened.has(s.tableId)) {
          reopened.add(s.tableId);
          reopen(s.tableId, e).then(() => { if (evalSeq.get(s.tableId) === my) { get().refreshSummary(); get().evaluate(); } })
            .catch((x) => onItsTable((y) => ({ ...y, evaluating: false, evalError: (x as Error).message }))).finally(() => window.setTimeout(() => reopened.delete(s.tableId), 5000));
          return;
        }
        onItsTable((x) => ({ ...x, evaluating: false, evalError: (e as Error).message }));
      });
    },
    refreshRuns: () => {
      const s = get().studies[get().active];
      if (!s?.answer || s.view.mode !== "runs") return;
      const my = ++runsSeq, draw = drawOf(s);
      runsPending = true;
      sweepApi.evaluate(s.tableId, wireQuestion(s), true, draw, "runs").finally(() => { if (my === runsSeq) runsPending = false; }).then((w) => {
        if (my !== runsSeq || !w.runs) return;
        const runs = { ...w.runs, columns: w.runs.columns.map((c) => decodeCol(c, "run")), selKey: draw.key };
        patch((x) => (x.tableId !== s.tableId || !x.answer ? x : { ...x, answer: { ...x.answer, runs } }), false);
      }).catch(() => { /* the next change asks again; the answer on screen stays */ });
    },
    refreshRunsTab: () => {
      const s = get().studies[get().active];
      const ask = s ? runsTabAsk(s) : null;
      if (!s || !ask || s.runsTab?.key === ask.key) return;
      const my = ++tabSeq;
      tabPending = true;
      sweepApi.select(s.tableId, wireQuestion(s), ask.select).finally(() => { if (my === tabSeq) tabPending = false; }).then((r) => {
        if (my !== tabSeq) return;
        patch((x) => (x.tableId !== s.tableId ? x : { ...x, runsTab: { key: ask.key, sets: r.sets, runs: r.runs } }), false);
      }).catch(() => { /* the next change asks again */ });
    },
    exportRerun: (path) => {
      const s = get().studies[get().active];
      // the sets as All together, and those chosen for one value of the split condition
      const all = { ...s, view: { ...s.view, splitValue: null } };
      return sweepApi.exportRerun(s.tableId, wireQuestion(all), s.view.rerun, columnsOf(s.answer, s.view.rerun), s.view.onlyMissing, path,
        (s.view.rerunSplit ?? []).map((r) => ({ params: r.params, holds: { [r.column]: r.value } })));
    },
  };
});

/* ------------------------------------------------------------------ autosave
   The open studies, as .svsweep documents, a moment after each change - only once the last ones
   were opened again (reopenLast), so an empty start never overwrites them. A table that was not read
   from a file (rows pasted from Recordings) cannot be opened again and is left out. */
/** studyFile (RL, the student's review: Sweeps forgot an open study on reload): the study file open beside the tables
 *  (optional - older autosaves have none) */
interface AutosaveDoc { version: 1; active: number; studies: SavedStudy[]; studyFile?: string;
  /** SF-1b: the study in hand (its tables are `studies`), and those that wait */
  draft?: KeptStudy; kept?: KeptStudy[];
  /** the tables closed, as they were left */
  closed?: SavedStudy[];
  /** the step on the screen (flow.ts) */
  step?: FlowStep }
/** The study in hand as the autosave keeps it (studyStore.ts sets it: it knows what is unsaved). */
let inHand: () => KeptStudy | null = () => null;
export function registerInHand(f: typeof inHand): void { inHand = f; }

/** What the last run left, read once and before anything is written over it: the studies that waited wait again. */
let last: Promise<{ doc: AutosaveDoc | null; damaged?: string }> | null = null;
export function lastRun(): Promise<{ doc: AutosaveDoc | null; damaged?: string }> {
  last ??= sweepApi.autosave().then(({ state, damaged }) => {
    const doc = state as AutosaveDoc | null;
    // closed then, or open and not opened again by itself: each is its file's (the study's own tables are the study's)
    const left = [...(doc?.studies ?? []).filter((s) => !s.studyTable && s.path), ...(doc?.closed ?? [])];
    if (left.length) useSweeps.setState((st) => {
      let more: SavedStudy[] = [];
      for (const s of left.reverse()) if (!closedOf(st.closed, s.path) && !st.studies.some((x) => samePath(x.path, s.path))) more = putClosed(more, s);
      return { closed: [...st.closed, ...more] };
    });
    if (doc?.kept?.length) useSweeps.setState((st) => ({ kept: [...st.kept, ...doc.kept!.filter((k) => !st.kept.some((x) => x.id === k.id))] }));
    return { doc, damaged };
  }).catch((e) => { last = null; throw e; });
  return last;
}
/** Something else is opened without going on with the last work: a study of it that was not saved waits with the others. */
async function lastGivesWay(): Promise<void> {
  const { doc } = await lastRun();
  if (!doc?.draft?.unsaved || doc.draft.example) return;
  const d = doc.draft, k = { ...d, id: `last-${Date.now()}`, studies: doc.studies.filter((s) => isOwn(d.study, s)) };
  useSweeps.setState((st) => ({ kept: putKept(st.kept, k).kept }));
}
const placeOf = (st: SweepsState): FlowAt => {
  const s = st.studies[st.active];
  return { part: st.part, table: s ? { step: s.view.step, center: s.view.center } : null, common: st.common.open, systems: st.common.study?.tables.length ?? 0 };
};
/** What the first screen offers of the last run: its name ("" - nothing), and how many rounds it had. */
export async function lastStudyName(): Promise<string> { return (await lastStudies())[0]?.replace(/\.(svstudy\.json|svsweep|csv|tsv|txt|xlsx?|parquet|pq)$/i, "") ?? ""; }
let restoreStarted = false;
let reopening: Promise<void> = Promise.resolve();
/** The last run's work is all open again (at once, when nothing is being opened). A study taken from *Back to…* before that got
 *  the table of the one it replaced: it was not known yet whose it was, so it stayed, and the next start opened at Data. */
export const lastIsOpen = (): Promise<void> => reopening;
let restored = false;
let savePending = false;
let lastSaved = "";
let saveTimer = 0;
useSweeps.subscribe((st, prev) => {
  const file = (x: typeof st) => (x.common.open && !x.common.demo ? x.common.path : "");
  if (st.studies === prev.studies && st.active === prev.active && file(st) === file(prev) && st.kept === prev.kept && st.closed === prev.closed
    && st.common.study === prev.common.study && st.common.saved === prev.common.saved && st.part === prev.part) return;
  // 1.40: the area starts empty - a study opened by other means is this start's work, and the last one gives way
  if (!restored && !restoreStarted && (st.studies.length || st.common.study || file(st))) { restored = true; givesWay = lastGivesWay().catch(() => { /* no autosave */ }); }
  if (!restored) return;
  window.clearTimeout(saveTimer);
  savePending = true;
  saveTimer = window.setTimeout(async () => {
    await givesWay;                      // never over a study of the last run that was not taken in yet
    const now = useSweeps.getState(), draft = inHand();
    const kept = now.studies.filter((s) => s.path || s.tables.some((x) => recipeFiles(x.recipe).length));
    const doc: AutosaveDoc = { version: 1, active: Math.max(0, kept.indexOf(now.studies[now.active])), studies: kept.map(savedHere),
      ...(file(now) ? { studyFile: file(now) } : {}), ...(draft ? { draft } : {}), ...(now.kept.length ? { kept: now.kept } : {}), ...(now.closed.length ? { closed: now.closed } : {}) };
    if (now.common.open || kept.length) doc.step = flowStep(placeOf(now));
    const text = JSON.stringify(doc);
    if (text === lastSaved) { savePending = false; return; }
    lastSaved = text;
    sweepApi.autosaveSave(doc).catch(() => { lastSaved = ""; }).finally(() => { savePending = false; });
  }, st.kept === prev.kept ? 800 : 0);      // one put aside is on the disk at once
});
let givesWay: Promise<void> = Promise.resolve();

/** 1.40 (owner, 2026-11-29: "a completely empty start, with a way to load the last work"): the studies of the last
 *  run, by name, without opening them - the area's start page offers them. A reload of the window (this tab already
 *  started the app) opens them again by itself, as before. */
export async function lastStudies(): Promise<string[]> {
  if (restoreStarted || restored) return [];
  try {
    const { doc } = await lastRun();
    return [...(doc?.studyFile ? [doc.studyFile] : doc?.draft ? [doc.draft.name || translate(useApp.getState().lang, "wsUntitled")] : []), ...(doc?.studies ?? []).map((s) => s.path)].map((p) => p.split(/[\\/]/).pop() || p);
  } catch { return []; }
}

/** Another question than the one its answer answers was asked, and the answer is not back yet. */
export const answerOnItsWay = (s: Study): boolean => (askPending || s.evaluating) && !!s.answer?.wire && s.answer.wire !== JSON.stringify(wireQuestion(s));

/* W11: what the e2e tests wait on instead of a sleep - an answer asked for (the 200 ms debounce
   before evaluate, when `evaluating` is still false) or on its way, and the autosave written. */
export const sweepsIdle = () => !askPending && !runsPending && !tabPending && !useSweeps.getState().studies.some((s) => s.evaluating) && !useSweeps.getState().busy;
(window as unknown as { __svSweeps: unknown }).__svSweeps = {
  idle: sweepsIdle,
  saved: () => !savePending,
  state: () => useSweeps.getState(),
  setState: useSweeps.setState,
  doc: () => useSweeps.getState().saved(),          // the active study as a .svsweep document (the examples are made from it)
  show: (part: Part) => useSweeps.setState({ part }),
  ask: (p: Partial<Question>) => useSweeps.getState().setQuestion(p),
  // SX5: one column of the active study's answer (its values as an array, its meta) - e2e reads what the server said
  col: (name: string) => {
    const st = useSweeps.getState(), c = st.studies[st.active]?.answer?.sets.find((x) => x.name === name);
    return c ? { ...c, values: Array.from(c.values) } : null;
  },     // SX3: a part of the question set (the goal...)   // C6: a part of the study shown (the navigator's clicks, C7)
  filters: () => useSweeps.getState().studies[useSweeps.getState().active]?.view.filters ?? {},       // a drag's exact range
  // an exact brush on an axis of the plot on screen (a text column's by its labels), as a drag would set it
  filter: (name: string, f: Filter | { kind: "labels"; labels: string[] } | null) => {
    if (!f) { useSweeps.getState().setFilter(name, null); return; }
    const s = useSweeps.getState().studies[useSweeps.getState().active];
    const cols = s?.view.mode === "runs" && s.answer?.runs ? s.answer.runs.columns : s?.answer?.sets ?? [];
    const labels = cols.find((c) => c.name === name)?.labels ?? [];
    useSweeps.getState().setFilter(name, f.kind === "labels" ? { kind: "values", values: f.labels.map((x) => labels.indexOf(x)).filter((i) => i >= 0) } : f);
  },
};

/** Whether the area's one Undo / Redo has a step (C4), for the buttons. */
export const useCanUndo = () => useSweeps((s) => s.undoOrder.length > 0);
export const useCanRedo = () => useSweeps((s) => s.redoOrder.length > 0);

/** The active study (or undefined), for components. */
export const useStudy = () => useSweeps((s) => s.studies[s.active]);
