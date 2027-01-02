/* Panels, dialogs, menus, toasts, selection, language / theme. UI state, never saved. */
import type { ReportView } from "../../reportLook";
import type { StoreApi } from "zustand";
import { AUTO_DEFAULTS, type AutoSettings, type PairMarks } from "../../autoSettings";
import type { Lang } from "../../i18n";
import { uid, type JournalStep } from "../model";
import type { CondResult, MenuItem, PanelId, PickerRequest, Toast } from "../types";
import type { AppState } from "../state";
import { inspectorPref } from "../inspectorPref";
import { lastArea, type AreaId } from "../../areas";
import type { PartedCase } from "../../parted";
import type { WcSettings } from "../../investigationKinds";

/** UPp: the version the server wrote into the page (<meta name="sv-version">, backend splash.stamp) - the top row's chip
 *  is there at the first render at its final size; "" (the dev server) until the updates state comes. */
export function pageVersion(): string {
  if (typeof document === "undefined" || typeof document.querySelector !== "function") return "";   // (tests' stand-ins)
  return document.querySelector('meta[name="sv-version"]')?.getAttribute("content")?.trim() ?? "";
}

export interface UiSlice {
  theme: "light" | "dark";
  lang: Lang;
  /** UR23: the Hebrew dictionary has arrived (i18n loadLang) - the screen is drawn again in its words */
  heLoaded: boolean;
  /** the work area on screen (areas.ts); the panels, dialogs and tabs below are the Recordings area's */
  area: AreaId;
  panel: PanelId | null;
  /** TR7: the area the report was opened from (openReport) - closing it goes back there (UI only) */
  reportFrom: AreaId | null;
  /** the Report screen's view, once somebody said (reportLook.ts; UI only) */
  reportView: ReportView | null;
  /** UR6: the session file the work was last saved to or opened from (the top row's workspace name) */
  sessionPath: string | null;
  /** UR5: a rail panel chosen by the user - before it, with no file open, the side panel stays collapsed */
  panelChosen: boolean;
  /** a side panel moved to the whole stage, or back beside the plots, this session (components/rail.ts isFull) */
  panelFull: Partial<Record<PanelId, boolean>>;
  inspectorOpen: boolean;
  inspectorScope: "active" | "all";
  selected: { plotId: string; sig: string } | null;
  multi: { plotId: string; sig: string }[];     // Ctrl+click several legend chips
  paletteOpen: boolean;
  paletteMode: "all" | "open";     // T24: Ctrl+P lists recent files and folders, favourites
  browserStart: string | null;     // T24: the folder the file dialog opens in once (quick open)
  browserOpen: boolean;
  /** The start page (the welcome screen and its examples) shown over open files - the brand or Ctrl+K (UI only). */
  startOpen: boolean;
  /** 1.40 (owner, 2026-11-29: "the app starts completely empty, with a way to load the last work"): the last work
   *  (the autosave) as it was when the app started - the start page, File ▾ and Ctrl+K open it (UI only) */
  lastWork: { state: unknown; files: string[] } | null;
  /** PF-1: a reloaded window is putting its last work back (seconds, with big files): the app is veiled until it
   *  is there, so nothing done meanwhile is replaced by it (UI only) */
  restoring: boolean;
  picker: PickerRequest | null;
  importPaths: string[] | null;
  toasts: Toast[];
  /** Q123: open files saved again on the disk since they were read -> when (polled; UI only) */
  newerOnDisk: Record<string, number>;
  menu: { x: number; y: number; items: MenuItem[] } | null;
  startCard: import("../../smartStart").StartCard | null;   // T29: suggestions after the first file (UI only)
  /** 2.0: the recording whose first view is being made, and the tab it is made on - its empty plot says so instead of asking for signals (UI only) */
  starting: { runId: string; tabId: string } | null;
  /** OR-N1: the active file's checks as the overview strip counts them - the Checks button's mark (UI only) */
  checksMark: { bad: number; warn: number; /** requirements that wait to be asked for (held.ts) */ pending?: boolean } | null;
  /** recordings just opened from a combination in Sweeps: the line that leads back (components/FromStudy.tsx; UI only) */
  fromStudy: { runs: string[]; name: string; study: string } | null;
  /** RV5: a demo's one line of what to do next, above the plots (UI only) */
  demoGuide: import("../../demoGuide").DemoGuide | null;
  /** SX8: the guided example of Run from the app open now, its checklist beside the study (UI only) */
  sweepCase: import("../../sweeps/cases").SweepCase | null;
  /** U2: the start card's findings (no template left to offer) are docked as "N findings" beside the
   *  timeline; this opens them over the plots (UI only) */
  findingsOpen: boolean;
  /** Files opened on the empty plot whose heavy work waits to be asked for (held.ts). UI only. */
  held: string[];
  /** What the empty plot's row offers now ("<runId>:<find>"), so *Found in* does not offer it a second time. UI only. */
  emptyOffers: string[];
  /** One plot at a time: the active plot fills the tab's grid (M, the layout button). UI only. */
  soloPlot: boolean;
  /** U2: a flight log's health findings as marks on the timeline, by file (UI only) */
  findingMarks: Record<string, import("../../api").HealthFinding[]>;
  syncFor: string | null;          // the file whose time the sync dialog aligns
  joinFor: string | null;          // RG3: the Join-into-one-recording dialog (the file its menu was opened on; "" none)
  templatesTarget: string | null;  // templates dialog opened for this file (its templates first)
  templatesNew: "tab" | "all" | "collection" | null;   // open the library on a new template (current / all tabs) or collection
  templatesSelect: string | null;  // open the library with this template selected (suggestions in the file panel)
  objectDialog: { plotId: string; objectId?: string; why?: boolean } | null;   // adding / editing a map object (N5 why: the found list, explanations open)
  objNoPosition: string[];
  /** P7: My places - the user's own, in every session (the app's places.json; loaded at start, saved on change) */
  myPlaces: import("../model").Place[];
  /** P8: Settings > Map and objects (mapDefaults.ts keeps them; this copy re-renders the views) */
  mapPrefs: import("../../mapDefaults").MapPrefs;
  /** P7: the Places panel, open in this Map plot */
  placesPanel: string | null;
  /** P7: the place dialog - a new place (its position filled in) or an existing one (`id`) */
  placeEdit: { plotId: string | null; place: Partial<import("../model").Place>; id?: string; where?: "session" | "mine" } | null;
  objSuggestHidden: string[];      // N5 / AU1: files whose *Found in this file* line was dismissed (by run id; the name is remembered in prefs)
  /** AU1: finds used ("<runId>:<find>") - their chips go for this run of the app */
  foundDone: string[];
  /** WA-6: each checked recording's chain as the server answered it (its language, the file's version) - never saved */
  /** each recording's checks file as it was judged last (answer.ts): Checks, the line over the plots and the plot read this one - never saved */
  checksOf: Record<string, import("../../api").ChecksFile & { lang: string }>;
  /** changes when the structures to keep away from did (siteModels.ts): what was judged against them is asked again */
  siteModelsKey: number;
  /** Checks: the files beside the recording are open to view (ChecksBeside.tsx; UI only) */
  besideOpen: boolean;
  /** what the automatic checks found is marked on the timeline (saved with the session's view; absent there: marked) */
  findingMarksOn: boolean;
  /** each recording's changes of mode for the map (runModes.ts), of this version of the file - never saved */
  runModes: Record<string, { version: string; at: import("../../runModes").ModeAt[] }>;
  /** the first item of the list the line over the active map says, marked on that map (RunAnswerBar.tsx) - never saved */
  runMark: { run: string; mark: import("../../api").RunMark } | null;
  chainOf: Record<string, { lang: string; version: string; res: import("../../api").ChainResult }>;
  /** AU4: Help -> Name your signals */
  namingOpen: boolean;
  capsOpen: boolean | string;  // What can it do? (capabilities.ts) - a string: opened searching for it (Ctrl+K)
  /** DS1: the tab of that dialog - its abilities, How do I…?, What's new */
  capsTab: "abilities" | "how" | "new";
  /** DS1: Ctrl+K opened on a command's second list (How do I… > Do it on Legend ▸) */
  paletteSub: string | null;
  /** N5: a map's trail while its slider is dragged (UI only - the plot's tail is committed when it is let go) */
  tailPreview: { plotIds: string[]; tail: number } | null;
  /** N6-N8: Settings ▸ Events found by themselves (autoEvents.ts) */
  autoEvents: AutoSettings;
  /** N6: per file, its command / response pairs' stretches - shading the plots that show both (UI only) */
  autoMarks: Record<string, PairMarks[]>;
  /** L8: Compare objects… open for this map / 3D plot */
  compareDialog: { plotId: string } | null;
  /** L9: Compare with similar… - a file and the signals it was asked for (a signal, a group's; [] = all) */
  similarDialog: { runId: string; ids: string[] } | null;
  /** MSG1: *Decode as messages…* - the byte signal(s) being defined as a stream of messages */
  /** MSG3: the Messages panel opened on these byte signals (a signal's right-click *Decode as messages…*) */
  msgFocus: { ids: string[]; carries?: "pair" } | null;
  /** L10: a plot being dragged by its handle (the tabs light up as drop targets) */
  plotDrag: string | null;
  compareOffer: string | null;     // N7: a map / 3D plot whose objects were just added - offer to compare them
  placeDialog: string | null;      // T17c: putting an XYZ plot's tracks on a map / 3D plot (the XYZ plot's id)
  axisDialog: string | null;            // plot id whose axis limits are being edited
  reportPreviewHtml: string | null;
  /** a ready report is being written: its page covers the one before it until it is there (reportReady.ts) */
  reportWriting: boolean;
  templatesOpen: boolean;
  transformTargets: string[] | null;     // signals whose change dialog is open
  listSel: string[];                      // signals selected in the file list (Ctrl / Shift + click, or from search)
  listAnchor: string | null;              // where a Shift + click range starts
  listSelUsed: boolean;                   // an action ran on listSel: the next pick starts a new selection
  analysisSeed: string[] | null;          // signals handed to the Analysis panel from the file list
  /** MT6: two sides handed to Create signals' *Pairs* (a selection's pairs, for another operation than − / +) */
  analysisPairSeed: { A: string[]; B: string[]; by: "names" | "order" } | null;
  retarget: { state: any; title: string; fromCurrent: boolean } | null;   // "open with new files"
  sameWorkFor: string | null;              // Q87: "add a run with the same work" as this run
  /** IV3: a list of files to tick (PickFilesDialog) - Make also for ▸ Chosen files…; `run` gets the ticked ids */
  pickFiles: { title: string; lead?: string; ok: string; items: { id: string; label: string; disabled?: boolean; note?: string }[];
    checked: string[]; run: (ids: string[]) => void; min?: number } | null;
  /** N4: Style lines dialog - a group's signals (the scope picks the lines) or the legend selection (`lines`) */
  styleDialog: { name: string; sigs: string[]; lines?: { plotId: string; sig: string }[] } | null;
  /** ANC C3a: define a group of signals as a quaternion / rotation matrix (AttDefineDialog); `then` runs after Save */
  attDefine: { ids: string[]; kind: "quat" | "dcm"; as?: { qlast: boolean; rev: boolean }; then?: () => void } | null;
  /** the quaternions found in the open files (svcore/quats.py), and the ones not answered for yet (QuatAsk) */
  quatFound: Record<string, import("../../api").QuatFound[]>;
  quatAsk: { runId: string; q: import("../../api").QuatFound }[];
  exportRecOpen: boolean;                  // E1: the Export recording… dialog
  timeAxisFor: string | null;              // the Time axis dialog of this file (column, unit, offset)
  /** Named conditions: their stretches per file (computed, never saved), the one in focus (shaded
   *  full height, ] / [ step through it), and the editor (a condition's id, or "new" with a draft). */
  condResults: Record<string, Record<string, CondResult>>;
  condFocus: string | null;
  /** "Where else does it look like this?": what was marked and what was found (whereElse.ts); not saved */
  whereElse: import("../../whereElse").WhereElse | null;
  condEdit: { id: string; draft?: { name?: string; text?: string } } | null;
  /** Investigation step 4: "What changed?" around this span (the panel shows it), and the first-change
   *  moments drawn as dashed lines on the plots (signal id -> time). */
  whatChanged: { a: number; b: number; /** IV6: a case opened again - its settings (WhatChanged.tsx starts from them) */ init?: WcSettings; } | null;
  /** *Why did this jump here?*: the signal asked about, the stretch round its jump and the moment pointed at - its picture stands in the plots' place (WhyHere.tsx) until it is left; not saved */
  why: { about: string; a: number; b: number; at?: number } | null;
  /** IV5: What changed's mode *where two runs parted* is shown (its settings and last answer's summary - one plain
   *  object, parted.ts); null: not. Shown in place of the span's answer: the two never at once. */
  parted: PartedCase | null;
  /** IV6: how many times an answer was opened (the answer's view starts again, so a case opened again runs again) */
  /** NC-7: the averages before and after this moment / stretch, in place of the Inspector's statistics */
  statsSplit: { a: number; b: number; whole?: boolean } | null;
  wcAsk: number;
  /** IV6: the case the answer shown belongs to (cases.ts) - its row open in the list; null: none yet */
  caseOpen: string | null;
  /** IV6: the case made by the answer shown and not touched since (no note, name, status...) with the workspace revision
   *  its last change left: asking again with other settings changes it in place (the same Undo step while nothing else
   *  changed) instead of making a case per try */
  caseFresh: { id: string; rev: number } | null;
  /** IV6: the answer of a case asked again in this showing, and how it differs from its snapshot (cases.ts snapshotDiff) */
  caseDiff: Record<string, import("../../cases").CaseCheck>;
  /** IV7b: *Check every case again* is running: how far (null: not running) */
  caseChecking: { done: number; total: number } | null;
  /** IV2: the *Compare with* the user chose on purpose while What changed is open (kept for the next span); null = none
   *  chosen, so a new span starts without one. Forgotten when What changed closes. */
  wcKeep: { cmp: string; align: "start" | "aligned" | "state" | null; state: string } | null;
  changeMarks: Record<string, number> | null;
  matrixOpen: boolean;                     // investigation step 5: runs x conditions
  /** FL1: the folder whose first recording is open to define measures on - the Runs matrix's Summarize uses it */
  matrixFolder: string | null;
  journal: JournalStep[];
  /** A selection made on the overview strip: per row the picked values (or "in" for a condition) -
   *  "or" within a row, "and" across rows - and its stretches in the strip's run (shaded on the plots). */
  /** whose the strip over the plots is (UI only): what else speaks of one recording follows it on a tab that is of none */
  stripRun: string | null;
  stripSel: { rid: string; picks: Record<string, string[]>; iv: [number, number][] } | null;                  // investigation step 6: saved with the session (files.ts), no undo steps
  compareTable: { rows: import("../../api").CompareAllRow[]; baseline: string; fileCount: number; tol: boolean;
    segment?: import("../../segments").SegmentChoice } | null;
  /** 26.U5: Compare's tolerances - every signal's and each signal's own (UI state; kept in a file
   *  signalviewer-cli compare reads, not in the session) */
  compareTol: import("../../api").Tolerances;
  /** 26.U4: "judge this run" - Compare starts on these files with this baseline (consumed by the panel) */
  compareJudge: { baseline: string; runs: string[] } | null;
  /** D7: the Checks view opens on this file (the run at a glance's Checks chip; consumed by the panel) */
  checksRun: string | null;
  /** 26.U7: each open file's data-quality summary (checked after opening), and the file whose dialog is open */
  quality: Record<string, import("../../api").RunQuality>;
  qualityFor: string | null;
  /** 26.U8: the event ] / [ went to (shown in the status bar while the cursor is on it) */
  eventAt: { text: string; t: number; n: number; of: number; level: "info" | "warning" | "error" } | null;
  promptDialog: { title: string; label: string; value: string; multiline?: boolean; many?: boolean; resolve: (v: string | null) => void;
    /** CP6: a choice instead of a text (value: the option chosen); note: a line under it */
    options?: { value: string; label: string; off?: string }[]; note?: string } | null;
  uiScale: 1 | 1.12 | 1.25 | 1.5 | 2;
  /** KB-2: the keys a person changed (keymap.ts; Settings ▸ Keyboard) */
  keymap: import("../../keymap").Keymap;
  /** RL-I: the presenter view (presenter.ts) - larger text and thicker plot lines, one switch */
  presenter: boolean;
  helpOpen: boolean;
  guideOpen: boolean;          // T55: the user guide dialog
  /** UG: which page of the docs that dialog shows - the user guide, or the page on managing versions and updates
   *  (docs/updates.md); closing it returns to the guide, so F1 always opens the guide */
  guidePage: "guide" | "updates";
  /** UG: Help ▸ About Signal Viewer - the version, the installation and how it looks for updates */
  aboutOpen: boolean;
  settingsOpen: boolean;       // T18
  /** the Settings section to scroll to when the dialog opens ("auto": Events found by themselves, "updates": W3 UP); the dialog clears it */
  settingsSection: "" | "look" | "time" | "keys" | "work" | "sweeps" | "auto" | "reports" | "confluence" | "net" | "updates" | "map" | "files";
  /** F28: how the timeline writes time - seconds as recorded (like the axes, the cursor, the
   *  Inspector) or a clock from the start of the recording (m:ss) */
  timeFormat: "seconds" | "clock";
  smoothFollow: boolean;           // N6: a camera following an object eases after it (Settings; default on)
  lineWidth: number;               // N3: a new line's width (Settings; 0.5-6, default 2 - MR4)
  askBeforeClose: boolean;
  sweepLines: number;              // 1.29: Sweeps - the most lines a parallel plot draws one by one (Settings; 0 = no limit)
  sweepOver: "density" | "sample"; // 1.29: above it - every run as density, the rare ones as lines (default), or a sample
  addNewFiles: boolean;            // IV4: a file opened later gets the plots' signals without asking (Settings; default off)
  clickPlacesCursor: boolean;      // W5: the first click on a plot places the cursor (Settings; default off)         // W10: Save / Don't save / Cancel when closing with unsaved work (Settings; default on)
  lineStyle: "solid" | "dash" | "dot" | "dashdot" | "longdash";   // N3: a new line's style (Settings; default solid)
  /** U1: a template with several tabs opened from its chip - ask which tabs, or open its default tabs */
  tplTabChoice: "ask" | "defaults";
  /** CP3: Copy for Confluence - the HTML macro's lines, or the Signal Viewer user macro's markup (Settings) */
  confluenceMacro: "html" | "user";
  /** MSG8: how the byte view shows a byte - hex, decimal, its ASCII character, or hex with the character under it */
  byteShow: "hex" | "dec" | "ascii" | "both";
  /** CP7: pictures copied (Copy image, Copy for Confluence): 1 = as on the screen, 2 = high, 3 = print */
  copyScale: 1 | 2 | 3;
  /** Review C11: a report's How to reproduce names each file by its name (false) or its full path (true) */
  reportPaths: boolean;
  /** TR18: [[differences]]'s defaults - how many signals on top, and the % of a signal's range a change counts from */
  diffTop: number;
  diffSmall: number;
  /** TR20: the report's signature (Settings ▸ Reports; the logo is a file the server keeps) - off by default */
  reportBrand: boolean;
  reportMadeLine: boolean;                   // the small line "Made with Signal Viewer" at the end of a report's page
  reportOrg: string;
  reportAuthor: string;                 // empty: the computer's user name
  reportFooter: string;
  /** O1: "Never use the network" (a setting): online map layers fall back to the offline map */
  offlineOnly: boolean;
  /** O1: SV_OFFLINE=1 for the app - the same, and the setting is locked on (from /api/settings; UI only) */
  offlineForced: boolean;
  /** U1: the "which tabs?" dialog (UI only) */
  /** Review C4: the plot Compare's row clicks flip through (made by the first click; never the user's other plots) */
  comparePlot: string | null;
  /** CMP-1: the comparison whose difference stands under its plot (CompareBand.tsx) - what the last press in Compare showed */
  compareDiff: { plotId: string; signals: string[]; baseline: string; alignment: string; tolerances: import("../../api").Tolerances; windows: Record<string, [number, number]> | null } | null;
  tabChoice: { tpl: import("../../api").Template; all: import("../../api").Template[]; bind: Record<string, string>;
    /** MR8: the recordings chosen before (whichRecordings.ts) - the tabs open on them */
    on?: import("../../whichRecordings").RecordingChoice } | null;
  /** F24: each plot's room left / right of its plot area (px), so a column of plots shares one -
   *  the time axes line up. Reported by the charts; UI only. */
  gutters: Record<string, [number, number]>;
  /** U3: each time plot's shown time window (reported by the charts; the tab's band follows it). UI only. */
  xViews: Record<string, [number, number]>;
  /** U3: the state signals the overview strip shows as rows (ids): the tab band does not repeat them. UI only. */
  stripLanes: string[];
  /** MR8 (W7): the *On which recordings?* dialog, open (whichRecordings.ts askRecordings). UI only. */
  whichRec: { preselect?: string; candidates: string[] } | null;
  /** MR8: the last answer to it, offered first for the rest of the app's session. UI only. */
  whichRecLast: import("../../whichRecordings").RecordingChoice | null;
  /** MR9 (W8): a made signal handed to Create signals to be made again, filled in ("Edit how it is made…"). UI only. */
  analysisEdit: string | null;
  /** DS2: Ctrl+K's formula function - Create signals opens on Formula with this written in */
  analysisFormula: string | null;
  /** Create opens on this operation of *Vectors and attitudes* (Ctrl+K: "euler rate", "course") */
  analysisVector: string | null;
  // W5 (MR5 / MR6)
  /** MR5: the picker of a strip is open - several states ticked at once, a row for each (one Undo). UI only. */
  stripPick: "overview" | "tab" | null;
  /** MRp: the overview strip folded away (×) - null: as the saved setting says (overviewOff). An add to the strip
   *  from elsewhere (Ctrl+K, the picker) unfolds it. UI only. */
  ovHidden: boolean | null;
  /** MR6: files selected in the file list (Ctrl / Shift + click on a file's row) - *These are one recording*. UI only. */
  fileSel: string[];
  /** MR6: the sets of files the Join offer named - after it went, a *Join?* chip stays on their rows. UI only. */
  joinHints: { ids: string[]; name: string; labels: string[] }[];
  // W3 (UP): updates (updates.ts) - UI only
  /** the last answer of GET /api/updates/state (null until it came, or when there is no updates route) */
  upgState: import("../../api").UpdatesState | null;
  /** the version the app's server reports, shown in the top row (UP3b) - from upgState, else /api/diagnostics */
  upgVersion: string;
  /** the first-start question is open */
  upgAsk: boolean;
  /** the notice at start: a newer version, its fetch / apply, or the message the last update left (updates.ts UpgNotice) */
  upgNotice: import("../../updates").UpgNotice | null;
  /** W4 (MR3): *Highlight one recording* - per plot id, the recording drawn in its colour and wider, the others thin
   *  and grey. UI only. */
  highlightRec: Record<string, string>;
  /** LY4 (audit, 2026-12-16): recordings hidden everywhere (their ids) - their lines are not drawn in any plot, strip,
   *  report or saved picture; their chips are dimmed. UI only: not saved, not a workspace change. */
  hiddenRecs: string[];
  /** LY4: plots selected together (Ctrl / Shift + click on their headers; ids, of the active tab) - the plot menu and
   *  Ctrl+K act on all of them. UI only. */
  plotSel: string[];
  // ANB (hand analysis): UI only
  /** *Link X ▾ → …and every tab*: switching tab carries the X window (switchTab) */
  linkXTabs: boolean;
  /** H (fewer.ts): tools asked for by name in this session - shown though the data does not call for them */
  unfolded: Record<string, boolean>;
  /** H (shell/DataCalls.tsx): the plotted signals in which the server found a step; a byte stream in an open file */
  steps: Record<string, boolean>;
  msgFound: boolean;
  /** the span's *Step-response numbers*: the Inspector's step numbers start unfolded for this signal id */
  stepInfoFor: string | null;
  /** the span's *Compare the recordings here*: Compare opens over the span between the cursors */
  compareOverSpan: boolean;

  set: (p: Partial<AppState>) => void;
  toast: (t: Omit<Toast, "id">) => void;
  dismiss: (id: string) => void;
}

/** A message that offers a next step for the plots on screen (`plots`, with a button that is not an Undo of the
 *  workspace): one at a time. What a file's opening offers (open it in parts, join these files) and every Undo stay
 *  until their time is up, whatever comes after them. */
export const isOffer = (t: Pick<Toast, "kind" | "action" | "undoesWs" | "plots">): boolean =>
  t.kind === "info" && !!t.plots && !!t.action && !t.undoesWs;

/** A notice goes by itself after `ms` in which it could be used: time the page was held by its own work (a 3D map being drawn)
 *  is not counted - a notice could leave before it was ever seen, or from under a press on its way - nor time with the
 *  pointer or the keyboard on one of the notices' buttons. */
const STEP = 200;
function lives(ms: number, here: () => boolean, gone: () => void): void {
  let left = ms, at = Date.now();
  const h = window.setInterval(() => {
    const now = Date.now(), passed = Math.max(0, Math.min(now - at, 2 * STEP));
    at = now;
    if (!globalThis.document?.querySelector?.(".toasts button:hover, .toasts button:focus-visible")) left -= passed;
    if (left > 0 && here()) return;
    window.clearInterval(h);
    gone();
  }, STEP);
}

export const uiSlice = (set: StoreApi<AppState>["setState"], get: StoreApi<AppState>["getState"]): UiSlice => ({
  theme: window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark",
  lang: (navigator.language || "").startsWith("he") ? "he" : "en",
  heLoaded: false,
  area: lastArea(),
  panel: "data",
  reportFrom: null,
  reportView: null,
  panelChosen: false,
  sessionPath: null,
  panelFull: {},
  inspectorOpen: inspectorPref() === "open",   // closed until there is something to show (T08)
  inspectorScope: "active",
  selected: null,
  multi: [],
  paletteOpen: false,
  paletteMode: "all",
  browserStart: null,
  browserOpen: false,
  startOpen: false,
  lastWork: null,
  restoring: false,
  picker: null,
  importPaths: null,
  toasts: [],
  newerOnDisk: {},
  menu: null,
  startCard: null,
  starting: null,
  checksMark: null,
  fromStudy: null,
  demoGuide: null,
  sweepCase: null,
  findingsOpen: false,
  held: [],
  emptyOffers: [],
  soloPlot: false,
  findingMarks: {},
  syncFor: null,
  joinFor: null,
  templatesTarget: null,
  templatesNew: null,
  templatesSelect: null,
  objectDialog: null,
  objNoPosition: [],
  myPlaces: [],
  mapPrefs: { icon: { truth: "aircraft", navigation: "aircraft", receiver: "aircraft", other: "aircraft" }, camera: "free", relation: "shown",
    names: "shown", trackWidth: 2.5, modelSize: 26, units: "metric", coords: "dd", rate: 10, story: "on", storyLength: 90 },   // = MAP_DEFAULTS
  placesPanel: null,
  placeEdit: null,
  objSuggestHidden: [],
  foundDone: [],
  runModes: {},
  runMark: null,
  chainOf: {},
  checksOf: {},
  siteModelsKey: 0,
  besideOpen: false,
  findingMarksOn: true,
  namingOpen: false,
  capsOpen: false,
  capsTab: "abilities",
  paletteSub: null,
  tailPreview: null,
  autoEvents: AUTO_DEFAULTS,
  autoMarks: {},
  compareDialog: null,
  similarDialog: null,
  msgFocus: null,
  plotDrag: null,
  compareOffer: null,
  placeDialog: null,
  axisDialog: null,
  reportPreviewHtml: null,
  reportWriting: false,
  templatesOpen: false,
  transformTargets: null,
  listSel: [],
  listSelUsed: false,
  listAnchor: null,
  analysisSeed: null,
  analysisPairSeed: null,
  checksRun: null,
  retarget: null,
  sameWorkFor: null,
  pickFiles: null,
  styleDialog: null,
  attDefine: null,
  quatFound: {},
  quatAsk: [],
  exportRecOpen: false,
  timeAxisFor: null,
  condResults: {},
  condFocus: null,
  whereElse: null,
  condEdit: null,
  whatChanged: null,
  why: null,
  parted: null,
  statsSplit: null,
  wcAsk: 0,
  caseOpen: null,
  caseFresh: null,
  caseDiff: {},
  caseChecking: null,
  wcKeep: null,
  changeMarks: null,
  matrixOpen: false,
  matrixFolder: null,
  journal: [],
  stripRun: null,
  stripSel: null,
  compareTable: null,
  compareTol: { default: {}, signals: {} },
  compareJudge: null,
  quality: {},
  qualityFor: null,
  eventAt: null,
  promptDialog: null,
  uiScale: 1,
  keymap: { set: "own", keys: {} },
  presenter: false,
  helpOpen: false,
  guideOpen: false,
  guidePage: "guide",
  aboutOpen: false,
  settingsOpen: false,
  settingsSection: "",
  timeFormat: "seconds",
  smoothFollow: true,
  lineWidth: 2,                    // MR4: = DEFAULT_LINE_WIDTH (selectors.ts)
  askBeforeClose: true,
  sweepLines: 200_000,
  sweepOver: "density",
  addNewFiles: false,
  clickPlacesCursor: false,
  lineStyle: "solid",
  tplTabChoice: "ask",
  confluenceMacro: "html",
  byteShow: "hex",
  copyScale: 2,
  reportPaths: false,
  diffTop: 6,
  diffSmall: 2,
  reportBrand: false,
  reportMadeLine: true,
  reportOrg: "",
  reportAuthor: "",
  reportFooter: "",
  offlineOnly: false,
  offlineForced: false,
  tabChoice: null,
  comparePlot: null,
  compareDiff: null,
  gutters: {},
  xViews: {},
  stripLanes: [],
  whichRec: null,
  whichRecLast: null,
  analysisEdit: null,
  analysisFormula: null,
  analysisVector: null,
  // W5 (MR5 / MR6)
  stripPick: null,
  ovHidden: null,
  fileSel: [],
  joinHints: [],
  // W3 (UP)
  upgState: null,
  upgVersion: pageVersion(),
  upgAsk: false,
  upgNotice: null,
  highlightRec: {},
  hiddenRecs: [],
  plotSel: [],
  // ANB
  linkXTabs: false,
  unfolded: {}, steps: {}, msgFound: false,
  stepInfoFor: null,
  compareOverSpan: false,

  set: (p) => set(p),
  toast: (t) => {
    const closed = t.kind === "error" ? /closed \(run (\w+)\)/.exec(t.text) : null;
    if (closed && !get().runs.some((r) => r.id === closed[1])) return;      // an answer about a file closed here meanwhile: nothing to say
    const id = uid("m");
    // the same message again replaces the old one instead of stacking up; LK-1: so does an offer about the plots an
    // earlier one (a line added to one plot, then to another: two "to the right axis?" stood over the plots at once)
    const offer = isOffer(t);
    set({ toasts: [...get().toasts.filter((x) => x.text !== t.text && !(t.key && x.key === t.key) && !(offer && isOffer(x))), { ...t, id }] });
    lives(t.ms ?? (t.kind === "error" ? 9000 : 4000), () => get().toasts.some((x) => x.id === id), () => get().dismiss(id));
  },
  dismiss: (id) => set({ toasts: get().toasts.filter((t) => t.id !== id) }),
});
