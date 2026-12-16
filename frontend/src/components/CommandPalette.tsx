import { stepEvent } from "../events";
import { clearAllTabs, clearReport, clearWork, closeOtherTabs } from "../clearing";
import { useEffect, useMemo, useRef, useState } from "react";
import { refreshAll, toggleLive } from "../live";
import { mavlinkDisconnect } from "../mavlink";
import { actions, activeTab, recordingExtent, useApp } from "../store";
import { clockText, isClock, parseTimeFor } from "../shownStats";
import { pairOf } from "../relation";
import { FIND_LABEL, findIn, onSomeMap, runFind } from "../found";
import { isMapPlot } from "../mapObjects";
import { fmtNum, useT } from "../i18n";
import { newCollection, openTemplates, saveAsTemplate } from "../templateMenu";
import { Icon } from "../icons";
import { clearEverything, openLastWork, openPaths, openSession, pickSessionForRetarget, recentToOpen, refreshRecent, saveSession, startRetarget } from "../files";
import { api, type FsPlaces } from "../api";
import { tieredSort } from "../fuzzy";
import { areaCommands, type AreaCommand } from "../areaCommands";
import { makeReplay } from "../replay";
import { selectionOps } from "../pairs";
import { copyForConfluence, sendToConfluence } from "../clip";
import { addToReport } from "../reportDoc";
import { getPrefValue, setPref } from "../prefs";
import { CAPABILITIES, capKey } from "../capabilities";
import { togglePresenter } from "../presenter";
import { plotPairsAsked } from "../whichRecordings";
import { stripCommand } from "../stripRows";          // W5 (MR5)
import { joinCommand } from "../recGroups";           // W5 (MR6)
import { listRecordings } from "../recordings";
import { checkUpdates } from "../updates";

const AREA_ICON: Record<NonNullable<AreaCommand["icon"]>, React.ReactNode> = {
  undo: <Icon.Undo />, redo: <Icon.Redo />, open: <Icon.Open />, save: <Icon.Save />, report: <Icon.Report />,
};
/** what the palette offers in every area: help, settings, text size, theme, language - and the report (TR7: it is
 *  beside the areas in the top row, one document for all of them; Ctrl+K is its second way in from any area) */
const EVERYWHERE = new Set(["settings", "guide", "help", "text1", "text2", "text3", "presenter", "theme", "lang", "report", "caps", "upg-check"]);

interface Cmd { id: string; label: string; group: string; icon?: React.ReactNode; run: () => void; keys?: string; sub?: () => Cmd[] }

/* W8: the last commands run, newest first (kept in the app folder), shown first when nothing is typed */
const RECENT_KEY = "paletteRecent";
const RECENT_N = 5;
function recentCommands(): string[] {
  const v = getPrefValue<unknown>(RECENT_KEY);
  return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string").slice(0, RECENT_N) : [];
}
function rememberCommand(id: string, kept: string[] = recentCommands()): string[] {
  const next = [id, ...kept.filter((x) => x !== id)].slice(0, RECENT_N);
  setPref(RECENT_KEY, next);
  return next;
}

/** A row of the list: a command, or (nothing typed) a group's header. */
type Row = { head: string } | { cmd: Cmd; n: number };

export default function CommandPalette() {
  const t = useT();
  const open = useApp((s) => s.paletteOpen);
  const mode = useApp((s) => s.paletteMode);
  const [places, setPlaces] = useState<FsPlaces | null>(null);
  useApp((s) => s.recent);
  useEffect(() => {
    if (!open || mode !== "open") return;
    refreshRecent();
    api.places().then(setPlaces).catch(() => setPlaces(null));
  }, [open, mode]);
  const runs = useApp((s) => s.runs);
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);

  const [sub, setSub] = useState<{ head: string; cmds: Cmd[]; time?: boolean } | null>(null);
  const close = () => { useApp.setState({ paletteOpen: false, paletteMode: "all" }); setQ(""); setSel(0); setSub(null); };

  const cmds = useMemo<Cmd[]>(() => {
    const st = () => useApp.getState();
    // "Clear: the report" - the item's own words go on after the colon, so not with a capital (English)
    const cl = (x: string) => `${t("clearMenu")}: ${st().lang === "en" ? x.charAt(0).toLowerCase() + x.slice(1) : x}`;
    const base: Cmd[] = [
      { id: "open", label: t("openFiles"), group: t("files"), icon: <Icon.Folder />, run: () => useApp.setState({ browserOpen: true }), keys: "Ctrl+O" },
      { id: "quickopen", label: t("quickOpen"), group: t("files"), icon: <Icon.Folder />, run: () => window.setTimeout(() => useApp.setState({ paletteOpen: true, paletteMode: "open" }), 0), keys: "Ctrl+P" },
      { id: "savesession", label: t("saveSession"), group: t("files"), icon: <Icon.Save />, run: saveSession, keys: "Ctrl+S" },
      { id: "exportrec", label: t("xrMenu"), group: t("files"), icon: <Icon.Download />, run: () => useApp.setState({ exportRecOpen: true }) },
      { id: "opensession", label: t("openSession"), group: t("files"), icon: <Icon.Open />, run: () => openSession(), keys: "Ctrl+Shift+O" },
      ...(st().lastWork ? [{ id: "lastwork", label: t("lastWorkMenu"), group: t("files"), icon: <Icon.Open />, run: () => { void openLastWork(); } }] : []),
      { id: "retarget-current", label: t("replaceInputFiles"), group: t("files"), icon: <Icon.Replace />, run: () => startRetarget() },
      { id: "retarget-session", label: t("openSessionNewFiles"), group: t("files"), icon: <Icon.Replace />, run: pickSessionForRetarget },
      { id: "templates", label: t("tplMenuOpen"), group: t("templates"), icon: <Icon.Layout />, run: () => openTemplates() },
      { id: "tplSave", label: t("tplMenuSave"), group: t("templates"), icon: <Icon.Save />, run: saveAsTemplate },
      { id: "evNext", label: t("evNext"), group: t("logEvents"), run: () => { void stepEvent(1); }, keys: "]" },
      { id: "evPrev", label: t("evPrev"), group: t("logEvents"), run: () => { void stepEvent(-1); }, keys: "[" },
      // ANA F12: a time typed here (also straight away, without choosing this) offers "Go to t = …"
      { id: "goto-time", label: t("anaGoToTime"), group: t("cursor"), run: () => {}, sub: () => [] },
      { id: "tplCollection", label: t("tplMenuCollection"), group: t("templates"), icon: <Icon.Layout />, run: newCollection },
      { id: "clearall", label: t("clearEverything"), group: t("files"), icon: <Icon.Trash />, run: clearEverything },
      { id: "compare", label: t("compare"), group: t("compare"), icon: <Icon.Compare />, run: () => useApp.setState({ panel: "compare" }) },
      { id: "messages", label: t("msgPanel"), group: t("msgPanel"), icon: <Icon.Messages />, run: () => useApp.setState({ panel: "messages" }) },
      { id: "report", label: t("report"), group: t("report"), icon: <Icon.Report />, run: () => actions.openReport() },
      { id: "replay", label: t("replayCmd"), group: t("report"), icon: <Icon.Send />, run: () => { makeReplay(); } },
      { id: "analysis", label: t("analysis"), group: t("analysis"), icon: <Icon.Analysis />, run: () => useApp.setState({ panel: "analysis" }) },
      // TR19: the signals selected in the list, together (A − B, pairs, magnitude, RMS across)
      ...selectionOps(st().listSel, (k, p) => t(k, p)).map((o) => ({ id: `sel-${o.id}`, label: o.label,
        group: t("palSelOps", { n: new Set(st().listSel).size }), icon: <Icon.Analysis />, run: o.run })),
      // W5 (MR5 / MR6): several state rows at once (the list's selection, else the strip's picker); files joined into one recording
      { id: "mrs-overview", label: t("mrsCmdOverview"), group: t("ovTitle"), icon: <Icon.Plus />, run: () => stripCommand("overview") },
      { id: "mrs-tab", label: t("mrsCmdTab"), group: t("bandTitle"), icon: <Icon.Plus />, run: () => stripCommand("tab") },
      ...(st().runs.filter((r) => r.format !== "derived" && r.format !== "group").length >= 2
        ? [{ id: "mrj-join", label: t("mrjCmd"), group: t("files"), icon: <Icon.Folder />, run: joinCommand }] : []),
      { id: "settings", label: t("settings"), group: t("hHelp"), icon: <Icon.Globe />, run: () => useApp.setState({ settingsOpen: true }), keys: "Ctrl+," },
      { id: "startpage", label: t("startPage"), group: t("hHelp"), run: () => useApp.setState({ area: "recordings", startOpen: true }) },
      { id: "guide", label: t("menuGuide"), group: t("hHelp"), icon: <Icon.Keyboard />, run: () => useApp.setState({ guideOpen: true }), keys: "F1" },
      { id: "help", label: t("shortcuts"), group: t("hHelp"), icon: <Icon.Keyboard />, run: () => useApp.setState({ helpOpen: true }), keys: "?" },
      { id: "text1", label: `${t("hTextSize")}: 100%`, group: t("hHelp"), icon: <Icon.Globe />, run: () => useApp.setState({ uiScale: 1 }) },
      { id: "text2", label: `${t("hTextSize")}: 112%`, group: t("hHelp"), icon: <Icon.Globe />, run: () => useApp.setState({ uiScale: 1.12 }) },
      { id: "text3", label: `${t("hTextSize")}: 125%`, group: t("hHelp"), icon: <Icon.Globe />, run: () => useApp.setState({ uiScale: 1.25 }) },
      { id: "presenter", label: t(st().presenter ? "palPresenterOff" : "palPresenterOn"), group: t("hHelp"), icon: <Icon.Globe />, run: () => togglePresenter() },
      // W3 (UP): Help ▸ Check for updates (a skipped version is offered too; the result is said also when nothing is new)
      { id: "upg-check", label: t("upgPalette"), group: t("hHelp"), icon: <Icon.Download />, run: () => { void checkUpdates(true); } },
      { id: "tab", label: t("addTab"), group: t("tab"), icon: <Icon.Plus />, run: actions.addTab },
      { id: "duptab", label: t("duplicateTab"), group: t("tab"), icon: <Icon.Copy />, run: () => actions.duplicateTab(st().ws.activeTab) },
      { id: "clearplots", label: t("clearAll"), group: t("tab"), icon: <Icon.Eraser />, run: actions.clearAllPlots },
      { id: "clearothertabs", label: cl(t("clearOtherTabs", { n: Math.max(0, useApp.getState().ws.tabs.length - 1) })), group: t("tab"), icon: <Icon.Eraser />, run: closeOtherTabs },
      { id: "clearalltabs", label: cl(t("clearAllTabs", { n: useApp.getState().ws.tabs.length })), group: t("tab"), icon: <Icon.Eraser />, run: clearAllTabs },
      { id: "clearwork", label: cl(t("clearWork", { d: useApp.getState().runs.find((r) => r.format === "derived")?.signals.length ?? 0, e: useApp.getState().runs.reduce((n, r) => n + r.signals.filter((s) => s.transform).length, 0) })), group: t("files"), icon: <Icon.Trash />, run: () => { clearWork(); } },
      { id: "clearreport", label: cl(t("clearReportItem")), group: t("report"), icon: <Icon.Eraser />, run: () => { void clearReport(); } },
      // CP1 / CP4, UR20: one "Confluence…" entry; its four ways (copy / send, the plot / the tab) as a short second list
      { id: "confluence", label: "Confluence…", group: t("report"), icon: <Icon.Copy />, run: () => {}, sub: () => {
        const tb = activeTab(st().ws); const p = tb?.plots[tb.active ?? 0];
        return [
          { id: "cfplot", label: t("cfSendPlot"), group: "Confluence", icon: <Icon.Send />, run: () => { if (tb && p) void sendToConfluence(tb, p); } },
          { id: "cftab", label: t("cfSendTab"), group: "Confluence", icon: <Icon.Send />, run: () => { if (tb) void sendToConfluence(tb); } },
          { id: "clipplot", label: t("clipPlot"), group: "Confluence", icon: <Icon.Copy />, run: () => { if (tb && p) void copyForConfluence(tb, p); } },
          { id: "cliptab", label: t("clipTab"), group: "Confluence", icon: <Icon.Copy />, run: () => { if (tb) void copyForConfluence(tb); } },
        ];
      } },
      { id: "rdplot", label: `${t("rdAddToReport")}: ${t("plotTitle", { n: "" }).trim()}`, group: t("report"), icon: <Icon.Report />, run: () => { const tb = activeTab(st().ws); if (tb?.plots.length) addToReport(tb, tb.active ?? 0); } },
      { id: "rdtab", label: `${t("rdAddToReport")}: ${t("tab")}`, group: t("report"), icon: <Icon.Report />, run: () => { const tb = activeTab(st().ws); if (tb) addToReport(tb); } },
      { id: "closetab", label: t("closeTab"), group: t("tab"), icon: <Icon.X />, run: () => actions.closeTab(st().ws.activeTab) },
      // P7: places - the panel of the tab's (first) Map, or a new place
      ...(() => {
        const mapId = () => activeTab(st().ws)?.plots.find(isMapPlot)?.id ?? null;
        const need = (f: (id: string) => void) => () => { const id = mapId(); if (id) f(id); else st().toast({ kind: "info", text: t("plNoMap") }); };
        return [
          { id: "placeGo", label: t("plCmdGo"), group: t("plPanel"), icon: <Icon.Globe />, run: need((id) => useApp.setState({ placesPanel: id })) },
          { id: "placeAdd", label: t("plCmdAdd"), group: t("plPanel"), icon: <Icon.Plus />, run: () => useApp.setState({ placeEdit: { plotId: mapId(), place: { kind: "point" } } }) },
        ];
      })(),
      // the Map's camera (2026-11-16): Free, or on each object - the active plot when it is a Map, else the tab's first
      ...(() => {
        const tab = activeTab(st().ws), act = tab?.plots[tab.active ?? 0];
        const isMap = (p?: typeof act): p is NonNullable<typeof act> => !!p && isMapPlot(p) && (p.objects?.length ?? 0) > 0;
        const pl = isMap(act) ? act : tab?.plots.find(isMap);
        if (!pl) return [];
        return [
          ...(pl.followObject ? [{ id: "camfree", label: t("cmdCamFree"), group: t("objects"), icon: <Icon.Globe />, keys: "F", run: () => actions.setMapCamera(pl.id, null) }] : []),
          ...pl.objects!.filter((o) => !o.hidden && o.id !== pl.followObject).map((o) => ({ id: `camon-${o.id}`, label: t("cmdCamOn", { name: o.name }), group: t("objects"),
            icon: <Icon.Globe />, run: () => actions.setMapCamera(pl.id, o.id) })),
        ];
      })(),
      // F22: every tab is reachable by name, however many there are
      // L10: the active plot to a new tab / to another tab
      ...(() => {
        const tab = activeTab(st().ws);
        const pl = tab?.plots[tab.active ?? 0];
        if (!pl || (!pl.signals.length && !(pl.objects?.length))) return [];
        return [
          { id: "plotnewtab", label: t("cmdMovePlotNewTab"), group: t("layout"), run: () => { actions.movePlotToTab(pl.id, "new"); } },
          ...st().ws.tabs.filter((x) => x.id !== tab.id).map((x, n) => ({ id: `plottab-${x.id}`, label: t("cmdMovePlotTab", { name: x.name || `${t("tab")} ${n + 1}` }),
            group: t("layout"), run: () => { actions.movePlotToTab(pl.id, x.id); } })),
        ];
      })(),
      // L9: Compare similar signals… - the file of the active plot's first line, else the newest file
      {
        id: "cmpsimilar", label: t("simCmd"), group: t("compare"), run: () => {
          const tab = activeTab(st().ws);
          const first = tab?.plots[tab.active ?? 0]?.signals.find((x) => !x.sig.startsWith("derived/"))?.sig;
          const runId = first ? first.slice(0, first.indexOf("/")) : [...st().runs].reverse().find((r) => r.format !== "derived")?.id;
          if (runId) useApp.setState({ similarDialog: { runId, ids: [] } });
          else st().toast({ kind: "info", text: t("simCmdNone") });
        },
      },
      // Align time… (the file's right-click menu is the first place) - the file of the active plot's first line, else the newest file
      {
        id: "syncalign", label: t("syncMenu") + "…", group: t("compare"), run: () => {
          const files = st().runs.filter((r) => r.format !== "derived");
          if (files.length < 2) { st().toast({ kind: "info", text: t("syncCmdNone") }); return; }
          const tab = activeTab(st().ws);
          const first = tab?.plots[tab.active ?? 0]?.signals.find((x) => !x.sig.startsWith("derived/"))?.sig;
          const runId = first ? first.slice(0, first.indexOf("/")) : files[files.length - 1].id;
          useApp.setState({ syncFor: runId });
        },
      },
      // L8: Compare objects… - the active map / 3D plot of the tab (else its first with two objects); none: how to get there
      {
        id: "cmpobjects", label: t("cmpCmdOpen"), group: t("objects"), run: () => {
          const tab = activeTab(st().ws);
          const many = (p: { mode?: string; objects?: unknown[] }) => (p.mode === "geo" || p.mode === "3d") && (p.objects?.length ?? 0) > 1;
          const act = tab?.plots[tab.active ?? 0];
          const pl = act && many(act) ? act : tab?.plots.find(many);
          if (pl) useApp.setState({ compareDialog: { plotId: pl.id } });
          else st().toast({ kind: "info", text: t("cmpCmdNone") });
        },
      },
      // L7: the reference object of the active tab's first map / 3D view with two or more objects (Ctrl+K)
      ...(() => {
        const pl = activeTab(st().ws)?.plots.find((p) => (p.mode === "geo" || p.mode === "3d") && (p.objects?.length ?? 0) > 1);
        if (!pl) return [];
        const pr = pairOf(pl);
        return [
          ...pl.objects!.filter((o) => o.id !== pr.primary).map((o) => ({ id: `relref-${o.id}`, label: t("relCmdSetRef", { name: o.name }), group: t("objects"),
            run: () => actions.setObjectPair(pl.id, o.id, o.id === pr.secondary ? pr.primary : pr.secondary) })),
          ...(pr.secondary ? [{ id: "relswap", label: t("relCmdSwap"), group: t("objects"), keys: "X", run: () => actions.setObjectPair(pl.id, pr.secondary, pr.primary) }] : []),
        ];
      })(),
      // AU1: what the app can do by itself with each open file (the file panel's *Found in this file* line)
      ...st().runs.filter((r) => r.format !== "derived").flatMap((r, _i, all) => findIn(r, st().runs, onSomeMap).map((f) => ({
        id: `found-${r.id}-${f.id}`, label: `${t(FIND_LABEL[f.id], { n: f.n })}${all.length > 1 ? ` · ${r.name}` : ""}`, group: t("fndPalette"),
        run: () => { void runFind(f.id, r); } }))),
      { id: "naming", label: t("nmTitle"), group: t("fndPalette"), run: () => useApp.setState({ namingOpen: true }) },
      // what it can do (capabilities.ts): each ability found by its words - opens the map at it, with Show me / Open
      { id: "caps", label: t("capMenu"), group: t("capPalette"), icon: <Icon.Search />, run: () => useApp.setState({ capsOpen: true }) },
      ...CAPABILITIES.map((c) => ({ id: `cap-${c.id}`, label: `${t(capKey(c))} - ${t(capKey(c, "_w"))}`, group: t("capPalette"),
        run: () => useApp.setState({ capsOpen: t(capKey(c)) }) })),
      ...st().ws.tabs.map((tb, i) => ({ id: `goto-${tb.id}`, label: t("goToTab", { name: tb.name || `${t("tab")} ${i + 1}` }), group: t("tab"),
        icon: <Icon.Layout />, run: () => actions.switchTab(tb.id) })),
      { id: "cursor", label: t("cursor"), group: t("cursor"), icon: <Icon.Cursor />, run: actions.toggleCursor, keys: "Space" },
      { id: "dual", label: t("dualCursor"), group: t("cursor"), icon: <Icon.Dual />, run: actions.toggleDual, keys: "D" },
      { id: "reset", label: t("resetZoom"), group: t("plot"), icon: <Icon.Reset />, run: actions.resetZoom, keys: "R" },
      { id: "link", label: t("linkX"), group: t("plot"), icon: <Icon.Link />, run: actions.toggleLinkX },
      { id: "link-tabs", label: t("anbLinkXTabs"), group: t("plot"), icon: <Icon.Link />, run: actions.toggleLinkXTabs },
      { id: "linky", label: t("linkY"), group: t("plot"), icon: <Icon.Link />, run: actions.toggleLinkY },
      { id: "restyle-lines", label: t("setLinesApply"), group: t("plot"), icon: <Icon.Layout />, run: () => { actions.applyLineDefaults(); } },
      { id: "sppairs", label: t("spPairs"), group: t("plot"), icon: <Icon.Layout />, run: () => { void plotPairsAsked(); } },
      ...(["left", "right", "up", "down"] as const).map((d) => ({ id: `moveplot-${d}`, label: t(`plotMove_${d}`), group: t("plot"),
        run: () => { actions.moveActivePlot(d); }, keys: `Ctrl+Shift+${{ left: "←", right: "→", up: "↑", down: "↓" }[d]}` })),
      { id: "undo", label: t("undo"), group: t("undo"), icon: <Icon.Undo />, run: () => st().undo(), keys: "Ctrl+Z" },
      { id: "redo", label: t("redo"), group: t("undo"), icon: <Icon.Redo />, run: () => st().redo(), keys: "Ctrl+Y" },
      { id: "theme", label: `${t("theme")}: ${st().theme === "dark" ? t("light") : t("dark")}`, group: t("theme"), icon: <Icon.Sun />, run: () => useApp.setState({ theme: st().theme === "dark" ? "light" : "dark" }) },
      { id: "lang", label: t("language"), group: t("theme"), icon: <Icon.Globe />, run: () => useApp.setState({ lang: st().lang === "he" ? "en" : "he" }) },
      { id: "live", label: t("stream"), group: t("files"), icon: <Icon.Live />, run: toggleLive },
      useApp.getState().mavlink?.running
        ? { id: "mav-off", label: t("mavCmdDisconnect"), group: t("files"), icon: <Icon.Live />, run: () => { mavlinkDisconnect(); } }
        : { id: "mav-on", label: t("mavCmdConnect"), group: t("files"), icon: <Icon.Live />, run: () => useApp.setState({ liveMenuOpen: true }) },
      { id: "refreshall", label: t("refreshAll"), group: t("files"), icon: <Icon.Reload />, run: () => { refreshAll(); }, keys: "F5" },
      // LY4: the plots selected together (Ctrl+click on their headers)
      ...(st().plotSel.length > 1 ? [
        { id: "sel-remove", label: t("ly4CmdRemoveSel", { n: st().plotSel.length }), group: t("plot"), icon: <Icon.X />, run: () => actions.removePlots(st().plotSel) },
        { id: "sel-clear", label: t("ly4CmdClearSel", { n: st().plotSel.length }), group: t("plot"), icon: <Icon.X />, run: () => actions.clearPlots(st().plotSel) },
      ] : []),
      // LY4: a recording hidden / shown everywhere (the eye on its row in the file list)
      ...listRecordings(st().runs).map((r) => { const off = st().hiddenRecs.includes(r.id);
        return { id: `rec-eye-${r.id}`, label: t(off ? "ly4CmdShow" : "ly4CmdHide", { name: r.tag ? `${r.tag} · ${r.label}` : r.label }), group: t("files"),
          icon: <Icon.Eye />, run: () => actions.toggleRecHidden(r.id) }; }),
      { id: "soloplot", label: t("soloPlot"), group: t("plot"), icon: <Icon.Layout />, run: () => useApp.setState({ soloPlot: !st().soloPlot }), keys: "M" },
      // TB6: the active plot as a histogram / as contours (its signals stay; the plot's type menu is the other way)
      ...(["hist", "contour"] as const).map((m) => ({ id: `mode-${m}`, label: t(m === "hist" ? "palPlotHist" : "palPlotContour"), group: t("plot"),
        icon: <Icon.Analysis />, run: () => { const tb = activeTab(st().ws); const p = tb?.plots[tb.active ?? 0]; if (p) actions.setPlotMode(p.id, m); } })),
      // LY1: the active plot out of its tab (its menu's *Remove this plot*)
      { id: "ly-remove-plot", label: t("lyRemovePlot"), group: t("plot"), icon: <Icon.Layout />,
        run: () => { const tb = activeTab(st().ws); const p = tb?.plots[tb.active ?? 0]; if (p) actions.removePlot(p.id); } },
    ];
    // another area: its own commands, and what is the same everywhere (areaCommands.ts)
    const area = st().area;
    if (area !== "recordings")
      return [...areaCommands(area).map((c) => ({ ...c, icon: c.icon ? AREA_ICON[c.icon] : <Icon.Analysis /> })), ...base.filter((c) => EVERYWHERE.has(c.id))];
    for (const [r, c] of [[1, 1], [2, 1], [3, 1], [4, 1], [2, 2]] as const)
      base.push({ id: `layout${r}${c}`, label: `${t("layout")} ${r} × ${c}`, group: t("layout"), icon: <Icon.Layout />, run: () => actions.setLayout(r, c) });
    for (const run of runs)
      for (const s of run.signals)
        base.push({ id: s.id, label: s.name, group: run.name, icon: <Icon.Analysis />, run: () => actions.addSignal(s.id) });
    return base;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runs, open, t]);

  // T24: quick open (Ctrl+P) - favourites, recent folders (open in the file dialog), recent files
  const quick: Cmd[] = [];
  if (mode === "open") {
    const folder = (p: string) => () => useApp.setState({ browserOpen: true, browserStart: p });
    const seen = new Set<string>();
    const once = (p: string) => { const k = p.toLowerCase(); if (seen.has(k)) return false; seen.add(k); return true; };
    for (const f of places?.favourites ?? []) if (f.exists && once(f.path)) quick.push({ id: `fav:${f.path}`, label: f.path, group: t("placesFav"), icon: <Icon.Folder />, run: folder(f.path) });
    for (const r of recentToOpen(12)) if (r.exists) quick.push({ id: `file:${r.path}`, label: r.name, group: r.folder, icon: <Icon.File />, run: () => { openPaths([r.path]); } });
    for (const f of places?.recent ?? []) if (f.exists && once(f.path)) quick.push({ id: `dir:${f.path}`, label: f.path, group: t("placesRecent"), icon: <Icon.Folder />, run: folder(f.path) });
  }
  // N16 (fix forward of N15): an ability of the map ("Templates - …") after the commands that match as well - "template"
  // + Enter opens the template library, as before the abilities were in the list
  const sorted = tieredSort(sub ? sub.cmds : mode === "open" ? quick : cmds, (c) => `${c.label} ${c.group}`, q);
  // ANA F12: a typed time (12.5, 12.5s, 1:02.5; a clock recording's 10:42:07) - first in the list
  const ext = recordingExtent(runs);
  const typedT = mode !== "open" && (!sub || sub.time) && useApp.getState().area === "recordings" && ext ? parseTimeFor(q, ext) : null;
  const goT: Cmd[] = typedT === null ? [] : [{ id: "goto-t", label: t("anaGoToT", { t: isClock(ext) ? clockText(typedT) : `${fmtNum(typedT, useApp.getState().lang, 10)} s` }),
    group: t("cursor"), icon: <Icon.Cursor />, run: () => actions.goToTime(typedT) }];
  const items0 = [...goT, ...sorted.filter((c) => !c.id.startsWith("cap-")), ...sorted.filter((c) => c.id.startsWith("cap-"))].slice(0, 60);
  // W8: nothing typed - the recent commands first, then every command under its group's header
  const grouped = mode !== "open" && !q.trim() && !sub;
  const rows: Row[] = [];
  let items: Cmd[] = items0;
  if (grouped) {
    const byId = new Map(cmds.map((c) => [c.id, c]));
    const recent = recentCommands().map((id) => byId.get(id)).filter((c): c is Cmd => !!c);
    const groups = new Map<string, Cmd[]>();
    for (const c of cmds.filter((c) => !runs.some((r) => r.name === c.group))) groups.set(c.group, [...(groups.get(c.group) ?? []), c]);
    items = [];
    const add = (head: string, cs: Cmd[]) => { if (!cs.length) return; rows.push({ head }); for (const c of cs) { rows.push({ cmd: c, n: items.length }); items.push(c); } };
    add(t("palRecent"), recent);
    for (const [g, cs] of groups) add(g, cs);
  } else {
    if (sub) rows.push({ head: sub.head });
    items.forEach((c, n) => rows.push({ cmd: c, n }));
  }
  const groupIcon: Record<string, React.ReactNode> = {
    [t("layout")]: <Icon.Layout />, [t("logEvents")]: <Icon.Log />, [t("plot")]: <Icon.Chart />, [t("objects")]: <Icon.Globe />,
    [t("files")]: <Icon.File />, [t("tab")]: <Icon.Layout />, [t("cursor")]: <Icon.Cursor />, [t("theme")]: <Icon.Settings />,
  };
  const iconOf = (c: Cmd) => c.icon ?? groupIcon[c.group] ?? <Icon.Chevron />;
  // a command with a second list (UR20: Confluence…) shows it in place; Backspace on an empty field goes back
  const runCmd = (c: Cmd) => {
    if (mode !== "open" && c.id !== "goto-t") rememberCommand(c.id);
    if (c.sub) { setSub({ head: c.label, cmds: c.sub(), time: c.id === "goto-time" }); setQ(""); setSel(0); return false; }
    c.run();
    return true;
  };

  useEffect(() => { setSel(0); }, [q]);
  useEffect(() => { listRef.current?.querySelector(".pal-item.on")?.scrollIntoView({ block: "nearest" }); }, [sel]);

  if (!open) return null;
  const tab = activeTab(useApp.getState().ws);
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog" role="dialog" aria-label={t("commands")} onMouseDown={(e) => e.stopPropagation()}>
        <input className="palette-input" autoFocus value={q} placeholder={mode === "open" ? t("quickOpen") : t("commands")} aria-label={mode === "open" ? t("quickOpen") : t("commands")}
          onChange={(e) => { setQ(e.target.value); setSel(0); }}
          onKeyDown={(e) => {
            if (e.key === "Escape") { if (sub) setSub(null); else close(); }
            else if (e.key === "Backspace" && sub && !q) { e.preventDefault(); setSub(null); }
            else if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(items.length - 1, s + 1)); }
            else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
            // 1.40: the row picked, or the first - a row the pointer rested on in the longer list before the typing
            // (sel left past the end of the filtered list) made a quick Enter do nothing
            else if (e.key === "Enter" && (items[sel] ?? items[0])) { if (runCmd(items[sel] ?? items[0])) close(); }
          }} />
        <div className="dialog-body" ref={listRef} role="listbox">
          {!items.length && <p className="empty-note">{mode === "open" ? t("quickOpenNone") : sub?.time ? t("anaGoToHint") : t("noCommands")}</p>}
          {rows.map((r) => "head" in r ? <div key={`h-${r.head}`} className="pal-head" role="presentation">{r.head}</div> : (() => {
            const c = r.cmd, i = r.n;
            return (
              <button key={`${c.id}-${i}`} role="option" aria-selected={i === sel} className={`pal-item${i === sel ? " on" : ""}`} data-cmd={c.id}
                onMouseEnter={() => setSel(i)} onClick={() => { if (runCmd(c)) close(); }}>
                {iconOf(c)}<span>{c.label}</span>
                {/* UR20: the right column is for the shortcut; a category is the list's header, not repeated per row -
                    only a signal says its file (and the plot it goes to) */}
                {/* (quick open, Ctrl+P: the group is where the file is - a folder, Recent folders - kept) */}
                <span className="grp">{mode === "open" ? c.group : runs.some((rn) => rn.name === c.group) && `${c.group} → ${tab.plots[tab.active] ? t("plotTitle", { n: tab.active + 1 }) : ""}`}</span>
                <span className="pal-keys">{c.keys && <span className="kbd">{c.keys}</span>}</span>
              </button>
            );
          })())}
        </div>
      </div>
    </div>
  );
}
