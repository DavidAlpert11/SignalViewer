/* The Recordings area's side panels: each one's view (a Record over PanelId - a new panel does not compile without
   one), the tool rail that opens them, and the ⤢ that moves a panel to the whole stage. Their order, widths and
   places are the table in components/rail.ts. */
import { useEffect, useSyncExternalStore, type ComponentType } from "react";
import { lazyPreload } from "../lazyPreload";
import DataPanel from "../components/DataPanel";
import { RAIL, canFill, isFull, pageOnScreen, setFull, shownPanel, showPlotsBeside } from "../components/rail";
import { Icon } from "../icons";
import { useT } from "../i18n";
import { wantsMessages } from "../fewer";
import { activeTab, useApp, type PanelId } from "../store";

const AnalysisPanel = lazyPreload(() => import("../components/AnalysisPanel"));
const InvestigatePanel = lazyPreload(() => import("../components/InvestigatePanel"), true);
const MessagesPanel = lazyPreload(() => import("../components/MessagesPanel"), true);
const ComparePanel = lazyPreload(() => import("../components/ComparePanel"));
const ReportScreen = lazyPreload(() => import("../components/ReportScreen"), true);   // RE1: the report, in place of the plots
const LogPanel = lazyPreload(() => import("../components/LogPanel"));

export const PANEL_VIEW: Record<PanelId, ComponentType> = {
  data: DataPanel, analysis: AnalysisPanel, compare: ComparePanel, investigate: InvestigatePanel,
  messages: MessagesPanel, report: ReportScreen, log: LogPanel,
};

/** The panel on screen and where: null (none), "side" (beside the plots) or "stage" (in place of them). */
export function usePanelPlace(hasFiles: boolean): { panel: PanelId | null; place: "side" | "stage" | null } {
  const shown = useApp((s) => shownPanel(s, hasFiles));
  const full = useApp((s) => !!shown && isFull(shown, s));
  return { panel: shown, place: shown ? (full ? "stage" : "side") : null };
}

const NARROW = "(max-width: 1199px)";
const onWidth = (f: () => void) => { const m = window.matchMedia?.(NARROW); m?.addEventListener("change", f); return () => m?.removeEventListener("change", f); };
/** The picture of *Why did this jump here?* stands and the window is narrow: the side panel is folded under it, as it is, and comes back with the plots. */
export function useWhyFolds(): boolean {
  const why = useApp((s) => !!s.why);
  const narrow = useSyncExternalStore(onWidth, () => !!window.matchMedia?.(NARROW).matches);
  return why && narrow;
}

/** A panel on the whole stage gives way to the plots when something it did needs them: the active tab or its plots
 *  changed, or the time cursor moved (a step through occurrences, a row of What changed). */
export function usePlotsComeBack() {
  // a subscription, not a selector: App must not render again on every frame of playback (the cursor moves - N6,
  // e2e test_map_smooth)
  useEffect(() => {
    const sigOf = (s: ReturnType<typeof useApp.getState>) => {
      const tb = activeTab(s.ws);
      return `${tb.id}|${tb.plots.map((p) => p.id + ":" + p.signals.map((x) => x.sig).join(",")).join(";")}|${s.cursor.on ? `${s.cursor.t1}|${s.cursor.t2}` : ""}`;
    };
    let last = sigOf(useApp.getState());
    return useApp.subscribe((s) => {
      if (s.why && pageOnScreen(s)) useApp.setState({ why: null });       // (a page goes where the picture stood)
      const sig = sigOf(s);
      if (sig === last) return;
      last = sig;
      // the time moving by itself - playback, live mode following the newest data - is not an action that needs the
      // plots: a page stays a page while it plays (review 2026-11-24)
      if (s.playing || s.streaming) return;
      if (s.why) useApp.setState({ why: null });                // (the picture that stands in their place, too)
      showPlotsBeside();
    });
  }, []);
}

/** The ⤢ / ⤡ in a side panel's head (nothing for a panel that cannot take the stage). */
export function FillButton({ id }: { id: PanelId }) {
  const t = useT();
  const full = useApp((s) => isFull(id, s));
  if (!canFill(id)) return null;
  const I = full ? Icon.Collapse : Icon.Expand;
  return (
    <button className="iconbtn panel-fill" data-panel-fill={id} aria-pressed={full} title={t(full ? "panelBeside" : "panelFill")}
      aria-label={t(full ? "panelBeside" : "panelFill")} onClick={() => setFull(id, !full)}><I width={15} height={15} /></button>
  );
}

/** The tool rail: a button per panel; a second click closes it. H (2026-12-25): the tools that need a file come with it
 *  (no file: the file list alone), Messages with a file that has messages or a link (fewer.ts). */
export function Rail({ hasFiles, logErrors }: { hasFiles: boolean; logErrors: number | null }) {
  const t = useT();
  const panel = useApp((s) => shownPanel(s, hasFiles));
  // OR-N1: what Checks would say about the active file (failed + to look at, as the overview strip counts them; a
  // log's errors are in it) - a count on the Checks button, red with a failure, amber with points to look at only;
  // it used to mark a log's errors only
  const folds = useWhyFolds();                         // a press then brings the panel, and leaves the picture that folded it
  const messages = useApp(wantsMessages);              // H: with a file that has messages, or a link
  const found = useApp((s) => s.checksMark);
  const nMark = found ? found.bad + found.warn : logErrors ?? 0;
  // TM8: red only for a declared criterion failed; a log's own errors are observations (amber)
  const markLevel = found?.bad ? "error" : "warning";
  const waits = !!found?.pending && !nMark;                 // (nothing checked yet: said, never a number and never a pass)
  return (
    <nav className="rail" aria-label={t("railPanels")}>
      {RAIL.filter((r) => !r.hidden && (r.id === "data" || panel === r.id || (r.id === "messages" ? messages : hasFiles))).map((r) => {
        const I = Icon[r.icon];
        return (
          <button key={r.id} className={`${panel === r.id && !folds ? "on" : ""}${r.id === "log" ? " rail-log" : ""}`} title={t(r.key)}
            data-tour={r.id === "compare" ? "compare" : undefined}
            aria-label={t(r.key)} aria-pressed={panel === r.id && !folds}
            onClick={() => useApp.setState({ panel: panel === r.id && !folds ? null : r.id, panelChosen: true, ...(folds ? { why: null } : {}) })}><I /><span className="rail-label" aria-hidden="true">{t(r.short)}</span>
            {r.id === "log" && (nMark > 0 || waits) && <span className={`rail-badge ${markLevel}`} data-testid="checks-mark"
              title={waits ? t("chkNotYet") : undefined}
              aria-label={waits ? t("chkNotYet") : logErrors && !found ? t("logErrorsN", { n: logErrors }) : nMark === 1 ? t("findingsOne") : t("findingsN", { n: nMark })}>{waits ? "?" : nMark > 99 ? "99+" : nMark}</span>}
          </button>
        );
      })}
      <span className="spacer" />
    </nav>
  );
}
