/* The Sweeps area (areas.ts): a results table - one row per run, parameters and scenario columns
   first, outputs last - and the question asked of it.

   This file is layout only. The pieces, each its own file:
     FlowNav                        the five steps of every study (PLAN 2026-11-16 §7a): data, columns,
                                    goal, results, next runs - for a table and a study file alike
     Navigator                      Data: the tables (layers of runs); PlanColumns: a study's definition (Columns)
     RawStep, RolesStep, GoalsStep  a table's steps, each with its side panel and its middle
     ResultsSide + CenterTabs       the results' views:
       PlotToolbar + ParallelPlot + SetsTable   the parameter sets / all runs as lines (+ AxisMenu)
       Desk         charts made from the columns   (the report is the top row's Report; the journal: JournalFold)
       StudyPanel   the systems together (a study file of several)
     NextStep                       Next runs: the proposal (NextRunsView) and running it (RunPanel)
     SetDetail                      one set on the right: why it fails, its runs, its recordings
   State: sweeps/state.ts. Styles: ./sweeps.css (its own file, to restyle the area alone). */
import { openExample } from "../Welcome";
import { formulaFrom } from "../../sweeps/formulaPreset";
import { Words } from "../../i18n";
import { RECORDING_WORDS } from "../../sweeps/i18n";
import DemoGuide from "../DemoGuide";
import CaseChecklist, { CaseChooser, CasePanel } from "./CaseChecklist";
import { useEffect, useMemo, useRef, useState } from "react";
import PanelResizer from "../PanelResizer";
import { usePanelWidth } from "../panelWidth";
import { pickPath, useApp, type MenuItem } from "../../store";
import { translate, useT, type TFn } from "../../i18n";
import { registerArea } from "../../areaCommands";
import { keyOf } from "../../keys";
import { sweepsKey } from "../../sweeps/keys";
import Toasts from "../Toasts";
import { normCenter, normStep } from "../../sweeps/model";
import { FLOW } from "../../sweeps/flow";
import FlowNav, { flowTitle, goFlow, useFlowStep } from "./FlowNav";
import { useLeftHidden } from "../../sweeps/narrow";
import { Icon } from "../../icons";
import { sweepApi } from "../../sweeps/api";
import { drawOf, lastRun, lastStudies, useCanRedo, useCanUndo, useSweeps, useStudy, wireQuestion, type Study } from "../../sweeps/state";
import { notify, notifyError, say } from "../../sweeps/notify";
import { activeParams, colLabel, reorderedAxes, scaleOf, scopedColumns, scopeKey, scopeMask, showKeyOf, showMask, shownAxes } from "../../sweeps/view";
import { hasFilter } from "../../sweeps/filters";
import { acrossFilters, filterParts, modeKeep, ownFilters, runsTabAsk, setFilterColumns, setKeep } from "../../sweeps/tabs";
import { filterText } from "../../sweeps/scales";
import { runSelection } from "../../sweeps/selection";
import { exportAnswer, putInReport } from "../../sweeps/reportPart";
import { reopenLastStudies } from "../../sweeps/reopen";
import BackToStudy from "./BackToStudy";
import TemplatesDialog from "./TemplatesDialog";
import ExportDialog from "./ExportDialog";
import { RawCenter, ZoomButtons } from "./RawStep";
import Navigator from "./Navigator";
import NextStep from "./NextStep";
import { NO_ZOOM } from "../../sweeps/zoom";
import { RolesCenter, RolesSide } from "./RolesStep";
import { templateSummary } from "../../sweeps/templates";
import BestSet from "./BestSet";
import { maskOfKey, setIds } from "../../sweeps/groups";
import ResultsSide from "./ResultsSide";
import { StepFoot } from "./StepNav";
import { exportPlot } from "./exportPlot";
import AxisMenu from "./AxisMenu";
import CenterTabs, { TogetherTabs } from "./CenterTabs";
import AcrossView from "./AcrossView";
import SplitBar from "./SplitBar";
import Desk from "./Desk";
import ParallelPlot from "./ParallelPlot";
import PlotToolbar from "./PlotToolbar";
import SetDetail from "./SetDetail";
import SetsTable from "./SetsTable";
import StudyPanel from "./StudyPanel";
import { HowItWorks } from "./DemoView";
import PlanColumns from "./PlanColumns";
import { ownTable } from "../../sweeps/tableRoles";
import { readiness } from "../../sweeps/setup";
import BestRun from "./BestRun";
import { chooseNewStudy, closeStudy, startFromNothing, startFromTemplate, openStudyFile, redoStudy, showStudyTable, undoStudy, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { onPlaceRequest, onStudyRequest, placeAsked, requestStudy, takePlace, takeStudy } from "../../sweeps/studyOpen";
import { onAreaExample, takeAreaExample } from "../../areaExample";
import { fromFolder } from "../../folderSummary";
import { api } from "../../api";
import { STUDY_EXT, openFolder, openResults, openStudy, openStudyPath, openTable, saveStudy } from "../../sweeps/fileMenu";
import { noScenario } from "../../sweeps/coverage";
import "./sweeps.css";

/** the middle (plot, tables) never narrower than this when a panel is dragged wider */
const MIN_MIDDLE = 380;
const LEFT_MIN = 220, LEFT_MAX = 320;

/* The area's keys and its commands in Ctrl+K (areaCommands.ts): registered when this code loads. */
const tNow: TFn = (k, v) => translate(useApp.getState().lang, k, v);
registerArea("sweeps", {
  onKey: (e) => {
    const st = useSweeps.getState();
    if (sweepsKey(e)) return true;          // KB-1: the steps, the step's tabs, its main button (sweeps/keys.ts)
    if (!(e.ctrlKey || e.metaKey)) return false;
    const k = keyOf(e);
    const undo = k === "z" && !e.shiftKey, redo = k === "y" || (k === "z" && e.shiftKey);
    // one Undo for the area (C4): the newest step, in a table or in the study file
    if (!st.studies[st.active] && !useStudyPanel.getState().open) return false;
    if (undo) { st.undo(); return true; }
    if (redo) { st.redo(); return true; }
    return false;
  },
  commands: () => {
    const t = tNow, st = useSweeps.getState(), study = st.studies[st.active], g = t("areaSweeps");
    const common = useStudyPanel.getState().open;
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
      { id: "sw-save-study", label: t("swSaveStudy"), group: g, icon: "save" as const, run: () => { void saveStudy(t); } },
      ...(common ? [{ id: "sw-close-study", label: t("cpClose"), group: g, run: closeStudy },
        { id: "sw-report", label: t("swReportMenu"), group: g, icon: "report" as const, run: () => { void putInReport(); } }] : []),
    ];
    if (!study) return both;
    return [
      ...both,
      ...(common ? [] : [{ id: "sw-report", label: t("swReportMenu"), group: g, icon: "report" as const, run: () => { void putInReport(); } },
        { id: "sw-export-answer", label: t("swExportAnswer"), group: g, run: () => { void exportAnswer(); } }]),
      { id: "sw-templates", label: t("swTemplates"), group: g, run: () => useSweeps.setState({ templatesOpen: true }) },
      { id: "sw-export", label: t("swExportMenu"), group: g, run: () => useSweeps.setState({ exportOpen: true }) },
      { id: "sw-start-over", label: t("swStartOver"), group: g, run: st.resetStudy },
      ...FLOW.map((s, i) => ({ id: `sw-step-${s}`, label: `${i + 1} ${flowTitle(t, s)}`, group: t("swSteps"), run: () => goFlow(s) })),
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
      if (useStudyPanel.getState().open) goFlow("next");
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
  if (part === "new" || (!common && !study)) return <><SweepsDialogs /><SweepsWelcome /></>;
  return <><SweepsDialogs /><StudyFlow /></>;
}

/** A study open (a table, a study file, or both): the five steps and the step shown (PLAN 2026-11-16 §7a). */
function StudyFlow() {
  const t = useT();
  const study = useStudy();
  const step = useFlowStep();
  const part = useSweeps((s) => s.part);
  const common = useStudyPanel((s) => s.open);
  const demo = useStudyPanel((s) => s.demo);
  const cs = useStudyPanel((s) => (s.demo ? null : s.study));
  const [navW, setNavW] = usePanelWidth("swNav", 260);
  const box = useRef<HTMLDivElement>(null);
  const empty = <p className="empty-note sw-flow-empty">{t("flNeedsTableHint")}</p>;
  let body: React.ReactNode;
  if (step === "data") {
    // the problem: its tables (layers of runs) on the start side, the table's data (or what to do first) in the middle
    const middle = common && demo && part === "about" ? <div className="cp-panel dm-panel dm-about"><HowItWorks /></div>
      : study && part !== "data" ? <StudyView study={study} /> : <NoRuns step="data" />;
    body = (
      <div className="sw-ws" ref={box} style={{ gridTemplateColumns: `${navW}px minmax(0, 1fr)` }}>
        <Navigator />
        <PanelResizer label={t("resizePanel")} style={{ insetInlineStart: navW - 3 }} width={navW} setWidth={setNavW} grow={+1} def={260}
          max={() => Math.min(480, (box.current?.clientWidth ?? window.innerWidth) - MIN_MIDDLE)} />
        {middle}
      </div>
    );
  } else if (step === "next") body = <NextStep />;
  else if (step === "columns" && common && (part === "setup" || !study || ownTable(cs, study))) body = <PlanColumns />;
  else if (step === "results" && (part === "together" || part === "results" || !study)) {
    body = common && (part === "together" || (useStudyPanel.getState().study?.tables.length ?? 0) > 1) ? <div className="sw-together"><TogetherTabs /><StudyPanel /></div>
      : common ? <NoRuns step="results" /> : empty;
  } else body = study ? <StudyView study={study} /> : empty;
  return (
    <Words.Provider value={study?.recordings && !common ? RECORDING_WORDS : null}>
    <div className="sw-study-wrap sw-flow" data-flow={step}>
      <div className="notices sw-notices"><Toasts /></div>
      <BackToStudy />
      <FlowNav />
      <DemoGuide area="sweeps" />
      <CaseChecklist />
      {body}
    </div>
    </Words.Provider>
  );
}

/** EV0b: Data or Results of a study with nothing to show yet - what there is (rounds run, tables to open) and the
 *  step that comes next. */
function NoRuns({ step }: { step: "data" | "results" }) {
  const t = useT();
  const cs = useStudyPanel((s) => s.study);
  const rounds = cs?.history?.length ?? 0;
  const ready = cs ? readiness(cs).missing.length === 0 : false;
  return (
    <div className="empty-state sw-no-runs" data-empty={step}>
      {step === "results" && rounds > 0 && <BestRun />}
      <h2>{t(rounds ? "flNoneOpen" : "flNoRuns")}</h2>
      <p className="hint">{t(rounds ? "flNoneOpenHint" : ready ? "flNoRunsReady" : "flNoRunsHint")}</p>
      <div className="card-next">
        {rounds > 0 && cs?.tables[0] && <button className="btn primary sw-open-whole" onClick={() => {
          void showStudyTable(cs.tables[0].id).then(() => goFlow(step)).catch(notifyError); }}>{t("brOpenAll")}</button>}
        {!rounds && !ready && <button className="btn primary sw-to-columns" onClick={() => goFlow("columns")}>{t("swStepColumns")}</button>}
        <button className={`btn ${!rounds && ready ? "primary" : "outline"} sw-to-next`} onClick={() => goFlow("next")}>{t("swCenterNext")}</button>
        {step === "results" && rounds > 0 && <button className="btn outline sw-to-data" onClick={() => goFlow("data")}>{t("swStepData")}</button>}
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
  if (!study && !common) return null;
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
  const templatesOpen = useSweeps((s) => s.templatesOpen);
  const exportOpen = useSweeps((s) => s.exportOpen);
  return <>
    {templatesOpen && study && <TemplatesDialog study={study} onClose={() => useSweeps.setState({ templatesOpen: false })} />}
    {exportOpen && study && <ExportDialog study={study} onClose={() => useSweeps.setState({ exportOpen: false })} />}
  </>;
}

/* a few rows of the example table, to show what a results table looks like */
const SAMPLE: { name: string; role: "hold" | "param" | "output" | "ignore" }[] = [
  { name: "scenario_wind_mps", role: "hold" }, { name: "kp_roll", role: "param" }, { name: "scenario_gusts", role: "hold" },
  { name: "filter_hz", role: "param" }, { name: "roll_error_deg", role: "output" }, { name: "overshoot_pct", role: "output" }, { name: "energy_wh", role: "output" },
];
const SAMPLE_ROWS = [
  ["0", "0.10", "none", "20", "1.81", "4.1", "26.3"],
  ["5", "0.20", "mild", "20", "2.62", "6.9", "30.4"],
  ["10", "0.20", "strong", "40", "4.75", "9.8", "35.2"],
  ["10", "0.30", "strong", "10", "3.10", "21.6", "38.0"],
];

function SweepsWelcome() {
  const t = useT();
  // EV0a (owner, 2026-12-12): three ways in, side by side - Continue · I have results · Run from the app. File ▾ New
  // study… shows this screen over an open study (part "new": a Back, and a table opened fills the study's definition).
  const fromMenu = useSweeps((s) => s.part === "new");
  const [demoPath, setDemoPath] = useState("");
  const [gainsPath, setGainsPath] = useState("");
  const [envelopePath, setEnvelopePath] = useState("");
  const [folderEx, setFolderEx] = useState<Parameters<typeof openExample>[0] | null>(null);
  const [cases, setCases] = useState(false);          // SX8: the guided examples' panel under the three columns
  useEffect(() => {
    api.examples().then((xs) => {
      setFolderEx(xs.find((e) => e.id === "folderOfFlights") ?? null);
      const last = (id: string) => { const x = xs.find((e) => e.id === id); return x ? x.paths[x.paths.length - 1] : ""; };
      // the three drones' study is among the smart-sweep example's files (its guide's last step)
      setDemoPath(last("smartSweepDemo")); setEnvelopePath(last("runEnvelope")); setGainsPath(xs.find((e) => e.id === "smartSweepDemo")?.paths.find((p) => /drones\.svstudy\.json$/.test(p)) ?? "");
    }).catch(() => {});
  }, []);
  const busy = useSweeps((s) => s.busy);
  const error = useSweeps((s) => s.error);
  const restoring = useSweeps((s) => s.restoring);
  const [last, setLast] = useState<string[]>([]);
  useEffect(() => { void lastStudies().then(setLast); }, []);
  const leave = () => { if (fromMenu) useSweeps.setState({ part: "" }); };
  const hasLast = last.length > 0 && !restoring, openSaved = "sw-open-saved";
  const saved = () => { leave(); void openStudy(t("swOpenStudy")).then((m) => m && notify(m, "error")); };
  const example = async () => { leave(); const { path } = await sweepApi.example(); await useSweeps.getState().open(path); };
  // the example's second sweep - finer where the first looked good - as a second table, both
  // merged into a third one, and the steps after Data on it
  const merged = async () => {
    leave();
    const { path, refine } = await sweepApi.example();
    await useSweeps.getState().open(path);
    const st = useSweeps.getState();
    await st.addTable(refine);
    const s = useSweeps.getState().studies[useSweeps.getState().active];
    await st.mergeTables(s.tables.map((x) => x.id), { names: s.tables.map((x) => x.name), how: "concat", keys: [], source: "_source", dedupe: false });
    notify(t("swMergedNew", { n: 2 }));
  };
  // one Examples ▾ per column: the app's menu
  const menu = (e: React.MouseEvent, items: MenuItem[]) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    useApp.setState({ menu: { x: r.left, y: r.bottom + 2, items } });
  };
  const resultEx: MenuItem[] = [
    { label: t("swTryExample"), run: () => { void example().catch(notifyError); } },
    { label: t("swTryMerged"), run: () => { void merged().catch(notifyError); } },
    ...(gainsPath ? [{ label: t("swTryGains"), run: () => { leave(); requestStudy(gainsPath); } }] : []),
    ...(folderEx ? [{ label: t("swTryFolder"), run: () => { leave(); openExample(folderEx); } }] : []),
  ];
  // EV7: *From a template ▾* - the examples' studies, then the user's own (asked when the menu opens: one saved a
  // moment ago is in it)
  const templates = (e: React.MouseEvent) => {
    const at = e.currentTarget as HTMLElement;
    void studyApi.templates().then(({ templates: ts }) => {
      const items: MenuItem[] = ts.map((x) => ({ label: x.kind === "example" ? t("stplExample", { n: x.name }) : x.kind === "lab" ? t("stplLab", { n: x.name }) : x.name,
        run: () => { leave(); void startFromTemplate(x.path).catch(notifyError); } }));
      const r = at.getBoundingClientRect();
      useApp.setState({ menu: { x: r.left, y: r.bottom + 2, items: items.length ? items : [{ label: t("stplNone"), disabled: true, run: () => {} }] } });
    }).catch(notifyError);
  };
  const runEx: MenuItem[] = [
    ...(demoPath ? [{ label: t("swTryDemo"), run: () => { leave(); requestStudy(demoPath, true); } }] : []),
    // EV7: from its own copy (it writes its rounds beside the study) - the same as Help ▸ Examples
    ...(envelopePath ? [{ label: t("swTryEnvelope"), run: () => { leave(); void api.prepareExample("runEnvelope").then((x) => requestStudy(x.paths[x.paths.length - 1])).catch(notifyError); } }] : []),
  ];
  return (
    <div className="sw-welcome" data-part={fromMenu ? "new" : undefined}>
      <div className="notices sw-notices"><Toasts /></div>
      <BackToStudy />
      <div className="welcome-card sw-welcome-card">
        <h1>{t("wlTitle")}</h1>
        <div className="sw-ways sw-starts">
          <section className="sw-way" data-start="continue">
            <h2 className="eyebrow">{t("wlContinue")}</h2>
            {/* the last studies when there are, else a saved one: one main button in each column, as the other two */}
            {hasLast ? (
              <button className="btn primary sw-start last-work-open" disabled={busy} title={last.join("\n")}
                onClick={() => { setLast([]); leave(); void reopenLastStudies(); }}>
                <Icon.Open /> {t("swLastOpen")}
              </button>
            ) : <button className={`btn primary sw-start ${openSaved}`} disabled={busy} onClick={saved}><Icon.Open /> {t("swOpenStudy")}…</button>}
            <p className="hint sw-last-names">{hasLast ? `${last.slice(0, 3).join(", ")}${last.length > 3 ? ", …" : ""}` : t("wlNoLast")}</p>
            {hasLast && <div className="sw-welcome-actions">
              <button className={`btn outline sm ${openSaved}`} disabled={busy} onClick={saved}>{t("swOpenStudy")}…</button>
            </div>}
          </section>
          <section className="sw-way" data-start="have">
            <h2 className="eyebrow">{t("nsHave")}</h2>
            <button className="btn primary sw-start sw-open-any" disabled={busy}
              onClick={() => { const study = fromMenu; leave(); void openResults(t, study).catch(notifyError); }}><Icon.Open /> {t("wlOpenAny")}</button>
            <p className="hint">{t("wlHaveHint")}</p>
            <div className="sw-welcome-actions">
              <button className="btn outline sm sw-examples" disabled={busy || !resultEx.length} onClick={(e) => menu(e, resultEx)}>{t("wlExamples")} ▾</button>
            </div>
            <details className="sw-sample" aria-label={t("swSampleTitle")}>
              <summary>{t("swSampleTitle")}</summary>
              <div className="sw-sample-wrap">
                <table className="sw-table">
                  <thead><tr>{SAMPLE.map((c) => <th key={c.name} className={`sw-th-${c.role}`}>{c.name}</th>)}</tr></thead>
                  <tbody>{SAMPLE_ROWS.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={SAMPLE[j].role === "ignore" ? "sw-dim" : ""}>{v}</td>)}</tr>)}
                    <tr><td colSpan={SAMPLE.length} className="hint">…</td></tr></tbody>
                </table>
              </div>
              <div className="sw-sample-legend">
                <span className="sw-th-param">■ {t("swRoleParam")}</span><span className="hint">{t("swWhatWeChoose")}</span>
                <span className="sw-th-hold">■ {t("swRoleHold")}</span><span className="hint">{t("swWhatWeDont")}</span>
                <span className="sw-th-output">■ {t("swRoleOutput")}</span><span className="hint">{t("swSampleOutputs")}</span>
              </div>
              <p className="hint">{t("swSampleNote")}</p>
            </details>
          </section>
          <section className="sw-way" data-start="nothing">
            <h2 className="eyebrow">{t("wlRun")}</h2>
            <button className="btn primary sw-start sw-start-nothing" disabled={busy} onClick={() => { leave(); startFromNothing(); }}>{t("nsNothing")}</button>
            <p className="hint">{t("swStartNothingHint")}</p>
            <div className="sw-welcome-actions">
              <button className="btn outline sm sw-from-template" disabled={busy} onClick={templates}>{t("stplFrom")} ▾</button>
              <CaseChooser open={cases} toggle={() => setCases(!cases)} />
            </div>
          </section>
        </div>
        {cases && <CasePanel before={leave} close={() => setCases(false)} more={runEx} />}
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
  // the Data step has no side panel (C7): its tables are the navigator's
  const side = step === "raw" ? null : step === "roles" ? <RolesSide study={study} />
    : <ResultsSide study={study} />;
  const noParams = !activeParams(study).length;
  // the side panels: widths dragged (and remembered) as in Recordings, the steps' panel can be hidden
  // the steps' panel: about 220 to 320 px (owner, 2026-11-02)
  const [leftW0, setLeftW] = usePanelWidth("swLeft", 280);
  const leftW = Math.max(LEFT_MIN, Math.min(LEFT_MAX, leftW0));
  const [detailW, setDetailW] = usePanelWidth("swDetail", 380);
  const leftHidden = useLeftHidden() || !side;
  const detail = step === "results" && study.view.pinned !== null && !!study.answer;
  const box = useRef<HTMLDivElement>(null);
  const room = (other: number) => () => (box.current?.clientWidth ?? window.innerWidth) - other - MIN_MIDDLE;
  const cols = [leftHidden ? "" : `${leftW}px`, "minmax(0, 1fr)", detail ? `${detailW}px` : ""].filter(Boolean).join(" ");
  return (
      <div className="sw-study" ref={box} style={{ gridTemplateColumns: cols }}>
        {!leftHidden && <aside className="side sw-left" aria-label={t("swSteps")}><div className="sw-left-body">{side}</div>
          {/* R48-A2: the step's buttons below the panel, not over it - the panel scrolls wholly above them */}
          <StepFoot study={study} next={step === "roles" ? t("swGoalSeeResults") : undefined} /></aside>}
        {!leftHidden && <PanelResizer label={t("resizePanel")} style={{ insetInlineStart: leftW - 3 }} width={leftW} setWidth={setLeftW}
          grow={+1} def={280} max={() => Math.min(LEFT_MAX, room(detail ? detailW : 0)())} />}
        {detail && <PanelResizer label={t("resizePanel")} style={{ insetInlineEnd: detailW - 3 }} width={detailW} setWidth={setDetailW}
          grow={-1} def={380} max={room(leftHidden ? 0 : leftW)} />}
        <main className="sw-center">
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
              <button className="btn primary" onClick={() => st.setView({ step: "roles" })}>{t("swStepColumns")}</button></div>
          )}
          {step === "raw" && <RawCenter study={study} />}
          {step === "roles" && <RolesCenter study={study} />}
          {step === "results" && <BestSet study={study} />}
          {step === "results" && <ResultsCenter study={study} />}
        </main>
        {detail && <SetDetail study={study} set={study.view.pinned!} />}
      </div>
  );
}

/** Step 5 in the middle: the lines (the parallel plot, filtered as in HiPlot) and the sets, and the
 *  other views of the same answer. */
function ResultsCenter({ study }: { study: Study }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const st = useSweeps.getState();
  const [menu, setMenu] = useState<{ name: string; at: DOMRect } | null>(null);
  const v = study.view;
  const { cols, n, index } = useMemo(() => scopedColumns(study), [study]);
  const axes = shownAxes(study);
  const scale = useMemo(() => (name: string) => scaleOf(study, name, cols.get(name)), [study, cols]);
  // the open set drawn thick: its line, or every run of it
  const setOfRow = (r: number) => (v.mode === "sets" ? (index ? index[r] : r) : (cols.get("#set")?.values[r] ?? -1));
  // the lines kept: the axes' filters and Show (all, those that hold, a group...) - as the table
  const showM = useMemo(() => showMask(study), [study]);
  // FT9: each filter by the tab it was made in (sweeps/tabs.ts) - those made in All runs keep, in Parameter sets, the
  // sets with a run that passes: the server says which (asked when they change)
  const tabAsk = runsTabAsk(study)?.key ?? "";
  useEffect(() => { if (tabAsk) st.refreshRunsTab(); }, [tabAsk]);   // eslint-disable-line react-hooks/exhaustive-deps
  const keep = useMemo(() => {
    const m = modeKeep(study, cols, n, index);
    if (showM) for (let i = 0; i < n; i++) if (m[i] && !showM[setOfRow(i)]) m[i] = 0;
    return m;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cols, v.filters, v.filterTab, n, showM, index, v.mode, study.runsTab, study.answer]);
  const tabPending = v.mode === "sets" && setKeep(study).pending;
  const drawnKept = useMemo(() => { let k = 0; for (let i = 0; i < n; i++) k += keep[i]; return k; }, [keep, n]);
  // All runs (1.29): every run up to the Settings cap, else a sample of those the brush keeps - asked again when
  // the brush, the open set or the cap change, once it rests; the count is then the server's, of every run
  const cap = useApp((s) => s.sweepLines);
  const over = useApp((s) => s.sweepOver);
  const runs = v.mode === "runs" ? study.answer?.runs : undefined;
  const partial = !!(runs?.sampled || runs?.density);               // not every run is a line on the page
  const wantKey = runs ? drawOf(study).key : "";
  useEffect(() => {
    if (!runs || runs.selKey === wantKey || (!partial && runs.cap === cap)) return;
    const h = window.setTimeout(() => st.refreshRuns(), 250);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wantKey, runs, cap, over]);
  const exact = (!partial || runs!.selKey === wantKey) && !tabPending;
  const shown = partial && runs!.kept !== undefined ? runs!.kept : drawnKept;
  const total = partial ? runs!.total : n;
  // the open set drawn thick; else (SX7) the active group's sets - a click on a group shows them
  // (not when the group is what Show ▾ shows: every line drawn would be thick - no mark at all)
  const showing = showKeyOf(study);
  const groupM = useMemo(() => (study.answer && v.activeGroup && v.activeGroup !== "all" && v.activeGroup !== (showing === "fail" ? "fails" : showing)
    ? maskOfKey(study.answer, v.groups ?? [], v.activeGroup, v.rerun, [], setIds(study.answer)) : null),
    [study.answer, v.activeGroup, v.groups, v.rerun, showing]);
  const highlight = useMemo(() => {
    if ((v.pinned === null && !groupM) || !n) return null;
    const h = new Uint8Array(n);
    for (let i = 0; i < n; i++) { const s = setOfRow(i); if (v.pinned !== null ? s === v.pinned : !!groupM![s]) h[i] = 1; }
    return h;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [v.pinned, v.mode, cols, n, index, groupM]);
  // what is selected now. Parameter sets: the lines every filter keeps (every set is drawn). All runs: the
  // runs drawn are a sample above the cap, so the server resolves the brush on the whole table (1.29)
  const shownSets = () => {
    const sets = new Set<number>();
    for (let i = 0; i < n; i++) if (keep[i]) sets.add(setOfRow(i));
    return [...sets];
  };
  const narrow = async (kind: "keep" | "exclude") => {
    const key = scopeKey(study);
    try {
      const sets = v.mode === "runs" ? (await sweepApi.select(study.tableId, wireQuestion(study), runSelection(study))).sets : shownSets();
      st.narrow(kind, sets, key);
    } catch (e) { notifyError(e); }
  };
  const exportShown = async () => {
    const p = await pickPath({ mode: "save", title: t("swExportShown"), exts: [".csv"], defaultName: study.name.replace(/\.[^.]+$/, "") + "_selected.csv" });
    if (!p) return;
    try {
      const r = await sweepApi.exportRows(study.tableId, wireQuestion(study), v.mode === "runs" ? { select: runSelection(study) } : { sets: shownSets() }, p);
      notify(t("swExported", { n: r.rows, path: r.path }));
      useSweeps.getState().journal("export", { path: r.path, n: r.rows });
    } catch (e) { notifyError(e); }
  };
  const menuCol = menu ? cols.get(menu.name) : undefined;
  const zoomKey = `res:${study.tableId}`;
  const zoom = useSweeps((s) => s.zooms[zoomKey]) ?? NO_ZOOM;
  return (
    <>
      {study.question.split && study.columns.some((c) => c.name === study.question.split && c.role === "hold") && <SplitBar study={study} />}
      <CenterTabs study={study} studies={useSweeps.getState().studies.length} />
      {study.answer && v.center === "charts" && <Desk study={study} />}
      {study.answer && v.center === "across" && <AcrossView study={study} />}
      {v.center === "lines" && v.mode === "runs" && study.answer && !study.answer.runs && (
        // owner, 2026-11-03: "All runs" once showed the sets (the runs were still on their way) - now it says so
        <p className="empty-note sw-runs-loading">{study.evalError || t("swRunsLoading")}</p>
      )}
      {v.center === "lines" && !(v.mode === "runs" && study.answer && !study.answer.runs) && (study.answer ? (
        <>
          <PlotToolbar study={study} shown={exact ? shown : null} total={total}
            what={v.mode === "sets" ? t(study.answer && noScenario(study) ? "swPerSetHintFlat" : "swPerSetHint") : t("swPerRunHint")}
            tools={<ZoomButtons zoom={zoom} onZoom={(z) => useSweeps.getState().setZoom(zoomKey, z)} />}
            onKeep={() => void narrow("keep")}
            onExclude={() => void narrow("exclude")}
            onExport={exportShown}
            onExportPlot={() => say(exportPlot(t, study, lang))} />
          <AcrossChip study={study} shown={exact ? shown : null} />
          {v.mode === "runs" && study.answer.counts.rows === study.answer.counts.sets && <p className="hint">{t("swRunsSameAsSets")}</p>}
          {runs?.sampled && exact && (runs.kept === undefined || runs.kept > drawnKept) && <p className="hint sw-sampled">{t("swSampled", { n: runs.n.toLocaleString(), of: runs.total.toLocaleString() })}</p>}
          {runs?.density && <p className="hint sw-density">{t("swDensityHint", { of: runs.total.toLocaleString(), n: runs.density.sparse.toLocaleString() })}</p>}
          {axes.length ? (
            <ParallelPlot sliderLabel={(a, b, n) => t("swAxesOnScreen", { a, b, n })} cols={cols} n={n} axes={axes} scaleOf={scale} reversed={v.reversed} colorBy={v.colorBy && cols.has(v.colorBy) ? v.colorBy : null}
              filters={ownFilters(study)} keep={keep} highlight={highlight} labelOf={(a) => colLabel(t, study, a)} fit={!!v.fitAxes}
              density={runs?.density ?? null} keptTotal={partial && exact ? shown : undefined}
              zoom={zoom} onZoom={(z) => useSweeps.getState().setZoom(zoomKey, z)}
              onPick={(r) => st.setView({ pinned: setOfRow(r) })}
              onFilter={(name, f) => st.setFilter(name, f)} onAxisMenu={(name, at) => setMenu({ name, at })}
              onMoveAxis={(name, to) => st.setAxes(reorderedAxes(study, name, to))} />
          ) : <p className="empty-note">{t("swNoAxes")}</p>}
          <SetsTable study={study} />
        </>
      ) : <p className="empty-note">{study.evalError || t("swReading")}</p>)}
      {!study.answer && v.center !== "lines" && <p className="empty-note">{study.evalError || t("swReading")}</p>}
      {menu && menuCol && (
        <AxisMenu col={menuCol} label={colLabel(t, study, menu.name)} at={menu.at} scale={scale(menu.name)} reversed={!!v.reversed[menu.name]}
          filter={ownFilters(study)[menu.name]} colouring={v.colorBy === menu.name}
          onScale={(s) => st.setScale(menu.name, s)}
          onReverse={() => st.setView({ reversed: { ...v.reversed, [menu.name]: !v.reversed[menu.name] } })}
          onColour={() => st.setView({ colorBy: menu.name })}
          onHide={() => { st.toggleAxis(menu.name, false); setMenu(null); }}
          onFilter={(f) => st.setFilter(menu.name, f)} onClose={() => setMenu(null)} 
          onFormula={() => { setMenu(null); formulaFrom(menu.name); }} />
      )}
    </>
  );
}

/** FT9: one line above the plot - the filters made in the other tab that apply here, and what they keep (owner,
 *  2026-11-17): in All runs, those made in Parameter sets keep sets - every run of them; in Parameter sets, those made
 *  in All runs keep the sets with a run that passes. × clears them. */
function AcrossChip({ study, shown }: { study: Study; shown: number | null }) {
  const t = useT();
  const across = acrossFilters(study);
  const names = Object.keys(across);
  const a = study.answer;
  if (!names.length || !a) return null;
  const runsMode = study.view.mode === "runs";
  const cols = runsMode ? setFilterColumns(study) : new Map((a.runs?.columns ?? []).map((c) => [c.name, c]));
  const what = names.map((c) => `${colLabel(t, study, c)} ${filterText(across[c], cols.get(c) ?? a.sets.find((x) => x.name === c))}`).join("; ");
  // what is on screen now, with every filter, Show and the keep / exclude steps - the plot's own count (owner, 2026-11-17)
  let text: string;
  if (runsMode) {
    const nSets = a.sets[0]?.values.length ?? 0, m = setKeep(study).mask, scope = scopeMask(study), show = showMask(study);
    let k = 0;
    for (let i = 0; i < nSets; i++) if (m[i] && (!scope || scope[i]) && (!show || show[i] === 1)) k++;
    const own = Object.values(filterParts(study).runs).some(hasFilter);        // runs filtered within those sets too
    const n = k.toLocaleString(), r = shown === null ? "…" : shown.toLocaleString();
    text = own ? t("swAcrossSetsSome", { what, n, r }) : shown === null ? t("swAcrossSets", { what, n }) : t("swAcrossSetsRuns", { what, n, r });
  } else {
    text = shown === null ? t("swAcrossRunsWait", { what }) : t("swAcrossRuns", { what, n: shown.toLocaleString() });
  }
  const clear = () => {
    const v = study.view, filters = { ...v.filters }, filterTab = { ...v.filterTab };
    for (const c of names) { delete filters[c]; delete filterTab[c]; }
    useSweeps.getState().setView({ filters, filterTab });
  };
  return (
    <div className="sw-across" role="status">
      <span>{text}</span>
      <button className="iconbtn" aria-label={t("swAcrossClear")} title={t("swAcrossClear")} onClick={clear}>×</button>
    </div>
  );
}
