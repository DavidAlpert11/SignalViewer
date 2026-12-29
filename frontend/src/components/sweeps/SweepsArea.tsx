/* The Sweeps area (areas.ts): a results table - one row per run, parameters and scenario columns
   first, outputs last - and the question asked of it.

   This file is layout only. The pieces, each its own file:
     FlowNav                    the rail of steps of every study: 1 Columns and goal, 2 Run, 3 Data, 4 Results (a ready table:
                                without Run, until asked for)
     RolesStep, GoalsStep       Columns and goal of a ready table; PlanColumns: of a study that runs (its definition)
     NextStep                   Run: the proposal (NextRunsView) and running it (RunPanel)
     MergeBox                   above Data, with two tables open or more: merge them into one
    DataStep                   Data: the one parallel plot and the table of its lines (PlotToolbar, ParallelPlot, AxisMenu,
                                SetsTable, RawStep); at the side the tables (Navigator), the groups, what is shown now
     AnswerFrame                the top of a step: what was asked, the answer, its reason, the buttons, *More*
     ResultsStep                Results: the answer (sweeps/conclusion.ts), the one picture (OnePicture) with the lines that
                                switch it (AskLines), the good places (PlacesList), the choice (ChooseOne), the recordings
                                (Recorded); from *More* the charts (Desk), Decide (AcrossView), Together (StudyPanel) and
                                what ResultsPanels has
     Checked                    what was checked, one line; opened: the values, the limits, the strip of what is computed
     SetDetail                  one set on the right: why it fails, its runs, its recordings
   State: sweeps/state.ts. Styles: ./sweeps.css (its own file, to restyle the area alone). */
import { showRunsPage, useRunsPage } from "../../sweeps/runsPage";
import { Words } from "../../i18n";
import { KIND_WORDS, RECORDING_WORDS } from "../../sweeps/i18n";
import DemoGuide from "../DemoGuide";
import CaseChecklist from "./CaseChecklist";
import StartScreen from "./StartScreen";
import PasteCommand from "./PasteCommand";
import StudyAsk from "./StudyAsk";
import StudyChecks from "./StudyChecks";
import SetupDialog from "./SetupDialog";
import { useEffect, useLayoutEffect, useRef, useState, lazy, Suspense } from "react";
import PanelResizer from "../PanelResizer";
import { usePanelWidth } from "../panelWidth";
import { useApp } from "../../store";
import { translate, useT, type TFn } from "../../i18n";
import { registerArea } from "../../areaCommands";
import { keyOf } from "../../keys";
import { sweepsKey } from "../../sweeps/keys";
import Toasts from "../Toasts";
import { normCenter, normStep } from "../../sweeps/model";
import { goFlowAfter, stepsNow } from "../../sweeps/goFlow";
import FlowNav, { flowTitle, goFlow, useFlowStep } from "./FlowNav";
import { Icon } from "../../icons";
import { lastRun, useCanRedo, useCanUndo, useSweeps, useStudy, type ColumnsPart, type Study } from "../../sweeps/state";
import { notify, notifyError } from "../../sweeps/notify";
import { activeParams } from "../../sweeps/view";
import { exportAnswer, putInReport } from "../../sweeps/reportPart";
import { reopenLastStudies } from "../../sweeps/reopen";
import BackToStudy from "./BackToStudy";
import TemplatesDialog from "./TemplatesDialog";
import ExportDialog from "./ExportDialog";
import CompareStudies from "./CompareStudies";
import DataCenter from "./DataStep";
import { NowShown } from "./DataParts";
import GroupsPanel from "./GroupsPanel";
import ResultsCenter from "./ResultsStep";
import DataSide from "./DataSide";
import MergeCard from "./MergeBox";
import { useStudySide } from "../../sweeps/studySide";
import NextStep from "./NextStep";
import { RolesCenter } from "./RolesStep";
import { templateSummary } from "../../sweeps/templates";
import { useScreen } from "../../sweeps/screen";
import { TogetherTabs } from "./CenterTabs";
import SetDetail from "./SetDetail";
import StudyPanel from "./StudyPanel";
import { HowItWorks } from "./DemoView";
import PlanColumns from "./PlanColumns";
import { ownTable } from "../../sweeps/tableRoles";
import { onStudy } from "../../sweeps/keptStudies";
import { readiness } from "../../sweeps/setup";
import BestRun from "./BestRun";
import { chooseNewStudy, closeStudy, openStudyFile, redoStudy, noRunsYet, showReadyTable, showStudyTab, showStudyTable, undoStudy, useStudyPanel } from "../../sweeps/studyStore";
import { openPart } from "../../sweeps/columnsPage";
import { pasteHeader } from "../../sweeps/pasteHeader";
import { canChoose } from "../../sweeps/fileRead";
import FileReadDialog from "./FileRead";
import { resultsTools } from "../../sweeps/resultsMore";
import { onPlaceRequest, onStudyRequest, placeAsked, requestPlace, takePlace, takeStudy } from "../../sweeps/studyOpen";
import { onAreaExample, takeAreaExample } from "../../areaExample";
import { fromFolder } from "../../folderSummary";
import { fromRecordings } from "../../sweeps/strip";
import { STUDY_EXT, openFolder, openStudy, openStudyPath, openTable, saveStudy, saveStudyAsNew, savesStudyFile } from "../../sweeps/fileMenu";
import { packStudy } from "../../sweeps/packStudy";
import { saveTemplate } from "../../sweeps/setups";
import { runCommands } from "../../sweeps/runCommands";
import "./sweeps.css";

/** the middle (plot, tables) never narrower than this when a panel is dragged wider */
const MIN_MIDDLE = 380;

/* The area's keys and its commands in Ctrl+K (areaCommands.ts): registered when this code loads. */
const tNow: TFn = (k, v) => translate(useApp.getState().lang, k, v);
registerArea("sweeps", {
  onKey: (e) => {
    const st = useSweeps.getState();
    if (sweepsKey(e)) return true;          // KB-1: the steps, the step's tabs, its main button (sweeps/keys.ts)
    if (!(e.ctrlKey || e.metaKey)) return false;
    const k = keyOf(e);
    if (k === "s" && !e.shiftKey && !e.altKey) {                    // what *Save* in the top row does
      if (!st.studies[st.active] && !useStudyPanel.getState().open) return false;
      void saveStudy(tNow);
      return true;
    }
    const undo = k === "z" && !e.shiftKey, redo = k === "y" || (k === "z" && e.shiftKey);
    // one Undo for the area (C4): the newest step, in a table or in the study file
    // (a table closed can be brought back from the start page too)
    if (!st.studies[st.active] && !useStudyPanel.getState().open && !(undo ? st.undoOrder : st.redoOrder).length) return false;
    if (undo) { st.undo(); return true; }
    if (redo) { st.redo(); return true; }
    return false;
  },
  commands: () => {
    const t = tNow, st = useSweeps.getState(), study = st.studies[st.active], g = t("areaSweeps");
    const common = useStudyPanel.getState().open, on = onStudy(st);
    // C10: each command once - New study, the three ways to open (a saved study of either kind is one)
    const open = [
      { id: "sw-new-study", label: t("nsTitle"), group: g, icon: "open" as const, run: chooseNewStudy },
      { id: "sw-open-table", label: t("swOpenTable"), group: g, icon: "open" as const, run: () => { openTable(t("swOpenTable")); } },
      { id: "sw-open-folder", label: t("swOpenFolder"), group: g, icon: "open" as const, run: () => { openFolder(t("swOpenFolder")); } },
      { id: "sw-from-folder", label: t("swFromFolder"), group: g, icon: "open" as const, run: () => { void fromFolder(); } },
      { id: "sw-open-study", label: t("swOpenStudy"), group: g, icon: "open" as const, run: () => { openStudy(t("swOpenStudy")).then((m) => m && notify(m, "error")); } },
    ];
    if (!study && !common) return open;
    const both = [
      { id: "sw-undo", label: t("undo"), group: g, icon: "undo" as const, keys: "Ctrl+Z", run: undoStudy },
      { id: "sw-redo", label: t("redo"), group: g, icon: "redo" as const, keys: "Ctrl+Y", run: redoStudy },
      ...open,
      { id: "sw-save-study", label: t("swSaveStudy"), group: g, icon: "save" as const, keys: "Ctrl+S", run: () => { void saveStudy(t); } },
      { id: "sw-save-study-as", label: t("swSaveStudyAs"), group: g, icon: "save" as const, run: () => { void saveStudyAsNew(t); } },
      { id: "sw-save-template", label: t("swSaveTemplate"), group: g, icon: "save" as const, run: () => { void saveTemplate(t); } },
      { id: "sw-templates", label: t("fmFromTpl"), group: g, run: () => useSweeps.setState({ templatesOpen: true }) },
      ...(on && savesStudyFile(st) && !useStudyPanel.getState().demo ? [{ id: "sw-pack", label: `${t("svPack")}…`, group: g, run: () => { void packStudy(t); } }] : []),
      ...(on && !useStudyPanel.getState().demo ? [{ id: "sw-paste-line", label: `${t("ssRunPaste")}…`, group: g, run: () => useSweeps.setState({ pasteOpen: true }) }] : []),
      ...(common ? [{ id: "sw-close-study", label: t("cpClose"), group: g, run: closeStudy }] : []),
      ...(on ? [{ id: "sw-report", label: t("swReportMenu"), group: g, icon: "report" as const, run: () => { void putInReport(); } }] : []),
    ];
    // *All tools…* of each step, and what Results' *More* has, by name
    const tool = (id: string, label: string, run: () => void) => ({ id: `sw-tool-${id}`, label, group: g, run: () => { showRunsPage(false); run(); } });
    const part = (id: ColumnsPart) => () => { goFlow("columns"); openPart(id); };
    const plan = on || (!!study && !study.recordings) ? [tool("mc", t("mcTitle"), part("mc")), ...(study ? [tool("table", t("swTableTools"), part("tools")), tool("scenario-values", t("ecScenarioValues"), part("scenarios"))] : []),
      ...(on ? [tool("study-name", t("suName"), part("name")), tool("paste-header", `${t("plPaste")}…`, () => { goFlow("columns"); void pasteHeader(t); })] : []),
      ...(study && canChoose(study) ? [tool("file-read", t("frdTitle"), () => useSweeps.setState({ readAsOpen: true }))] : [])] : [];
    const map = on ? [tool("map", t("nrTabMap"), () => { requestPlace("map"); goFlow("next"); })] : [];
    if (!study) return [...both, ...plan, ...map];
    const res = resultsTools(t, study);
    return [
      ...both, ...[...res.front, ...res.all].map((x) => tool(x.id, x.item.label, () => { goFlow("results"); x.item.run(); })), ...plan, ...map,
      ...(on ? [] : [{ id: "sw-report", label: t("swReportMenu"), group: g, icon: "report" as const, run: () => { void putInReport(); } },
        { id: "sw-export-answer", label: t("swExportAnswer"), group: g, run: () => { void exportAnswer(); } }]),
      { id: "sw-export", label: t("swExportMenu"), group: g, run: () => useSweeps.setState({ exportOpen: true }) },
      { id: "sw-start-over", label: t("swStartOver"), group: g, run: st.resetStudy },
      ...runCommands(t, t("runCommands")),
      ...stepsNow().map((s, i) => ({ id: `sw-step-${s}`, label: `${i + 1} ${flowTitle(t, s)}`, group: t("swSteps"), keys: `Alt+${i + 1}`, run: () => { showRunsPage(false); goFlow(s); } })),
    ];
  },
});


/** The whole area: its bar (the app's second row) and what is under it (the third). */
export default function SweepsScreen() {
  const study = useStudy();
  // 1.40: the studies of the last run are offered on the start page; a reload of the window opens them by itself
  useEffect(() => {
    let reload = false;
    try { reload = sessionStorage.getItem("sv-sweeps-started") === "1"; sessionStorage.setItem("sv-sweeps-started", "1"); } catch { /* none */ }
    if (reload) void reopenLastStudies();
    else void lastRun().catch(() => { /* no autosave */ });          // the studies that wait are in sight at once
  }, []);
  // W14 / W18: a study asked for from outside the area (the welcome screen's cards)
  useEffect(() => {
    // the demo opens on Next runs - its Next round and the chart converging (§7a)
    const take = () => { const r = takeStudy(); if (r) { if (r.demo) useSweeps.setState({ part: "run" }); void openStudyFile(r.path, r.demo, true); } };
    take();
    return onStudyRequest(take);
  }, []);
  // SC: Ctrl+K "Scenarios for each proposed point" - Next runs, where the control is (it takes the request there)
  useEffect(() => {
    const go = () => {
      if (placeAsked() !== "scenarios") return;
      if (useStudyPanel.getState().open) { if (!onStudy(useSweeps.getState())) showStudyTab(); goFlow("next"); }
      else { takePlace("scenarios"); notify(tNow("scNeedStudy")); }
    };
    go();
    return onPlaceRequest(go);
  }, []);
  // the welcome screen's sweep card: its table
  useEffect(() => {
    const take = () => { const p = takeAreaExample("sweeps"); if (p) void (p.endsWith(STUDY_EXT) ? openStudyPath(p) : useSweeps.getState().open(p)); };
    take();
    return onAreaExample(take);
  }, []);
  const common = useStudyPanel((s) => s.open);
  const part = useSweeps((s) => s.part);
  const runs = useRunsPage((s) => s.on);
  if (runs && part !== "new") return <><SweepsDialogs /><RunsArea rail={!!common || !!study} /></>;
  if (part === "new" || (!common && !study)) return <><SweepsDialogs /><SweepsWelcome /></>;
  return <><SweepsDialogs /><StudyFlow /></>;
}

const RunsPage = lazy(() => import("../RunsPage"));

/** SWP-1: the Runs page - beside the steps of the study in hand, when there is one. */
function RunsArea({ rail }: { rail: boolean }) {
  return (
    <div className="sw-study-wrap sw-flow" data-flow="runs">
      <div className="notices sw-notices"><Toasts /></div>
      {rail && <FlowNav />}
      <div className="sw-flow-main"><Suspense fallback={null}><RunsPage back={!rail} /></Suspense></div>
    </div>
  );
}

/** A study open (a table, a study file, or both): its steps and the one shown (PLAN 2026-11-16 §7a). */
function StudyFlow() {
  const t = useT();
  const study = useStudy();
  const step = useFlowStep();
  const part = useSweeps((s) => s.part);
  const common = useStudyPanel((s) => s.open);
  const on = useSweeps(onStudy);
  const demo = useStudyPanel((s) => s.demo);
  const cs = useStudyPanel((s) => (s.demo ? null : s.study));
  const [navW, setNavW] = usePanelWidth("swNav", 260);
  const box = useRef<HTMLDivElement>(null);
  const ofStudy = useStudySide();
  const groups = useScreen(study?.tableId ?? "").groups;
  const empty = <p className="empty-note sw-flow-empty">{t("flNeedsTableHint")}</p>;
  let body: React.ReactNode;
  if (step === "data") {
    // the data takes the width (T): the groups and what is shown now beside it only once asked for (*More*), a study of several
    // systems its systems
    const middle = common && demo && part === "about" ? <div className="cp-panel dm-panel dm-about"><HowItWorks /></div>
      : study && part !== "data" ? <StudyView study={study} /> : <NoRuns step="data" />;
    const own = !!study && part !== "data" && part !== "about", side = ofStudy || (own && groups && !!study.answer);
    // (one tree with the side or without it: what is open in the middle stays open when the groups come and go)
    body = (
      <div className="sw-ws" ref={box} style={{ gridTemplateColumns: side ? `${navW}px minmax(0, 1fr)` : "minmax(0, 1fr)" }}>
        {side && <DataSide>{own && groups && study.answer && <><GroupsPanel study={study} /><NowShown study={study} /></>}</DataSide>}
        {side && <PanelResizer label={t("resizePanel")} style={{ insetInlineStart: navW - 3 }} width={navW} setWidth={setNavW} grow={+1} def={260}
          max={() => Math.min(480, (box.current?.clientWidth ?? window.innerWidth) - MIN_MIDDLE)} />}
        {middle}
      </div>
    );
  } else if (step === "next") body = <NextStep />;
  else if (step === "columns" && common && (part === "setup" || !study || ownTable(cs, study))) body = <PlanColumns />;
  else if (step === "results" && (part === "together" || part === "results" || !study)) {
    // one table has nothing beside it: its own Results
    const systems = useStudyPanel.getState().study?.tables.length ?? 0;
    body = common && study && part === "together" && systems === 1 && !demo ? <StudyView study={study} />
      : common && (part === "together" || systems > 1) ? <div className="sw-together"><TogetherTabs /><StudyPanel /></div>
      : common ? <NoRuns step="results" /> : empty;
  } else body = study ? <StudyView study={study} /> : empty;
  return (
    <Words.Provider value={study?.recordings && !on ? (study.answer && study.answer.counts.sets < study.rows ? KIND_WORDS : RECORDING_WORDS) : null}>
    <div className="sw-study-wrap sw-flow" data-flow={step}>
      <div className="notices sw-notices"><Toasts /></div>
      <FlowNav />
      <div className="sw-flow-main">
        <BackToStudy />
        {common && !demo && <StudyChecks step={step} />}
        <DemoGuide area="sweeps" />
        <CaseChecklist />
        {step === "data" && study && part !== "about" && <MergeCard study={study} />}
        {body}
      </div>
    </div>
    </Words.Provider>
  );
}

/** EV0b: Data or Results of a study with nothing to show yet - what there is (rounds run, tables to open) and the
 *  step that comes next. */
function NoRuns({ step }: { step: "data" | "results" }) {
  const t = useT();
  const cs = useStudyPanel((s) => s.study);
  const demo = useStudyPanel((s) => (s.demo ? s.demoProgress?.points.length ?? 0 : 0));                 // (the demo's rounds are followed by its progress)
  const rounds = Math.max(cs?.history?.length ?? 0, demo);
  const ready = cs ? readiness(cs).missing.length === 0 : false;
  // a study made of tables that are there (the three drones): their runs, each table to open
  const there = cs && !rounds && !noRunsYet(cs) ? cs.tables : [];
  const hasRuns = useApp((s) => s.runs.length > 0);
  return (
    <div className="empty-state sw-no-runs" data-empty={step}>
      {step === "results" && rounds > 0 && <BestRun />}
      <h2>{t(rounds || there.length ? "flNoneOpen" : "flNoRuns")}</h2>
      <p className="hint">{t(there.length ? "flReadyHint" : rounds ? "flNoneOpenHint" : ready ? "flNoRunsReady" : "flNoRunsHint")}</p>
      <div className="card-next">
        {rounds > 0 && cs?.tables[0] && <button className="btn primary sw-open-whole" onClick={() => {
          void showStudyTable(cs.tables[0].id).then(goFlowAfter(step)).catch(notifyError); }}>{t("brOpenAll")}</button>}
        {there.map((x, i) => <button key={x.id} className={`btn ${i ? "outline" : "primary"} sw-open-ready`} data-table={x.id} onClick={() => {
          void showReadyTable(x.id).then(goFlowAfter(step)).catch(notifyError); }}>{x.name || x.id}</button>)}
        {!rounds && !ready && !there.length && <button className="btn primary sw-to-columns" onClick={() => goFlow("columns")}>{t("swStepColumns")}</button>}
        <button className={`btn ${!rounds && ready && !there.length ? "primary" : "outline"} sw-to-next`} onClick={() => goFlow("next")}>{t("swCenterNext")}</button>
        {step === "data" && !rounds && <button className="btn ghost sw-nav-add" onClick={() => openTable(t("swAddTable"))}>{t("swAddTable")}</button>}
        {step === "data" && !rounds && hasRuns && <button className="btn ghost sw-nav-recordings" onClick={fromRecordings} title={t("swFromRecordingsHint")}>{t("swFromRecordings")}</button>}
      </div>
    </div>
  );
}

/** The study's undo / redo (C10: the area's one Undo), in the top row beside File ▾. */
export function SweepsUndo() {
  const canUndo = useCanUndo(), canRedo = useCanRedo();
  const t = useT();
  const study = useSweeps((s) => !!s.studies[s.active]);
  const common = useStudyPanel((s) => s.open);
  if (!study && !common && !canUndo && !canRedo) return null;
  return <>
    <button className="iconbtn" disabled={!canUndo} onClick={() => useSweeps.getState().undo()} title={`${t("undo")} (Ctrl+Z)`} aria-label={t("undo")}><Icon.Undo /></button>
    <button className="iconbtn" disabled={!canRedo} onClick={() => useSweeps.getState().redo()} title={`${t("redo")} (Ctrl+Y)`} aria-label={t("redo")}><Icon.Redo /></button>
  </>;
}

/** The study's dialogs (its templates) - opened from File ▾. */
function SweepsDialogs() {
  const studies = useSweeps((s) => s.studies);
  const active = useSweeps((s) => s.active);
  const study = studies[active];
  useEffect(() => { useSweeps.getState().loadTemplates(); }, []);
  const templatesOpen = useSweeps((s) => s.templatesOpen), readAsOpen = useSweeps((s) => s.readAsOpen);
  const exportOpen = useSweeps((s) => s.exportOpen);
  const pasteOpen = useSweeps((s) => s.pasteOpen);
  const whole = useSweeps((s) => onStudy(s) && !!s.common.study && !s.common.demo);
  return <>
    {/* a study run from the app takes a set-up by its parts; a table opened alone, its own kind of templates */}
    <StudyAsk />
    {templatesOpen && whole && <SetupDialog onClose={() => useSweeps.setState({ templatesOpen: false })} />}
    {pasteOpen && whole && <PasteCommand onClose={() => useSweeps.setState({ pasteOpen: false })} />}
    {readAsOpen && study && <FileReadDialog study={study} onClose={() => useSweeps.setState({ readAsOpen: false })} />}
    {templatesOpen && study && !whole && <TemplatesDialog study={study} onClose={() => useSweeps.setState({ templatesOpen: false })} />}
    <CompareStudies />
    {exportOpen && (study || whole) && <ExportDialog study={study} onClose={() => useSweeps.setState({ exportOpen: false })} />}
  </>;
}

function SweepsWelcome() {
  const t = useT();
  // EV0a / H1: the three ways in (StartScreen.tsx). File ▾ New study… shows this screen over an open study (part "new": a
  // Back, and a table opened fills the study's definition).
  const fromMenu = useSweeps((s) => s.part === "new");
  const busy = useSweeps((s) => s.busy);
  const error = useSweeps((s) => s.error);
  const restoring = useSweeps((s) => s.restoring);
  const leave = () => { if (fromMenu) useSweeps.setState({ part: "" }); };
  return (
    <div className="sw-welcome" data-part={fromMenu ? "new" : undefined}>
      <div className="notices sw-notices"><Toasts /></div>
      <BackToStudy />
      <div className="welcome-card sw-welcome-card">
        <h1>{t("wlTitle")}</h1>
        <StartScreen leave={leave} fromMenu={fromMenu} />
        {fromMenu && <button className="btn ghost ns-back" onClick={leave}>{t("nsCancel")}</button>}
        {busy && <p className="hint">{restoring ? t("swReopening") : t("swReading")}</p>}
        {error && <p className="sw-error" role="alert">{error}</p>}
      </div>
    </div>
  );
}

function StudyView({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const step = normStep(study.view.step);
  // a study saved on an older step (clean, report, run) or view (TR7: the Report tab) opens on its place in the steps
  useEffect(() => {
    const old = study.view.step, center = normCenter(study.view.center);
    if (old === step && center === study.view.center) return;
    useSweeps.getState().setView({ step, center });
  }, [study.view.step, study.view.center, step]);
  // follow the file: is it newer than what is on screen? (every few seconds, only this study)
  useEffect(() => {
    if (!study.path) return;
    const h = window.setInterval(() => useSweeps.getState().checkChanged(), 3000);
    return () => window.clearInterval(h);
  }, [study.tableId, study.path]);
  const noParams = !activeParams(study).length;
  // every step has the whole width (T): only the set that is open stands beside it, its width dragged and remembered
  const [detailW, setDetailW] = usePanelWidth("swDetail", 380);
  const detail = step !== "roles" && study.view.pinned !== null && !!study.answer;
  const box = useRef<HTMLDivElement>(null);
  // (the open combination lies over the side: nothing moves) - below Results' buttons, never on them
  const [top, setTop] = useState(0);
  useLayoutEffect(() => {
    if (!detail) return;
    const place = () => {
      const own = box.current?.getBoundingClientRect(), acts = box.current?.querySelector(".fr-acts")?.getBoundingClientRect();
      setTop(own && acts ? Math.max(0, Math.min(own.height / 3, acts.bottom - own.top + 8)) : 0);
    };
    place();
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  }, [detail, step, study.view.pinned, study.answer]);
  const cols = "minmax(0, 1fr)", over = { "--sw-detail-w": `${detailW}px`, "--sw-detail-top": `${top}px` } as React.CSSProperties;
  return (
      <div className="sw-study" ref={box} style={{ gridTemplateColumns: cols, ...over }}>
        {detail && <PanelResizer label={t("resizePanel")} style={{ insetInlineEnd: detailW - 3 }} width={detailW} setWidth={setDetailW}
          grow={-1} def={380} max={() => (box.current?.clientWidth ?? window.innerWidth) - MIN_MIDDLE} />}
        <main className={`sw-center${step === "roles" ? " ec-page" : ""}`}>
          {study.changed && (
            <div className="sw-banner" role="status">{t("swFileChanged")}
              <button className="btn primary" onClick={() => st.reload()}>{t("swRefresh")}</button>
              <button className="btn outline" onClick={() => { st.setView({ follow: true }); st.reload(); }}>{t("swFollowFromNow")}</button></div>
          )}
          {study.offer && (
            <div className="sw-banner" role="status">{t("swTemplateFits", { n: study.offer })}
              <button className="btn primary" onClick={() => { const r = st.applyTemplate(study.offer!); if (r) notify(templateSummary(t, r), "info", 12000); }}>{t("swApply")}</button>
              <button className="iconbtn" aria-label={t("swDismiss")} onClick={() => useSweeps.setState((x) => ({ studies: x.studies.map((y) => (y.tableId === study.tableId ? { ...y, offer: null } : y)) }))}>×</button></div>
          )}
          {noParams && step === "results" && (
            <div className="sw-banner" role="status">{t("swChooseParams")}
              <button className="btn primary" onClick={() => goFlow("columns")}>{t("swStepColumns")}</button></div>
          )}
          {step === "raw" && <DataCenter study={study} />}
          {step === "roles" && <RolesCenter study={study} />}
          {step === "results" && <ResultsCenter study={study} />}
        </main>
        {detail && <SetDetail study={study} set={study.view.pinned!} />}
      </div>
  );
}
