/* DS1 (owner, 2026-12-16: "although there are many abilities, it must be clear to the user how to find them - no hidden
   abilities"): the one registry of the app's commands. Ctrl+K (CommandPalette.tsx) lists it, every command found by its
   label, its group, its keywords and its label in the other language (English words work in the Hebrew UI and the
   reverse); a command whose need is not met (two signals selected, a span...) stays listed when typed, greyed, with
   what it needs. A menu item names its command with `cmd: "<id>"` (drawn as data-cmd).

   A new command / a menu item of an action:
   1. an entry below: { id, labelKey, group, needs?, run } - `run` calls the store action / the module's exported
      function (never a copy of a menu's code);
   2. its words in i18n/commands.ts + i18n/he/commands.ts: `kw_<id>` (the words a user would type, both languages'
      habits: "delete remove close plot chart graph") and `hp_<id>` (one line: what it does); a new label `cmd_<id>`;
   3. the menu item gets `cmd: "<id>"` (and `why` when it is greyed);
   4. commands.test.ts checks the words, and that every menu row carries its `cmd` (or is in NOT_COMMANDS with a reason). */
import { openRuns } from "./running";
import { shownKeys } from "./keymap";
import { byRecordingItem, toggleByRecording } from "./lineMenu";
import { addModelPlace } from "./placeModel";
import { api, type OperationCard, type OperationPlace, type RunInfo, type Words } from "./api";
import { dictionaries, translate, type Lang, type TKey } from "./i18n";
import { actions, activeTab, plotHasContent, setInspectorByUser, useApp, type AppState, type Plot } from "./store";
import { pickPath } from "./store/selectors";
import { canAddNextTo } from "./store/actions/layout";
import { fuzzyQuery, fuzzyScore, fuzzyText, type FuzzyText } from "./fuzzy";
import { menuSub, type SubCmd } from "./menuRows";
import { MENU_COMMANDS } from "./commandsMenus";
export { menuSub, type SubCmd };
import { acrossRecordings, manyOps, quickOpItems, twoLabel, twoOps } from "./quickOps";
import { inWords, labelOver, offeredIn, withOperations } from "./operations";
import { quickLabels } from "./quickLabels";
import { listRecordings, recordingOf, recordingsOf } from "./recordings";
import { errorsOf, twoLines } from "./errors";
import { stepNumbers } from "./spanActions";
import { askWhereElse } from "./whereElse";
import { openWhatChanged, openWhyHere } from "./investigation";
import { openWhereTheyParted } from "./compareRuns";
import { checkAllCases, showCases } from "./cases";
import { createSignalItem } from "./createSignalMenu";
import { selectionOps } from "./pairs";
import { clearFileItem, clearMenuItems } from "./clearing";
import { unfold } from "./fewer";
import { prompt } from "./components/Overlays";
import { DATA_EXTS } from "./values";
import { stepEvent } from "./events";
import { refreshAll, toggleLive } from "./live";
import { newCollection, openTemplates, saveAsTemplate } from "./templateMenu";
import { clearEverything, openLastWork, openSession, pickSessionForRetarget, removeRun, saveSession, startRetarget } from "./files";
import { makeReplay } from "./replay";
import { addCursorNumbersToReport, addToReport, saveReportAs } from "./reportDoc";
import { togglePresenter } from "./presenter";
import { plotPairsAsked } from "./whichRecordings";
import { stripCommand } from "./stripRows";
import { joinCommand } from "./recGroups";
import { chooseLinkSet } from "./linkSet";
import { checkUpdates, openUpdatesGuide } from "./updates";
import { requestPlace } from "./sweeps/studyOpen";
import { resetHints } from "./hints";
import { copyForConfluence, sendToConfluence } from "./clip";
import { isMapPlot } from "./mapObjects";
import type { Icon } from "./icons";

/** What a command acts on, when it needs something: a line (a legend chip), a plot, a file, signals selected (Ctrl+click
 *  chips or rows - one or more, exactly two, three or more, the same signals of two recordings), two cursors, two
 *  files, a plot with two lines / two recordings. Unmet: the command is listed greyed with what to do. */
export type Need = "line" | "plot" | "plotc" | "file" | "sel1" | "sel2" | "sel3" | "tworec" | "pairs" | "twofiles" | "span" | "twolines" | "tworecplot" | "plots2"
  | "selmany" | "selvec" | "linechanged" | "linemade" | "lineworked" | "threerecplot" | "map";

type Tr = (k: TKey, p?: Record<string, string | number>) => string;

export interface Command {
  id: string;
  /** (an operation on signals has its words in its card: operations.ts) */
  labelKey: TKey | Words;
  /** its group in Ctrl+K (the list's header) */
  group: TKey;
  needs?: Need;
  keys?: string;
  icon?: keyof typeof Icon;
  /** the label with what it acts on ("Roll − Pitch"), when the need is met; else labelKey's words */
  label?: (tr: Tr, c: Ctx) => string;
  /** with `needs`: what else must hold - the need's words say what to do while it does not (DS2) */
  ok?: (c: Ctx) => boolean;
  /** the words it is found by instead of kw_<id> (an operation's card) */
  find?: Words | null;
  /** words it is found by beside kw_<id> (both languages; a generated command: the formula functions) */
  words?: string;
  /** its one line of help when it has no hp_<id> */
  helpOf?: (l: Lang) => string;
  /** listed after the other commands that match as well (a formula function: "cross product" finds the vectors' A × B first) */
  late?: boolean;
  /** listed only while this holds (unlike `needs`, which lists it greyed) */
  when?: (c: Ctx) => boolean;
  /** in every area (help, settings, theme...), not only Recordings */
  everywhere?: boolean;
  /** a second list shown in place (Legend ▸, Clear this file ▸) */
  sub?: (tr: Tr, c: Ctx) => SubCmd[];
  /** its second list takes a typed time (ANA F12: Go to time…) */
  time?: boolean;
  run: (c: Ctx) => void;
}

/* ------------------------------------------------------------------ what the commands act on */
export interface Ctx {
  plot: Plot | null;
  line: { plotId: string; sig: string } | null;
  file: RunInfo | null;
  files: RunInfo[];
  /** the selected signals: the Ctrl+clicked legend chips, then the list's rows (one mechanism for both) */
  sel: string[];
  /** where results of the selection go: the chips' plot, else the active plot */
  selPlot?: string;
  span: { a: number; b: number } | null;
}

export function context(): Ctx {
  const st = useApp.getState();
  const tab = activeTab(st.ws);
  const plot = tab?.plots[tab.active ?? 0] ?? null;
  const has = (l: { plotId: string; sig: string } | null) =>
    !!l && st.ws.tabs.some((tb) => tb.plots.some((p) => p.id === l.plotId && p.signals.some((s) => s.sig === l.sig)));
  const one = st.multi.length === 1 ? st.multi[0] : null;
  const lone = plot && plot.signals.length === 1 ? { plotId: plot.id, sig: plot.signals[0].sig } : null;
  const line = [st.selected, one, lone].find(has) ?? null;
  const files = st.runs.filter((r) => r.format !== "derived" && r.format !== "group");
  const first = plot?.signals.find((s) => !s.sig.startsWith("derived/"))?.sig;
  const file = (first && st.runs.find((r) => r.id === first.slice(0, first.indexOf("/")))) || files[files.length - 1] || null;
  const sel = Array.from(new Set([...st.multi.map((m) => m.sig), ...st.listSel]));
  const c = st.cursor;
  const span = c.on && c.dual && c.t1 !== null && c.t2 !== null && c.t1 !== c.t2 ? { a: Math.min(c.t1, c.t2), b: Math.max(c.t1, c.t2) } : null;
  return { plot, line, file, files, sel, selPlot: st.multi[0]?.plotId, span };
}

/** whether the need is met now */
export function needMet(n: Need | undefined, c: Ctx): boolean {
  switch (n) {
    case undefined: return true;
    case "line": return !!c.line;
    case "plot": return !!c.plot;
    case "plotc": return !!c.plot && (plotHasContent(c.plot) || !!c.plot.xSignal);
    case "file": return !!c.file;
    case "sel1": return c.sel.length >= 1;
    case "sel2": return c.sel.length === 2;
    case "sel3": return c.sel.length >= 3;
    case "tworec": { const ac = acrossRecordings(c.sel, useApp.getState().runs); return !!ac && ac.recs.length === 2 && ac.names.length > 1; }
    case "pairs": return needMet("tworec", c) || !!namePairs(c);
    case "twofiles": return c.files.length >= 2;
    case "span": return !!c.span;
    case "twolines": return !!c.plot && !!twoLines(c.plot);
    case "tworecplot": return !!c.plot && plotRecs(c.plot).length >= 2;
    case "plots2": return useApp.getState().plotSel.length > 1;
    case "selmany": return c.sel.length >= 2;
    case "selvec": return c.sel.length >= 3;
    case "linechanged": return !!c.line && !!st().runs.some((r) => r.signals.some((s) => s.id === c.line!.sig && s.transform));
    case "linemade": return !!c.line && c.line.sig.startsWith("derived/");
    case "lineworked": return !!c.line && (needMet("linechanged", c) || needMet("linemade", c));
    case "threerecplot": return !!c.plot && plotRecs(c.plot).length >= 3;
    case "map": return !!c.plot && isMapPlot(c.plot) || !!activeTab(st().ws)?.plots.some((p) => isMapPlot(p) && (p.objects?.length ?? 0) > 0);
  }
}
export const needKey = (n: Need) => `need_${n}` as TKey;
/** its need met, and what else it asks (`ok`) */
export const isMet = (c: Command, ctx: Ctx) => needMet(c.needs, ctx) && (!c.needs || !c.ok || c.ok(ctx));

const plotRecs = (p: Plot) => recordingsOf(useApp.getState().runs, p.signals.filter((s) => !s.state).map((s) => s.sig));
const st = () => useApp.getState();
const set = (s: Partial<AppState>) => () => useApp.setState(s);
const fail = (e: unknown) => st().toast({ kind: "error", text: String((e as Error).message) });
const refreshRuns = async () => { useApp.setState({ runs: await api.listRuns(), dataVersion: st().dataVersion + 1 }); actions.dropStaleRanges(); };
const plotType = (c: Ctx, m: "hist" | "contour") => { if (c.plot) actions.setPlotMode(c.plot.id, m); };

/* the quick operations of the selection (quickOps.ts): the same items as the right-click of selected chips / rows,
   run from there - their labels name the signals ("Roll − Pitch") */
const quick = (c: Ctx) => quickOpItems(c.sel, c.selPlot);
function runQuick(c: Ctx, label: string) {
  const it = quick(c).find((x) => x.label === label && !x.heading);
  if (it) it.run();
}
const selNames = (c: Ctx) => { const lab = quickLabels(c.sel, st().runs); return c.sel.map((id) => lab.get(id)!); };
/* one row for each operation offered over a selection (svcore/operations: a card says where, and its words) */
const operationRow = (c: OperationCard, at: OperationPlace, id: string, needs: Need, text: (x: Ctx) => string): Command =>
  ({ id, labelKey: at.title ?? c.label, find: at.find ?? c.label, helpOf: (l) => inWords(at.help ?? c.hint ?? at.title ?? c.label, undefined, l), group: "cmdGSel", icon: "Analysis", needs,
    label: (_tr, x) => text(x), run: (x) => runQuick(x, text(x)) });
const operationRows = (): Command[] => [
  ...twoOps().map(({ c, at, cmd, swap }) => operationRow(c, at, cmd, "sel2", (x) => { const [a, b] = selNames(x); return twoLabel(c.id, a, b, swap); })),
  ...manyOps().map(({ c, at, cmd }) => operationRow(c, at, cmd, "sel3", (x) => labelOver(c, selNames(x)))),
];
const pairsText = (c: Ctx, tr: Tr) => {
  const ac = acrossRecordings(c.sel, st().runs)!;
  return tr("selPairs", { a: ac.recs[0].label, b: ac.recs[1].label, n: ac.names.length });
};
/* MT6: pairs inside one selection that are not two recordings' - two prefixes, one name difference (vx / vx1), or two
   runs chosen in order (pairs.ts selectionOps, as the row's Create signal ▸) */
const namePairs = (c: Ctx, tr: Tr = (k, p) => translate(st().lang, k, p)) => selectionOps(c.sel, tr).find((o) => o.id === "selPairs");

export const COMMANDS: Command[] = [
  /* ---------------------------------------------------------------- files */
  // FD-1: what acts on the open files needs one - with nothing open these rows are not offered (typed: greyed, "open a file first")
  { id: "open", labelKey: "openFiles", group: "files", icon: "Folder", keys: "Ctrl+O", run: set({ browserOpen: true }) },
  { id: "quickopen", labelKey: "quickOpen", group: "files", icon: "Folder", keys: "Ctrl+P",
    run: () => window.setTimeout(() => useApp.setState({ paletteOpen: true, paletteMode: "open" }), 0) },
  { id: "savesession", labelKey: "saveSession", group: "files", icon: "Save", keys: "Ctrl+S", needs: "file", run: () => saveSession() },
  { id: "exportrec", labelKey: "xrMenu", group: "files", icon: "Download", needs: "file", run: set({ exportRecOpen: true }) },
  { id: "opensession", labelKey: "openSession", group: "files", icon: "Open", keys: "Ctrl+Shift+O", run: () => openSession() },
  { id: "lastwork", labelKey: "lastWorkMenu", group: "files", icon: "Open", when: () => !!st().lastWork, run: () => { void openLastWork(); } },
  { id: "retarget-current", labelKey: "replaceInputFiles", group: "files", icon: "Replace", needs: "file", run: () => startRetarget() },
  { id: "retarget-session", labelKey: "openSessionNewFiles", group: "files", icon: "Replace", run: () => pickSessionForRetarget() },
  { id: "clearall", labelKey: "clearEverything", group: "files", icon: "Trash", needs: "file", run: () => clearEverything() },
  // W5 (MR6): files joined into one recording - two files open (greyed with fewer: it says what it needs)
  { id: "mrj-join", labelKey: "mrjCmd", group: "files", icon: "Folder", needs: "twofiles", run: () => joinCommand() },
  // IV4: the files Link plots / Link operations act on
  { id: "link-set", labelKey: "lsTitle", group: "files", icon: "Link", needs: "twofiles", run: () => chooseLinkSet() },
  { id: "clear", labelKey: "clearMenu", group: "files", icon: "Trash", needs: "file", run: () => {}, sub: () => menuSub("clear", clearMenuItems()) },
  { id: "live", labelKey: "stream", group: "files", icon: "Live", needs: "file", run: () => toggleLive() },
  { id: "refreshall", labelKey: "refreshAll", group: "files", icon: "Reload", keys: "F5", needs: "file", run: () => { refreshAll(); } },
  /* ---------------------------------------------------------------- the file of the active plot (its right-click) */
  { id: "file-rename", labelKey: "cmd_file-rename", group: "cmdGFile", needs: "file", run: (c) => { void renameFile(c.file!); } },
  { id: "file-tag", labelKey: "cmd_file-tag", group: "cmdGFile", needs: "file", run: (c) => { void tagFile(c.file!); } },
  { id: "file-desc", labelKey: "cmd_file-desc", group: "cmdGFile", needs: "file", run: (c) => { void describeFile(c.file!); } },
  { id: "file-timeaxis", labelKey: "cmd_file-timeaxis", group: "cmdGFile", needs: "file", when: (c) => !c.file || !!c.file.timeAxis,
    run: (c) => useApp.setState({ timeAxisFor: c.file!.id }) },
  { id: "file-quality", labelKey: "cmd_file-quality", group: "cmdGFile", needs: "file", run: (c) => useApp.setState({ qualityFor: c.file!.id }) },
  { id: "file-samework", labelKey: "cmd_file-samework", group: "cmdGFile", needs: "file", run: (c) => useApp.setState({ sameWorkFor: c.file!.id }) },
  { id: "file-clear", labelKey: "cmd_file-clear", group: "cmdGFile", needs: "file", run: () => {},
    sub: (_tr, c) => (c.file ? menuSub("file-clear", clearFileItem(c.file.id).items) : []) },
  { id: "file-replace", labelKey: "cmd_file-replace", group: "cmdGFile", needs: "file", run: (c) => { void replaceFile(c.file!); } },
  { id: "file-remove", labelKey: "cmd_file-remove", group: "cmdGFile", needs: "file", run: (c) => { void removeRun(c.file!.id); } },
  /* ---------------------------------------------------------------- templates, events, areas */
  { id: "templates", labelKey: "tplMenuOpen", group: "templates", icon: "Layout", run: () => openTemplates() },
  { id: "tplSave", labelKey: "tplMenuSave", group: "templates", icon: "Save", run: () => saveAsTemplate() },
  { id: "tplCollection", labelKey: "tplMenuCollection", group: "templates", icon: "Layout", run: () => newCollection() },
  { id: "evNext", labelKey: "evNext", group: "logEvents", keys: "]", run: () => { void stepEvent(1); } },
  { id: "evPrev", labelKey: "evPrev", group: "logEvents", keys: "[", run: () => { void stepEvent(-1); } },
  { id: "compare", labelKey: "compare", group: "compare", icon: "Compare", run: set({ panel: "compare" }) },
  { id: "messages", labelKey: "msgPanel", group: "msgPanel", icon: "Messages", run: () => { unfold("messages"); useApp.setState({ panel: "messages", panelChosen: true }); } },
  { id: "report", labelKey: "report", group: "report", icon: "Report", everywhere: true, run: () => actions.openReport() },
  // KB-1 item 7: the empty plot's *Automatic report* chip by its name in Ctrl+K (it answered "No commands match")
  { id: "auto-report", labelKey: "chipAutoReport", group: "report", icon: "Report", needs: "file", run: () => { void import("./reportReady").then((m) => m.openAutoReport("auto")); } },
  // FD-1: the areas of the top row, by their names - from any area (Report above is the third)
  { id: "area-recordings", labelKey: "areaRecordings", group: "workAreas", everywhere: true, run: set({ area: "recordings" }) },
  { id: "area-sweeps", labelKey: "areaSweeps", group: "workAreas", everywhere: true, run: set({ area: "sweeps", startOpen: false }) },
  { id: "replay", labelKey: "replayCmd", group: "report", icon: "Send", run: () => { makeReplay(); } },
  { id: "rdplot", labelKey: "rdAddToReport", group: "report", icon: "Report", label: (tr) => `${tr("rdAddToReport")}: ${tr("plotTitle", { n: "" }).trim()}`,
    run: () => { const tb = activeTab(st().ws); if (tb?.plots.length) addToReport(tb, tb.active ?? 0); } },
  { id: "rd-leave-out", labelKey: "rdLeaveOut", group: "report", icon: "Report", needs: "plot",
    run: (c) => { const p = c.plot; if (p) actions.updatePlot(p.id, { excludeFromReport: p.excludeFromReport ? undefined : true }); } },
  { id: "files-beside", labelKey: "bsTitle", group: "files", needs: "file", run: () => useApp.setState({ panel: "log", besideOpen: true }) },
  { id: "rdtab", labelKey: "rdAddToReport", group: "report", icon: "Report", label: (tr) => `${tr("rdAddToReport")}: ${tr("tab")}`,
    run: () => { const tb = activeTab(st().ws); if (tb) addToReport(tb); } },
  // RP (1.58): the Inspector's numbers (between the cursors / at the cursor / over the window shown) as a table of the report
  { id: "rdcursor", labelKey: "rdAddCursor", group: "report", icon: "Report", run: () => addCursorNumbersToReport() },
  // RP (1.58): "send what I see as a PDF" - the report saved as its own buttons save it
  { id: "rdpdf", labelKey: "cmd_rdpdf", group: "report", icon: "Report", run: () => saveReportAs("pdf") },
  { id: "rddocx", labelKey: "cmd_rddocx", group: "report", icon: "Report", run: () => saveReportAs("docx") },
  { id: "rdhtml", labelKey: "cmd_rdhtml", group: "report", icon: "Report", run: () => saveReportAs("html") },
  // CP1 / CP4, UR20: one "Confluence…" entry; its four ways (copy / send, the plot / the tab) as a short second list
  { id: "confluence", labelKey: "cmd_confluence", group: "report", icon: "Copy", run: () => {}, sub: (tr) => {
    const tb = activeTab(st().ws); const p = tb?.plots[tb.active ?? 0];
    return [
      { id: "cfplot", label: tr("cfSendPlot"), run: () => { if (tb && p) void sendToConfluence(tb, p); } },
      { id: "cftab", label: tr("cfSendTab"), run: () => { if (tb) void sendToConfluence(tb); } },
      { id: "clipplot", label: tr("clipPlot"), run: () => { if (tb && p) void copyForConfluence(tb, p); } },
      { id: "cliptab", label: tr("clipTab"), run: () => { if (tb) void copyForConfluence(tb); } },
    ];
  } },
  { id: "investigate", labelKey: "cmd_investigate", group: "investigate", icon: "Search", run: set({ panel: "investigate" }) },
  // IV5: What changed's second mode - two runs open, no cursors needed
  { id: "runs-parted", labelKey: "cmd_runs-parted", group: "investigate", icon: "Search", needs: "twofiles", run: () => { openWhereTheyParted(); } },
  // IV6: the cases (the Investigate panel's list) and My investigations (the cases kept as templates)
  { id: "cases", labelKey: "cmd_cases", group: "investigate", icon: "Search", run: () => showCases() },
  { id: "matrix", labelKey: "mxTitle", group: "investigate", icon: "Search", needs: "file", run: () => { unfold("matrix"); useApp.setState({ panel: "investigate", panelChosen: true, matrixOpen: true }); } },
  { id: "instruments", labelKey: "insTab", group: "chkTitle", icon: "Log", needs: "file", run: () => { unfold("instruments"); unfold("instrumentsNow"); useApp.setState({ panel: "log", panelChosen: true }); } },
  { id: "case-templates", labelKey: "cmd_case-templates", group: "investigate", icon: "Search", run: () => showCases(true) },
  { id: "cases-check", labelKey: "cmd_cases-check", group: "investigate", icon: "Search", run: () => { showCases(); void checkAllCases(); } },
  { id: "analysis", labelKey: "analysis", group: "analysis", icon: "Analysis", run: set({ panel: "analysis" }) },
  // W5 (MR5): several state rows at once (the list's selection, else the strip's picker)
  { id: "mrs-overview", labelKey: "mrsCmdOverview", group: "ovTitle", icon: "Plus", run: () => stripCommand("overview") },
  { id: "mrs-tab", labelKey: "mrsCmdTab", group: "bandTitle", icon: "Plus", run: () => stripCommand("tab") },
  /* ---------------------------------------------------------------- the selected signals (Ctrl+click chips or rows) */
  // (the operations over a selection stand here: operationRows, below)
  { id: "sel-pairs", labelKey: "cmd_sel-pairs", group: "cmdGSel", icon: "Analysis", needs: "pairs",
    label: (tr, c) => (needMet("tworec", c) ? pairsText(c, tr) : namePairs(c, tr)!.label),
    run: (c) => (needMet("tworec", c) ? runQuick(c, pairsText(c, (k, p) => translate(st().lang, k, p))) : namePairs(c)?.run()) },
  { id: "sel-newplots", labelKey: "cmd_sel-newplots", group: "cmdGSel", needs: "sel1",
    run: (c) => { actions.addSignalsToNewPlots(c.sel); useApp.setState({ listSelUsed: true }); } },
  { id: "sel-hist", labelKey: "cmd_sel-hist", group: "cmdGSel", needs: "sel1",
    run: (c) => { actions.addSignalsToOneNewPlot(c.sel, "hist"); useApp.setState({ listSelUsed: true }); } },
  { id: "sel-decode", labelKey: "cmd_sel-decode", group: "cmdGSel", needs: "sel1",
    run: (c) => useApp.setState({ panel: "messages", msgFocus: { ids: c.sel.filter((id) => !id.startsWith("derived/")) } }) },
  { id: "sel-clear", labelKey: "cmd_sel-clear", group: "cmdGSel", needs: "sel1", run: set({ multi: [], listSel: [], listAnchor: null, listSelUsed: false }) },
  /* ---------------------------------------------------------------- the line (a chip: selected, or the plot's only one) */
  { id: "line-props", labelKey: "cmd_line-props", group: "cmdGLine", needs: "line",
    run: (c) => useApp.setState({ selected: c.line, inspectorOpen: true }) },
  { id: "line-states", labelKey: "cmd_line-states", group: "cmdGLine", needs: "line",
    label: (tr, c) => tr(lineSig(c)?.state ? "cmd_line-states-off" : "cmd_line-states"),
    run: (c) => actions.updateSignal(c.line!.plotId, c.line!.sig, { state: !lineSig(c)?.state }) },
  { id: "line-step", labelKey: "siTitle", group: "cmdGLine", needs: "line", run: (c) => stepNumbers(c.line!.plotId, c.line!.sig) },
  { id: "line-axis", labelKey: "cmd_line-axis", group: "cmdGLine", needs: "line",
    label: (tr, c) => tr(lineSig(c)?.axis === "right" ? "cmd_line-axis-off" : "cmd_line-axis"),
    run: (c) => actions.updateSignal(c.line!.plotId, c.line!.sig, { axis: lineSig(c)?.axis === "right" ? undefined : "right" }) },
  { id: "line-asx", labelKey: "cmd_line-asx", group: "cmdGLine", needs: "line", run: (c) => actions.setAsX(c.line!.plotId, c.line!.sig) },
  { id: "line-newplot", labelKey: "cmd_line-newplot", group: "cmdGLine", needs: "line", run: (c) => actions.duplicateToNewPlot(c.line!.plotId, c.line!.sig) },
  { id: "line-change", labelKey: "cmd_line-change", group: "cmdGLine", needs: "line",
    run: (c) => useApp.setState({ transformTargets: [c.line!.sig] }) },
  { id: "line-create", labelKey: "cmd_line-create", group: "cmdGLine", needs: "line", run: () => {},
    sub: (_tr, c) => (c.line ? menuSub("line-create", createSignalItem(c.line.sig, c.line.plotId).items) : []) },
  { id: "line-remove", labelKey: "cmd_line-remove", group: "cmdGLine", needs: "line", keys: "Delete", run: (c) => actions.removeSignal(c.line!.plotId, c.line!.sig) },
  /* ---------------------------------------------------------------- the active plot */
  { id: "plot-rename", labelKey: "cmd_plot-rename", group: "plot", needs: "plot", run: (c) => { void renamePlot(c.plot!); } },
  { id: "plot-caption", labelKey: "cmd_plot-caption", group: "plot", needs: "plot", run: (c) => { void captionPlot(c.plot!); } },
  { id: "plot-axis", labelKey: "cmd_plot-axis", group: "plot", needs: "plot", run: (c) => useApp.setState({ axisDialog: c.plot!.id }) },
  { id: "plot-legend", labelKey: "cmd_plot-legend", group: "plot", needs: "plot", run: () => {}, sub: (tr, c) => {
    const p = c.plot;
    if (!p) return [];
    return ([["auto", "legendAuto"], ["top", "legendTop"], ["side", "legendSide"], ["off", "legendOff"]] as const).map(([k, key]) => ({
      id: `plot-legend-${k}`, label: `${(p.legend ?? "auto") === k ? "✓ " : ""}${tr(key)}`,
      run: () => actions.updatePlot(p.id, { legend: k === "auto" ? undefined : k }) }));
  } },
  { id: "plot-byrec", labelKey: "mrcByRecItem", group: "plot", needs: "tworecplot", when: (c) => !!c.plot && byRecordingItem(c.plot.id).length > 0,
    run: (c) => { if (c.plot) toggleByRecording(c.plot.id); } },
  { id: "plot-highlight", labelKey: "cmd_plot-highlight", group: "plot", needs: "tworecplot", run: () => {}, sub: (tr, c) => {
    const p = c.plot;
    if (!p) return [];
    const setHl = (r: string | null) => { const { [p.id]: _, ...rest } = st().highlightRec; useApp.setState({ highlightRec: r ? { ...rest, [p.id]: r } : rest }); };
    const recs = plotRecs(p);
    return [{ id: "plot-highlight-none", label: tr("mrcHighlightNone"), run: () => setHl(null) },
      ...listRecordings(st().runs).filter((r) => recs.includes(r.id)).map((r) => ({ id: `plot-highlight-${r.id}`, label: `${r.tag} · ${r.label}`, run: () => setHl(r.id) }))];
  } },
  { id: "plot-error", labelKey: "cmd_plot-error", group: "plot", needs: "twolines",
    // as the plot menu names them (WC: the same signal from two recordings read "Roll − Roll" here)
    label: (tr, c) => { const two = twoLines(c.plot!)!, lab = quickLabels(two, st().runs); return tr("pairErrOne", { b: lab.get(two[1])!, a: lab.get(two[0])! }); },
    run: (c) => { void errorsOf([c.plot!]); } },
  { id: "plot-copy", labelKey: "cmd_plot-copy", group: "plot", needs: "plotc", run: (c) => { actions.movePlotToTab(c.plot!.id, activeTab(st().ws).id, undefined, true); } },
  { id: "plot-clear", labelKey: "cmd_plot-clear", group: "plot", needs: "plotc", run: (c) => actions.clearPlot(c.plot!.id) },
  { id: "plot-add-beside", labelKey: "cmd_plot-add-beside", group: "plot", needs: "plot",
    run: (c) => { if (canAddNextTo(activeTab(st().ws), "beside")) actions.addPlotNextTo(c.plot!.id, "beside"); else full(); } },
  { id: "plot-add-below", labelKey: "cmd_plot-add-below", group: "plot", needs: "plot",
    run: (c) => { if (canAddNextTo(activeTab(st().ws), "below")) actions.addPlotNextTo(c.plot!.id, "below"); else full(); } },
  // LY1: the active plot out of its tab (its menu's *Remove this plot*)
  { id: "ly-remove-plot", labelKey: "lyRemovePlot", group: "plot", icon: "Layout", needs: "plot", run: (c) => actions.removePlot(c.plot!.id) },
  // TB6: the active plot as a histogram / as contours (its signals stay; the plot's type menu is the other way)
  { id: "mode-step", labelKey: "cmd_mode-step", group: "plot", icon: "Analysis", needs: "plot", run: (c) => { unfold("step"); if (c.plot) actions.setPlotMode(c.plot.id, "step"); } },
  { id: "mode-hist", labelKey: "palPlotHist", group: "plot", icon: "Analysis", needs: "plot", run: (c) => plotType(c, "hist") },
  { id: "mode-contour", labelKey: "palPlotContour", group: "plot", icon: "Analysis", needs: "plot", run: (c) => plotType(c, "contour") },
  { id: "reset", labelKey: "resetZoom", group: "plot", icon: "Reset", keys: "Space · R", run: () => actions.fitView() },
  { id: "zoomback", labelKey: "zoomBack", group: "plot", icon: "Undo", keys: "Backspace", run: () => actions.zoomBack() },
  { id: "link", labelKey: "linkX", group: "plot", icon: "Link", keys: "L", run: () => actions.toggleLinkX() },
  { id: "link-tabs", labelKey: "anbLinkXTabs", group: "plot", icon: "Link", run: () => actions.toggleLinkXTabs() },
  // ANA F12: a time typed in its list (or straight away in Ctrl+K) offers "Go to t = …"
  { id: "goto-time", labelKey: "anaGoToTime", group: "cursor", icon: "Cursor", time: true, sub: () => [], run: () => {} },
  // LY4: the plots selected together (Ctrl+click on their headers)
  { id: "plots-remove", labelKey: "cmd_plots-remove", group: "plot", icon: "X", needs: "plots2",
    label: (tr) => tr("ly4CmdRemoveSel", { n: st().plotSel.length }), run: () => actions.removePlots(st().plotSel) },
  { id: "plots-clear", labelKey: "cmd_plots-clear", group: "plot", icon: "X", needs: "plots2",
    label: (tr) => tr("ly4CmdClearSel", { n: st().plotSel.length }), run: () => actions.clearPlots(st().plotSel) },
  { id: "linky", labelKey: "linkY", group: "plot", icon: "Link", run: () => actions.toggleLinkY() },
  { id: "restyle-lines", labelKey: "setLinesApply", group: "plot", icon: "Layout", run: () => { actions.applyLineDefaults(); } },
  { id: "sppairs", labelKey: "spPairs", group: "plot", icon: "Layout", run: () => { void plotPairsAsked(); } },
  ...(["left", "right", "up", "down"] as const).map((d): Command => ({ id: `moveplot-${d}`, labelKey: `plotMove_${d}` as TKey, group: "plot",
    keys: `Ctrl+Shift+${{ left: "←", right: "→", up: "↑", down: "↓" }[d]}`, run: () => { actions.moveActivePlot(d); } })),
  { id: "soloplot", labelKey: "soloPlot", group: "plot", icon: "Layout", keys: "M", run: () => useApp.setState({ soloPlot: !st().soloPlot }) },
  /* ---------------------------------------------------------------- the span between the two cursors */
  { id: "span-note", labelKey: "cmd_span-note", group: "cursor", needs: "span", keys: "Shift+N", run: () => { void actions.addNoteOnSpan(); } },
  { id: "span-similar", labelKey: "cmd_span-similar", group: "cursor", needs: "span",
    run: (c) => { if (c.plot) askWhereElse(c.plot.id); } },
  { id: "span-changed", labelKey: "cmd_span-changed", group: "cursor", needs: "span", run: (c) => openWhatChanged(c.span!) },
  { id: "span-why", labelKey: "cmd_span-why", group: "cursor", needs: "span",
    run: (c) => { const sig = st().selected?.sig ?? c.plot?.signals[0]?.sig; if (sig) openWhyHere(sig, { span: c.span! }); } },
  { id: "cursor-rates", labelKey: "anaRates", group: "cursor", icon: "Dual", run: () => {
    const c = st().cursor;
    if (!c.on || !c.dual) actions.toggleDual();
    useApp.setState({ inspectorOpen: true }); unfold("rates");
  } },
  { id: "cursor", labelKey: "cursor", group: "cursor", icon: "Cursor", keys: "C", run: () => actions.toggleCursor() },
  { id: "dual", labelKey: "dualCursor", group: "cursor", icon: "Dual", keys: "D", run: () => actions.toggleDual() },
  /* ---------------------------------------------------------------- tabs */
  { id: "tab", labelKey: "addTab", group: "tab", icon: "Plus", run: () => actions.addTab() },
  { id: "duptab", labelKey: "duplicateTab", group: "tab", icon: "Copy", run: () => actions.duplicateTab(st().ws.activeTab) },
  { id: "clearplots", labelKey: "clearAll", group: "tab", icon: "Eraser", run: () => actions.clearAllPlots() },
  { id: "tab-rename", labelKey: "renameTab", group: "tab", run: () => { void renameTab(); } },
  { id: "closetab", labelKey: "closeTab", group: "tab", icon: "X", run: () => actions.closeTab(st().ws.activeTab) },
  /* ---------------------------------------------------------------- compare, objects, places */
  // L9: Compare similar signals… - the file of the active plot's first line, else the newest file
  { id: "cmpsimilar", labelKey: "simCmd", group: "compare", run: (c) => {
    const first = c.plot?.signals.find((x) => !x.sig.startsWith("derived/"))?.sig;
    const runId = first ? first.slice(0, first.indexOf("/")) : [...st().runs].reverse().find((r) => r.format !== "derived")?.id;
    if (runId) useApp.setState({ similarDialog: { runId, ids: [] } });
    else st().toast({ kind: "info", text: translate(st().lang, "simCmdNone") });
  } },
  // Align time… (the file's right-click menu is the first place) - the file of the active plot's first line, else the newest file
  { id: "syncalign", labelKey: "syncMenu", group: "compare", label: (tr) => `${tr("syncMenu")}…`, run: (c) => {
    const files = st().runs.filter((r) => r.format !== "derived");
    if (files.length < 2) { st().toast({ kind: "info", text: translate(st().lang, "syncCmdNone") }); return; }
    const first = c.plot?.signals.find((x) => !x.sig.startsWith("derived/"))?.sig;
    useApp.setState({ syncFor: first ? first.slice(0, first.indexOf("/")) : files[files.length - 1].id });
  } },
  // L8: Compare objects… - the active map / 3D plot of the tab (else its first with two objects); none: how to get there
  { id: "cmpobjects", labelKey: "cmpCmdOpen", group: "objects", run: (c) => {
    const many = (p: { mode?: string; objects?: unknown[] }) => (p.mode === "geo" || p.mode === "3d") && (p.objects?.length ?? 0) > 1;
    const pl = c.plot && many(c.plot) ? c.plot : activeTab(st().ws)?.plots.find(many);
    if (pl) useApp.setState({ compareDialog: { plotId: pl.id } });
    else st().toast({ kind: "info", text: translate(st().lang, "cmpCmdNone") });
  } },
  // P7: places - the panel of the tab's (first) Map, or a new place
  { id: "placeGo", labelKey: "plCmdGo", group: "plPanel", icon: "Globe", run: () => {
    const id = mapId();
    if (id) useApp.setState({ placesPanel: id }); else st().toast({ kind: "info", text: translate(st().lang, "plNoMap") });
  } },
  { id: "placeAdd", labelKey: "plCmdAdd", group: "plPanel", icon: "Plus", run: () => useApp.setState({ placeEdit: { plotId: mapId(), place: { kind: "point" } } }) },
  { id: "placeModel", labelKey: "plCmdModel", group: "plPanel", icon: "Plus", run: () => {
    const id = mapId();
    if (id) void addModelPlace(id); else st().toast({ kind: "info", text: translate(st().lang, "plNoMap") });
  } },
  { id: "naming", labelKey: "nmTitle", group: "fndPalette", run: set({ namingOpen: true }) },
  /* ---------------------------------------------------------------- help, settings, look */
  { id: "caps", labelKey: "capMenu", group: "capPalette", icon: "Search", everywhere: true, run: set({ capsOpen: true, capsTab: "abilities" }) },
  { id: "howto", labelKey: "cmd_howto", group: "hHelp", icon: "Search", everywhere: true, run: set({ capsOpen: true, capsTab: "how" }) },
  { id: "whatsnew", labelKey: "cmd_whatsnew", group: "hHelp", icon: "Star", everywhere: true, run: set({ capsOpen: true, capsTab: "new" }) },
  { id: "settings", labelKey: "settings", group: "hHelp", icon: "Globe", keys: "Ctrl+,", everywhere: true, run: set({ settingsOpen: true }) },
  // SWP-1: what runs in the background, from every area
  { id: "runs-window", labelKey: "rnwOpen", group: "hHelp", icon: "Log", everywhere: true, run: () => openRuns() },
  { id: "startpage", labelKey: "startPage", group: "hHelp", run: set({ area: "recordings", startOpen: true }) },
  // SC: the Sweeps area's Scenarios control (Next runs ▸ The next round) - from any area
  { id: "sw-scenarios", labelKey: "cmd_sw-scenarios", group: "areaSweeps", everywhere: true, run: () => requestPlace("scenarios") },
  // FIN-1 B1: File ▾ Compare with another study… (the Sweeps area loads it)
  { id: "sw-compare-studies", labelKey: "cmd_sw-compare-studies", group: "areaSweeps", everywhere: true, run: () => {
    useApp.setState({ area: "sweeps", startOpen: false });
    void import("./sweeps/compareStudies").then((m) => m.compareWithAnother());
  } },
  { id: "keys", labelKey: "setKeysOpen", group: "hHelp", icon: "Keyboard", everywhere: true, run: set({ settingsOpen: true, settingsSection: "keys" }) },
  { id: "guide", labelKey: "menuGuide", group: "hHelp", icon: "Keyboard", keys: "F1", everywhere: true, run: set({ guideOpen: true }) },
  { id: "help", labelKey: "shortcuts", group: "hHelp", icon: "Keyboard", keys: "?", everywhere: true, run: set({ helpOpen: true }) },
  ...([1, 1.12, 1.25, 1.5, 2] as const).map((v, i): Command => ({ id: `text${i + 1}`, labelKey: "hTextSize", group: "hHelp", icon: "Globe", everywhere: true,
    label: (tr) => `${tr("hTextSize")}: ${Math.round(v * 100)}%`, run: set({ uiScale: v }) })),
  { id: "presenter", labelKey: "palPresenterOn", group: "hHelp", icon: "Globe", everywhere: true,
    label: (tr) => tr(st().presenter ? "palPresenterOff" : "palPresenterOn"), run: () => togglePresenter() },
  // W3 (UP): Help ▸ Check for updates (a skipped version is offered too; the result is said also when nothing is new)
  { id: "upg-check", labelKey: "upgPalette", group: "hHelp", icon: "Download", everywhere: true, run: () => { void checkUpdates(true); } },
  // UG: how updates work, for a user and for whoever looks after a lab's computers (docs/updates.md in the app); About
  { id: "upg-guide", labelKey: "upgGuideMenu", group: "hHelp", icon: "Download", everywhere: true, run: () => openUpdatesGuide() },
  { id: "about", labelKey: "menuAbout", group: "hHelp", everywhere: true, run: set({ aboutOpen: true }) },
  { id: "tips-again", labelKey: "cmd_tips-again", group: "hHelp", everywhere: true, run: () => resetHints() },
  { id: "undo", labelKey: "undo", group: "undo", icon: "Undo", keys: "Ctrl+Z", run: () => st().undo() },
  { id: "redo", labelKey: "redo", group: "undo", icon: "Redo", keys: "Ctrl+Y", run: () => st().redo() },
  { id: "inspector", labelKey: "inspector", group: "plot", icon: "Inspector", keys: "I", run: () => setInspectorByUser(!st().inspectorOpen) },
  { id: "theme", labelKey: "theme", group: "theme", icon: "Sun", everywhere: true, label: (tr) => `${tr("theme")}: ${st().theme === "dark" ? tr("light") : tr("dark")}`,
    run: () => useApp.setState({ theme: st().theme === "dark" ? "light" : "dark" }) },
  { id: "lang", labelKey: "language", group: "theme", icon: "Globe", everywhere: true, label: (tr) => `${tr("setLanguage")}: ${tr("language")}`, run: () => useApp.setState({ lang: st().lang === "he" ? "en" : "he" }) },
  // DS2: the commands of the chip's, the plot's, the span's, a file's and a row's menus (commandsMenus.ts)
  ...MENU_COMMANDS,
];
/* the operations' rows, before the pairs' - put in when the cards have arrived; those offered on one line are found by their
   names too, and open its *Create signal* list */
let rowIds: string[] = [];
withOperations(() => {
  const rows = operationRows(), had = new Set(rowIds);
  const rest = COMMANDS.filter((c) => !had.has(c.id)), at = rest.findIndex((c) => c.id === "sel-pairs");
  COMMANDS.splice(0, COMMANDS.length, ...rest.slice(0, at), ...rows, ...rest.slice(at));
  rowIds = rows.map((c) => c.id);
  COMMANDS.find((c) => c.id === "line-create")!.words = offeredIn("quick").flatMap((c) => { const w = c.offered.quick.find ?? c.label; return [w.en, w.he]; }).join(" ");
});

/* ------------------------------------------------------------------ the runs that need a few lines */
const lineSig = (c: Ctx) => {
  const l = c.line;
  return l ? st().ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === l.plotId)?.signals.find((s) => s.sig === l.sig) : undefined;
};
const mapId = () => activeTab(st().ws)?.plots.find(isMapPlot)?.id ?? null;
const full = () => st().toast({ kind: "info", text: translate(st().lang, "cmd_plot-add-full") });
async function renamePlot(p: Plot) {
  const L = st().lang;
  const v = await prompt(translate(L, "plotRename"), translate(L, "cmd_plot-rename-label"), p.title ?? "");
  if (v !== null) actions.renamePlot(p.id, v.trim());
}
async function captionPlot(p: Plot) {
  const L = st().lang;
  const v = await prompt(translate(L, "plotCaption"), translate(L, "plotCaptionLabel"), p.caption ?? "", true, translate(L, "plotCaptionNote"));
  if (v !== null) actions.setPlotCaption(p.id, v.trim());
}
async function renameTab() {
  const tb = activeTab(st().ws);
  const v = await prompt(translate(st().lang, "renameTab"), translate(st().lang, "tab"), tb.name ?? "");
  if (v !== null) actions.renameTab(tb.id, v.trim());
}
async function renameFile(run: RunInfo) {
  const v = await prompt(translate(st().lang, "rename"), run.name, run.name);
  const name = v?.trim();
  if (!name || name === run.name) return;
  try { await api.patchRun(run.id, { name }); await refreshRuns(); } catch (e) { fail(e); }
}
async function tagFile(run: RunInfo) {
  const L = st().lang, runs = st().runs;
  const v = await prompt(translate(L, "fileTag"), `${run.name} - ${translate(L, "fileTagLimit")}`, run.tag ?? "");
  if (v === null || !v.trim()) return;
  try { await api.patchRun(recordingOf(runs, run.id) ?? run.id, { tag: v.trim() }); await refreshRuns(); } catch (e) { fail(e); }
}
async function describeFile(run: RunInfo) {
  const v = await prompt(translate(st().lang, "fileDescription"), run.name, run.description ?? "", true);
  if (v === null) return;
  try { await api.patchRun(run.id, { description: v }); await refreshRuns(); } catch (e) { fail(e); }
}
async function replaceFile(run: RunInfo) {
  const path = await pickPath({ mode: "open", title: translate(st().lang, "replaceFile"), exts: DATA_EXTS });
  if (!path) return;
  try { await api.replace(run.id, path); await refreshRuns(); } catch (e) { fail(e); }
}

/* ------------------------------------------------------------------ the words a command is found by */
const otherLang = (l: Lang): Lang => (l === "he" ? "en" : "he");
const word = (k: string, l: Lang) => ((dictionaries[l] ?? dictionaries.en) as Record<string, string>)[k] ?? "";
/** its keywords in both languages ("" when it has none) */
export const kwText = (id: string) => `${word(`kw_${id}`, "en")} ${word(`kw_${id}`, "he")}`.trim();
/** its name in a language: a key's words, or its own */
const nameOf = (c: Command, l: Lang) => (typeof c.labelKey === "string" ? translate(l, c.labelKey) : inWords(c.labelKey, undefined, l));

/** One row of Ctrl+K, as the ranking sees it. */
export interface Entry {
  id: string; label: string; group: string;
  /** the rest of what it is found by: its group, keywords (both languages), its label in the other language */
  more?: string;
  keys?: string; help?: string;
  /** what it needs, when that is not met (the row is greyed and says it) */
  unmet?: string;
  /** a signal (letters-in-order matching, after the commands) */
  signal?: boolean;
  /** an ability of the map / a how-to: after the commands that match as well */
  late?: boolean;
  sub?: () => SubCmd[];
  time?: boolean;
  run: () => void;
}

/** A registry command as a row of Ctrl+K in `lang` (null: not listed now - its `when`). */
export function entryOf(c: Command, lang: Lang, ctx: Ctx = context()): Entry | null {
  if (c.when && !c.when(ctx)) return null;
  const tr: Tr = (k, p) => translate(lang, k, p);
  const met = isMet(c, ctx);
  const label = (met || !c.needs) && c.label ? c.label(tr, ctx) : nameOf(c, lang);
  const other = nameOf(c, otherLang(lang));
  return {
    id: c.id, label, group: tr(c.group), keys: c.keys && shownKeys(c.keys), help: word(`hp_${c.id}`, lang) || c.helpOf?.(lang) || undefined,
    more: `${tr(c.group)} ${c.find ? `${c.find.en} ${c.find.he}` : kwText(c.id)} ${other} ${c.words ?? ""}`,
    unmet: met ? undefined : tr(needKey(c.needs!)),
    sub: c.sub && met ? () => c.sub!(tr, ctx) : undefined, time: c.time, late: c.late,
    run: () => c.run(ctx),
  };
}

export const commandById = (id: string) => COMMANDS.find((c) => c.id === id);

/** Run a registry command by its id (How do I…'s *Do it*, What's new): its need unmet - say what it needs. */
export function runCommand(id: string): boolean {
  const c = commandById(id);
  if (!c) return false;
  const ctx = context();
  if (!isMet(c, ctx)) { st().toast({ kind: "info", text: translate(st().lang, needKey(c.needs!)) }); return false; }
  if (c.sub) { useApp.setState({ paletteOpen: true, paletteMode: "all", paletteSub: c.id }); return true; }
  c.run(ctx);
  return true;
}

/* ------------------------------------------------------------------ ranking (no letters-in-order for commands) */
const HE = /[\u05d0-\u05ea]/;
const HE_PREFIX = /^[הובלמשכ](?=[\u05d0-\u05ea]{2})/;
const wordsOf = (s: string) => s.toLowerCase().split(/[\s,.:;()[\]{}/\\|"…·?!–—-]+/).filter(Boolean);
/** a Hebrew word without its one-letter prefix (ה, ו, ב, ל, מ, ש, כ): "הגרף" is found by "גרף" and the reverse */
const bare = (w: string) => (HE.test(w) ? w.replace(HE_PREFIX, "") : w);
function damerau1(a: string, b: string): boolean {
  if (Math.abs(a.length - b.length) > 1 || a === b) return a === b;
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  const ra = a.slice(i + 1), rb = b.slice(i + 1);
  return ra === rb || a.slice(i + 1) === b.slice(i) || a.slice(i) === b.slice(i + 1) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
}
/** How well one typed word matches: a whole word or a word's start (in the label most), else inside a word or one typo */
function tokenScore(tok: string, label: string[], more: string[], text: string): { s: number; strong: boolean; typo?: boolean } | null {
  const b = bare(tok);
  let s = 0;
  for (const [ws, whole, start] of [[label, 12, 9], [more, 7, 5]] as const) {
    for (const w of ws) {
      const bw = bare(w);
      if (w === tok || bw === b) s = Math.max(s, whole);
      else if (w.startsWith(tok) || bw.startsWith(b)) s = Math.max(s, start);
    }
  }
  if (s) return { s, strong: true };
  if (tok.length >= 3 && text.includes(tok)) return { s: 2, strong: false };
  if (tok.length >= 4 && !/\d/.test(tok) && [...label, ...more].some((w) => damerau1(w, tok) || (w.length > tok.length && damerau1(w.slice(0, tok.length), tok)))) return { s: 1, strong: false, typo: true };
  return null;
}

/** Ctrl+K's order for what is typed (DS1): the commands whose every word matches a word (or a word's start) of their
 *  label, group, keywords or other-language label first - the abilities and how-tos after the commands -, then the
 *  signals that contain the words, then the commands matched only inside a word or with a typo; the signals matched
 *  by letters in order only when nothing else matches (review R9: "roll" lists the Roll signals). A command whose need
 *  is not met keeps its place a little lower. */
/** UAT: the small words of a phrase ("the difference between two signals", "מחק את הגרף") - a command need not
 *  contain them, and they never rank one before another */
const FILLER = new Set(["a", "an", "the", "of", "to", "for", "in", "on", "at", "and", "or", "with", "between", "two", "three",
  "my", "this", "that", "these", "those", "how", "do", "i", "is", "it", "from", "by", "into", "me", "can", "want", "please", "does", "did", "should", "get",
  "של", "את", "בין", "עם", "על", "איך", "אני", "שני", "שתי", "זה", "הזה", "הזאת", "שלי", "רוצה", "לי"]);
/** words that say what is acted on - they rank a command that has them first, but one that lacks them still matches */
const SOFT = new Set(["signal", "signals", "סיגנל", "סיגנלים", "אות", "אותות"]);
/* BC2: each entry's words, lower-cased and split once - not again on every key typed (an entry is made again when its
   words can change: Ctrl+K builds its list when it opens) */
type Ready = { sig: FuzzyText } | { label: string; lw: string[]; mw: string[]; text: string };
const ready = new WeakMap<Entry, Ready>();
function readyOf(e: Entry): Ready {
  let r = ready.get(e);
  if (!r) {
    if (e.signal) r = { sig: fuzzyText(`${e.label} ${e.more ?? ""} ${e.group}`) };
    else { const label = e.label.toLowerCase(), more = (e.more ?? "").toLowerCase(); r = { label, lw: wordsOf(label), mw: wordsOf(more), text: `${label} ${more}` }; }
    ready.set(e, r);
  }
  return r;
}

export function rankEntries(items: Entry[], q: string): Entry[] {
  const query = q.trim().toLowerCase();
  if (!query) return items;
  const toks = wordsOf(query);
  if (!toks.length) return items;
  // a small word counts when it matches and is let go when it does not - while another word is typed
  const firm = (w: string) => !FILLER.has(w) && !SOFT.has(w);
  const optional = (tok: string) => !firm(tok) && toks.some(firm);
  const fq = fuzzyQuery(q);
  const scored: { e: Entry; tier: number; late: number; s: number; n: number; typo?: boolean }[] = [];
  items.forEach((e, n) => {
    const r = readyOf(e);
    if ("sig" in r) {
      const f = fuzzyScore(r.sig, fq);
      if (f === null) return;
      scored.push({ e, tier: fq.every((tok) => r.sig.t.includes(tok)) ? 1 : 3, late: 0, s: f, n });     // (exactMatch)
      return;
    }
    const { label, lw, mw, text } = r;
    let s = 0, strong = true, typo = false;
    for (const tok of toks) {
      const r = tokenScore(tok, lw, mw, text);
      if (!r) { if (optional(tok)) continue; return; }
      if (optional(tok)) { if (SOFT.has(tok) && r.strong) s += r.s; continue; }
      s += r.s; strong &&= r.strong; typo ||= !!r.typo;
    }
    if (label === query) s += 100;
    else if (label.startsWith(query)) s += 40;
    if (toks.every((tok) => optional(tok) || lw.some((w) => w.startsWith(tok) || bare(w).startsWith(bare(tok))))) s += 8;
    // what cannot run now stays listed, under what can and matches about as well ("הפרש" with two signals selected:
    // their A − B before the pairs of two recordings)
    if (e.unmet) s -= 4;
    scored.push({ e, tier: strong ? 0 : 2, late: e.late ? 1 : 0, s, n, typo });
  });
  // a typo of a command's word ("sped" ~ "spec|trum") never hides the signal whose letters were typed in order
  const anyFirm = scored.some((x) => x.tier < 2);
  if (!anyFirm) for (const x of scored) if (x.tier === 2) x.tier = 4;
  // FD-1: a word that matches a command whole is not a typo of another row's word ("theme" ~ "them", "these" in a
  // how-to's sentence): the one-letter-off rows are listed only when no command has the words as typed
  const anyWhole = scored.some((x) => x.tier === 0);
  return scored.filter((x) => (x.tier < 3 || !anyFirm) && !(anyWhole && x.typo))
    .sort((a, b) => a.tier - b.tier || a.late - b.late || b.s - a.s || a.e.label.length - b.e.label.length || a.n - b.n)
    .map((x) => x.e);
}
