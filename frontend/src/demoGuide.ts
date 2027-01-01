/* RV5: a demo opens what its welcome card promises and says, in one line, what to do next - with the
   click that does it (align the two clocks, put the cursors on the fault, open the panel that answers).
   Owner, 2026-11-23: "some examples load the finished result instead of showing how it is built - load, then lead the
   user". A demo is a short list of steps: each says what is on screen and what to do next, its button does that one
   thing, and the line moves to the next step; *Show the result* does every step left at once.
   UI only: the line is not saved; it goes when closed, when its files close or when another demo opens. */
import { readReport } from "./reportLook";
import { api, type ExampleId } from "./api";
import { actions, rangeKey, useApp, type AppState } from "./store";
import { translate, type TKey } from "./i18n";
import { openPaths } from "./files";
import { applySyncOffset } from "./sync";
import { resolveFormula } from "./formulaRefs";
import { keepChannel, makeRecording, plotTiming, recordingName, streamFor, streamsOf } from "./messages";
import type { MessageStream } from "./store/model";
import { openWhatChanged } from "./investigation";
import { openWhereTheyParted, plotPartedLine, plotPartedRow } from "./compareRuns";
import { lineSignals } from "./partedStory";
import { partedRequest, shownAnswer } from "./parted";
import { summarizeFolder } from "./folderSummary";
import { addSweepSection, keepCurrentReport, studyOpened } from "./templateExample";
import type { SweepsState } from "./sweeps/studyState";
import { chainOpts } from "./autoSettings";

export interface DemoGuide { id: ExampleId; runs: string[]; step?: number; done?: boolean;
  /** the example's first tab (the one on screen when its line came): its steps show the tabs after it */
  tab?: string;
  /** review C6: the panel on screen and the files open when the demo's last line came - leaving the panel or opening
   *  another file ends the line (the files the demo itself made, a recording of messages, are among them) */
  donePanel?: string | null; doneRuns?: string[] }

interface Step {
  text: TKey; act?: TKey; go?: (runs: string[]) => Promise<void> | void;
  /** the step's result already holds (the user did it by hand: opened the panel, played): the line moves on by itself
   *  - it never offers what is already done (review 2026-11-24) */
  done?: (s: AppState) => boolean;
  /** the same for a step done in Sweeps (its own store) */
  sweepsDone?: (s: SweepsState) => boolean;
}
interface Demo {
  steps: Step[];
  /** what the line says once the last step's button was pressed (else the line goes) */
  done?: TKey;
  /** FR5: a demo that opens in Sweeps has its line there (no recordings open); in Recordings only over the report or
   *  the recordings one of its steps opened */
  area?: "sweeps";
}

const panel = (p: "compare" | "log" | "report") => () => { if (p === "report") readReport(); useApp.setState({ panel: p }); };   // (an example is read)
const isOpen = (p: AppState["panel"]) => (s: AppState) => s.panel === p;
/** the steps that open a panel: the button opens it; opened from the rail, the line moves on as well */
const open = (text: TKey, act: TKey, p: "compare" | "log"): Step => ({ text, act, go: panel(p), done: isOpen(p) });
/** the last step of an example with a layout: the report its template wrote (never the automatic one - it would
 *  take the written report's place) */
const toReport = (text: TKey): Step => ({ text, act: "demoReportAct", go: panel("report"), done: isOpen("report") });
const play: Pick<Step, "act" | "go" | "done"> = { act: "demoPlayAct", go: () => { if (!useApp.getState().playing) actions.togglePlay(); }, done: (s) => s.playing };

/** The example's tab `k` places after its first one (null: closed since). */
function tabAt(s: AppState, k: number): string | null {
  const i = s.ws.tabs.findIndex((t) => t.id === s.demoGuide?.tab);
  return i < 0 ? null : s.ws.tabs[i + k]?.id ?? null;
}
/** Show it - with `zoom`, its time plots on that stretch. */
function showTab(k: number, zoom?: [number, number]) {
  const id = tabAt(useApp.getState(), k);
  if (!id) return;
  actions.switchTab(id);
  const tab = useApp.getState().ws.tabs.find((t) => t.id === id);
  if (zoom && tab) tab.plots.forEach((p) => actions.setRange(rangeKey(tab, p), zoom));
}
function onTab(k: number) { return (s: AppState) => !!s.demoGuide?.tab && s.ws.activeTab === tabAt(s, k); }

/* UX5.4 (owner, 2026-11-23: "load, then lead the user") and EX (2026-12-09: each example a finished story of one area):
   an example opens on its layout, then two to four steps lead through the work - look (play, align, the cursors),
   check or decode, then the report written with it. */
export const DEMOS: Partial<Record<ExampleId, Demo>> = {
  // a flight log: play it on the map, the health check, the report
  ardupilot: { steps: [
    { text: "demoArdu1", ...play },
    { text: "demoArdu2", act: "demoChecksAct", go: () => { if (useApp.getState().playing) actions.togglePlay(); useApp.setState({ panel: "log" }); },
      done: isOpen("log") },
    toReport("demoArdu3"),
  ], done: "demoArduDone" },
  // a pump on a bench: the requirements' verdict, a signal the file does not have made by a formula, the report
  bench: { steps: [
    open("demoBench1", "demoChecksAct", "log"),
    { text: "demoBench2", act: "demoBenchEffAct", go: makeEfficiency, done: (s) => s.runs.some((r) => r.signals.some((x) => x.name === EFFICIENCY)) },
    toReport("demoBench3"),
  ], done: "demoBenchDone" },
  // a servo (.mat) and a tank (HDF5), each judged by the requirements file beside it
  servoStep: { steps: [
    open("demoServo1", "demoChecksAct", "log"),
    // the tank's tab, and Checks on the tank's own requirements
    { text: "demoServo2", act: "demoServo2Act", go: (runs) => { showTab(2); useApp.setState({ checksRun: runs[1] }); }, done: onTab(2) },
    toReport("demoServo3"),
  ], done: "demoServoDone" },
  simVsFlight: { steps: [
    // aligned by hand too (Align time, a typed offset): the second file's clock has moved - the line goes on by itself
    { text: "demoSimVsFlight1", act: "demoAlignAct", go: alignSecond,
      done: (s) => !!s.runs.find((r) => r.id === s.demoGuide?.runs[1])?.timeOffset },
    open("demoSimVsFlight2", "demoCompareAct", "compare"),
    toReport("demoSimVsFlight3"),
  ], done: "demoSimVsFlightDone" },
  // the chain end to end: the events found by themselves, the track continued to the ground (a template cannot carry
  // a signal the app works out), the written report
  gncEndToEnd: { steps: [
    open("demoGnc1", "demoChecksAct", "log"),
    { text: "demoGnc2", act: "demoGncFallAct", go: continueToTheGround, done: (s) => mapObjects(s).some((o) => o.id.includes("-fall-")) },
    toReport("demoGnc3"),
  ], done: "demoGncDone" },
  // RG4: one simulation in five files for three scenarios - each scenario joined into one recording (the toast's Join),
  // then the ready report Flight end to end: each flight in its own section, then the scenarios compared
  gncSplit: { steps: [
    { text: "demoSplit1", act: "demoSplit1Act", go: joinOffered, done: (s) => s.runs.filter((r) => r.format === "group").length >= 3 },
    { text: "demoSplit2", act: "demoSplit2Act", go: async () => { panel("report")(); await (await import("./reportReady")).openAutoReport("chain"); },
      done: (s) => (s.ws.report?.doc?.text ?? "").includes("[[chain scenarios") },
  ], done: "demoSplitDone" },
  // an inspection: the site file's bodies, points and 3D model on the maps (a template cannot carry a file beside the
  // recordings), the mission played around the bridge, the written report
  bridgeInspection: { steps: [
    { text: "demoBridge1", act: "demoBridgeSiteAct", go: showTheSite, done: (s) => (s.ws.places ?? []).some((p) => !!p.model) },
    { text: "demoBridge2", ...play },
    { text: "demoBridge3", act: "demoReportAct", go: () => { if (useApp.getState().playing) actions.togglePlay(); panel("report")(); }, done: isOpen("report") },
  ], done: "demoBridgeDone" },
  // the lecture: play the flight on the map, then the report
  ballistics: { steps: [
    { text: "demoBallistics1", ...play },
    toReport("demoBallistics2"),
  ], done: "demoBallisticsDone" },
  // the cursors are this demo's own (around the first gust): placed elsewhere by hand they do not count; What changed?
  // reads the signals of the tab on screen - the second tab holds the heavy run's alone
  investigate: { steps: [
    { text: "demoInvestigate1", act: "demoInvestigate1Act", go: () => { showTab(1); cursorsOnFirstBump(); openWhatChanged({ a: 38.4, b: 39.3 }); }, done: (s) => !!s.whatChanged },
    { text: "demoInvestigate2", act: "demoInvestigate2Act", go: () => useApp.setState({ panel: "investigate", matrixOpen: true }), done: (s) => s.matrixOpen },
    // the matrix is a dialog over the line: the report comes with it closed
    { text: "demoInvestigate3", act: "demoReportAct", go: () => { useApp.setState({ matrixOpen: false }); panel("report")(); }, done: isOpen("report") },
  ], done: "demoInvestigateDone" },
  // IV5: two runs, one parameter changed - where did they part (What changed's second mode), then the first on the plots
  paramChange: { steps: [
    { text: "demoParted1", act: "demoParted1Act", go: ([a, b]) => { openWhereTheyParted([a], [b]); }, done: (s) => !!s.parted },
    { text: "demoParted2", act: "demoParted2Act", go: plotFirstParted },
  ], done: "demoPartedDone" },
  // IV9: two runs, one goes wrong - the account of how they parted, then its first event on the plots
  navFault: { steps: [
    { text: "demoNav1", act: "demoNav1Act", go: ([a, b]) => { openWhereTheyParted([a], [b]); }, done: (s) => !!s.parted },
    { text: "demoNav2", act: "demoNav2Act", go: plotFirstEvent },
  ], done: "demoNavDone" },
  // an engine's map, then why it shakes at one speed: the run-up's spectrogram, the spectra of the steady hold
  engineMap: { steps: [
    { text: "demoEngine1", act: "demoEngine1Act", go: () => showTab(1), done: onTab(1) },
    { text: "demoEngine2", act: "demoEngine2Act", go: spectraOfTheHold },
    toReport("demoEngine3"),
  ], done: "demoEngineDone" },
  // raw bytes -> the messages found in them -> named fields, a recording per direction -> the link as one channel, the
  // next day's recording compared with it -> the link's report
  serialLink: { steps: [
    { text: "demoLink1", act: "demoLink1Act", go: (runs) => openMixed(runs[1]), done: isOpen("messages") },
    { text: "demoLink2", act: "demoLink2Act", go: async (runs) => { await applyStructureFiles(runs[0]); await makeBothRecordings(runs[0]); await linkTiming(runs[0]); } },
    { text: "demoLink3", act: "demoLink3Act", go: (runs) => openChannel(runs[0]) },
    toReport("demoLink4"),
  ], done: "demoLinkDone" },
  // a receiver's NMEA read as a recording: its requirements, the report, then the same sentences from the port's bytes
  gpsNmea: { steps: [
    open("demoGps1", "demoGps1Act", "log"),
    toReport("demoGps2"),
    { text: "demoGps3", act: "demoGps3Act", go: (runs) => decodeNmeaPort(runs[1]) },
  ], done: "demoGpsDone" },
  // a candump log decoded by its DBC: the requirements, the moment of the fault between two cursors, the report
  canBus: { steps: [
    open("demoCan1", "demoCan1Act", "log"),
    { text: "demoCan2", act: "demoCan2Act", go: () => {
      showTab(1, [90, 130]);          // the dropout at 95 s and the hard stop at 125 s
      useApp.setState({ cursor: { ...useApp.getState().cursor, on: true, dual: true, t1: 94.5, t2: 96.5, active: 1 }, panel: null });   // the tab at its full width
    } },
    toReport("demoCan3"),
  ], done: "demoCanDone" },
  // RT1: the written report read, kept as the user's own template, then a Sweeps table's answer joined to it
  reportDemo: { steps: [
    toReport("demoReport1"),
    { text: "demoReport2", act: "demoReport2Act", go: keepCurrentReport },
    { text: "demoReport3", act: "demoReport3Act", go: addSweepSection },
  ], done: "demoReportDone" },
  sweepTable: { area: "sweeps", steps: [
    { text: "demoSweep1", act: "demoSweep1Act", go: () => sweepView({ step: "results", center: "across" }), sweepsDone: (s) => s.studies[s.active]?.view.center === "across" },
    { text: "demoSweep2", act: "demoSweepReportAct", go: async () => { readReport(); await (await import("./sweeps/reportPart")).putInReport(); } },
  ], done: "demoSweepDone" },
  sweepAssumptions: { area: "sweeps", steps: [
    { text: "demoAssume1", act: "demoAssume1Act", go: () => sweepView({ step: "raw", mode: "sets" }), sweepsDone: (s) => s.studies[s.active]?.view.step === "raw" },
    { text: "demoAssume2", act: "demoSweepReportAct", go: async () => { await sweepView({ step: "results", center: "across" }); readReport(); await (await import("./sweeps/reportPart")).putAcrossInReport(); } },
  ], done: "demoAssumeDone" },
  // FR5: a folder of flights as a table, its worst flight opened as a recording, then a Monte-Carlo folder the same way
  folderOfFlights: { area: "sweeps", steps: [
    { text: "demoFolder1", act: "demoFolder1Act", go: worstCopterFirst },
    { text: "demoFolder2", act: "demoFolder2Act", go: openWorstFlight },
    { text: "demoFolder3", act: "demoFolder3Act", go: monteCarloFolder },
  ], done: "demoFolderDone" },
  // W18: the smart sweep - its own buttons do the first two steps as well (the line follows them)
  smartSweepDemo: { area: "sweeps", steps: [
    { text: "demoSmart1", act: "demoSmart1Act", go: () => smartSweep("next"), sweepsDone: (s) => !s.common.demoProgress?.running && (s.common.demoProgress?.round ?? 0) >= 1 },
    { text: "demoSmart2", act: "demoSmart2Act", go: () => smartSweep("run"), sweepsDone: (s) => !!s.common.demoProgress && !s.common.demoProgress.running && (s.common.demoProgress.converged || s.common.demoProgress.exhausted) },
    { text: "demoSmart3", act: "demoSmart3Act", go: threeDronesStudy },
  ], done: "demoSmartDone" },
  // EV7: an envelope run from the app - round 1 (spread), then genetic rounds until the study's stop condition
  runEnvelope: { area: "sweeps", steps: [
    // done already (the example's copy keeps its rounds - opened again, or run with Next runs' own buttons): the line
    // moves on, never "Send round 1" over a study four rounds in (the owner, 2026-12-14)
    { text: "demoEnv1", act: "demoEnv1Act", go: () => envelopeLoop("next"), sweepsDone: (s) => envRounds(s) >= 1 },
    { text: "demoEnv2", act: "demoEnv2Act", go: () => envelopeLoop("run"), sweepsDone: (s) => envRounds(s) >= 2 },
  ], done: "demoEnvDone" },
  // RL / student review N2: a homework - the measured step's numbers (the Inspector's Step response), the simulation
  // against the measurement in Compare, then the two-page report
  homework: { steps: [
    { text: "demoHomework1", act: "demoHomework1Act", go: ([, meas]) => stepNumbersOf(`${meas}/y`),
      done: (s) => s.inspectorOpen && s.selected?.sig === `${s.demoGuide?.runs[1]}/y` },
    open("demoHomework2", "demoCompareAct", "compare"),
    toReport("demoHomework3"),
  ], done: "demoHomeworkDone" },
};

/** IV5: the first signal that parted, on the plots (A, B and A − B) - what a click on its row does. */
async function plotFirstParted() {
  const c = useApp.getState().parted;
  const q = c && partedRequest(c.settings, [], 400);
  if (!q || "why" in q) return;
  const r = shownAnswer(q) ?? await api.divergence(q);     // the answer on screen (IV perf), else asked
  if (r.ranked[0]) await plotPartedRow([...r.ranked].sort((x, y) => (x.t ?? 0) - (y.t ?? 0))[0], r);
}

/** IV9: the first thing the other run did that the reference never did, on the plots - what a click on its line does. */
async function plotFirstEvent() {
  const c = useApp.getState().parted;
  const q = c && partedRequest(c.settings, [], 400);
  if (!q || "why" in q) return;
  const r = shownAnswer(q) ?? await api.divergence(q);     // the answer on screen (IV perf), else asked
  const e = r.lookFirst?.event ?? r.lookFirst?.parted;
  if (e) plotPartedLine(lineSignals(e), e.t, r, (e as { pairs?: string[][] }).pairs);
}

/** RG4: the files that look like one recording joined, each set its own (what the toast's Join does). */
async function joinOffered() {
  const { joinAll, groupOf } = await import("./recGroups");
  const found = await api.groupsSuggest();
  joinAll(found.groups.filter((g) => !g.ids.some((x) => groupOf(x))));
}

/** RL (homework): select a signal of the tab on screen in the Inspector and open its *Step response* (a section the
 *  Inspector keeps folded until asked - pressed for the user once it is drawn). */
function stepNumbersOf(sig: string) {
  const s = useApp.getState(), tab = s.ws.tabs.find((t) => t.id === s.ws.activeTab);
  const plot = tab?.plots.find((p) => p.signals.some((x) => x.sig === sig));
  if (!plot) return;
  useApp.setState({ selected: { plotId: plot.id, sig }, inspectorOpen: true, panel: null });
  let tries = 0;
  const unfold = () => {
    const btn = document.querySelector<HTMLButtonElement>(".step-info .si-toggle");
    if (btn) { if (!btn.classList.contains("on")) btn.click(); }
    else if (++tries < 40) setTimeout(unfold, 50);
  };
  setTimeout(unfold, 0);
}

/** the demo's step on screen now (null once its last button was pressed) */
export const currentStep = (g: DemoGuide): Step | null => DEMOS[g.id]?.steps[g.step ?? 0] ?? null;

/** Is the demo's line on screen in Recordings: a demo with steps, its files still open, the welcome screen not over the
 *  plots; a Sweeps demo only over the report, or over the recordings one of its steps opened.
 *  (FR2: the strip gives it the row of its own head - one rule for both.) */
export const demoLineUp = (s: { demoGuide: DemoGuide | null; runs: { id: string }[]; startOpen: boolean; panel?: AppState["panel"] }): boolean => {
  const g = s.demoGuide, d = g && DEMOS[g.id];
  if (!g || !d || s.startOpen || !g.runs.every((id) => s.runs.some((r) => r.id === id))) return false;
  return !d.area || s.panel === "report" || g.runs.length > 0;
};

/** Called once an example's files are open with their view: its line. */
export async function startDemoGuide(id: ExampleId, runs: string[]) {
  const d = DEMOS[id];
  if (!d || (!runs.length && !d.area)) return;
  if (d.area === "sweeps") void watchSweeps();
  useApp.setState({ demoGuide: { id, runs, step: 0, tab: useApp.getState().ws.activeTab } });
}

/** The current step's button: its action, then the next step (or the demo's last line). Throws when it failed. */
export async function demoNext(g: DemoGuide) {
  const d = DEMOS[g.id], i = g.step ?? 0, step = d?.steps[i];
  if (!d || !step) return;
  await step.go?.(g.runs);
  const cur = useApp.getState().demoGuide;
  if (!cur || cur.id !== g.id || (cur.step ?? 0) > i || cur.done) return;     // moved on already (its result held: demoSkip)
  const next = i + 1;
  // FR2: once its button was pressed the line says what happened (the next step, or the "done" text) or goes -
  // it never keeps offering what was just done (`cur`: a step may have given the line the recordings it opened)
  useApp.setState({ demoGuide: next < d.steps.length ? { ...cur, step: next } : d.done ? { ...cur, step: next, ...doneAt() } : null });
}

const doneAt = () => { const s = useApp.getState(); return { done: true, donePanel: s.panel, doneRuns: s.runs.map((r) => r.id) }; };

/** The current step's result already holds (done by hand): the next step, without running this one's action. */
function demoSkip(g: DemoGuide) {
  const d = DEMOS[g.id];
  if (!d) return;
  const next = (g.step ?? 0) + 1;
  useApp.setState({ demoGuide: next < d.steps.length ? { ...g, step: next } : d.done ? { ...g, step: next, ...doneAt() } : null });
}
// one watcher for every place the line is shown (above the plots, on a page, in the Report)
useApp.subscribe((s) => {
  const g = s.demoGuide;
  if (!g) return;
  if (g.done) {
    // review C6: the last line explains what is on screen - once the user leaves it (another panel, another file) it
    // goes; never on a timer (it is read). Help -> Examples opens the demo again.
    const other = s.runs.some((r) => r.format !== "derived" && !g.runs.includes(r.id) && !(g.doneRuns ?? []).includes(r.id));
    if ((g.donePanel !== undefined && s.panel !== g.donePanel) || other) useApp.setState({ demoGuide: null });
    return;
  }
  if (currentStep(g)?.done?.(s)) demoSkip(g);
});

// a Sweeps demo's steps done by hand there (Decide chosen, Next round pressed): the same rule, on the area's own store
let sweepsWatched = false;
async function watchSweeps() {
  if (sweepsWatched) return;
  sweepsWatched = true;
  const { useSweeps } = await import("./sweeps/state");
  useSweeps.subscribe((s) => {
    const g = useApp.getState().demoGuide;
    if (g && !g.done && currentStep(g)?.sweepsDone?.(s)) demoSkip(g);
  });
}

/** *Show the result*: every step left, one after the other. */
export async function demoFinish(g: DemoGuide) {
  let cur: DemoGuide | null = g;
  while (cur && !cur.done && currentStep(cur)) {
    await demoNext(cur);
    cur = useApp.getState().demoGuide;
  }
}

/* ---- the demos' own steps ------------------------------------------------------------------------------- */

const mapObjects = (s: AppState) => s.ws.tabs.flatMap((t) => t.plots).flatMap((p) => p.objects ?? []);

/** The end-to-end recording ends in the air: its truth's track continued to the ground on the example's map - what a
 *  map's menu ▸ *Continue to the ground* does, with the drag of the model file beside the recording. */
const GNC_BALLISTIC = 444;          // kg/m²: m / (CD0 · S) of mission_run.model.json (13.5 kg, 0.032, 0.95 m²)
async function continueToTheGround([run]: string[]) {
  const st = useApp.getState();
  useApp.setState({ panel: "data" });
  showTab(0);
  const plot = st.ws.tabs.flatMap((t) => t.plots).find((p) => (p.mode === "3d" || p.mode === "geo") && p.objects?.some((o) => o.cls === "truth" && o.lat.startsWith(`${run}/`)));
  const truth = plot?.objects?.find((o) => o.cls === "truth" && o.lat.startsWith(`${run}/`));
  if (!plot || !truth) throw new Error(translate(st.lang, "fallNoTrack"));
  await (await import("./fallToGround")).fallOf(plot.id, truth, null, GNC_BALLISTIC);
}

/** The site file beside the recordings (svcore/site.py): its bodies, its points to inspect and its 3D model as places
 *  of every map - what *End to end* adds, without its tabs. */
async function showTheSite([run]: string[]) {
  const st = useApp.getState();
  const ch = await api.chain(run, st.lang, chainOpts(st.autoEvents));
  if (ch.site?.error) throw new Error(translate(st.lang, "gncSiteError", { e: ch.site.error }));
  if (!ch.site?.places.length) throw new Error(translate(st.lang, "bridgeNoSite"));
  actions.addPlaces(ch.site.places, "session", true);
  useApp.setState({ panel: "data" });
  showTab(0);
}

const sigId = (run: string, name: string) => useApp.getState().runs.find((r) => r.id === run)?.signals.find((s) => s.name === name)?.id;

/** The bench run has no efficiency: hydraulic power over electrical power, made by a formula of four of its signals
 *  (what Create ▸ Formula does) and plotted in a tab of its own. */
const EFFICIENCY = "Efficiency [%]";
async function makeEfficiency([run]: string[]) {
  const st = useApp.getState();
  const tr = (k: string, v?: Record<string, string | number>) => translate(st.lang, k as TKey, v);
  const text = "{Flow [l/min]} * {Pressure [bar]} / 600 / ({Voltage [V]} * {Current [A]} / 1000) * 100";
  const fx = resolveFormula(text, st.runs.filter((r) => r.id === run), tr);
  if (fx.error) throw new Error(fx.error);
  const r = await api.createDerived("expr", fx.sources, { expr: fx.expr, text }, EFFICIENCY);
  useApp.setState({ runs: r.runs });
  actions.plotTabs([{ name: tr("demoBenchEffTab"), plots: [{ title: EFFICIENCY, ids: [r.id] }, { title: "RPM", ids: [sigId(run, "RPM_cmd"), sigId(run, "RPM")].filter((x): x is string => !!x) }] }]);
}

/** The model and its flight ran on different clocks: the best offset the server finds, with Undo. */
async function alignSecond([ref, other]: string[]) {
  const c = (await api.syncSuggest(ref, other)).candidates[0];
  if (!c) throw new Error("no offset");
  await applySyncOffset(other, c.offset);
  actions.resetZoom();                    // both now in the same window
}

/** The roll leaves its command first at ~38.4-39.3 s: the two cursors around it, Investigate open. */
function cursorsOnFirstBump() {
  const st = useApp.getState();
  useApp.setState({ cursor: { ...st.cursor, on: true, dual: true, t1: 38.4, t2: 39.3, active: 1 }, panel: "investigate" });
}

/** The engine's run-up ends in a steady hold (14.5 - 20 s): the two cursors on it, so the spectra of the third tab
 *  are the hold's alone, and the engine's orders marked on the vibration's spectrum by the speed signal. */
function spectraOfTheHold(runs: string[]) {
  showTab(2);
  const st = useApp.getState();
  useApp.setState({ cursor: { ...st.cursor, on: true, dual: true, t1: 14.5, t2: 20, active: 1 } });
  const accel = sigId(runs[1], "block.accel [g]"), rpm = sigId(runs[1], "engine.rpm");
  const p = st.ws.tabs.find((t) => t.id === st.ws.activeTab)?.plots.find((x) => x.mode === "fft" && x.signals[0]?.sig === accel);
  if (p && rpm && !p.fftOrders) actions.updatePlot(p.id, { fftOrders: { sig: rpm, unit: "rpm" } });
}

/** The link's two signals as one stream: TX and RX (kept definition when there is one). */
function linkDef(run: string): MessageStream {
  const ids = [sigId(run, "tx_byte"), sigId(run, "rx_byte")];
  if (!ids[0] || !ids[1]) throw new Error("no tx_byte / rx_byte");
  const d = streamFor(ids as string[]);
  return d.carries === "pair" ? d : { ...d, carries: "pair", dir: null };
}

/** The Messages panel on the link recorded as one signal with a direction column (what Add a stream does): the two
 *  directions split by the column, each one's framing found by itself. */
function openMixed(run: string) {
  const id = sigId(run, "byte");
  if (!id) throw new Error("no byte");
  useApp.setState({ panel: "messages", msgFocus: { ids: [id] } });
}

/** CH1: the link's TX and RX kept as one channel, its page open (what *Make one channel* does). */
function openChannel(run: string) {
  const [tx, rx] = [sigId(run, "tx_byte"), sigId(run, "rx_byte")];
  if (!tx || !rx) throw new Error("no tx_byte / rx_byte");
  keepChannel(tx, rx);
  // the channel needs the stage's width (this once: the user's own choice for the panel is not changed)
  useApp.setState({ panel: "messages", panelFull: { ...useApp.getState().panelFull, messages: true }, msgFocus: { ids: [tx, rx], carries: "pair" } });
  // UR19: the channel follows the four steps - the next step speaks of it, so it is brought into view once read
  const t0 = Date.now();
  const show = () => {
    // with its structures made, the stream's page keeps the channel folded under the fields: opened here
    const fold = document.querySelector<HTMLDetailsElement>(".ch-fold");
    if (fold && !fold.open) fold.open = true;
    const el = document.querySelector(".ch-fold[open] .ch-view[data-total]");
    if (el) el.closest(".ch-fold")?.scrollIntoView({ block: "start", behavior: "smooth" });
    else if (Date.now() - t0 < 30000) window.setTimeout(show, 300);
  };
  window.setTimeout(show, 300);
}

/** The link's two structure files (beside it in the example's folder) as the structures of TX and RX - one Undo step;
 *  the stream's editor shows them. */
async function applyStructureFiles(run: string) {
  const path = useApp.getState().runs.find((r) => r.id === run)?.path ?? "";
  const dir = path.replace(/[\\/][^\\/]*$/, ""), sep = path.includes("\\") ? "\\" : "/";
  const [tx, rx] = await Promise.all(["link_tx", "link_rx"].map((n) => api.messagesStructure(`${dir}${sep}${n}.svmsg.json`).then((r) => r.structure)));
  const def = { ...linkDef(run), structures: { TX: tx, RX: rx } };
  useApp.getState().commit((ws) => {
    const key = def.sources.join(",");
    ws.messageStreams = [...(ws.messageStreams ?? []).filter((m) => m.sources.join(",") !== key), def];
    return ws;
  });
}

const keptLink = (run: string) => { const def = linkDef(run); return useApp.getState().ws.messageStreams?.find((m) => m.id === def.id) ?? def; };

async function makeBothRecordings(run: string) {
  for (const side of ["TX", "RX"]) if (!await makeRecording(keptLink(run), side)) throw new Error("make");
}

/** MS-T: the RX direction's timing - per message type the histograms of the interval and of the duration, the
 *  interval's shape (one rate, the messages lost) in each title. */
async function linkTiming(run: string) {
  const def = keptLink(run), side = streamsOf(def).find((x) => x.label === "RX");
  if (!side) throw new Error("no RX");
  const r = await api.messagesInspect(side.sources, side.params, def.structures?.RX ?? null, 1);
  if (!await plotTiming(def, "RX", r.summary?.timing)) throw new Error("timing");
  useApp.setState({ panel: null });                 // the histograms at their full width
}

/** The receiver's serial port, byte by byte: the structure the app proposes for it (NMEA, the maker's own sentence by
 *  place), a recording made of it, and the maker's sentence plotted - what the NMEA reader skipped. */
async function decodeNmeaPort(run: string) {
  const id = sigId(run, "rx_byte");
  if (!id) throw new Error("no rx_byte");
  const def = streamFor([id]), side = streamsOf(def)[0];
  const { structure } = await api.messagesSuggest(side.sources, side.params);
  const made = await makeRecording({ ...def, structures: { ...def.structures, [side.label]: structure } }, side.label, { plot: false });
  if (!made) throw new Error("make");
  const sigs = useApp.getState().runs.find((r) => r.id === made)?.signals ?? [];
  const plots = ["PRCVS.f1", "PRCVS.f2"].map((n) => ({ title: n, ids: sigs.filter((x) => x.name === n).map((x) => x.id) }));
  if (plots.some((p) => !p.ids.length)) throw new Error("no PRCVS");
  actions.plotTabs([{ name: recordingName(def, side.label), plots }]);
  useApp.setState({ panel: null });                 // the new tab at its full width
}

/* ---- Sweeps ---- */

async function sweepView(view: Partial<import("./sweeps/model").View>) {
  const { useSweeps } = await import("./sweeps/state");
  if (!useSweeps.getState().studies[useSweeps.getState().active]) throw new Error("no table");
  useSweeps.setState({ part: "table" });
  useSweeps.getState().setView(view);
}

/** FR5: the folder of recordings - its answer is X8-A's vibration, 18 -> 67 over its six flights. The table sorted by
 *  vibration (X8-A's six flights are its top six) with them ticked: one more click opens them in Recordings. */
async function worstCopterFirst() {
  const [{ useSweeps }, { goFlow }] = await Promise.all([import("./sweeps/state"), import("./sweeps/goFlow")]);
  const st = useSweeps.getState(), s = st.studies[st.active];
  const tb = s?.tables[s.use];
  if (!s || !tb || !s.columns.some((c) => c.name === "vibration_max")) throw new Error("no vibration column");
  useSweeps.getState().setView({ mode: "runs", show: "all" });
  useSweeps.setState({ rawAsk: { table: tb.id, sort: { c: "vibration_max", desc: true }, tick: { col: "vehicle", value: "X8-A" } } });
  goFlow("data");
}

const examplePath = async (id: ExampleId, end: RegExp) => {
  const p = (await api.prepareExample(id)).paths.find((x) => end.test(x));
  if (!p) throw new Error("no file");
  return p;
};

/** X8-A's last flight (the top row) opened as a recording, Checks beside it: the line goes with it to Recordings. */
async function openWorstFlight() {
  const path = await examplePath("folderOfFlights", /X8-A_2026-10-07\.bin$/);
  useApp.setState({ area: "recordings", startOpen: false });
  const ids = await openPaths([path], undefined, { autoView: true });
  const run = ids[0] ?? useApp.getState().runs.find((r) => r.path === path)?.id;
  const g = useApp.getState().demoGuide;
  if (!run || !g) throw new Error("not opened");
  useApp.setState({ panel: "log", demoGuide: { ...g, runs: [run] } });
}

/** The second folder of the example, 24 Monte-Carlo runs of a simulation, summed up the same way. */
async function monteCarloFolder() {
  const path = await examplePath("folderOfFlights", /montecarlo[\\/]measures\.json$/);
  if (!await summarizeFolder(path.replace(/[\\/][^\\/]*$/, ""))) throw new Error("no table");
  const g = useApp.getState().demoGuide;
  if (g) useApp.setState({ demoGuide: { ...g, runs: [] } });       // back in Sweeps: no longer over the flight in Recordings
}

/** The smart sweep's own buttons (Next round, Run until converged), waited for: the line speaks of the result. */
async function smartSweep(action: "next" | "run") {
  const [{ useSweeps }, { demoAction }] = await Promise.all([import("./sweeps/state"), import("./sweeps/studyStore")]);
  const p = () => useSweeps.getState().common.demoProgress;
  const round = p()?.round ?? 0;
  await demoAction(action);
  const err = useSweeps.getState().common.error;
  if (err) throw new Error(err);
  const end = Date.now() + 10 * 60000;
  const ready = () => { const x = p(); return !!x && !x.running && (action === "next" ? x.round > round : x.converged || x.exhausted); };
  while (Date.now() < end && !ready() && useApp.getState().demoGuide?.id === "smartSweepDemo") await new Promise((r) => window.setTimeout(r, 300));
}

/** The envelope example's loop: a round (its results folder emptied - the example's own), or rounds until the stop. */
/** The rounds of the open study that came back (none while one runs) - by their points: a round just sent is in the study's file
 *  before the progress says that it runs, and the guide said it was done. */
const envRounds = (s: SweepsState) => (s.common.loopProgress?.running ? 0 : s.common.loopProgress?.points.length ?? 0);

async function envelopeLoop(action: "next" | "run") {
  const { loopAction, useStudyPanel } = await import("./sweeps/studyStore");
  const before = useStudyPanel.getState().loopProgress?.points.length ?? 0;
  await loopAction(action, true);
  const err = () => useStudyPanel.getState().error;
  const done = () => { const p = useStudyPanel.getState().loopProgress; return !!p && !p.running && p.points.length > before; };
  const end = Date.now() + 10 * 60000;
  while (Date.now() < end && !done() && !err() && useApp.getState().demoGuide?.id === "runEnvelope") await new Promise((r) => window.setTimeout(r, 300));
  if (err()) throw new Error(err());
}

/** The example's second study: the three drones with their grids already run - one set of gains for all of them. */
async function threeDronesStudy() {
  const path = await examplePath("smartSweepDemo", /drones\.svstudy\.json$/);
  const { requestStudy } = await import("./sweeps/studyOpen");
  const { useSweeps } = await import("./sweeps/state");
  requestStudy(path, false);
  await new Promise((r) => window.setTimeout(r, 0));
  if (!await studyOpened() || useSweeps.getState().common.demo) throw new Error("not opened");
  // its answer: the three systems together (the demo stood on Next runs)
  const end = Date.now() + 30000;
  while (Date.now() < end && !useSweeps.getState().common.result) await new Promise((r) => window.setTimeout(r, 200));
  useSweeps.setState({ part: "together" });
}
