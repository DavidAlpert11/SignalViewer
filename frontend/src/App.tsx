/* The app's frame: the top bar, the area on screen (Recordings: the rail, a panel, the stage, the Inspector;
   Sweeps), the status bar and what floats over them. The background work is in shell/effects.ts, the panels in
   shell/panels.tsx (their table: components/rail.ts), the dialogs in shell/Dialogs.tsx. */
import { countRender } from "./perf";
import { Suspense, useEffect } from "react";
import { lazyPreload, preloadAll } from "./lazyPreload";
import OverviewStrip from "./components/OverviewStrip";
import RunAnswerBar from "./components/RunAnswerBar";
import AnswerBar from "./components/AnswerBar";
import WhereElseBar from "./components/WhereElseBar";
import QuatAsk from "./components/QuatAsk";
import TabBand from "./components/TabBand";
import PanelResizer from "./components/PanelResizer";
import { usePanelWidth } from "./components/panelWidth";
import PreviewPlots from "./components/PreviewPlots";
import StartCard from "./components/StartCard";
import DemoGuide from "./components/DemoGuide";
import Timeline from "./components/Timeline";
import { useApp } from "./store";
import { loadWords, useT } from "./i18n";
import TopBar, { RecordingsBar } from "./components/TopBar";
import FromStudy from "./components/FromStudy";
import StageBar from "./components/StageBar";
import Inspector from "./components/Inspector";
import StatusBar from "./components/StatusBar";
import FileBrowser from "./components/FileBrowser";
import Toasts from "./components/Toasts";
import Jobs from "./components/Jobs";
import { AxisDialog, ContextMenu, ModalFocus, PromptDialog } from "./components/Overlays";
import UnsavedDialog from "./components/UnsavedDialog";
import RoundsCloseDialog from "./components/RoundsCloseDialog";
import Tour from "./components/Tour";
import LettersLayer from "./components/LettersLayer";
import TabChoiceDialog from "./components/TabChoice";
import Welcome from "./components/Welcome";
import CompareBand from "./components/CompareBand";
import PlotGrid from "./components/PlotGrid";
import { RAIL_W, pageOnScreen, panelDef } from "./components/rail";
import { useShortcuts } from "./shortcuts";
import { PANEL_VIEW, Rail, usePanelPlace, usePlotsComeBack } from "./shell/panels";
import { useWhyFolds } from "./shell/whyFolds";
import Dialogs from "./shell/Dialogs";
import { PlaceContext } from "./shell/PanelFrame";
import DataCalls from "./shell/DataCalls";
import CursorValues from "./shell/CursorValues";
import {
  useConditions, useDocumentLook, useFileDrop, useGroundOnline, useLinksResume, useLiveFollow, useLivePoll, useLogData, useLogErrors,
  usePanelChosen, usePlayback, usePlotNoticesGo, useAreaKept, usePushEvents, useRestoreAndAutosave, useServerPing, useStartGivesWay,
} from "./shell/effects";
// FINB: Ctrl+K (its registry, menus and words) is not needed for the first paint - loaded on idle after the start
const CommandPalette = lazyPreload(async () => { await loadWords(); return import("./components/CommandPalette"); });
const SweepsScreen = lazyPreload(() => import("./components/sweeps/SweepsArea"), true);
const SweepsStatus = lazyPreload(() => import("./components/sweeps/SweepsStatus"), true);

/* resizable side panels: components/PanelResizer.tsx */
const MIN_STAGE = 380;

/** R48-F5: the first Tab stop - past the top bar to the area's own content (the first visible main part) */
function SkipLink() {
  const t = useT();
  const go = (e: React.MouseEvent) => {
    e.preventDefault();
    const target = Array.from(document.querySelectorAll<HTMLElement>("main.stage, .stage-panel, .sw-center, .rd, .cp-main"))
      .find((el) => el.getClientRects().length > 0);
    if (!target) return;
    target.tabIndex = -1;
    target.focus();
  };
  return <a className="skip-link" href="#main" onClick={go}>{t("skipToContent")}</a>;
}

const WhyHere = lazyPreload(() => import("./components/WhyHere"));

export default function App() {
  countRender("App");
  useEffect(() => { preloadAll(); }, []);          // panels / dialogs: ready before their first open
  const t = useT();
  const area = useApp((s) => s.area);
  const paletteOpen = useApp((s) => s.paletteOpen);
  const runs = useApp((s) => s.runs);
  const restoring = useApp((s) => s.restoring);
  const startOpen = useApp((s) => s.startOpen);
  // UX5.1: the Inspector is the plots' properties - not beside a page that is in their place
  const inspectorOpen = useApp((s) => s.inspectorOpen && !pageOnScreen(s) && !s.why);
  const why = useApp((s) => !!s.why);              // the picture of *Why did this jump here?* in the plots' place; the plots stay as they are under it
  const hasFiles = runs.some((r) => r.format !== "derived");      // D7: Checks for any open file
  const pristine = useApp((s) => !s.runs.length && s.ws.tabs.length === 1 && s.ws.tabs[0].rows === 1 && s.ws.tabs[0].cols === 1
    && s.ws.tabs[0].plots.every((p) => !p.signals.length && !p.objects?.length));
  const logErrors = useLogErrors();

  useDocumentLook();
  useLinksResume();
  useGroundOnline();
  useConditions();
  useServerPing();
  useAreaKept();
  const restored = useRestoreAndAutosave();
  useStartGivesWay();
  useLogData(logErrors, hasFiles);
  usePlayback();
  useLiveFollow();
  usePushEvents(restored);
  useLivePoll();
  useShortcuts();                       // A3: the keyboard (shortcuts.ts)
  usePlotsComeBack();
  const dropping = useFileDrop();

  usePanelChosen();
  usePlotNoticesGo();
  // UP3 / UP4: after the first render - the version shown, the question, the check (FINB: its code loaded then, not at start)
  useEffect(() => { void import("./updates").then((m) => m.bootUpdatesOnce()); }, []);
  const { panel, place } = usePanelPlace(hasFiles);
  // every panel keeps its own remembered width (rail.ts); the hooks are called for all, in a fixed order
  const [sideW0, setSideW0] = usePanelWidth("side", 280);
  const [invW, setInvW] = usePanelWidth("investigate", 380);
  const [msgW, setMsgW] = usePanelWidth("messages", 520);
  const [inspW, setInspW] = usePanelWidth("inspector", 320);     // inspector on the other side
  const widths: Record<string, [number, (w: number) => void]> = { side: [sideW0, setSideW0], investigate: [invW, setInvW], messages: [msgW, setMsgW] };
  const [wKey, wDef] = panel ? panelDef(panel).width : ["side", 280] as [string, number];
  const [sideW, setSideW] = widths[wKey] ?? widths.side;
  const folds = useWhyFolds();                       // (the picture of one jump in a narrow window: the side panel folds while it stands)
  const beside = place === "side", side = beside && !folds;
  // R48-C8: the Report is an area of its own in the top row - Recordings' tool rail (Data, Create, Compare...) does not
  // act on it, so it is not beside it (the top row's Recordings goes back to them)
  const reportShown = panel === "report" && place === "stage";
  const cols = [reportShown ? 0 : RAIL_W, side ? sideW : 0, "1fr", inspectorOpen ? inspW : 0].map((c) => (typeof c === "number" ? `${c}px` : c)).join(" ");
  const View = panel ? PANEL_VIEW[panel] : null;

  return (
    <div className="app">
      {restoring && <div className="restore-veil" role="status" data-testid="restore-veil"><span>{t("restoring")}</span></div>}
      <SkipLink />
      <TopBar />
      {/* the area on screen: its bar, then its body (areas.ts). A Record over AreaId, so a new area
          does not compile until it has a view here */}
      {/* UR18: the Recordings area stays mounted under Sweeps (display: none) - coming back drew it all again (~160 ms) */}
      <RecordingsBar />
      <div className="main" style={{ gridTemplateColumns: cols, ...(area === "recordings" ? {} : { display: "none" }) }}
        aria-hidden={area === "recordings" ? undefined : true}>
        {side && <PanelResizer label={t("resizePanel")} style={{ insetInlineStart: RAIL_W + sideW - 3 }} width={sideW} setWidth={setSideW}
          grow={+1} def={wDef} max={() => window.innerWidth - RAIL_W - (inspectorOpen ? inspW : 0) - MIN_STAGE} />}
        {inspectorOpen && <PanelResizer label={t("resizePanel")} style={{ insetInlineEnd: inspW - 3 }} width={inspW} setWidth={setInspW}
          grow={-1} def={320} max={() => window.innerWidth - RAIL_W - (side ? sideW : 0) - MIN_STAGE} />}
        {!reportShown && <Rail hasFiles={hasFiles} logErrors={logErrors} />}
        {/* the panel, in ONE place in the tree whether beside the plots or on the whole stage (its grid column moves):
            moving it does not remount it, so what it had open stays open */}
        {View ? (
          <div className={place === "stage" ? `stage stage-panel stage-${panel}` : "panel-slot"} role={place === "stage" ? "main" : undefined}
            style={{ gridColumn: place === "stage" ? 3 : 2, gridRow: 1, ...(beside && folds ? { display: "none" } : {}) }}>
            <PlaceContext.Provider value={place ?? "side"}>
              <Suspense fallback={place === "stage" ? <div className="rd" /> : <aside className="side" />}><View /></Suspense>
            </PlaceContext.Provider>
            {/* the Report (RE1), or a workspace on the whole stage (rail.ts isFull): the notices over it */}
            {place === "stage" && area === "recordings" && <div className="notices"><div className="notices-in"><Toasts /></div></div>}
          </div>
        ) : <div style={{ gridColumn: 2, gridRow: 1 }} />}
        {why && place !== "stage" && area === "recordings" && <main className="stage stage-panel stage-why" style={{ gridColumn: 3, gridRow: 1 }}>
          <Suspense fallback={<div className="rd" />}><WhyHere /></Suspense>
          <div className="notices"><div className="notices-in"><Toasts /></div></div>
        </main>}
        {place === "stage" ? null : <main className="stage" style={{ gridColumn: 3, gridRow: 1, ...(why ? { display: "none" } : {}) }}>
          {/* UR5: an empty start - no file, the one empty tab as it came - has no plots to act on: the welcome alone */}
          {!pristine && <StageBar />}
          {runs.length > 0 && area === "recordings" && <DemoGuide />}
          {area === "recordings" && <FromStudy />}
          {runs.length > 0 && <OverviewStrip />}
          {runs.length > 0 && <TabBand />}
          {runs.length > 0 && !startOpen && area === "recordings" && <QuatAsk />}
          {runs.length > 0 && !startOpen && <RunAnswerBar />}
          {runs.length > 0 && !startOpen && <AnswerBar />}
          {runs.length > 0 && !startOpen && area === "recordings" && <WhereElseBar />}
          {!runs.length || startOpen ? <div className="stage-body"><Welcome /></div> : (
            <PlotGrid />
          )}
          {runs.length > 0 && !startOpen && <CompareBand />}
          {runs.length > 0 && <PreviewPlots />}
          {/* one place for every notice - the start card and the messages - above the timeline,
              instead of a card over the plots and messages over the timeline's controls */}
          {/* UR18: kept mounted under Sweeps - its messages are then Sweeps' own (shown once) */}
          {area === "recordings" && <div className="notices"><div className="notices-in"><StartCard /><Toasts /></div></div>}
          {runs.length > 0 && <Timeline />}
        </main>}
        {inspectorOpen ? <div className="panel-slot" style={{ gridColumn: 4, gridRow: 1 }}><Inspector /></div> : <div style={{ gridColumn: 4, gridRow: 1 }} />}
      </div>
      {area === "sweeps" && <Suspense fallback={<div />}><SweepsScreen /></Suspense>}
      {area === "sweeps" ? <Suspense fallback={<footer className="status" />}><SweepsStatus /></Suspense>
        : <StatusBar />}
      <CursorValues />
      <DataCalls />
      {paletteOpen && <Suspense fallback={null}><CommandPalette /></Suspense>}
      <FileBrowser />
      <Dialogs />
      <Jobs />
      <ContextMenu />
      <ModalFocus />
      <LettersLayer />
      <PromptDialog />
      <UnsavedDialog />
      <RoundsCloseDialog />
      <Tour />
      <TabChoiceDialog />
      <AxisDialog />
      {dropping && <div className="drop-overlay"><div>{t("dropOverlay")}</div></div>}
    </div>
  );
}
