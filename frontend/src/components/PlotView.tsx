import { pandasCode } from "../pandasCode";
import { momentText, momentFull, isClockTime } from "../moment";
import { shownKind } from "../movingParts";
import { matlabCode } from "../matlabCode";
import { FileTag, MadeMark } from "./FileTag";
import { madeTip } from "../madeTip";
import { copyText } from "../errorReport";
import { PairIcon } from "./RelationPanel";
import { loadGlobe } from "../mapPreload";
import { countRender } from "../perf";
import { lazyPreload } from "../lazyPreload";
import TrustBadge, { AngleGuessBadge, AttitudeSourceBadge } from "./TrustBadge";
import { lazy, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { canAddNextTo, canSpan, mergeKind, PLOT_ID_MIME } from "../store/actions/layout";
import { openWhyHere } from "../investigation";
import { plotHasContent, actions, onTimeAxis, shownPlot, isHiddenRec, coveredCells, gridCells, nextPlotSel, tabBandLanes, fileMarks, pickPath, showFileTags, signalName, useApp, type MenuItem, type Plot, type PlotMode, type Tab } from "../store";
import { fmtNum, translate, useT } from "../i18n";
import { api, latest } from "../api";
import { exportRange, placesSpec, plotSpec } from "../plotSpec";
import { nameDrawn, plotSignalUnit, withUnit } from "../units";
import { cursorDecimals, cursorTimeText, labelsOf, labelText } from "../values";
import { Icon } from "../icons";
import TimeChart from "./TimeChart";
import { EmptyPlotSuggestions } from "./TemplateStrip";
import SignalPicker from "./SignalPicker";
import { fxTitle } from "../fxActions";
import { gridNote, quatAngleItem } from "../quickOps";
import { quickLabels } from "../quickLabels";
import { errorsOf, plotsWithTwoLines, twoLines } from "../errors";
import XYChart from "./XYChart";
import { withLineTracks } from "../mapDefaults";
import { beforeAfter } from "../beforeAfter";
import { runLineOn } from "../runAnswer";
import { hasWebGL } from "../webgl";
import { AIM_MARK, isFoldedFall, isMapPlot, mapObjectsFor } from "../mapObjects";
import { mapObjectAt } from "../globeBridge";
const PlacesPanel = lazy(() => import("./PlacesPanel"));
import { iconSvg } from "./mapIcons";
import { placeGround } from "../places";
// the 3D view (CesiumJS, a few MB) loads only when a plot is switched to 3D
const Globe3D = lazy(loadGlobe);                     // UR18: the same chunk the preload fetched
const VideoView = lazy(() => import("./VideoView"));
// PERF-4: the still map and the 3D X-Y-Z plot out of the start-up bundle (fetched in the background once the app is up)
const MapStill = lazyPreload(() => import("./MapStill"));
const XYZChart = lazyPreload(() => import("./XYZChart"));
const AttitudeChart = lazyPreload(() => import("./AttitudeChart"));
import FFTChart, { type SpectrumPeak } from "./FFTChart";
const FrfChart = lazyPreload(() => import("./FrfChart"));       // FINB: not in the start-up bundle
import HistChart from "./HistChart";
import ContourChart from "./ContourChart";
import { ContourLevels } from "./ContourCanvas";
import EnvelopeChart from "./EnvelopeChart";
import StepChart from "./StepChart";
import SpecChart from "./SpecChart";
import PlotBoundary from "./PlotBoundary";
import { ink, useSize } from "./chartUtil";
import { globeImage } from "../globeBridge";

export const SIGNAL_MIME = "application/x-sv-signal";
const CHIP_MIME = "application/x-sv-chip";      // a chip dragged from a plot legend
const PLOT_MIME = "application/x-sv-plot-move"; // N2: a plot dragged by its handle to another cell
import { openMenu, prompt } from "./Overlays";
import { compareObjects, errorSignals, pairOf } from "../relation";
import { laneMenuItems } from "../lanes";
import { addFoundObjects, allFilesFresh, manyFiles } from "../found";
import { lineLook, setpointsIn } from "../desired";
import { homeRecording, listRecordings, recordingsOf } from "../recordings";
import OccChart from "./OccChart";
import { copyForConfluence, dragOutEnd, dragOutStart, sendToConfluence } from "../clip";
import { addToReport } from "../reportDoc";
import { insteadItem } from "../instead";
import { spanMenuItems } from "../spanActions";
import { byRecordingItem, highlightItems, lineMenuItems, otherPlotsOf } from "../lineMenu";
import { flatSub } from "../menuRows";
import { plotHandles } from "../plotHandles";

interface Props { tab: Tab; plot: Plot; index: number; active: boolean;
  /** LY4: its place in the grid (row / column and span) - PlotGrid's */
  cell?: React.CSSProperties }

/** The time the chips' values are of (by itself: the plot is not drawn again for each move of the cursor). */
function CursorAt() {
  const t = useT(), t1 = useApp((s) => s.cursor.t1), runs = useApp((s) => s.runs);
  return t1 === null ? null : <span className="cursor-t" title={t("cursorValueHint")}>T1 = {cursorTimeText(t1, cursorDecimals(runs))}</span>;
}

export default function PlotView({ tab, plot, index, active, cell }: Props) {
  countRender("PlotView");
  const t = useT();
  const lang = useApp((s) => s.lang);
  const hasFiles = useApp((s) => s.runs.some((r) => r.format !== "derived"));
  const runs = useApp((s) => s.runs);
  // N6: whether the cursor is on, not where - the plot's head is not redrawn every frame of playback
  const cursor = { on: useApp((s) => s.cursor.on) };
  const dual = useApp((s) => s.cursor.on && s.cursor.dual);       // R2: the difference between the cursors in the chips
  const cvals = useApp((s) => s.cvals);
  const selected = useApp((s) => s.selected);
  const multi = useApp((s) => s.multi);
  const hover = useApp((s) => (s.hover && s.hover.plotId === plot.id ? s.hover : null));
  const [moveOver, setMoveOver] = useState<boolean | "merge" | "copy">(false);
  const [dragOver, setDragOver] = useState<null | "y" | "x" | "right" | "bottom">(null);
  const [editingTitle, setEditingTitle] = useState(false);
  const [loading, setLoading] = useState(false);
  const [peaks, setPeaks] = useState<Record<string, SpectrumPeak>>({});
  const [histStats, setHistStats] = useState<Record<string, string>>({});   // TB3: mean ± std · n per signal
  const theme = useApp((s) => s.theme);
  const sectionRef = useRef<HTMLElement>(null);

  const done = (path: string) => useApp.getState().toast({ kind: "info", text: translate(lang, "savedTo", { path }) });
  const failed = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
  const baseName = (plot.title || t("plotTitle", { n: index + 1 })).replace(/[\\/:*?"<>|]+/g, "_");
  // every other plot, on any tab, named as the menus show it (tab · title, else its cell)
  // MR3: the recordings of this plot's lines (Highlight one recording, Envelope, Remove the lines of)
  const plotRecordings = () => recordingsOf(runs, plot.signals.filter((s) => !s.state).map((s) => s.sig));
  // DS2: a legend chip's right-click (lineMenu.ts: named groups, at most 12 rows, every item a registry command)
  const chipMenu = (e: React.MouseEvent, sig: string) => openMenu(e, lineMenuItems(plot.id, sig));
  const exportCsv = async () => {
    const path = await pickPath({ mode: "save", title: t("exportData"), exts: [".csv"], defaultName: `${baseName}.csv` });
    if (!path) return;
    const r = exportRange(tab, plot);
    try {
      const res = await api.exportCsv(path, plot.signals.map((s) => ({ id: s.sig, label: s.label || signalName(runs, s.sig), scale: s.scale, offset: s.offset, tOffset: s.tOffset ?? 0 })),
        r?.[0] ?? null, r?.[1] ?? null);
      done(res.path);
    } catch (e) { failed(e); }
  };
  // PNG (scale 2: high resolution, for a report or a slide), SVG, or the plot alone as an interactive page
  const saveImage = async (format: "png" | "svg" | "html", scale = 1) => {
    const path = await pickPath({ mode: "save", title: t(format === "html" ? "saveInteractivePage" : "saveImage"), exts: [`.${format}`], defaultName: `${baseName}${scale > 1 ? "_hires" : ""}.${format}` });
    if (!path) return;
    try { done((await api.image(path, format, theme, plotSpec(tab, plot, index, t("plotTitle", { n: "{n}" })), scale, lang)).path); } catch (e) { failed(e); }
  };
  const isMap = isMapPlot(plot);                           // P4: drawn by the 3D view
  const [no3d, setNo3d] = useState<string | null>(() => (hasWebGL() ? null : "WebGL is not available in this browser."));   // why this computer cannot draw 3D: the still picture
  // N8 / P1: the objects of this map / 3D view for Tacview (.acmi or CSV files) and Google Earth (.kml) -
  // positions and attitudes as this view draws them, one submenu "Export the run"
  const exportFlight = async (kind: "acmi" | "csv" | "kml") => {
    const objs = withLineTracks(plot).objects ?? [];
    const path = kind === "csv"
      ? await pickPath({ mode: "folder", title: t("exportFlightCsv") })
      : await pickPath({ mode: "save", title: t(kind === "acmi" ? "exportAcmi" : "exportKml"), exts: [`.${kind}`], defaultName: `${baseName}.${kind}` });
    if (!path) return;
    try {
      const { trackRequest } = await import("../mapObjects");        // the map's code stays in its own chunk
      const reqs = objs.map((o) => trackRequest(o, objs));
      const title = plot.title || baseName;
      // P7: the shown places go too (ACMI: the points, as stationary objects)
      const rate = useApp.getState().mapPrefs.rate;                  // P8: Settings > Map and objects
      const res = kind === "acmi" ? await api.exportAcmi(path, title, reqs, rate, placesSpec())
        : kind === "csv" ? await api.exportTacviewCsv(path, title, reqs, rate) : await api.exportKml(path, title, reqs, rate, placesSpec());
      const parts = [translate(lang, kind === "acmi" ? "acmiSaved" : kind === "csv" ? "tacviewCsvSaved" : "kmlSaved", { n: res.objects, path: res.path })];
      if (res.leftOut?.length) parts.push(translate(lang, "exportLeftOut", { list: res.leftOut.join(", ") }));
      if (res.placeless) parts.push(translate(lang, "exportPlaceless"));
      if (res.lowered) parts.push(translate(lang, "exportRateLowered", { rate: Math.round(res.rate * 10) / 10 }));
      if (kind === "csv") parts.push(translate(lang, "tacviewCsvHowTo"));
      useApp.getState().toast({ kind: "info", text: parts.join(" ") });
    } catch (e) { failed(e); }
  };
  const copyImage = async () => {
    const canvas = sectionRef.current?.querySelector("canvas");
    const scale = useApp.getState().copyScale;
    // CP7: drawn again by the server at 2 or 3 times the pixels (Settings: Copied pictures); as on the screen at 1,
    // and for a map (its own drawing)
    const server = scale > 1 && !isMap;
    if (!canvas && !server) return;
    try {
      const blob: Promise<Blob> = server ? api.imageBytes(plotSpec(tab, plot, index, t("plotTitle", { n: "{n}" })), theme, scale, lang)
        : new Promise((res, rej) => canvas!.toBlob((b) => (b ? res(b) : rej(new Error("No image"))), "image/png"));
      // ClipboardItem takes the promise: the write starts inside the click while the server draws
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      useApp.getState().toast({ kind: "info", text: t("copied") });
    } catch { useApp.getState().toast({ kind: "error", text: t("copyFailed") }); }
  };
  const noPos = useApp((s) => s.objNoPosition);
  const placesOpen = useApp((s) => s.placesPanel === plot.id);
          // P2: objects with no position (chips say so)
  const mode: PlotMode = plot.mode ?? "time";
  // LY4: the recordings hidden everywhere - their lines are not drawn (the chips stay, dimmed)
  const hiddenRecs = useApp((s) => s.hiddenRecs);
  const plotSel = useApp((s) => s.plotSel);               // LY4: plots selected together
  const drawn = useMemo(() => withLineTracks(shownPlot(plot, runs, hiddenRecs)), [plot, runs, hiddenRecs]);
  const lineTracks = mode === "geo" ? drawn.objects?.filter((o) => o.id.startsWith("line-")) ?? [] : [];   // a map's lon / lat signals
  const setpoints = setpointsIn(plot.signals);      // U4: drawn dashed (and the legend shows it)
  /* T49 item 12 / F25: the plot's options live in the app's one menu (drawn above everything, so a
     short plot no longer cuts them off); the ⋯ button and a right-click on the plot open them */
  // 26.U3: on a map whose objects draw the track, the plain Lon / Lat track's pickers (and its
  // alignment) say nothing until asked for - "Lat / lon track…" in the plot's menu shows them
  const [geoPicks, setGeoPicks] = useState(false);
  const geoPicksHidden = mode === "geo" && (plot.objects?.length ?? 0) > 0 && !plot.xSignal && !plot.signals[0] && !geoPicks;
  const mapEmpty = t(mode === "geo" && plot.signals.length > 0 && !plot.xSignal ? "geoNeedsLon" : "globeNeedsObject");
  // the plot's every way to be saved or exported, one submenu (below)
  const saveExportItems = (): MenuItem[] => [
    { cmd: "plot-csv", label: t("exportData"), run: exportCsv, disabled: !plot.signals.length },
    // the same signals and span as Export CSV, as Python that reads them from their files (pandasCode.ts)
    { cmd: "plot-pandas", label: t("copyPandas"), disabled: !plot.signals.length, run: () => {
      const r = exportRange(tab, plot);
      void copyText(pandasCode(plot.signals.map((s) => s.sig), runs, r ? [r[0], r[1]] : null)).then((ok) =>
        useApp.getState().toast({ kind: ok ? "info" : "error", text: t(ok ? "copyPandasDone" : "copyPandasFail") }));
    } },
    // N3: the same as MATLAB (matlabCode.ts: a CSV by readtable, any other file through the app's reader)
    { cmd: "plot-matlab", label: t("copyMatlab"), disabled: !plot.signals.length, run: () => {
      const r = exportRange(tab, plot);
      void copyText(matlabCode(plot.signals.map((s) => s.sig), runs, r ? [r[0], r[1]] : null)).then((ok) =>
        useApp.getState().toast({ kind: ok ? "info" : "error", text: t(ok ? "copyMatlabDone" : "copyPandasFail") }));
    } },
    // the 3D view's picture is Cesium's (globeBridge); every other plot's comes from the server
    ...(isMap ? [
      ...(no3d ? [] : [{ cmd: "plot-png", label: `${t("saveImage")} (PNG)`, run: () => globeImage.get(plot.id)?.(1) },
        { cmd: "plot-pnghi", label: t("saveImageHires"), run: () => globeImage.get(plot.id)?.(2) }]),
      // 1.26: as reports draw it (the server's picture), and its own live offline page (three.js)
      ...(drawn.objects?.length ? [{ cmd: no3d ? "plot-png" : "plot-pnghi", label: t("sceneSavePicture"), run: () => saveImage("png", 2) }, { cmd: "plot-html", label: t("sceneSaveHtml"), run: () => saveImage("html") }] : []),
    ] : [
      { cmd: "plot-png", label: `${t("saveImage")} (PNG)`, run: () => saveImage("png"), disabled: !plot.signals.length },
      { cmd: "plot-pnghi", label: t("saveImageHires"), run: () => saveImage("png", 2), disabled: !plot.signals.length },
    ]),
    ...(isMap ? [] : [
      { cmd: "plot-svg", label: `${t("saveImage")} (SVG)`, run: () => saveImage("svg"), disabled: !plot.signals.length },
      { cmd: "plot-html", label: t("saveImageHtml"), run: () => saveImage("html"), disabled: !plot.signals.length },
    ]),
    // the flight's objects for other tools (the menu has one submenu level: listed here, under a line)
    ...(isMap && drawn.objects?.length ? [
      { label: "", run: () => {}, sep: true },
      { cmd: "plot-flight", label: t("exportAcmi"), run: () => { void exportFlight("acmi"); } },
      { cmd: "plot-flight", label: t("exportFlightCsv"), run: () => { void exportFlight("csv"); } },
      { cmd: "plot-flight", label: t("exportKml"), run: () => { void exportFlight("kml"); } },
    ] : []),
  ];
  /* DS2 (the audit's design (a)): the plot's menu in named groups, at most 12 rows a user can click - the span first,
     then View ▸, Its lines ▸, This plot ▸, Save / export / share ▸ and Remove this plot. Each part is also a registry
     command's second list (plotHandles.ts), and each item names its command. */
  const SEP: MenuItem = { label: "", run: () => {}, sep: true };
  const heading = (label: string): MenuItem => ({ label, run: () => {}, heading: true });
  const cellName = (tb: Tab, k: number) => t("plotCell", { r: Math.floor(k / Math.max(1, tb.cols)) + 1, c: (k % Math.max(1, tb.cols)) + 1 });
  const stepWanted = useApp((s) => plot.mode === "step" || !!s.unfolded.step || plot.signals.some((x) => s.steps[x.sig]));
  const legendPref = plot.legend ?? "auto";
  const winOn = useApp((s) => !!s.windowStats[plot.id]) && mode === "time";
  const legendItems = (): MenuItem[] => [
    ...([["auto", "legendAuto"], ["top", "legendTop"], ["side", "legendSide"], ["off", "legendOff"]] as const)
      .map(([k, key]) => ({ cmd: "plot-legend", label: t(key), checked: legendPref === k, run: () => actions.updatePlot(plot.id, { legend: k === "auto" ? undefined : k }) })),
    // F2: on demand - the statistics of the time on screen beside each line (a view choice, not saved)
    ...(mode === "time" ? [{ label: "", run: () => {}, sep: true }, { cmd: "plot-winstats", label: t("legendWinStats"), checked: winOn, run: () => useApp.setState((st) => {
      const w = { ...st.windowStats };
      if (w[plot.id]) delete w[plot.id]; else w[plot.id] = true;
      return { windowStats: w };
    }) }] : []),
  ];
  const viewItems = (): MenuItem[] => {
    const hl = highlightItems(plot.id);
    return [
      // LY4: this plot only, unless its X is linked to the others (then they reset together - the item says so)
      { cmd: "plot-showall", label: tab.linkX && tab.plots.length > 1 ? t("ly4ShowAllLinked") : t("ly4ShowAllPlot"), run: () => actions.resetPlotZoom(plot.id) },
      { cmd: "plot-axis", label: t("axisLimits") + ((plot.xlim || plot.ylim) ? " •" : ""), run: () => useApp.setState({ axisDialog: plot.id }) },
      SEP, heading(t("legend")), ...legendItems(),
      // MR3: two or more recordings in the plot - one of them in its colour, the rest thin grey (UI only); three or
      // more: their envelope (the existing env view) instead of a line each
      ...((x) => (x.length ? [SEP, ...x] : []))(byRecordingItem(plot.id)),
      ...(hl.length ? [SEP, heading(t("mrcHighlight")), ...hl,
        ...(plotRecordings().length >= 3 ? [{ cmd: "plot-envelope", label: t("mrcEnvelope"), run: () => actions.setPlotMode(plot.id, "env") }] : [])] : []),
    ];
  };
  const linesItems = (): MenuItem[] => {
    // the error between two lines (a flight computer's X against the true X), here or in every such plot
    const two = twoLines(plot), all = plotsWithTwoLines();
    const lab = two ? quickLabels(two, runs) : null;
    const recs = plotRecordings();
    const instead = insteadItem([plot]);
    return [
      ...((plot.mode ?? "time") === "time" ? quatAngleItem(plot.signals.map((s) => s.sig)) : []),
      ...(two && lab ? [{ cmd: "plot-error", label: t("pairErrOne", { b: lab.get(two[1])!, a: lab.get(two[0])! }), run: () => { void errorsOf([plot]); } }] : []),
      ...(all.length > 1 ? [{ cmd: "plot-error-all", label: t("pairErrAll", { n: all.length }), run: () => { void errorsOf(all); } }] : []),
      // U3: the tab shows its lanes once above the plots; this plot can show them again itself
      ...(onTimeAxis(plot) && tabBandLanes(useApp.getState().ws.globalStates, tab).length
        ? [{ cmd: "plot-band", label: (plot.ownBand ? "✓ " : "") + t("bandInPlot"), run: () => actions.updatePlot(plot.id, { ownBand: !plot.ownBand || undefined }) }] : []),
      // LY3: one recording's lines out of this plot; the file's own menu clears them everywhere
      ...(recs.length >= 2 ? [SEP, heading(t("lyRemoveRecLines")), ...listRecordings(runs).filter((r) => recs.includes(r.id))
        .map((r): MenuItem => ({ cmd: "plot-reclines", label: `${r.tag} · ${r.label}`, run: () => actions.removeRecordingFromPlot(plot.id, r.runIds) }))] : []),
      // LY4: this plot's lines of one recording as the same signals of another (the tab's right-click: the whole tab)
      ...(instead ? [SEP, ...flatSub([{ ...instead, cmd: "plot-instead" }])] : []),
      SEP,
      { cmd: "plot-clear", label: t("mnClearPlot"), run: () => actions.clearPlot(plot.id), disabled: !plotHasContent(plot) && !plot.xSignal },
    ];
  };
  const thisPlotItems = (): MenuItem[] => {
    const kind = mergeKind(plot);
    const mergeTo = useApp.getState().ws.tabs.flatMap((tb, n) => tb.plots.map((p, k) => ({ tb, n, p, k })))
      .filter(({ p }) => p.id !== plot.id && plotHasContent(p) && mergeKind(p) === kind);
    const copyTo = otherPlotsOf(plot.id).filter(({ p }) => !plotHasContent(p) || mergeKind(p) === kind);
    const tabName = (tb: Tab, n: number) => tb.name || `${t("tab")} ${n + 1}`;
    return [
      // FR1: the rename is always here (a one-line plot shows no title; the others only a double-click on it)
      ...(!editingTitle ? [{ cmd: "plot-rename", label: t("plotRename"), run: () => setEditingTitle(true) }] : []),
      // M5 (student review): a figure's caption and y-axis label for the report (PDF / Word / HTML)
      { cmd: "plot-caption", label: t("plotCaption"), run: async () => {
        const v = await prompt(t("plotCaption"), t("plotCaptionLabel"), plot.caption ?? "", true, t("plotCaptionNote"));
        if (v !== null) actions.setPlotCaption(plot.id, v.trim());
      } },
      // the line over the plots (RunAnswerBar): taken off or put back - over any recording's plots, as over the view the app opened
      ...(plotHasContent(plot) ? [{ cmd: "run-line", label: t("raMenu"), checked: runLineOn(tab, useApp.getState().runLineAs),
        run: () => actions.setRunLine(tab.id, runLineOn(tab, useApp.getState().runLineAs) ? "hidden" : "shown") }] : []),
      ...(mode === "3d" ? [{ cmd: "g3-remove", label: t("g3Remove"), run: () => actions.remove3d(plot.id) }] : []),
      // N2 / L10: another cell of this tab (the two change places), another tab (its first free cell), a new tab
      SEP, heading(t("plotMoveTo")),
      ...(tab.plots.length > 1 ? tab.plots.map((p, k) => ({ p, k })).filter(({ k }) => !coveredCells(tab).has(k)).map(({ p, k }): MenuItem => ({
        cmd: "plot-moveto", label: `${cellName(tab, k)}${p.title ? ` · ${p.title}` : ""}`, checked: k === index, disabled: k === index, run: () => actions.swapPlots(index, k) })) : []),
      ...useApp.getState().ws.tabs.map((tb, n) => ({ tb, n })).filter(({ tb }) => tb.id !== tab.id).map(({ tb, n }): MenuItem => ({
        cmd: "plot-moveto", label: t("toTabArrow", { name: tabName(tb, n) }), run: () => { actions.movePlotToTab(plot.id, tb.id); } })),
      { cmd: "plot-moveto", label: `+ ${t("plotMoveNewTab")}`, run: () => { actions.movePlotToTab(plot.id, "new"); } },
      // owner, 2026-11-18: a full copy of this plot - into another plot, a new plot on this tab or a new tab
      SEP, heading(t("plotCopyTo")),
      ...copyTo.map(({ p, label }): MenuItem => ({ cmd: "plot-copyto", label, run: () => { actions.copyPlotInto(plot.id, p.id); }, disabled: !plotHasContent(plot) })),
      { cmd: "plot-copy", label: `+ ${t("plotCopyNewPlot")}`, run: () => { actions.movePlotToTab(plot.id, tab.id, undefined, true); }, disabled: !plotHasContent(plot) },
      { cmd: "plot-copyto", label: `+ ${t("plotMoveNewTab")}`, run: () => { actions.movePlotToTab(plot.id, "new", undefined, true); }, disabled: !plotHasContent(plot) },
      // L10: its lines (or objects) into a plot of the same kind, on any tab
      SEP, heading(t("plotAddLinesTo")),
      ...(mergeTo.length ? mergeTo.map(({ tb, n, p, k }): MenuItem => ({ cmd: "plot-addlines", label: `${tabName(tb, n)} · ${p.title || cellName(tb, k)}`,
        run: () => { actions.mergePlotInto(plot.id, p.id); }, disabled: !plotHasContent(plot) }))
        : [{ cmd: "plot-addlines", label: t("plotNoMergeTargetShort"), why: t("plotNoMergeTarget"), disabled: true, run: () => {} }]),
      // LY3: an empty plot next to this one (a column / a row more, the others keep their places)
      SEP, heading(t("lyAddPlot")),
      ...(["beside", "below"] as const).map((w): MenuItem => ({ cmd: w === "beside" ? "plot-add-beside" : "plot-add-below",
        label: t(w === "beside" ? "lyAddBeside" : "lyAddBelow"), run: () => { actions.addPlotNextTo(plot.id, w); }, disabled: !canAddNextTo(tab, w) })),
      // LY4: the plot over its whole row / column (the empty plots there go), or back to its one cell
      ...(tab.plots.length > 1 ? [SEP, heading(t("ly4Span")), ...(["row", "col", "one"] as const).map((h): MenuItem => ({ cmd: "plot-size",
        label: t(h === "row" ? "ly4SpanRow" : h === "col" ? "ly4SpanCol" : "ly4SpanOne"), run: () => { actions.spanPlot(plot.id, h); },
        disabled: !canSpan(tab, index, h), why: h !== "one" && !canSpan(tab, index, h) ? t("ly4SpanWhyNot") : undefined }))] : []),
    ];
  };
  const shareItems = (): MenuItem[] => [
    { cmd: "plot-copyimg", label: t("copyImage"), run: copyImage, disabled: !plot.signals.length },
    { cmd: "rdplot", label: t("rdAddToReport"), run: () => addToReport(tab, tab.plots.indexOf(plot)), disabled: !plotHasContent(plot) },   // RE1
    { cmd: "rd-leave-out", label: t("rdLeaveOut"), title: t("rdLeaveOutHint"), checked: !!plot.excludeFromReport,
      run: () => actions.updatePlot(plot.id, { excludeFromReport: plot.excludeFromReport ? undefined : true }) },
    // CP1: for a Confluence page (the HTML macro: interactive; pasted straight in: picture + table + notes)
    { cmd: "confluence", label: t("cfSendPlot"), run: () => { void sendToConfluence(tab, plot); }, disabled: !plotHasContent(plot) },   // CP4: straight to the page
    { cmd: "confluence", label: t("clipPlot"), run: () => { void copyForConfluence(tab, plot); }, disabled: !plotHasContent(plot) },
    SEP, heading(t("mnExport")), ...saveExportItems(),
  ];
  const plotItems = (withSpan = true): MenuItem[] => [
    // CC4: the span between the two cursors - a note, What changed?, Where else, its analyses - first (a time plot)
    ...(withSpan && onTimeAxis(plot) ? spanMenuItems(plot.id) : []),
    ...(geoPicksHidden ? [{ cmd: "geo-track", label: t("geoTrackShow"), run: () => setGeoPicks(true) }, SEP] : []),
    // P7: the Places panel, docked in this Map; N11: the objects' attitudes beside it; N16b: where each track would land
    ...(isMap ? [heading(t("mnMap")),
      { cmd: "placeGo", label: `${t("plPanel")}…`, run: () => useApp.setState({ placesPanel: plot.id }) },
      { cmd: "att-beside", label: t("attBeside"), run: () => actions.attitudeBeside(plot.id) },
      { cmd: "shadow", label: t("shadowMenu"), run: () => { void import("../fallToGround").then((m) => m.toggleComesDown(plot.id)); }, disabled: !plot.objects?.some((o) => o.alt) },
      SEP] : []),
    { cmd: "plot-view", label: t("mnView"), run: () => {}, items: viewItems() },
    { cmd: "plot-lines", label: t("mnLines"), run: () => {}, items: linesItems() },
    { cmd: "plot-this", label: t("mnThisPlot"), run: () => {}, items: thisPlotItems() },
    { cmd: "plot-share", label: t("mnShare"), run: () => {}, items: shareItems() },
    SEP,
    // LY1 (owner, 2026-12-16): the plot itself out of the tab - the others keep their places (layout.ts gridWithout)
    { cmd: "ly-remove-plot", label: t("lyRemovePlot"), run: () => actions.removePlot(plot.id),
      disabled: tab.plots.length <= 1 && !plotHasContent(plot) && !plot.xSignal && !plot.title },
  ];
  // DS2: the same parts for Ctrl+K's plot commands (plot-view, plot-csv, plot-copyimg...) - the active plot's
  // (after each render, never during it: the parts read refs when they run)
  useEffect(() => { plotHandles.set(plot.id, { view: viewItems, lines: linesItems, thisPlot: thisPlotItems, share: shareItems,
    exports: saveExportItems, copyImage: () => { void copyImage(); }, geoTrack: geoPicksHidden ? () => setGeoPicks(true) : null }); });
  useEffect(() => () => { plotHandles.delete(plot.id); }, [plot.id]);
  /* LY4: two or more plots selected (Ctrl / Shift + click on their headers) - the menu acts on all of them and says so;
     what is for one plot at a time is one greyed row with the reason */
  const selIds = () => { const sel = useApp.getState().plotSel; return sel.length > 1 && sel.includes(plot.id) ? tab.plots.filter((p) => sel.includes(p.id)).map((p) => p.id) : null; };
  const multiItems = (ids: string[]): MenuItem[] => {
    const n = ids.length, sel = tab.plots.filter((p) => ids.includes(p.id));
    const lines = sel.flatMap((p) => p.signals.map((s) => ({ plotId: p.id, sig: s.sig })));
    return [
      heading(t("ly4SelN", { n })),
      { cmd: "plots-showall", label: t("ly4ShowAllN", { n }), run: () => ids.forEach((id) => actions.resetPlotZoom(id)) },
      { cmd: "plots-style", label: t("ly4StyleN", { n }), run: () => useApp.setState({ styleDialog: { name: t("ly4SelN", { n }), sigs: Array.from(new Set(lines.map((l) => l.sig))), lines } }), disabled: !lines.length },
      { cmd: "plots-legend", label: t("ly4LegendN", { n }), run: () => {}, items: ([["auto", "legendAuto"], ["top", "legendTop"], ["side", "legendSide"], ["off", "legendOff"]] as const)
        .map(([k, key]): MenuItem => ({ cmd: "plots-legend", label: t(key), run: () => actions.updatePlots(ids, { legend: k === "auto" ? undefined : k }) })) },
      { cmd: "plots-move", label: t("ly4MoveTabN", { n }), run: () => {}, items: [
        ...useApp.getState().ws.tabs.map((tb, k) => ({ tb, k })).filter(({ tb }) => tb.id !== tab.id).map(({ tb, k }): MenuItem => ({
          cmd: "plots-move", label: t("toTabArrow", { name: tb.name || `${t("tab")} ${k + 1}` }), run: () => actions.movePlotsToTab(ids, tb.id) })),
        { cmd: "plots-move", label: `+ ${t("plotMoveNewTab")}`, run: () => actions.movePlotsToTab(ids, "new") }] },
      SEP,
      { cmd: "plots-clear", label: t("ly4ClearN", { n }), run: () => actions.clearPlots(ids), disabled: !sel.some((p) => plotHasContent(p) || p.xSignal) },
      { cmd: "plots-remove", label: t("ly4RemoveN", { n }), run: () => actions.removePlots(ids), danger: true },
      SEP,
      { cmd: "plot-rename", label: t("mnOneOnly"), why: t("ly4OneOnly"), disabled: true, run: () => {} },
      SEP,
      { cmd: "plots-selclear", label: t("ly4SelClear"), run: () => useApp.setState({ plotSel: [] }) },
    ];
  };
  const openPlotMenu = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    e.stopPropagation();
    // under the button, its end edge lined up with the button's (the menu keeps itself in the window)
    const rtl = document.documentElement.dir === "rtl";
    const ids = selIds();
    useApp.setState({ menu: { x: rtl ? r.left : r.right - 200, y: r.bottom + 4, items: ids ? multiItems(ids) : plotItems() } });
  };
  /* a right-click in the plot: the moment under the pointer (time-like plots put it on the event) first */
  /* a right-click in the plot: the span (time plots), the moment under the pointer (time-like plots put it on the
     event), a lane's own items, a place on the map - then the plot's menu */
  const onPlotContext = (e: React.MouseEvent) => {
    const ids = selIds();
    if (ids) { openMenu(e, multiItems(ids)); return; }
    const at = (e.nativeEvent as MouseEvent & { svTime?: number }).svTime;
    // no span yet: the ⋯ menu's teaching row is left out here - the moment's "Second cursor here" is that step
    const { svSig, svLane, svView } = e.nativeEvent as MouseEvent & { svSig?: string; svLane?: string; svView?: number };
    const spanAll = onTimeAxis(plot) ? spanMenuItems(plot.id, svSig, at) : [];
    const hasSpan = spanAll.some((x) => x.heading);
    // *Why did this jump here?*: on a line (or a state's lane), at the moment pointed at - the span's own row asks about the span, when the pointer is in it
    const line = svSig ?? svLane;
    const spanItems = hasSpan ? spanAll : [];
    const timeItems: MenuItem[] = typeof at === "number" && Number.isFinite(at) ? [
      heading(t("mnAtHead", { t: momentText(at, lang) })),
      { cmd: "cursor", label: t("ctxCursorHere"), run: () => useApp.setState({ cursor: { ...useApp.getState().cursor, on: true, t1: at, active: 1 } }) },
      { cmd: "dual", label: t("ctxCursor2Here"), run: () => {
        const c = useApp.getState().cursor;
        useApp.setState({ cursor: { ...c, on: true, dual: true, t1: c.t1 ?? at, t2: at, active: 2 } });
      } },
      ...(line && onTimeAxis(plot) && !spanAll.some((x) => x.cmd === "span-why") ? [{ cmd: "span-why", label: `? ${t("whAsk", { name: signalName(runs, line, false) })}`,
        title: t("whAskHint"), run: () => openWhyHere(line, { at, view: svView ?? 0 }) }] : []),
      // NC-5: a note at this moment, whatever the cursors are around (the span's own note is above, by its own name)
      { cmd: "before-after", label: t("baHere"), run: () => beforeAfter({ a: at, b: at }) },
      { cmd: "note", label: t("ctxNoteHere"), run: () => { void actions.addNoteAtCursor(at); } },
      SEP,
    ] : [];
    // a right-click on a state lane: that lane's menu (where it is shown, remove it), named by its signal
    const lane = (e.nativeEvent as MouseEvent & { svLane?: string }).svLane;
    const laneItems: MenuItem[] = lane ? [
      { cmd: "line-lane", label: signalName(runs, lane, false), run: () => {}, items: laneMenuItems(plot.id, lane, true).map((x) => ({ ...x, cmd: "line-lane" })) },
      SEP,
    ] : [];
    // P7: a right-click on the Map's ground: a place there (the drawing put the position on the event)
    const geo = (e.nativeEvent as MouseEvent & { svGeo?: { lat: number; lon: number } }).svGeo;
    const geoItems: MenuItem[] = geo ? [
      { cmd: "placeAdd", label: t("plAddHere"), run: async () => {
        const alt = await placeGround(geo.lat, geo.lon);
        useApp.setState({ placeEdit: { plotId: plot.id, place: { kind: "point", lat: geo.lat, lon: geo.lon, ...(alt !== undefined ? { alt } : {}) } } });
      } },
      SEP,
    ] : [];
    openMenu(e, [...spanItems, ...geoItems, ...laneItems, ...timeItems, ...plotItems(false)]);
  };
  // H: where a line of the plot makes a step (or it is asked for by name: Ctrl+K)
  const modes: [PlotMode, string][] = [["time", t("modeTime")], ["xy", "X-Y"], ["xyz", t("modeXyz")], ["geo", t("modeGeo")], ["att", t("modeAtt")], ["fft", "FFT"], ["hist", t("modeHist")], ["contour", t("modeContour")], ...(stepWanted ? [["step", t("modeStep")] as [PlotMode, string]] : []), ["spec", t("modeSpec")], ["env", t("modeEnv")], ["video", t("modeVideo")],
    // occ is made from the Investigate panel (it needs a condition): listed only on such a plot
    ...(plot.occ ? [["occ", t("modeOcc")] as [PlotMode, string]] : [])];
  /* T49 item 9: the plot type is one button with its name (a menu of the types), not nine buttons on
     every plot - the header keeps room for the legend and the type's own settings */
  // one Map; "3D" alone is XYZ, three signals on plain axes
  const modeShown = mode === "3d" ? "geo" : mode;
  const openModeMenu = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    e.stopPropagation();
    const rtl = document.documentElement.dir === "rtl";
    useApp.setState({ menu: { x: rtl ? r.right - 160 : r.left, y: r.bottom + 4,
      items: modes.map(([m, label]) => ({ label, checked: modeShown === m,
        run: () => { if (m !== modeShown) actions.setPlotMode(plot.id, m); } })) } });
  };
  const allSignals = runs.flatMap((r) => r.signals.map((s) => ({ id: s.id, label: r.format === "derived" ? `ƒ ${signalName(runs, s.id)}` : s.name, group: r.format === "derived" ? undefined : r.name })));

  // T20: dropping on a plot's right or bottom edge splits it (a new plot there with the signal)
  const edgeOf = (e: React.DragEvent): "right" | "bottom" | null => {
    const r = sectionRef.current?.getBoundingClientRect();
    if (!r) return null;
    const rtl = document.documentElement.dir === "rtl";
    const fromEnd = rtl ? e.clientX - r.left : r.right - e.clientX;
    if (fromEnd < Math.min(48, r.width * 0.15)) return "right";
    if (r.bottom - e.clientY < Math.min(40, r.height * 0.15)) return "bottom";
    return null;
  };
  const onDrop = (e: React.DragEvent, target: "x" | "y" | "right" | "bottom", beforeSig: string | null = null) => {
    setDragOver(null);
    const chip = e.dataTransfer.getData(CHIP_MIME);
    if (chip) {
      e.preventDefault(); e.stopPropagation();
      const { plotId, sig } = JSON.parse(chip);
      if (target === "right" || target === "bottom") actions.splitPlot(plot.id, sig, target, e.ctrlKey || e.altKey ? undefined : plotId);
      else if (target === "x") actions.setAsX(plot.id, sig);
      else actions.dropSignal(plotId, sig, plot.id, beforeSig, e.ctrlKey || e.altKey);
      return;
    }
    const sig = e.dataTransfer.getData(SIGNAL_MIME);
    if (!sig) return;
    e.preventDefault();
    e.stopPropagation();
    if (target === "x") actions.updatePlot(plot.id, { xSignal: sig });
    else if (target === "right" || target === "bottom") actions.splitPlot(plot.id, sig, target);
    else actions.addSignalLinked(sig, plot.id);
  };

  /* the legend: above the plot while it fits in two rows, else a column beside it (owner, 2026-11-03:
     40 signals filled the plot with names). The estimate counts a value's place in every chip, so
     moving the pointer never switches it. */
  const secSize = useSize(sectionRef);
  const valuesOn = cursor.on || (!!hover && mode === "time");
  const valW = useRef<Record<string, number>>({});
  const [legendQ, setLegendQ] = useState("");
  const sideW = Math.max(120, Math.min(plot.legendW ?? 240, Math.max(140, secSize.w * 0.5)));
  const legendAt: "top" | "side" | "off" = legendPref !== "auto" ? legendPref : (() => {
    if (!plot.signals.length || !secSize.w) return "top";
    const room = 2 * secSize.w - 200;            // the first row beside the title and the type, the second whole
    const need = plot.signals.reduce((a, ps) => a + (ps.label || signalName(runs, ps.sig)).length * 6.5 + 40 + 80 + (dual ? 90 : 0), 0);          // (with two cursors a chip carries their difference too)
    // a narrow pane too, when it is short: the chips of many signals would leave no room for the curve - but never
    // beside a curve that would be left narrower than 200 px (UAT: a 2×3 grid with the Inspector open drew 40 px)
    // UAT: a short plot (five in a column) whose chips take a second row kept 49 px - no curve at all: beside it then
    const rows = need > secSize.w - 200 ? 2 : 1;
    const tooShort = secSize.h - 34 - rows * 26 < 90;
    // (three plots at 1024 x 700: above it nothing at all was left to draw in - a narrow curve is better than none)
    if (rows > 1 && secSize.h - 34 - rows * 26 < 40 && secSize.w - sideW >= 140) return "side";
    return (need > room && (secSize.w > 380 || secSize.h < 260) || tooShort && rows > 1) && secSize.w - sideW >= 200 ? "side" : "top";
  })();
  const startResize = (e: React.MouseEvent) => {
    e.preventDefault(); e.stopPropagation();
    const x0 = e.clientX, w0 = sideW, rtl = document.documentElement.dir === "rtl";
    let w = w0;
    const move = (ev: MouseEvent) => {
      w = Math.round(Math.max(120, Math.min(secSize.w * 0.6, w0 + (rtl ? ev.clientX - x0 : x0 - ev.clientX))));
      const el = sectionRef.current?.querySelector<HTMLElement>(".legend-side");
      if (el) el.style.width = `${w}px`;
    };
    const up = () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); actions.updatePlot(plot.id, { legendW: w }); };
    window.addEventListener("mousemove", move); window.addEventListener("mouseup", up);
  };
  // while the pointer is in the plot the header never gets lower (a value that needs a second line
  // grows it once, then it stays until the pointer leaves) - no more jumping up and down
  const headRef = useRef<HTMLElement>(null);
  const [inPlot, setInPlot] = useState(false);
  const headMin = useRef(0);
  // UAT: ... but a legend that moved beside the plot, or lines added / removed, start it afresh (the cursor kept an 80 px
  // header with nothing in its first row after the legend went to the side)
  const headKey = `${legendAt}|${plot.signals.length}`;
  const lastHeadKey = useRef(headKey);
  useLayoutEffect(() => {
    const h = headRef.current;
    if (!h) return;
    if (lastHeadKey.current !== headKey) { lastHeadKey.current = headKey; headMin.current = 0; h.style.minHeight = ""; }
    if (!inPlot && !cursor.on) { headMin.current = 0; h.style.minHeight = ""; return; }
    headMin.current = Math.max(headMin.current, h.offsetHeight);
    h.style.minHeight = `${headMin.current}px`;
  });
  /* F2: the statistics of the visible window (/api/stats/window), asked again when the view settles */
  const xView = useApp((s) => (winOn ? s.xViews[plot.id] : undefined));
  const dataVersion = useApp((s) => s.dataVersion);
  const [winStats, setWinStats] = useState<Record<string, { min: number; max: number; mean: number }>>({});
  const winKey = winOn && xView ? `${xView[0]}|${xView[1]}|${plot.signals.map((s) => `${s.sig}:${s.tOffset ?? 0}`).join(",")}|${dataVersion}` : "";
  useEffect(() => {
    if (!winKey || !xView) { setWinStats({}); return; }
    let gone = false;
    const h = window.setTimeout(() => {
      // a line moved in time (its own offset) is read over its own stretch of the shown window
      const groups = new Map<number, string[]>();
      plot.signals.filter((s) => !s.state).forEach((s) => { const o = s.tOffset ?? 0; groups.set(o, [...(groups.get(o) ?? []), s.sig]); });
      Promise.all(Array.from(groups, ([o, ids]) => latest(`win:${plot.id}:${o}`, () => api.windowStats(ids, xView[0] - o, xView[1] - o))))
        .then((rs) => { if (!gone) setWinStats(Object.assign({}, ...rs.map((r) => r.stats))); })
        .catch(() => { if (!gone) setWinStats({}); });
    }, 150);
    return () => { gone = true; window.clearTimeout(h); };
  }, [winKey]);          // eslint-disable-line react-hooks/exhaustive-deps

  /* one entry of the legend: a chip above the plot, or a row of the column beside it */
  const entry = (s: Plot["signals"][number], side: boolean) => {
            const inMulti = multi.some((m) => m.plotId === plot.id && m.sig === s.sig);
            const sel = (selected?.plotId === plot.id && selected.sig === s.sig) || inMulti;
            const tagged = showFileTags(runs);
            const raw = cvals[s.sig]?.[0];
            let val: string | null = null;
            const unit = plotSignalUnit(runs, s);          // FI 12: a scaled signal in its new unit
            let hv = false;
            let vu: string | null = null;              // B2: the value's unit, after it in its own muted span
            if (mode === "fft") {
              const pk = peaks[s.sig];
              val = Number.isFinite(pk?.f) ? `${fmtNum(pk.f, lang, 4)} Hz${pk.a === null ? "" : ` · ${fmtNum(pk.a * Math.abs(s.scale), lang, 4)}`}` : null;
            }
            if (mode === "hist") val = histStats[s.sig] || null;
            const labels = labelsOf(runs, s.sig);
            const plain = s.scale === 1 && s.offset === 0;
            const shownName = s.label || signalName(runs, s.sig);
            // the unit once: a name that already ends in [deg] does not repeat it after the value
            const u = unit && shownName.includes(`[${unit}]`) ? null : unit;
            if (mode === "fft" || mode === "occ" || mode === "hist" || mode === "contour") { /* peak / spread above; occ, hist, contour: no time axis */ }
            else if (cursor.on && raw !== undefined && raw !== null) {
              const lt = plain && labelText(labels, raw);
              val = lt || fmtNum(raw * s.scale + s.offset, lang); vu = lt ? null : u;
            }
            else if (hover && mode === "time" && hover.vals[s.sig] !== null && hover.vals[s.sig] !== undefined) {
              const hvv = hover.vals[s.sig] as number;     // already scaled
              const lt = plain && labelText(labels, hvv);
              val = lt || fmtNum(hvv, lang); vu = lt ? null : u; hv = true;
            }
            // while values are shown every entry keeps a place for one, as wide as the widest it had:
            // a value that grows or comes and goes no longer moves the legend (owner, 2026-11-03)
            const showing = valuesOn && mode !== "fft" && mode !== "occ" && mode !== "hist" && mode !== "contour";
            const wkey = `${s.sig}|${s.scale}|${s.offset}`;
            if (val && showing) valW.current[wkey] = Math.max(valW.current[wkey] ?? 0, val.length);
            const slot = showing ? valW.current[wkey] ?? 0 : 0;
            if (showing && !val) { val = "—"; hv = !cursor.on; vu = labels ? null : u; }   // the unit keeps its place too
            // R2: with two cursors, how much the line changed between them (cursor 2 - cursor 1) - read at a
            // glance in the chip, as on a scope; a state's labels have no difference
            const raw2 = cvals[s.sig]?.[1];
            let dlt: string | null = null;
            if (dual && mode === "time" && !labels && raw !== undefined && raw !== null && raw2 !== undefined && raw2 !== null) {
              const d = (raw2 - raw) * s.scale;
              dlt = withUnit(`${d > 0 ? "+" : d < 0 ? "−" : "±"}${fmtNum(Math.abs(d), lang)}`, u);
              valW.current[`${wkey}|d`] = Math.max(valW.current[`${wkey}|d`] ?? 0, dlt.length);
            }
            // T46: with several files the chip shows the file's tag (in its colour) instead of the
            // long " · file.csv" - the part that told files apart was cut off; the tooltip has it all
            const tags = tagged && fileMarks(runs, s.sig).some((m) => m.tag);
            const run = runs.find((r) => r.id === s.sig.split("/")[0]), from = runs.find((r) => r.id === (homeRecording(runs, s.sig) ?? run?.id));
            // lecturer review 3.9: the same signal from several files (six students' Pos) - the tag's letter alone
            // makes the reader look the file up; the chip says the file's short name beside it
            const bare = (x: string) => signalName(runs, x, false);
            const fileShort = tags && from && from.format !== "derived" && !s.label && plot.signals.some((o) => o.sig !== s.sig && bare(o.sig) === bare(s.sig))
              // UAT: a file joined into a recording says the recording's name ("gusty", not "gusty_6dof")
              ? shortFileName((runs.find((g) => g.format === "group" && g.group?.members.includes(from.id)) ?? from).name) : null;
            return (
              <span key={s.sig} className={`${side ? "lrow" : "chip"}${sel ? " sel" : ""}${isHiddenRec(runs, hiddenRecs, s.sig) ? " rec-hidden" : ""}`} role={side ? "listitem" : "button"} tabIndex={0} draggable
                onMouseEnter={() => useApp.setState({ legendFocus: { plotId: plot.id, sig: s.sig } })}
                onMouseLeave={() => { if (useApp.getState().legendFocus?.plotId === plot.id) useApp.setState({ legendFocus: null }); }}
                title={`${s.label || signalName(runs, s.sig)}${run && run.format !== "derived" && run.path ? `\n${run.path}` : ""}${run?.format === "derived" ? `\n${madeTip(runs, s.sig, lang)}\n${gridNote(s.sig, runs, lang)}`.trimEnd() : ""}\n\n${t("chipHint")}`}
                onDragStart={(e) => { e.dataTransfer.setData(CHIP_MIME, JSON.stringify({ plotId: plot.id, sig: s.sig })); e.dataTransfer.effectAllowed = "copyMove"; }}
                onDragOver={(e) => { if (e.dataTransfer.types.includes(CHIP_MIME)) { e.preventDefault(); e.stopPropagation(); } }}
                onDrop={(e) => onDrop(e, "y", s.sig)}
                onContextMenu={(e) => chipMenu(e, s.sig)}
                onClick={(e) => {
                  const me = { plotId: plot.id, sig: s.sig };
                  if (e.ctrlKey || e.metaKey) {      // multi-select for batch editing
                    const st = useApp.getState();
                    const base = st.multi.length ? st.multi : st.selected ? [st.selected] : [];
                    const next = inMulti || (st.selected?.plotId === me.plotId && st.selected.sig === me.sig && !st.multi.length)
                      ? base.filter((m) => !(m.plotId === me.plotId && m.sig === me.sig)) : [...base, me];
                    useApp.setState({ multi: next, selected: next.length === 1 ? next[0] : st.selected, inspectorOpen: true });
                  } else useApp.setState({ selected: me, multi: [], inspectorOpen: true });
                }}
                onKeyDown={(e) => { if (e.key === "Delete") actions.removeSignal(plot.id, s.sig); }}>
                {(() => { const lk = mode === "time" ? lineLook(s, setpoints) : { dashed: false, faded: false, style: "solid" as const };   // U4: the line as drawn
                  return <span className={`sw${lk.dashed ? ` dashed ls-${lk.style}` : ""}`} style={lk.dashed ? { color: ink(s.color, theme), opacity: lk.faded ? 0.75 : 1 } : { background: ink(s.color, theme) }} />; })()}
                {(() => { const tf = run?.signals.find((x) => x.id === s.sig)?.transform;      // MR9; IV1: a made signal's steps too
                  return tf && <span className="tf-badge chip-fx" title={fxTitle(tf)}>ƒ</span>; })()}
                <FileTag runs={runs} sig={s.sig} /><MadeMark runs={runs} sig={s.sig} />
                {/* NC-7: with values, a delta or the window's statistics beside it the name keeps up to 14 letters - which line
                    it is comes before a number about it ("Fl…", "Temp o…", and with the statistics on no name at all) */}
                {(() => { const nm = s.label || nameDrawn(runs, s, signalName(runs, s.sig, !tags)); return <span className="nm" style={side ? undefined : nm.length <= 14 ? { flex: "none" } : { minWidth: "7.5em" }}><Named name={nm} /></span>; })()}
                {fileShort && <bdi className="chip-file" dir="ltr">{fileShort}</bdi>}
                {run?.format === "derived" && <TrustBadge compact q={run.signals.find((x) => x.id === s.sig)?.quality} />}
                {s.state && mode === "time" && <span className="tag">{t("stateTag")}</span>}
                {s.axis === "right" && !s.state && mode === "time" && <span className="tag" title={t("toLeftAxis")}>{t("rightAxisTag")}</span>}
                {val && <span className={`val${hv ? " hov" : ""}`} style={slot ? { minWidth: `${slot}ch` } : undefined} title={mode === "fft" ? t(peaks[s.sig]?.a === null ? "peak" : "fftPeakHint") : mode === "hist" ? t("histStatsHint") : hv ? t("hoverValue") : undefined}>{val}</span>}
                {val && showing && <span className="u">{vu ?? ""}</span>}
                {winOn && winStats[s.sig] && !s.state && (() => {
                  const w = winStats[s.sig], f = (v: number) => fmtNum(v * s.scale + s.offset, lang, 4);
                  const [lo, hi] = s.scale < 0 ? [w.max, w.min] : [w.min, w.max];
                  return <span className="wstat" title={t("winStatsHint")}>{t("winMin")} <b>{f(lo)}</b> · {t("winMean")} <b>{f(w.mean)}</b> · {t("winMax")} <b>{f(hi)}</b></span>;
                })()}
                {/* WC: its room counts "Δ " and the padding (the delta ran over the unit beside it); a width, not a minimum,
                    so in a narrow plot it gives way before the name does (index.css .chip .dlt) */}
                {dlt && <span className="dlt" style={{ width: `calc(${valW.current[`${wkey}|d`] + 2}ch + 8px)` }} title={t("deltaHint")}>Δ {dlt}</span>}
                {/* DS2 / FX2: the chip's menu without knowing the right-click - its room always kept, faint on the active
                    plot, whole on hover / focus / selection (index.css); Tab reaches it, Enter or Space opens the menu */}
                <span className="chip-more" role="button" tabIndex={0} aria-haspopup="menu" aria-label={t("chipMore", { name: shownName })} title={t("chipMore", { name: shownName })}
                  onClick={(e) => chipMenu(e, s.sig)} onMouseDown={(e) => e.stopPropagation()}
                  onKeyDown={(e) => {
                    if (e.key !== "Enter" && e.key !== " ") return;
                    e.preventDefault(); e.stopPropagation();
                    const r = e.currentTarget.getBoundingClientRect();
                    useApp.setState({ menu: { x: r.left, y: r.bottom + 2, items: lineMenuItems(plot.id, s.sig) } });
                  }}><span className="caret-mark" aria-hidden="true" /></span>
                <span className="rm" role="button" aria-label={t("removeSigNamed", { name: shownName })} title={t("removeSigNamed", { name: shownName })}
                  // US-1: in a plot that is not the active one the press makes it active and the chips are drawn anew
                  // under the pointer, so the click never arrived - the press itself removes there
                  onMouseDown={(e) => { if (e.button === 0 && !active) { e.preventDefault(); actions.removeSignal(plot.id, s.sig); } }}
                  onClick={(e) => { e.stopPropagation(); actions.removeSignal(plot.id, s.sig); }}><Icon.X width={11} height={11} /></span>
              </span>
            );
            };
  const title = plot.title || t("plotTitle", { n: index + 1 });
  // KB-1: PgDn / PgUp / 1-9 move the active plot - the keyboard's focus goes with it when it was on a plot
  useEffect(() => {
    const at = document.activeElement;
    if (active && at instanceof HTMLElement && at !== sectionRef.current && at.classList.contains("plot")) sectionRef.current?.focus({ preventScroll: true });
  }, [active]);
  // FR1: a plot with one line says its name once - in the chip; a title that only repeats it (or the bare
  // "Plot n") is left out. A title the user gave stays. Rename from the plot's menu while it is hidden.
  const lone = plot.signals.length === 1 && legendAt === "top" ? plot.signals[0] : null;
  // LEAP C: under the answer's headline the head is the signals' names alone (the rest is in its ⋯ menu, and back with the marks off)
  const quietHead = !!plot.answer && mode === "time";
  const titleShown = quietHead ? !!plot.title : !lone || (!!plot.title && plot.title !== (lone.label || signalName(runs, lone.sig)) && plot.title !== signalName(runs, lone.sig, false));
  const nLines = plot.signals.length;
  const metaText = !quietHead && nLines >= 2 && mode !== "geo" && mode !== "3d"
    // UAT: a legend beside the plot (or hidden) says the count on its own button - not twice in one head
    ? [legendAt === "top" ? t("plotMetaLines", { n: nLines }) : "", mode === "time" && plot.signals.some((s) => s.axis === "right" && !s.state) ? t("plotMetaTwoY") : ""].filter(Boolean).join(" · ")
    : "";

  return (
    <section
      ref={sectionRef}
      // KB-1: the active plot is a focus stop, so the keys have a home (Tab reaches it; a click on any plot takes it)
      tabIndex={active ? 0 : -1} {...{ "aria-description": t("plotKeysDesc", { n: index + 1, of: tab.plots.length }) }}
      data-plot={plot.id} data-merge-hint={moveOver === "merge" ? t("plotMergeDrop") : moveOver === "copy" ? t("plotCopyDrop") : undefined}
      className={`plot${active ? " active" : ""}${plotSel.includes(plot.id) ? " multi-sel" : ""}${dragOver ? " dragover" : ""}${moveOver ? " move-target" : ""}${moveOver === "merge" || moveOver === "copy" ? " merge-target" : ""}${dragOver === "right" || dragOver === "bottom" ? ` split-${dragOver}` : ""}`}
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes(PLOT_MIME)) { e.preventDefault(); e.dataTransfer.dropEffect = e.shiftKey || e.ctrlKey ? "copy" : "move"; setMoveOver(e.ctrlKey ? "copy" : e.shiftKey ? "merge" : true); return; }
        if (e.dataTransfer.types.includes(SIGNAL_MIME) || e.dataTransfer.types.includes(CHIP_MIME)) { e.preventDefault(); setDragOver(edgeOf(e) ?? "y"); } }}
      onDragLeave={() => { setDragOver(null); setMoveOver(false); }}
      onDrop={(e) => {
        const from = e.dataTransfer.getData(PLOT_MIME);
        const fromId = e.dataTransfer.getData(PLOT_ID_MIME);
        // L10: Shift - its lines join this plot; a plot from another tab - it moves into this cell when empty
        // owner, 2026-11-18: Ctrl - a full copy of it into this plot (the dragged one stays)
        if (from !== "" && e.ctrlKey && fromId && fromId !== plot.id) { e.preventDefault(); setMoveOver(false); actions.copyPlotInto(fromId, plot.id); return; }
        if (from !== "" && e.shiftKey && fromId && fromId !== plot.id) { e.preventDefault(); setMoveOver(false); actions.mergePlotInto(fromId, plot.id); return; }
        if (fromId && !tab.plots.some((p) => p.id === fromId)) { e.preventDefault(); setMoveOver(false); actions.movePlotToTab(fromId, tab.id, index, e.ctrlKey); return; }
        if (from !== "") { e.preventDefault(); setMoveOver(false); actions.swapPlots(Number(from), index); return; }
        onDrop(e, edgeOf(e) ?? "y");
      }}
      onMouseDown={(e) => {
        // LY4: a plain click in a plot lets the plot selection go (a click with Ctrl / Shift on a header makes it) -
        // not the ⋯ button, whose menu then acts on the selected plots
        if (e.button === 0 && !e.ctrlKey && !e.metaKey && !e.shiftKey && useApp.getState().plotSel.length
          && !(e.target as HTMLElement).closest(".plot-more")) useApp.setState({ plotSel: [] });
        actions.setActivePlot(index);
      }}
      onMouseEnter={() => setInPlot(true)} onMouseLeave={() => setInPlot(false)}
      aria-label={title} style={cell} data-span={(plot.rowSpan ?? 1) > 1 || (plot.colSpan ?? 1) > 1 ? `${plot.rowSpan ?? 1}x${plot.colSpan ?? 1}` : undefined}
    >
      {/* LY4: a double-click on the header's empty part maximises this plot and again brings the layout back - the M /
          *One plot at a time* switch, not a second one; never on a chip, a button, a picker or the grip */}
      <header className="plot-head" ref={headRef} title={t("ly4SelHint")} onMouseDown={(e) => {
        // LY4: Ctrl+click (Shift+click: a range) on a header selects several plots - never on a chip (Ctrl+click there
        // selects lines), a button or a picker
        if (e.button !== 0 || !(e.ctrlKey || e.metaKey || e.shiftKey)) return;
        if ((e.target as HTMLElement).closest("button, input, select, textarea, label, a, [role=button], [role=listitem], .chip, .xpick, .plot-grip, .legend-side")) return;
        e.preventDefault();
        const st = useApp.getState();
        const order = gridCells(tab).cells.map((x) => tab.plots[x.i].id);
        useApp.setState({ plotSel: nextPlotSel(st.plotSel, order, tab.plots[tab.active]?.id, plot.id, e.shiftKey ? "shift" : "ctrl") });
      }} onDoubleClick={(e) => {
        if ((e.target as HTMLElement).closest("button, input, select, textarea, label, a, [role=button], [role=listitem], .chip, .xpick, .plot-grip, .legend-side")) return;
        actions.setActivePlot(index);
        useApp.setState({ soloPlot: !useApp.getState().soloPlot });
      }}>
        {/* L10: also with one plot in the tab - it can go to another tab */}
        {!(quietHead && tab.plots.length < 2) && <span className="plot-grip" draggable role="button" tabIndex={-1} aria-label={t("plotMoveGrip")} title={`${t("plotMoveGrip")} · ${t("plotMoveHint")}`}
          onDragStart={(e) => { e.dataTransfer.setData(PLOT_MIME, String(index)); e.dataTransfer.setData(PLOT_ID_MIME, plot.id); e.dataTransfer.effectAllowed = "copyMove"; useApp.setState({ plotDrag: plot.id });
            if (plotHasContent(plot)) dragOutStart(e, tab, plot); }}                 // CP5: out of the window too
          onDragEnd={(e) => { useApp.setState({ plotDrag: null }); if (plotHasContent(plot)) dragOutEnd(e, tab, plot); }}>⠿</span>}
        {editingTitle ? (
          <input className="plot-title" autoFocus defaultValue={plot.title} placeholder={title}
            onBlur={(e) => { actions.renamePlot(plot.id, e.target.value.trim()); setEditingTitle(false); }}
            onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") setEditingTitle(false); }} />
        ) : titleShown && (
          <button className="plot-title" onDoubleClick={() => setEditingTitle(true)} title={plot.hint ? `${title}\n${plot.hint}` : title}>{title}</button>
        )}
        {/* B1: the card's meta - how many lines and whether a second value axis is used (muted) */}
        {metaText && <span className="plot-meta">{metaText}</span>}
        {!quietHead && <button className={`mode-btn${mode === "time" ? " is-time" : ""}`} aria-haspopup="menu" aria-label={`${t("plotMode")}: ${modes.find(([m]) => m === modeShown)?.[1] ?? mode}`}
          title={t("plotMode")} onClick={openModeMenu}>
          {modes.find(([m]) => m === modeShown)?.[1] ?? mode}<Icon.Chevron width={12} height={12} />
        </button>}
        {(mode === "xy" || (mode === "geo" && !geoPicksHidden)) && (
          <span className={`xpick${dragOver === "x" ? " over" : ""}`}
            onDragOver={(e) => { if (e.dataTransfer.types.includes(SIGNAL_MIME) || e.dataTransfer.types.includes(CHIP_MIME)) { e.preventDefault(); e.stopPropagation(); setDragOver("x"); } }}
            onDrop={(e) => onDrop(e, "x")}>
            <label>{mode === "geo" ? t("geoLon") : "X"}</label>
            <SignalPicker compact value={plot.xSignal ?? null} options={allSignals} ariaLabel={mode === "geo" ? t("geoLon") : t("xSignal")}
              onChange={(id) => actions.updatePlot(plot.id, { xSignal: id })} />
            {mode === "geo" && <>
              <label>{t("geoLat")}</label>
              <SignalPicker compact value={plot.signals[0]?.sig ?? null} options={allSignals} ariaLabel={t("geoLat")}
                onChange={(id) => actions.setGeoLat(plot.id, id)} />
            </>}
            {/* the alignment matters only once there is a line to align (26.U3) */}
            {(mode === "xy" || (plot.xSignal && plot.signals[0])) && <select value={plot.xyAlign ?? "linear"} onChange={(e) => actions.updatePlot(plot.id, { xyAlign: e.target.value as "linear" | "nearest" })} aria-label={t("alignment")} title={t("alignment")}>
              <option value="linear">{t("alignLinear")}</option>
              <option value="nearest">{t("alignNearest")}</option>
            </select>}
          </span>
        )}
        {mode === "fft" && plot.frf && (
          <span className="xpick">
            {/* ANC C5: which part of the frequency response; "spectrum" goes back to the plain spectrum of the signal */}
            <select className="frf-part" value={plot.frf.part} aria-label={t("ancFrfPart")} title={t("ancFrfPartHint", { a: signalName(runs, plot.frf.a) })}
              onChange={(e) => { const v = e.target.value; actions.updatePlot(plot.id, { frf: v === "spec" ? undefined : { ...plot.frf!, part: v as "gain" | "phase" | "coh" } }); }}>
              <option value="gain">{t("ancFrfGain")}</option><option value="phase">{t("ancFrfPhase")}</option>
              <option value="coh">{t("ancFrfCoh")}</option><option value="spec">{t("ancFrfSpectrum")}</option>
            </select>
          </span>
        )}
        {mode === "fft" && !plot.frf && (
          <span className="xpick">
            <select value={plot.fftMethod ?? "fft"} onChange={(e) => actions.updatePlot(plot.id, { fftMethod: e.target.value as Plot["fftMethod"] })} aria-label={t("fftMethod")} title={t("fftMethodHint")}>
              <option value="fft">FFT</option><option value="welch">{t("fftWelch")}</option>
            </select>
            <select value={plot.fftWindow ?? "hanning"} onChange={(e) => actions.updatePlot(plot.id, { fftWindow: e.target.value as Plot["fftWindow"] })} aria-label={t("fftWindow")} title={t("fftWindow")}>
              <option value="hanning">Hann</option><option value="hamming">Hamming</option>
              <option value="blackman">Blackman</option><option value="none">{t("noWindow")}</option>
            </select>
            <button className="btn" aria-pressed={plot.fftLog ?? true} onClick={() => actions.updatePlot(plot.id, { fftLog: !(plot.fftLog ?? true) })}>{t("logScale")}</button>
            <button className="btn" aria-pressed={!!plot.fftFilters} title={t("fftFiltersTitle")}
              onClick={() => actions.updatePlot(plot.id, { fftFilters: !plot.fftFilters })}>{t("fftFilters")}</button>
            <OrderPicker plot={plot} />
          </span>
        )}
        {mode === "hist" && (
          <span className="xpick">
            <select className="hist-bins" value={plot.histBins ?? 0} onChange={(e) => actions.updatePlot(plot.id, { histBins: Number(e.target.value) || undefined })}
              aria-label={t("histBins")} title={t("histBinsHint")}>
              <option value={0}>{t("histBinsAuto")}</option>
              {[10, 20, 50, 100, 200].map((n) => <option key={n} value={n}>{t("histBinsN", { n })}</option>)}
            </select>
            <button className="btn sm hist-pct" aria-pressed={plot.histNorm === "pct"} title={t("histPctHint")}
              onClick={() => actions.updatePlot(plot.id, { histNorm: plot.histNorm === "pct" ? undefined : "pct" })}>%</button>
          </span>
        )}
        {mode === "contour" && (
          <span className="xpick">
            <ContourLevels value={plot.contourLevels ?? 10} onChange={(n) => actions.updatePlot(plot.id, { contourLevels: n })} />
            <select value={plot.xyAlign ?? "linear"} onChange={(e) => actions.updatePlot(plot.id, { xyAlign: e.target.value as "linear" | "nearest" })} aria-label={t("alignment")} title={t("alignment")}>
              <option value="linear">{t("alignLinear")}</option>
              <option value="nearest">{t("alignNearest")}</option>
            </select>
          </span>
        )}
        {mode === "xyz" && (
          <span className="xpick">
            <button className="btn sm" aria-pressed={plot.xyzEqual !== false} title={t("xyzEqualHint")}
              onClick={() => actions.updatePlot(plot.id, { xyzEqual: plot.xyzEqual === false })}>{t("xyzEqual")}</button>
            <button className="btn sm" aria-pressed={!!plot.xyzFlipZ} title={t("xyzFlipZHint")}
              onClick={() => actions.updatePlot(plot.id, { xyzFlipZ: !plot.xyzFlipZ })}>{t("xyzFlipZ")}</button>
            <button className="btn sm obj-add" disabled={plot.signals.length < 3} title={t("placeHint")}
              onClick={() => useApp.setState({ placeDialog: plot.id })}>{t("placeBtn")}</button>
          </span>
        )}
        {(mode === "geo" || mode === "3d" || mode === "att") && (
          <span className="xpick">
            {/* objects: things that move, drawn at the timeline's time */}
            <button className="btn sm obj-add" onClick={() => useApp.setState({ objectDialog: { plotId: plot.id } })} title={t("objAddHint")}>
              + {t("objAdd")}</button>
            <AllFilesObjects plot={plot} />
            {mode === "att" && <UseMapObjects plot={plot} />}
          </span>
        )}
        {(mode === "geo" || mode === "3d" || mode === "att") && (plot.objects?.length ?? 0) > 0 && (() => { const pair = pairOf(plot); return (
          <span className="obj-chips" role="list" aria-label={t("objects")} data-no-position={noPos.length || undefined}>
            {plot.objects!.filter((o) => !isFoldedFall(o)).map((o) => (
              <span key={o.id} className={`obj-chip${o.hidden ? " hidden" : ""}${pair.primary === o.id ? " primary" : pair.secondary === o.id ? " secondary" : ""}`} role="listitem"
                onContextMenu={(e) => openMenu(e, [
                  { cmd: "obj-primary", label: t("relSetPrimary"), checked: pair.primary === o.id, run: () => actions.setObjectPair(plot.id, o.id, o.id === pair.secondary ? pair.primary : pair.secondary) },
                  ...(plot.objects!.length > 1 ? [{ cmd: "obj-secondary", label: t("relSetSecondary"), checked: pair.secondary === o.id, disabled: pair.primary === o.id,
                    run: () => actions.setObjectPair(plot.id, pair.primary, o.id) }] : []),
                  ...(pair.primary && pair.primary !== o.id ? [{ cmd: "obj-errors", label: t("relErrors"), run: () => { const P = plot.objects!.find((x) => x.id === pair.primary); if (P) void errorSignals(P, o, plot.objects!); } },
                    { cmd: "cmpobjects", label: t("relCompareWith"), run: () => { const P = plot.objects!.find((x) => x.id === pair.primary); if (P) void compareObjects(P, plot.objects!, "ned", o); } }] : []),
                  { cmd: "obj-follow", label: t("objFollow"), checked: plot.followObject === o.id, run: () => actions.updatePlot(plot.id, { followObject: plot.followObject === o.id ? null : o.id }) },
                  ...(pair.secondary && (o.id === pair.primary || o.id === pair.secondary) ? [{ cmd: "map-relation", label: t("relPanel"), checked: !plot.relHidden, run: () => actions.updatePlot(plot.id, { relHidden: plot.relHidden ? undefined : true }) }] : []),
                  { cmd: "obj-edit", label: t("objEdit"), run: () => useApp.setState({ objectDialog: { plotId: plot.id, objectId: o.id } }) },
                  // P7: a place where it is at the cursor
                  { cmd: "obj-mark", label: t("plMark"), disabled: !mapObjectAt.get(plot.id)?.(o.id), run: () => {
                    const at = mapObjectAt.get(plot.id)?.(o.id);
                    const c = useApp.getState().cursor;
                    if (at) useApp.setState({ placeEdit: { plotId: plot.id, place: { kind: "point", lat: at.lat, lon: at.lon, ...(at.alt !== null ? { alt: at.alt } : {}), color: o.color,
                      name: c.on && c.t1 !== null ? `${o.name} @ ${momentFull(c.t1, lang)}` : o.name } } });
                  } },
                ])}
                title={pair.primary === o.id ? t("relRingTip_primary") : pair.secondary === o.id ? t("relRingTip_secondary") : undefined}>
                {(pair.primary === o.id || pair.secondary === o.id) && <PairIcon kind={pair.primary === o.id ? "primary" : "secondary"} />}
                <button className={`iconbtn sm obj-eye${o.hidden ? "" : " on"}`} aria-pressed={!o.hidden}
                  title={`${t(o.hidden ? "objShowOnMap" : "objHideOnMap")} · ${t("objOnlyThisHint")}`} aria-label={`${t(o.hidden ? "objShowOnMap" : "objHideOnMap")}: ${o.name}`}
                  onClick={(e) => actions.toggleObjectHidden(plot.id, o.id, e.altKey)}>{o.hidden ? "◌" : "◉"}</button>
                <button className="obj-chip-main" onClick={() => useApp.setState({ objectDialog: { plotId: plot.id, objectId: o.id } })} title={o.id.includes("-fall-") ? `${t("fallTip")}\n${t("objEdit")}` : t("objEdit")}>
                  {o.aim ? <span className="obj-aim" aria-hidden="true" style={{ color: o.color }}>{AIM_MARK[o.aim]}</span>
                    : <img src={iconSvg(shownKind(o, useApp.getState().runs), o.color)} alt="" width={16} height={16} />}{o.name}
                </button>
                {noPos.includes(o.id) && <span className="obj-no-position" title={t("objNoPositionWhy")}>{t("objNoPositionChip")}</span>}
                {!o.aim && <AngleGuessBadge o={o} />}
                {!o.aim && <AttitudeSourceBadge o={o} all={plot.objects!} />}
                {/* (chosen in the bar's On the object, or by the menu: here only while it is on) */}
                {plot.followObject === o.id && <button className={`iconbtn sm${plot.followObject === o.id ? " on" : ""}`} aria-pressed={plot.followObject === o.id}
                  title={t("objFollow")} aria-label={`${t("objFollow")}: ${o.name}`}
                  onClick={() => actions.updatePlot(plot.id, { followObject: plot.followObject === o.id ? null : o.id })}>
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="12" cy="12" r="7" /><circle cx="12" cy="12" r="2" fill="currentColor" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></svg>
                </button>}
                <button className="iconbtn sm" aria-label={`${t("remove")}: ${o.name}`} title={t("remove")} onClick={() => actions.removeObject(plot.id, o.id)}>×</button>
              </span>
            ))}
          </span>
        ); })()}
        {mode === "spec" && (
          <span className="xpick">
            <select value={plot.specN ?? 1024} onChange={(e) => actions.updatePlot(plot.id, { specN: Number(e.target.value) })}
              aria-label={t("specWindow")} title={t("specWindowHint")}>
              {[128, 256, 512, 1024, 2048, 4096, 8192].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
            <select value={plot.specFmax ?? ""} onChange={(e) => actions.updatePlot(plot.id, { specFmax: e.target.value ? Number(e.target.value) : null })}
              aria-label={t("specFmax")} title={t("specFmax")}>
              <option value="">{t("specAllFreq")}</option>
              {[10, 25, 50, 100, 200, 500, 1000].map((f) => <option key={f} value={f}>≤ {f} Hz</option>)}
            </select>
          </span>
        )}
        {/* FR1: the legend shares the head's row when it fits, else it takes a line of its own (CSS: its
            natural width decides); the two cursors' bar at its end */}
        {legendAt === "top" && <div className="legend">{plot.signals.map((s) => entry(s, false))}</div>}
        {legendAt !== "top" && plot.signals.length > 0 && (
          <button className="legend-hidden" onClick={() => actions.updatePlot(plot.id, { legend: legendAt === "off" ? undefined : "top" })}
            title={legendAt === "off" ? t("legendShow") : t("legendTop")}>
            {legendAt === "off" ? t("legendHiddenN", { n: plot.signals.length }) : t("legendBesideN", { n: plot.signals.length })}</button>
        )}
        <button className="iconbtn plot-more" aria-haspopup="menu" aria-label={t("plotMenu")} title={t("plotMenu")}
          onClick={openPlotMenu}><Icon.More /></button>
      </header>
      {/* B3: the tab's mode band comes here in the top time plot (TabBand puts it in) */}
      <div className="band-slot" />
      <div className={`plot-body${legendAt === "side" ? " with-legend" : ""}`} onContextMenu={onPlotContext}>
        <PlotBoundary label={t("plotFailed")} retry={t("tryAgain")} resetKey={`${mode}|${plot.signals.map((x) => x.sig).join(",")}|${plot.xSignal ?? ""}`}>
          {mode === "time" && <TimeChart tab={tab} plot={drawn} index={index} onLoading={setLoading} />}
          {mode === "xy" && <XYChart plot={drawn} index={index} onLoading={setLoading} emptyText={!plot.xSignal ? t("xyNeedsX") : t("emptyPlot")} />}
          {/* every map is 3D (owner, 2026-12-24); a computer that cannot draw it gets the same scene as a still picture */}
          {isMap && <Suspense fallback={<div className="plot-empty">{t("globeLoading")}</div>}>{no3d
            ? <MapStill plot={drawn} index={index} why={no3d} emptyText={mapEmpty} />
            : <Globe3D plot={drawn} index={index} onLoading={setLoading} emptyText={mapEmpty} onFailed={setNo3d} />}</Suspense>}
          {lineTracks.length > 0 && lineTracks.every((o) => noPos.includes(o.id)) && <div className="plot-empty">{t("geoNotDegrees")}</div>}
          {isMap && placesOpen && <Suspense fallback={null}><PlacesPanel plotId={plot.id} /></Suspense>}
          {mode === "att" && <Suspense fallback={null}><AttitudeChart plot={drawn} onLoading={setLoading} /></Suspense>}
          {mode === "env" && <EnvelopeChart tab={tab} plot={drawn} index={index} onLoading={setLoading} />}
          {mode === "step" && <StepChart plot={drawn} index={index} onLoading={setLoading} />}
          {mode === "occ" && <OccChart plot={drawn} index={index} onLoading={setLoading} />}
          {mode === "xyz" && <Suspense fallback={null}><XYZChart plot={drawn} index={index} onLoading={setLoading} emptyText={t("xyzNeedsThree")} /></Suspense>}
          {mode === "fft" && !plot.frf && <FFTChart plot={drawn} index={index} onLoading={setLoading} onPeaks={setPeaks} />}
          {mode === "fft" && plot.frf && <Suspense fallback={null}><FrfChart plot={drawn} index={index} onLoading={setLoading} /></Suspense>}
          {mode === "hist" && <HistChart plot={drawn} index={index} onLoading={setLoading} onStats={setHistStats} />}
          {mode === "contour" && <ContourChart plot={drawn} onLoading={setLoading} emptyText={t("contourNeedsThree")} />}
          {mode === "spec" && <SpecChart tab={tab} plot={drawn} index={index} onLoading={setLoading} />}
          {mode === "video" && <Suspense fallback={null}><VideoView plot={plot} /></Suspense>}
        </PlotBoundary>
        {!plot.signals.length && mode !== "xy" && mode !== "geo" && mode !== "3d" && mode !== "att" && mode !== "xyz" && mode !== "contour" && mode !== "video" && (
          // W3: an empty tab's active plot offers the views that fit the open files, where the eye is
          !tab.plots.some(plotHasContent) && tab.plots[tab.active ?? 0]?.id === plot.id && hasFiles
            ? <EmptyPlotSuggestions /> : <div className="plot-empty">{t("emptyPlot")}</div>)}
        {/* W13.4: a skeleton, not a word, while the plot's data comes */}
        {loading && <div className="plot-loading skeleton" role="status" aria-label={t("loading")}><i /><i /><i /></div>}
        {hover && mode === "time" && <span className="hover-t" title={t("hoverValue")}>t = {isClockTime(hover.t) ? cursorTimeText(hover.t, cursorDecimals(runs)) : fmtNum(hover.t, lang, 7)}</span>}
        {/* a cursor is on: the chips' values are its, not the pointer's - said where the pointer's time would stand, while the pointer is here */}
        {!hover && cursor.on && mode === "time" && plot.signals.length > 0 && <CursorAt />}
        {legendAt === "side" && (
          <aside className="legend-side" style={{ width: sideW }} aria-label={t("legend")}
            onMouseDown={(e) => e.stopPropagation()}>
            <span className="legend-grip" role="separator" aria-orientation="vertical" aria-label={t("legendResize")} title={t("legendResize")}
              onMouseDown={startResize} onDoubleClick={() => actions.updatePlot(plot.id, { legendW: undefined })} />
            {plot.signals.length > 8 && (
              <input className="legend-filter" type="search" value={legendQ} placeholder={t("legendFilter")} aria-label={t("legendFilter")}
                onChange={(e) => setLegendQ(e.target.value)} />
            )}
            <div className="legend-rows" role="list">
              {plot.signals.filter((s) => !legendQ.trim() || (s.label || signalName(runs, s.sig)).toLowerCase().includes(legendQ.trim().toLowerCase()))
                .map((s) => entry(s, true))}
            </div>
          </aside>
        )}
      </div>
    </section>
  );
}

/** T16b: which rotation signal (RPM / ESC / motor speed of the plotted files) marks the spectrum
 *  with its 1x / 2x / 3x orders, and how many blades (the blade-pass frequency). */
function OrderPicker({ plot }: { plot: Plot }) {
  const t = useT();
  const runs = useApp((s) => s.runs);
  const ord = plot.fftOrders;
  const rids = new Set(plot.signals.map((s) => s.sig.split("/")[0]));
  const cands = runs.filter((r) => rids.has(r.id) || r.id === ord?.sig.split("/")[0]).flatMap((r) => r.signals
    .filter((s) => !s.labels && (ORDER_NAME.test(s.name) || s.id === ord?.sig)).map((s) => ({ id: s.id, name: s.name })));
  if (!cands.length && !ord) return null;
  const unitOf = (name: string): "rpm" | "hz" => (/rpm|rev.?min|\[1\/min\]/i.test(name) ? "rpm" : "hz");
  return <>
    <select value={ord?.sig ?? ""} aria-label={t("fftOrders")} title={t("fftOrdersHint")}
      onChange={(e) => {
        const c = cands.find((x) => x.id === e.target.value);
        actions.updatePlot(plot.id, { fftOrders: c ? { sig: c.id, unit: unitOf(c.name), blades: ord?.blades } : undefined });
      }}>
      <option value="">{t("fftOrdersOff")}</option>
      {cands.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
    </select>
    {ord && <select value={ord.blades ?? 0} aria-label={t("fftBlades")} title={t("fftBlades")}
      onChange={(e) => actions.updatePlot(plot.id, { fftOrders: { ...ord, blades: Number(e.target.value) || undefined } })}>
      <option value={0}>{t("fftNoBlades")}</option>
      {[2, 3, 4, 5].map((b) => <option key={b} value={b}>{t("fftBladesN", { n: b })}</option>)}
    </select>}
  </>;
}
/** Names that are a rotation rate: RPM, ESC telemetry, motor / rotor / propeller speed. */
const ORDER_NAME = /rpm|^esc[^.]*\.(rpm|erpm)|motor.*(speed|rate)|rotor.*(speed|rate)|prop.*(speed|rate)/i;

/* MT2 (owner, 2026-12-08): several files open - the map offers every file's objects at once, beside + Object (one
   Undo, each named with its file); gone when they are all on it */
/** The attitude view: the objects already set on the maps, in one click (owner, 2026-12-09) - shown while a map has
 *  objects this view does not. */
function UseMapObjects({ plot }: { plot: Plot }) {
  const t = useT();
  const n = useApp((s) => mapObjectsFor(s.ws, plot.id).length);
  if (!n) return null;
  return <button className="btn sm att-use-map" title={t("attUseMapHint")} onClick={() => actions.useMapObjects(plot.id)}>{t("attUseMap", { n })}</button>;
}

function AllFilesObjects({ plot }: { plot: Plot }) {
  const t = useT();
  const runs = useApp((s) => s.runs);
  const fresh = useMemo(() => allFilesFresh(plot), [runs, plot]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [busy, setBusy] = useState(false);
  if (!manyFiles(fresh)) return null;
  const files = new Set(fresh.map((c) => c.runId)).size;
  return (
    <button className="btn sm obj-add-all-files" disabled={busy} title={fresh.map((c) => c.name).join(", ")}
      onClick={() => { setBusy(true); void addFoundObjects(fresh, plot.id).finally(() => setBusy(false)); }}>
      + {t(files < runs.filter((r) => r.format !== "derived").length ? "objAddManyFiles" : "objAddAllFiles", { n: fresh.length, f: files })}</button>
  );
}

/** A file's name short enough for a legend chip: without its extension, at most 14 characters (lecturer review 3.9). */
function shortFileName(name: string): string {
  const stem = name.replace(/\.[A-Za-z0-9]{1,5}$/, "");
  return stem.length > 14 ? `${stem.slice(0, 13)}…` : stem;
}

/** A long made name keeps its end - the component and what tells it from another ("… · yaw (reference → body)"): cut at the end, the
 *  pitch and the yaw of one attitude read alike. */
function Named({ name }: { name: string }) {
  const k = name.indexOf(" · "), tail = k > 0 ? name.slice(k) : "";
  if (!tail || name.length < 22 || tail.length > 44) return <>{name}</>;
  return <><span className="nm-head" dir="auto" style={{ maxWidth: `max(2.5em, calc(100% - ${(tail.length * 0.56).toFixed(1)}em))` }}>{name.slice(0, k)}</span>{tail}</>;
}
