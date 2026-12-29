/* The Sweeps area's file actions (CC1 / CC2): opening a table, a folder, a saved study; saving the study; and the
   top row's File ▾ built from them. Plain functions - the views that use them are SweepsArea and SweepsTools. */
import { showRunsPage } from "./runsPage";
import { marked } from "../i18n/drawn";
import { onStudy } from "./keptStudies";
import { runMore, runStepOf } from "./goFlow";
import { pickPath, pickPaths, useApp, type MenuItem } from "../store";
import { translate, type TFn } from "../i18n";
import { sweepApi } from "./api";
import { fileSig, recipeFiles, samePath, useSweeps, type SavedStudy } from "./state";
import { emptyView, materialize, newGoal } from "./model";
import { notify, say } from "./notify";
import { joinAll } from "./readyTables";
import { TABLE_EXTS, fileKind } from "./studyFile";
import { chooseNewStudy, closePanel, closeStudy, haveResults, openStudyFile, refreshLoop, useStudyPanel } from "./studyStore";
import { fromFolder } from "../folderSummary";
import { choose, confirmAsk } from "../components/Overlays";
import { saveStudyDialog } from "../components/sweeps/StudyPanel";
import { saveTemplate } from "./setups";
import { packStudy } from "./packStudy";
import { loadTemplateFile, saveTemplateFile } from "./templateFile";
import { exportAnswer, putInReport } from "./reportPart";
import { compareWithAnother } from "./compareStudies";

export const STUDY_EXT = ".svsweep";
const STUDY_FILE_EXT = ".svstudy.json";

export async function openTable(title: string) {
  await openTables(await pickPaths({ mode: "open", title, exts: TABLE_EXTS }));
}
/** A table (or a folder read as one) opened; false: it was not, and why was said. Told by the table that is new, never by how
 *  many there are: a study put aside takes its own tables with it. */
async function openedOne(path: string, study: boolean): Promise<boolean> {
  if (study) return haveResults(path);
  const were = new Set(useSweeps.getState().studies.map((s) => s.tableId));
  await useSweeps.getState().open(path);
  return useSweeps.getState().studies.some((s) => !were.has(s.tableId) || samePath(s.path, path));
}
/** Several tables picked at once are one study's: the first opens, the rest join it on the strip.
 *  `study`: the first also fills a study's definition. One that cannot be read is said; the others stay. */
export async function openTables(paths: string[], study = false, quiet = false): Promise<boolean> {
  const [first, ...rest] = paths;
  // one of them is open already, with its own goal and choice: each in a tab of its own, nothing is put into it - and none is left out in silence
  const open = (p: string) => useSweeps.getState().studies.some((s) => !s.studyTable && samePath(s.path, p));
  const all = rest.length ? useSweeps.getState().studies.find((s) => !s.studyTable && paths.every((p) => s.tables.some((x) => recipeFiles(x.recipe).some((f) => samePath(f, p))))) : undefined;
  if (!study && all) return openedOne(all.path, false);                                  // (they are together in one already)
  if (!study && rest.length && paths.some(open)) {
    let any = false;
    for (const p of [...paths.filter(open), ...paths.filter((p) => !open(p))]) any = (await openedOne(p, false)) || any;
    if (!quiet) notify(translate(useApp.getState().lang, "ssTablesApart", { n: paths.length }));
    return any;
  }
  const t: TFn = (k, v) => translate(useApp.getState().lang, k, v);
  // several picked at once: one study of them all, or a tab each (a study's definition takes them all; a folder says what it did)
  if (!study && !quiet && rest.length) {
    const how = await choose(t("smTitle", { n: paths.length }), t("smAsk"), [{ value: "together", label: t("smTogether") }, { value: "apart", label: t("smApart") }], "together");
    if (!how) return false;
    if (how === "apart") { let any = false; for (const p of paths) any = (await openedOne(p, false)) || any; return any; }
  }
  if (!first || !(await openedOne(first, study))) return false;                          // the first was not opened: said already
  if (!rest.length) return true;
  // (opened as it was left, it may have its other tables already)
  const has = new Set(useSweeps.getState().studies[useSweeps.getState().active]?.tables.flatMap((x) => recipeFiles(x.recipe)));
  if (rest.every((p) => has.has(p))) return true;
  for (const p of rest.filter((x) => !has.has(x))) {
    try { await useSweeps.getState().addTable(p); }
    catch (e) { notify(t("ssTableFailed", { name: marked`\u2068${p.split(/[\\/]/).pop()}\u2069`, why: (e as Error).message }), "error", 12000); }
  }
  const st = useSweeps.getState(), s = st.studies[st.active];
  if (!s || s.tables.length < 2) return true;
  // put together at once, a chip each on the strip (L); tables of other things (no column in common) stay apart
  if (!(await joinAll().catch(() => false))) st.setPicked(s.tables.map((x) => x.id));
  st.setView({ step: "raw" });
  useSweeps.setState({ part: st.common.open ? "table" : "" });
  if (!quiet) notify(t("ssTablesIn", { n: s.tables.filter((x) => !x.merged).length }));
  return true;
}
export async function openFolder(title: string) {
  const p = await pickPath({ mode: "folder", title });
  if (!p) return;
  const k = await sweepApi.folderKind(p);
  if (k.kind === "none") { await useSweeps.getState().open(p); return; }            // (it says what is wrong with it)
  await openFolderAs(k.folder, k.each ?? "run", k.files ?? []);
}
/** A folder of tables is its tables, a chip each, as when they are picked together; a file per run is one table. What it was
 *  taken as is said, with the other way beside it. */
export async function openFolderAs(folder: string, as: "table" | "run", files: string[], study = false): Promise<void> {
  const t: TFn = (k, v) => translate(useApp.getState().lang, k, v);
  const opened = as === "table" ? await openTables(files, study, true) : await openedOne(folder, study);
  if (files.length < 2 || !opened) return;
  const id = useSweeps.getState().studies[useSweeps.getState().active]?.tableId, name = marked`\u2068${folder.split(/[\\/]/).filter(Boolean).pop() ?? folder}\u2069`;
  useApp.getState().toast({ kind: "info", key: "sw-folder-as", ms: 20000, text: t(as === "table" ? "ssFolderTables" : "ssFolderRuns", { name, n: files.length }),
    action: { label: t(as === "table" ? "ssFolderAsOne" : "ssFolderAsTables"), run: () => {
      const st = useSweeps.getState(), i = st.studies.findIndex((s) => s.tableId === id || s.path === folder || s.path === files[0]);
      if (i >= 0) st.close(i);
      void openFolderAs(folder, as === "table" ? "run" : "table", files, study).catch((e: Error) => notify(e.message, "error"));
    } } });
}
/** EV0a: *I have results* - one *Open a file or a folder…*: a table, a folder with a file per run (one table) or a
 *  folder of recordings (summed up, a row each), told apart by the backend; asked only when it cannot tell.
 *  `study`: the table also fills a study's definition (File ▾ New study…, as the old New study page did). */
export async function openResults(t: TFn, study = false): Promise<void> {
  const picked = await pickPaths({ mode: "open", title: t("ssHaveOpen"), exts: TABLE_EXTS, folderToo: true });
  if (picked.length > 1) { await openTables(picked, study); return; }
  const p = picked[0];
  if (!p) return;
  const k = await sweepApi.folderKind(p);
  const name = k.folder.split(/[\\/]/).filter(Boolean).pop() ?? k.folder;
  let kind: string | null = k.kind;
  if (kind === "none") { notify(t("wlFolderNone", { folder: name }), "error"); return; }
  if (kind === "ask") {
    kind = await choose(t("wlFolderWhich"), t("wlFolderAsk", { folder: name, tables: k.tables, recordings: k.recordings }),
      [{ value: "runs", label: t("wlFolderRuns") }, { value: "recordings", label: t("wlFolderRecs") }], "runs");
    if (!kind) return;
  }
  if (kind === "recordings") { await fromFolder(k.folder); return; }
  if (k.kind === "file") { await (study ? haveResults(k.folder) : useSweeps.getState().open(k.folder)); return; }
  await openFolderAs(k.folder, k.each ?? "run", k.files ?? [], study);
}

/** RB-1: a .svsweep read - damaged JSON says the file and where (not "Unterminated string in JSON at position 1635"),
 *  a shape that is no study is "not a study" (not "i.columns.map is not a function"), a newer version opens with one
 *  notice. */
async function readSaved(p: string): Promise<SavedStudy> {
  const text = (await sweepApi.loadText(p)).text;
  const [{ useApp }, { translate }, { sayNewerFile }] = await Promise.all([import("../store"), import("../i18n"), import("../files")]);
  const lang = useApp.getState().lang;
  let doc: unknown;
  try { doc = JSON.parse(text); }
  catch (e) { throw new Error(translate(lang, "fileNotValid", { name: p.split(/[\\/]/).pop() ?? p, what: translate(lang, "fileWhatStudy"), where: jsonWhere(text, e) })); }
  const d = doc as SavedStudy & { version?: unknown };
  if (!d || typeof d !== "object" || Array.isArray(d) || (d.columns !== undefined && !Array.isArray(d.columns))) return { kind: "" } as unknown as SavedStudy;
  if (typeof d.version === "number" && d.version > SWEEP_FILE_VERSION) sayNewerFile({ version: d.version, reads: SWEEP_FILE_VERSION });
  return d;
}
/** the newest .svsweep this app writes and knows */
export const SWEEP_FILE_VERSION = 1;
/** Where a JSON text stops being JSON: "line 107, column 8" from the parser's position (or its own words). */
export function jsonWhere(text: string, e: unknown): string {
  const msg = e instanceof Error ? e.message : String(e);
  const lc = /line (\d+) column (\d+)/.exec(msg);
  if (lc) return `line ${lc[1]}, column ${lc[2]}`;
  const at = /position (\d+)/.exec(msg);
  if (!at) return text.trim() ? msg : "the file is empty";
  const before = text.slice(0, Number(at[1]));
  return `line ${before.split("\n").length}, column ${before.length - before.lastIndexOf("\n")}`;
}

/** C10: one *Open a saved study* for either kind - a table's `.svsweep` or a study file (`.svstudy.json`). */
export async function openStudy(title: string): Promise<string> {
  showRunsPage(false);
  const p = await pickPath({ mode: "open", title, exts: [STUDY_EXT, STUDY_FILE_EXT, ".json"] });
  if (!p) return "";
  try {
    if (!p.endsWith(STUDY_EXT)) { await openStudyFile(p); return ""; }
    const doc = await readSaved(p);
    if (doc.kind !== "signalviewer-sweep") return "not a study";
    // a study saved with its tables needs no `path` (its first table may be a merged one); tables named
    // relative to the file (a copied or shipped study) are found beside it, as the welcome card does
    const r = resolveIn(doc, p.replace(/[\\/][^\\/]*$/, ""));
    await useSweeps.getState().open(r.path, r);
    useSweeps.setState((x) => ({ studies: x.studies.map((y, i) => (i === x.active && !useSweeps.getState().error ? { ...y, file: { path: p, sig: fileSig(y) } } : y)) }));
    return "";
  } catch (e) { return (e as Error).message; }
}

/** `rel` from the folder `dir`, with its "." and ".." taken out: a table beside the file is the same path as the one
 *  chosen in the file dialog. */
export function joinPath(dir: string, rel: string): string {
  const at = dir.replace(/[\\/]+$/, "").split(/[\\/]/);
  for (const x of rel.split(/[\\/]/)) { if (x === "..") at.pop(); else if (x && x !== ".") at.push(x); }
  return at.join(dir.includes("\\") && !dir.includes("/") ? "\\" : "/");
}

/** A .svsweep that names its tables relative to itself (shipped with the examples, copied elsewhere): made absolute. */
function resolveIn(doc: SavedStudy, dir: string): SavedStudy {
  const abs = (p: string) => (!p || /^([a-zA-Z]:)?[\\/]/.test(p) ? p : joinPath(dir, p));
  const fix = (r: unknown): unknown => (r && typeof r === "object"
    ? Object.fromEntries(Object.entries(r as Record<string, unknown>).map(([k, v]) => [k, k === "path" && typeof v === "string" ? abs(v) : Array.isArray(v) ? v.map(fix) : fix(v)]))
    : r);
  return { ...doc, path: abs(doc.path), tables: doc.tables?.map((x) => ({ ...x, recipe: fix(x.recipe) as typeof x.recipe })) };
}

/** Open a .svsweep (a table and its question) by its path - the welcome screen's sweep card. */
export async function openStudyPath(p: string): Promise<void> {
  showRunsPage(false);
  const doc = await readSaved(p);
  if (doc.kind !== "signalviewer-sweep") throw new Error("not a study");
  const r = resolveIn(doc, p.replace(/[\\/][^\\/]*$/, ""));
  await useSweeps.getState().open(r.path, { ...r, name: studyName(p) });
}
/** A study's own name: its file's, without the ending. */
const studyName = (p: string) => p.split(/[\\/]/).pop()!.replace(/\.svsweep$/i, "");

/** C10: one Save - the study file when the study needs one (C5 `fileKind`); one table with a guessed Set up (*I have
 *  results*) stays the table's own .svsweep. */
export function savesStudyFile(st: ReturnType<typeof useSweeps.getState>): boolean {
  const cp = st.common;
  return onStudy(st) && (!st.studies.length || !!cp.path?.toLowerCase().endsWith(STUDY_FILE_EXT) || fileKind(cp.study, st.studies.length) === "svstudy");
}
/** *Save the study as…*: always asks where. */
export async function saveStudyAsNew(t: TFn) {
  if (savesStudyFile(useSweeps.getState())) await saveStudyDialog(t, true, true);
  else await saveTable(t, true);
}
/** *Save* (the top row, Ctrl+S): where it was saved before, else asked where. */
export async function saveStudy(t: TFn) {
  if (savesStudyFile(useSweeps.getState())) await saveStudyDialog(t, false, true);
  else await saveTable(t, false);
}
async function saveTable(t: TFn, as: boolean) {
  const st = useSweeps.getState();
  const study = st.studies[st.active], doc = st.saved();
  if (!study || !doc) return;
  if (!doc.path && !doc.tables?.length) { notify(t("swCannotSaveRows"), "error"); return; }
  const p = (!as && study.file?.path) || await pickPath({ mode: "save", title: t("swSaveStudy"), exts: [STUDY_EXT], defaultName: (study.savedAs ?? study.name.replace(/\.[^.]+$/, "")) + STUDY_EXT });
  if (!p) return;
  const name = p === study.file?.path && study.savedAs ? study.savedAs : studyName(p);
  say(sweepApi.saveText(p, JSON.stringify({ ...doc, name }, null, 1)).then((r) => {
    useSweeps.setState((x) => ({ studies: x.studies.map((s) => (s.tableId === study.tableId ? { ...s, savedAs: name, file: { path: r.path, at: Date.now(), sig: fileSig({ ...study, savedAs: name }) } } : s)) }));
    return t("swSaved", { path: r.path });
  }));
}

/** CC1 / CC2 (owner, 2026-11-26: one way through Sweeps): the area's file actions are the top row's File ▾ - a new
 *  study, a table, a folder, a saved study; the study kept (save, template, report); reloading / following its file;
 *  Clear - and its undo / redo are the top row's (SweepsTools). No second toolbar row. */
export function sweepsFileItems(t: TFn): MenuItem[] {
  const st = useSweeps.getState();
  const studies = st.studies;
  const study = studies[st.active];
  const common = useStudyPanel.getState().open, on = onStudy(st);
  const SEP: MenuItem = { label: "", sep: true, run: () => {} };
  // C10: one Open - a new study, a table, a folder, a saved study of either kind (.svsweep or .svstudy.json)
  const open: MenuItem[] = [
    { label: t("nsTitle") + "…", run: chooseNewStudy },
    { label: t("swOpenTable"), run: () => openTable(t("swOpenTable")) },
    { label: t("swOpenFolder"), run: () => openFolder(t("swOpenFolder")) },
    // FL1: a folder of recordings summed up, a row each
    { label: t("swFromFolder"), run: () => { void fromFolder(); } },
    { label: t("swOpenStudy"), run: () => say(openStudy(t("swOpenStudy")).then((m) => { if (m) throw new Error(m); })) },
  ];
  // what is kept of the study: the study itself and a report - COH-5: one Report…, into the report document
  // ([[sweep]]: a study file's answer while one is open, else the table's)
  const studyReport: MenuItem = { label: t("swReportMenu"), run: () => { void putInReport(); } };
  const saveAs: MenuItem = { label: t("swSaveStudyAs"), run: () => { void saveStudyAsNew(t); } };
  // B4: which kind is in hand - a study with a file of its own, or the view of one table
  const kept: MenuItem[] = !study && !common ? [] : [{ label: t(savesStudyFile(st) ? "svKindStudy" : "svKindView"), heading: true, run: () => {} }, { label: t("swSaveStudy"), keys: "Ctrl+S", run: () => saveStudy(t) }, saveAs,
    ...(on && st.common.study ? [{ label: t("stcWith"), cmd: "sw-compare-studies", run: compareWithAnother }] : []),
    !study || on ? studyReport : { ...studyReport, disabled: !study.answer }];
  // SWP-3: templates and files for others, under a title of their own, each with a line of what is in the file
  const demo = useStudyPanel.getState().demo;
  const files: MenuItem[] = (!study && !common) || (!study && demo) ? [] : [
    { label: t("fmTitle"), heading: true, run: () => {} },
    { label: t("swSaveTemplate"), what: t(on ? "ssSaveTplWhat" : "ssSaveTplTableWhat"), run: () => { void saveTemplate(t); } },
    { label: t("fmFromTpl"), what: t("fmFromTplWhat"), run: () => useSweeps.setState({ templatesOpen: true }) },
    // B3: one zip to send, of a study that has (or gets) a file of its own
    ...(on && savesStudyFile(st) && !demo ? [{ label: `${t("svPack")}…`, what: t("svPackMenuWhat"), run: () => { void packStudy(t); } }] : []),
    ...(study && !on ? [{ label: t("fmTplInFile"), run: () => {}, items: [
      { label: t("ssTplFile"), what: t("ssTplFileWhat"), run: () => { void saveTemplateFile(t, study); } },
      { label: t("ssTplLoad"), what: t("ssTplLoadWhat"), run: () => { void loadTemplateFile(t); } },
    ] }] : []),
    ...(study && !on ? [{ label: t("swExportAnswer"), what: t("swExportAnswerWhat"), disabled: !study.answer, run: () => { void exportAnswer(); } }] : []),
    // TB5: several exports at once - the table, the runs kept, the answer, the charts, Confluence - into one folder
    { label: t("swExportMenu"), what: t(study ? "ssSaveExportWhat" : "ssSaveExportNone"), run: () => useSweeps.setState({ exportOpen: true }) },
  ];
  // the table's file: read again now, or follow it as it grows
  const file: MenuItem[] = study?.path ? [
    { label: t("swRefresh"), run: () => useSweeps.getState().reload() },
    { label: t("swFollow"), checked: !!study.view.follow, run: () => useSweeps.getState().setView({ follow: !study.view.follow }) },
  ] : [];
  // Q: a ready table has no Run step until it is asked for - the suggested runs and running them from the app, whole
  const more: MenuItem[] = study && !study.recordings && !runStepOf(st) ? [{ label: t("sfRunMore"), title: t("sfRunMoreTip"), run: runMore }] : [];
  /* Clear (owner, 2026-11-03: as in Recordings) - from the least to everything; each but the last is
     undone with Ctrl+Z, closing the studies with the notice's Undo (they are opened again) */
  const clear: MenuItem[] = [
    ...(study ? [
      { label: t("swClearCharts"), run: () => st.setView({ groups: [], activeGroup: undefined, desk: undefined, rerun: [], rerunSplit: [], filters: {}, filterTab: {}, pinned: null }) },
      { label: t("swClearGoal"), run: () => {
        st.setQuestion(materialize({ ...study.question, goals: [newGoal("1")], active: 0, robust: undefined, split: undefined }));
        st.setView({ ...emptyView(), step: "roles" });
        useSweeps.getState().evaluate();
      } },
      { label: t("swStartOver"), run: () => st.resetStudy() },
      SEP,
    ] : []),
    ...(common ? [{ label: t("cpClose"), run: closeStudy }, SEP] : []),
    // SF1 (owner): everything = the study file too (asked first; the notice's one Undo opens it all again)
    { label: t("swClearAll", { n: studies.length + (common ? 1 : 0) }), danger: true, disabled: !studies.length && !common, run: async () => {
      if (!(await confirmAsk(t("swClearAllTitle"), t("swClearAllAsk"), t("swClearAllOk"), true))) return;
      const now = useSweeps.getState();
      // what can be opened again (read from files): put back by the notice's Undo
      const f = now.common.open ? now.common : null;
      // (one step of the one Undo, the study file with its tables)
      if (!(await now.closeTabs(now.studies.map((_, i) => i), true, { back: () => { if (f) { useStudyPanel.setState({ ...f, past: [], future: [] }); void refreshLoop(); } }, again: () => { if (f) closePanel(); } }))) return;
      useSweeps.setState({ part: "" });
      const n = now.studies.length + (f ? 1 : 0);
      useApp.getState().toast({ kind: "info", text: t("swClearedAll", { n }),
        action: { label: t("undo"), run: () => useSweeps.getState().undo() } });
    } },
  ];
  return [...open, ...(kept.length ? [SEP, ...kept] : []), ...(files.length ? [SEP, ...files] : []), ...(more.length ? [SEP, ...more] : []), ...(file.length ? [SEP, ...file] : []),
    ...(studies.length || common ? [SEP, { label: t("swClear"), run: () => {}, items: clear }] : [])];
}

