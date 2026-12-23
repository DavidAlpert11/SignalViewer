/* The Recordings area's side panels: each one's view (a Record over PanelId - a new panel does not compile without
   one), the tool rail that opens them, and the ⤢ that moves a panel to the whole stage. Their order, widths and
   places are the table in components/rail.ts. */
import { useEffect, type ComponentType } from "react";
import { lazyPreload } from "../lazyPreload";
import DataPanel from "../components/DataPanel";
import { RAIL, canFill, isFull, setFull, shownPanel, showPlotsBeside } from "../components/rail";
import { Icon } from "../icons";
import { useT } from "../i18n";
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
      const sig = sigOf(s);
      if (sig === last) return;
      last = sig;
      // the time moving by itself - playback, live mode following the newest data - is not an action that needs the
      // plots: a page stays a page while it plays (review 2026-11-24)
      if (s.playing || s.streaming) return;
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

/** The tool rail: a button per panel; a second click closes it. */
export function Rail({ hasFiles, logErrors }: { hasFiles: boolean; logErrors: number | null }) {
  const t = useT();
  const panel = useApp((s) => shownPanel(s, hasFiles));
  // OR-N1: what Checks would say about the active file (failed + to look at, as the overview strip counts them; a
  // log's errors are in it) - a count on the Checks button, red with a failure, amber with points to look at only;
  // it used to mark a log's errors only
  const found = useApp((s) => s.checksMark);
  const nMark = found ? found.bad + found.warn : logErrors ?? 0;
  // TM8: red only for a declared criterion failed; a log's own errors are observations (amber)
  const markLevel = found?.bad ? "error" : "warning";
  return (
    <nav className="rail" aria-label={t("railPanels")}>
      {RAIL.filter((r) => !r.hidden).map((r) => {
        const I = Icon[r.icon];
        // U9: the Log tool stays in its place, disabled while no file is open (it used to vanish)
        const off = r.id === "log" && !hasFiles;     // D7: Checks for any open file
        return (
          <button key={r.id} className={`${panel === r.id ? "on" : ""}${r.id === "log" ? " rail-log" : ""}`} title={off ? t("chkNone") : t(r.key)}
            data-tour={r.id === "compare" ? "compare" : undefined}
            aria-label={t(r.key)} aria-pressed={panel === r.id}
            aria-disabled={off || undefined}   // R48-F4: not `disabled`: it stays in the Tab order and says why when pressed
            onClick={() => off ? useApp.getState().toast({ kind: "info", text: t("chkNone") }) : useApp.setState({ panel: panel === r.id ? null : r.id, panelChosen: true })}><I /><span className="rail-label" aria-hidden="true">{t(r.short)}</span>
            {r.id === "log" && nMark > 0 && <span className={`rail-badge ${markLevel}`} data-testid="checks-mark"
              aria-label={logErrors && !found ? t("logErrorsN", { n: logErrors }) : nMark === 1 ? t("findingsOne") : t("findingsN", { n: nMark })}>{nMark > 99 ? "99+" : nMark}</span>}
          </button>
        );
      })}
      <span className="spacer" />
    </nav>
  );
}
