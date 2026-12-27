import { shownKeys } from "../keymap";
import { useEdgeFade } from "./edgeFade";
import { clearMenuItems } from "../clearing";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { refreshAll, toggleLive } from "../live";
import LiveLinks, { LinkPills } from "./LiveLinks";
import { api } from "../api";
import { actions, fileLabel, setInspectorByUser, useApp } from "../store";
import { tabOwner } from "../tabRun";
import { PLOT_ID_MIME } from "../store/actions/layout";
import { shownTabName } from "../store/selectors";
import { AREAS, areaDef } from "../areas";
import { pageOnScreen } from "./rail";
import { useT } from "../i18n";
import { BrandMark, Icon } from "../icons";
import { openLastWork, openPaths, openSession, recentToOpen, refreshRecent, soon, saveSession, startRetarget } from "../files";
import { copyErrorDetails, reportProblem } from "../errorReport";
import type { MenuItem, MoreTabs } from "../store";
import { openMenu } from "./Overlays";
import { copyForConfluence, dragOutEnd, dragOutStart, sendToConfluence } from "../clip";
import { addToReport } from "../reportDoc";
import { insteadItem } from "../instead";
import { EXAMPLE_LABEL, openExample } from "./Welcome";
import { EXAMPLE_TASKS } from "../exampleTasks";
import { startTour } from "./Tour";
import { openTemplates, saveAsTemplate } from "../templateMenu";
import { forgetMore, moreUsable, openMoreTabs, tx } from "../templates";
// FINB: the updates code is loaded when one of these is used (and after the first render by App), not at start
const upd = () => import("../updates");
// the Sweeps area's open tables and its File ▾ / undo (its own code stays out of the main bundle, loaded with the area)
const SweepsTables = lazy(() => import("./sweeps/SweepsTables"));
const SweepsTools = lazy(() => import("./sweeps/SweepsTools"));
const SweepsWorkName = lazy(() => import("./sweeps/SweepsWorkName"));


/** Where a menu opens under its button (left-aligned, or right-aligned in Hebrew). */
function menuAt(e: React.MouseEvent, w = 240) {
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
  const rtl = document.documentElement.dir === "rtl";
  return { clientX: rtl ? Math.max(8, r.right - w) : r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent;
}

/** The app's top row (CC1, owner 2026-11-26: calm and clear): the name, the areas, search, the area's File ▾ (its
 *  files, session, export, links), Refresh and Clear ▾, its views, live, undo / redo, then ⚙ (language, theme, Settings) and Help.
 *  The Inspector's switch is about the plots: in the stage bar. */
/** A tab of the run's check: what its mark says, and that a stage of many plots goes on in a second tab ("Mixer (2)"). */
function checkHint(tab: { name: string; check?: string }, t: ReturnType<typeof useT>): string | undefined {
  if (!tab.check) return undefined;
  const st = ({ "✔": "ok", "◐": "limit", "✖": "error", "?": "doubt" } as const)[tab.name[0] as "✔"], page = /\((\d+)\)$/.exec(tab.name)?.[1];
  return [st && t(`chkMark_${st}`), page && t("chkPage", { n: page })].filter(Boolean).join("\n") || undefined;
}

/** A file's name on a tab: without its ending, its middle left out when long. */
const shortFile = (s: string) => { const b = s.replace(/\.[A-Za-z0-9]{1,8}$/, ""); return b.length > 18 ? `${b.slice(0, 10)}…${b.slice(-6)}` : b; };

export default function TopBar() {
  const t = useT();
  const area = useApp((s) => s.area);
  const at = menuAt;

  // F35 (owner, 2026-10-20): no File menu - its few entries are buttons again (opening files is
  // in the file panel and Ctrl+O): open / save session, Clear with its scopes, settings, day / night.
  // Help stays a menu (guide, shortcuts, examples, about).
  const helpMenu = async (e: React.MouseEvent) => {
    const pos = at(e);
    let ex: Awaited<ReturnType<typeof api.examples>> = [];
    try { ex = await api.examples(); } catch { /* no examples folder */ }
    const items: MenuItem[] = [
      // FD-1: one row for the dialog of three tabs - what it can do by task (capabilities.ts), the tasks users ask about
      // (howTo.ts), what each version brought (whatsNew.ts); Ctrl+K keeps a command for each tab
      { label: t("helpLearn"), run: () => useApp.setState({ capsOpen: true, capsTab: "abilities" }), cmd: "caps" },
      { label: t("menuGuide"), keys: "F1", run: () => useApp.setState({ guideOpen: true }), cmd: "guide" },
      { label: t("shortcuts"), keys: "?", run: () => useApp.setState({ helpOpen: true }), cmd: "help" },
      { label: t("menuTour"), run: startTour },
      { label: `${t("nmTitle")}…`, run: () => useApp.setState({ namingOpen: true }), cmd: "naming" },   // AU4; FD-1: the dialog's own name
      // EX: by what they show - a first look, a model against reality, a fault to find, bytes, reports, many runs
      ...(ex.length ? [{ label: t("menuExamples"), run: () => {},
        items: EXAMPLE_TASKS.flatMap((g, k) => {
          const xs = g.ids.map((id) => ex.find((x) => x.id === id)).filter((x): x is (typeof ex)[number] => !!x);
          return xs.length ? [...(k ? [{ label: "", run: () => {}, sep: true }] : []), { label: t(g.label), run: () => {}, heading: true },     // FI 14: a named group
            ...xs.map((x) => ({ label: t(EXAMPLE_LABEL[x.id]), run: () => openExample(x) }))] : [];
        }) }] : []),
      { label: "", run: () => {}, sep: true },
      { label: t("copyErrorDetails"), run: () => copyErrorDetails(t, useApp.getState().toast) },
      { label: t("menuReportProblem"), run: () => reportProblem(t, useApp.getState().toast) },
      // FD-1: what is about updates under one row (About has the version and the same links)
      { label: t("helpUpdates"), run: () => {}, items: [
        // W3 (UP): look for a newer version now (the folder / online, as Settings ▸ Updates says)
        { label: t("upgMenu"), run: () => { void upd().then((m) => m.checkUpdates(true)); }, cmd: "upg-check" },
        // UG: how updates work and how to look after a lab's computers - docs/updates.md, offline, in the app's language
        { label: t("upgGuideMenu"), run: () => { void upd().then((m) => m.openUpdatesGuide()); }, cmd: "upg-guide" },
        // REV (owner, 2026-12-11): no update check (offline, 127.0.0.1) - the Releases page in the user's browser, when asked
        { label: t("menuReleases"), run: async () => {
          let v = "";
          try { v = (await api.diagnostics()).version; } catch { /* no version known */ }
          try {
            const r = await api.openReleases();
            useApp.getState().toast({ kind: "info", text: t(r.opened ? "releasesOpened" : "releasesOpenHere", { url: r.url, v }), ms: r.opened ? 10000 : 20000 });
          } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
        } },
      ] },
      // UG: About is a dialog - the version, the installation, how it looks for updates (AboutDialog.tsx)
      { label: t("menuAbout"), run: () => useApp.setState({ aboutOpen: true }), cmd: "about" },
    ];
    openMenu(pos, items);
  };

  return (
    <header className="topbar">
      <div className="top-side top-start">
      {/* the brand opens the start page - the examples and recent files - also with files open */}
      <button className="brand" title={t("startPageHint")} aria-label={t("startPage")}
        onClick={() => useApp.setState({ area: "recordings", startOpen: true })}><BrandMark /><span className="hide-compact brand-name">{t("appName")}</span></button>
      <AppVersion />
      <AreaSwitcher />
      {/* C10: the Sweeps area's tables, as Recordings' tools below - one top row */}
      {area === "sweeps" && <Suspense fallback={null}><SweepsTables /></Suspense>}
      </div>
      {/* UR6 (two reviewers, 2026-11-29): the band between the areas and the tools is the work's name and Ctrl+K - the
          one sanctioned second way to every action - centred and wide; no buttons that repeat the rail or File ▾ */}
      <div className="top-center">
        {area === "recordings" && <WorkName />}
        {/* COH-7: the same place for the Sweeps study file */}
        {area === "sweeps" && <Suspense fallback={null}><SweepsWorkName /></Suspense>}
        <button className="search-trigger" data-tour="palette" title={`${t("commands")} (Ctrl+K)`} aria-label={t("commands")} onClick={() => useApp.setState({ paletteOpen: true, paletteMode: "all" })}>
          <Icon.Search width={14} height={14} /> <span>{t("commandsShort")}</span><span className="kbd">Ctrl+K</span>
        </button>
      </div>
      <div className="top-side top-end">
      {/* D1 (decision 5): one top row - the area's own tools sit here (CC1: File ▾, its views, live, undo / redo) */}
      {area === "recordings" && <RecordingsTools />}
      {area === "sweeps" && <Suspense fallback={null}><SweepsTools /></Suspense>}
      {/* CC1: the choices made once - language, theme - are in Settings (and the palette), not three buttons here */}
      <button className="iconbtn" onClick={() => useApp.setState({ settingsOpen: true })} title={`${t("settings")} (Ctrl+,)`} aria-label={t("settings")}>
        <Icon.Settings />
      </button>
      <button className="btn menubar-btn" aria-haspopup="menu" onClick={helpMenu}>{t("menuHelp")}</button>
      </div>
    </header>
  );
}

/** UP3b (owner, 2026-12-16): the version, always in sight beside the app's name - the one the server reports (the
 *  updates state's); a click opens Settings ▸ Updates. Help ▸ About still says it in a sentence. */
function AppVersion() {
  const t = useT();
  const v = useApp((s) => s.upgVersion);
  // UPp: the server writes the version into the page (store pageVersion), so the chip is here at the first render;
  // without it (the dev server) a hidden stand-in of the same width keeps the row from moving when it comes
  if (!v) return <span className="app-version app-version-pending" aria-hidden="true"><bdi dir="ltr">v0.00.0</bdi></span>;
  return (
    <button className="app-version" onClick={() => { void upd().then((m) => m.openUpdatesSettings()); }} title={t("upgVersionHint", { v })} aria-label={t("upgVersionHint", { v })}>
      <bdi dir="ltr">v{v}</bdi>
    </button>
  );
}

/** UR6: the work's name - its session file, or "Untitled" - with a dot while it has unsaved changes; a click saves it. */
function WorkName() {
  const t = useT();
  const path = useApp((s) => s.sessionPath);
  const unsaved = useApp((s) => s.wsRev !== s.savedRev);
  // H: with nothing open and nothing done there is no work to name
  const none = useApp((s) => !s.sessionPath && !s.runs.length && s.wsRev === s.savedRev);
  const name = path ? (path.split(/[\\/]/).pop() ?? path).replace(/\.svsession$/i, "") : t("wsUntitled");
  const tip = `${path ?? t("wsUntitled")}${unsaved ? ` · ${t("wsUnsaved")}` : ""}\n${t("wsSaveHint")} (Ctrl+S)`;
  if (none) return null;
  return (
    <button className={`work-name${unsaved ? " unsaved" : ""}`} onClick={() => { void saveSession(); }} title={tip}
      aria-label={`${name}${unsaved ? `, ${t("wsUnsaved")}` : ""} - ${t("wsSaveHint")}`}>
      <span className="work-name-text">{name}</span>{unsaved && <span className="work-dot" aria-hidden="true">●</span>}
    </button>
  );
}

/** The work areas (Mission Planner style): with one area only its name shows - no tabs to explain;
 *  the switch appears when a second area is registered in areas.ts. */
function AreaSwitcher() {
  const t = useT();
  const area = useApp((s) => s.area);
  // TR5 (owner, 2026-12-04: "the report in a general place, not under Recordings"): the one report document is for
  // every area - Report beside the areas shows it (it is kept with the work, as before: one document, one editor).
  // TR7: pressing Report again goes back to the area it was opened from; an area's button while it shows goes there
  const report = useApp((s) => s.area === "recordings" && s.panel === "report");
  if (AREAS.length < 2) return <span className="area-name" aria-current="page">{t(areaDef(area).label)}</span>;
  return (
    <nav className="areas" aria-label={t("workAreas")}>
      {AREAS.map((a) => {
        const on = a.id === area && !(a.id === "recordings" && report);
        return <button key={a.id} className={`area-btn${on ? " on" : ""}`} aria-current={on ? "page" : undefined}
          onClick={() => useApp.setState(report ? { area: a.id, panel: null, reportFrom: null } : { area: a.id })}>{t(a.label)}</button>;
      })}
      <button className={`area-btn area-report${report ? " on" : ""}`} aria-current={report ? "page" : undefined} data-area="report"
        onClick={() => (report ? actions.closeReport() : actions.openReport())}>{t("report")}</button>
    </nav>
  );
}

/** D1: the Recordings area has no bar of its own any more (one top row: its tools are in TopBar, its plot
 *  tabs in the stage bar). Kept so App's area table stays as it is. */
export function RecordingsBar() {
  return null;
}

/** The Recordings area's tools in the top row (CC1): File ▾ (open, recent, refresh, follow, clear, session, export, live
 *  links), Refresh and Live while a file on the disk calls for them, undo / redo. Live follows the open files (and MAVLink): it is the Recordings area's, not the app's. */
function RecordingsTools() {
  const t = useT();
  const streaming = useApp((s) => s.streaming);
  const liveStarting = useApp((s) => s.liveStarting);
  const liveMenu = useApp((s) => s.liveMenuOpen);
  const setLiveMenu = (v: boolean) => useApp.setState({ liveMenuOpen: v });
  const mav = useApp((s) => s.mavlink);
  const link = useApp((s) => s.rawlink);
  const mavOn = !!mav?.running;
  const past = useApp((s) => s.past.length);
  const future = useApp((s) => s.future.length);
  const hasRuns = useApp((s) => s.runs.some((r) => r.format !== "derived"));
  const newerKey = useApp((s) => s.runs.filter((r) => r.id in s.newerOnDisk).map((r) => r.name).join("\n"));
  const newer = newerKey ? newerKey.split("\n") : [];
  const at = menuAt;
  // review C3 + CC1: one labelled File ▾ - what is done with files and the session (the Files panel's + stays that
  // list's own add; Ctrl+O, Ctrl+S and the palette reach the same)
  const fileMenu = async (e: React.MouseEvent) => {
    const pos = at(e, 300);
    // the menu never waits for a busy server: the recent files as they are known (they are asked for again with every opening)
    await soon(refreshRecent());
    const recent = recentToOpen(8);
    const SEP = { label: "", run: () => {}, sep: true };
    openMenu(pos, [
      { label: `${t("openFiles")}…`, keys: "Ctrl+O", run: () => useApp.setState({ browserOpen: true }) },
      { label: `${t("openSession")}…`, keys: "Ctrl+Shift+O", run: () => { void openSession(); } },
      ...(useApp.getState().lastWork ? [{ cmd: "lastwork", label: t("lastWorkMenu"), run: () => { void openLastWork(); } }] : []),
      { label: t("recentFiles"), run: () => {}, disabled: !recent.length,
        items: recent.map((x) => ({ label: x.exists ? `${x.name}  ·  ${x.folder}` : `${x.name}  ·  ${t("notFound")}`,
          run: () => { void openPaths([x.path]); }, disabled: !x.exists })) },
      // RW-1.7: the same work on other files - an action on the whole work, so here (was an unnamed icon in the Data
      // panel's head, beside two link icons)
      { cmd: "retarget-current", label: t("replaceInputFiles"), disabled: !hasRuns, why: t("capNeedsFile"), run: () => { void startRetarget(); } },
      // H (2026-12-25): what is done with the open files now and then - here, not three buttons in the row
      { cmd: "refreshall", label: t("refreshAll"), keys: "F5", disabled: !hasRuns, why: t("capNeedsFile"), run: () => { void refreshAll(); } },
      { cmd: "live", label: t(streaming ? "liveMenuStop" : "liveMenuStart"), disabled: !hasRuns, why: t("capNeedsFile"), run: () => { void toggleLive(); } },
      { cmd: "clear", label: t("clearMenu"), disabled: !hasRuns, why: t("capNeedsFile"), run: () => {}, ...(hasRuns ? { items: clearMenuItems() } : {}) },
      SEP,
      { cmd: "savesession", label: t("saveSession"), keys: "Ctrl+S", run: saveSession },
      // US-1: "save my layout for another file" was looked for here - a session is these files and this work, a
      // template the same view for other files (its one visible place; Ctrl+K and a tab's right-click reach it too)
      { cmd: "tplSave", label: t("tplMenuSaveFile"), disabled: !hasRuns, why: t("capNeedsFile"), run: saveAsTemplate },
      // E1: a part of a recording as a new file - a file action, beside Save
      { cmd: "exportrec", label: t("xrMenu"), disabled: !hasRuns, run: () => useApp.setState({ exportRecOpen: true }) },
      SEP,
      // T12 / LINK1: a MAVLink or byte link recorded to a file that opens and is followed live. UR7: the ONE place of the
      // live links and settings (Ctrl+K reaches it too; the Live button only starts / stops, a pill shows each running link)
      { label: `${t("liveSettings")}…`, run: () => setLiveMenu(true) },
    ]);
  };
  return (
    <span className="area-tools" role="toolbar" aria-label={t(areaDef("recordings").label)}>
      <button className="btn file-menu-btn" aria-haspopup="menu" aria-label={t("topFile")} title={t("topFileHint")} onClick={fileMenu}>
        <Icon.Folder /><span className="hide-compact">{t("topFile")}</span> <Icon.Chevron width={12} height={12} />
      </button>
      {/* H (2026-12-25): both stand here only while a file on the disk is newer than what is shown (or is being written);
          always in File ▾, F5 and Ctrl+K */}
      {newer.length > 0 && <button className="btn refresh-btn" onClick={() => { void refreshAll(); }}
        title={`${t(newer.length === 1 ? "topRefreshOne" : "topRefreshMany", { name: newer[0], n: newer.length })} (${shownKeys("F5")})`} aria-label={t("refreshAll")}>
        <Icon.Reload /><span className="hide-compact">{t("topRefresh")}</span>
      </button>}
      {(newer.length > 0 || liveStarting || streaming || mavOn || !!link?.running) && <span className="live-group">
        <button className={`btn live-btn${streaming ? " on" : ""}`} aria-pressed={streaming} disabled={liveStarting} onClick={toggleLive}
          title={streaming ? t("liveStopHint") : t("liveStartHint")} aria-label={liveStarting ? t("liveStarting") : t("stream")}>
          <Icon.Live /> <span className="live-label">{liveStarting ? t("liveStarting") : t("stream")}</span>
        </button>
        <LinkPills onOpen={() => setLiveMenu(true)} />
      </span>}
      {liveMenu && <LiveLinks onClose={() => setLiveMenu(false)} />}
      {(hasRuns || past > 0 || future > 0) && <>
      <span className="sep" />
      <button className="iconbtn" disabled={!past} onClick={useApp.getState().undo} title={`${t("undo")} (Ctrl+Z)`} aria-label={t("undo")}><Icon.Undo /></button>
      <button className="iconbtn" disabled={!future} onClick={useApp.getState().redo} title={`${t("redo")} (Ctrl+Y)`} aria-label={t("redo")}><Icon.Redo /></button>
      </>}
    </span>
  );
}

/** The Inspector's switch (CC1: about the plots - the stage bar's right end; off while a page is in the plots' place,
 *  UX5.1: the Inspector comes back with them). */
export function InspectorToggle() {
  const t = useT();
  const inspectorOpen = useApp((s) => s.inspectorOpen);
  const onPage = useApp(pageOnScreen);
  return (
    <button className="iconbtn insp-toggle" aria-pressed={inspectorOpen && !onPage} disabled={onPage} onClick={() => setInspectorByUser(!inspectorOpen)}
      aria-label={t("inspector")} title={onPage ? t("inspectorOnPage") : t("inspector")}><Icon.Inspector /></button>
  );
}

/** D1 (decision 5): the plot tabs - about the plots, so in the stage bar (StageBar renders this): rename,
 *  reorder, close, drop a plot on a tab, the views menu (+ ▾). */
export function PlotTabs() {
  const t = useT();
  const ws = useApp((s) => s.ws);
  const plotDrag = useApp((s) => s.plotDrag);
  const lang = useApp((s) => s.lang);
  const [editing, setEditing] = useState<string | null>(null);
  const at = menuAt;
  // F22: with many tabs the strip scrolls (its scrollbar is hidden): the wheel scrolls it, the active
  // tab is kept in view, and an "All tabs" list reaches every tab
  const strip = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState(false);
  useEffect(() => {
    const el = strip.current;
    if (!el) return;
    // UAT: when the strip narrows (its "all tabs" button appears with a new tab) the active tab stays in view
    const check = () => {
      setOverflow(el.scrollWidth > el.clientWidth + 1);
      el.querySelector<HTMLElement>(".tab.active")?.scrollIntoView({ block: "nearest", inline: "nearest" });
    };
    check();
    const ro = new ResizeObserver(check);
    ro.observe(el);
    return () => ro.disconnect();
  }, [ws.tabs.length]);
  useEffect(() => {
    strip.current?.querySelector<HTMLElement>(".tab.active")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [ws.activeTab, ws.tabs.length]);
  useEdgeFade(strip, `${ws.tabs.length}|${ws.activeTab}|${editing}`);      // LK-1: a tab cut at the strip's edge fades out there
  const onStripWheel = (e: React.WheelEvent) => {
    const el = strip.current;
    if (!el || Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return;      // a horizontal wheel / touchpad scrolls by itself
    el.scrollLeft += document.documentElement.dir === "rtl" ? -e.deltaY : e.deltaY;
  };
  const allTabsMenu = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const rtl = document.documentElement.dir === "rtl";
    openMenu({ clientX: rtl ? Math.max(8, r.right - 240) : r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent,
      ws.tabs.map((tab, i) => ({ label: `${tab.id === ws.activeTab ? "✓ " : "\u2003"}${shownTabName(tab, i, lang)}${tabOwner(tab, runs) ? ` · ${shortFile(fileLabel(runs, tabOwner(tab, runs)!.id))}` : ""}`,
        run: () => actions.switchTab(tab.id) })));
  };
  // U1: the tabs a template left out, a click away - one button per template, its files still open
  const runs = useApp((s) => s.runs);
  const more = (ws.moreTabs ?? []).filter((m) => m.tabs.length && moreUsable(m, runs));
  // one button even for several templates (a section each), so the tab bar does not fill up
  const nameOf = (m: MoreTabs) => (m.builtin ? tx(m.name) : m.name);
  const moreItems = (m: MoreTabs, head: boolean): MenuItem[] => [
    ...(head ? [{ label: m.tabs.length === 1 ? t("moreTabsOne", { name: nameOf(m) }) : t("moreTabs", { n: m.tabs.length, name: nameOf(m) }), run: () => {}, disabled: true }] : []),
    ...m.tabs.map((n) => ({ label: (head ? "\u2003" : "") + (m.builtin ? tx(n) : n), run: () => { openMoreTabs(m, [n]); } })),
    ...(m.tabs.length > 1 ? [{ label: (head ? "\u2003" : "") + t("moreTabsAll", { n: m.tabs.length }), run: () => { openMoreTabs(m, m.tabs); } }] : []),
    { label: (head ? "\u2003" : "") + t("moreTabsDismiss"), run: () => forgetMore(m.tpl) },
  ];
  // U9 (owner, 2026-11-07): one menu for views - a new one, from a template, and the tabs templates
  // left out (U1's "+N more", a section per template)
  const viewsMenu = (e: React.MouseEvent) => openMenu(at(e, 280), [
    { cmd: "tab", label: t("addTab"), run: actions.addTab },
    { cmd: "templates", label: t("tplMenuOpen"), run: () => openTemplates() },
    ...more.flatMap((m) => [{ label: "", run: () => {}, sep: true }, ...moreItems(m, true)]),
  ]);
  const moreN = more.reduce((a, m) => a + m.tabs.length, 0);
  const moreLabel = more.length > 1 ? t("moreTabsN", { n: moreN })
    : more.length ? (moreN === 1 ? t("moreTabsOne", { name: nameOf(more[0]) }) : t("moreTabs", { n: moreN, name: nameOf(more[0]) })) : "";

  return (
    <nav className="tabs-wrap">
      <div className="tabs" role="tablist" ref={strip} onWheel={onStripWheel}>
        {ws.tabs.map((tab, i) => {
          const name = shownTabName(tab, i, lang), owner = tabOwner(tab, runs);      // (a check's tab says whose it is when more than one recording is open)
          return (
            <div key={tab.id} role="tab" aria-selected={tab.id === ws.activeTab} tabIndex={0} draggable
              onDragStart={(e) => { e.dataTransfer.setData("application/x-sv-tab", tab.id); e.dataTransfer.effectAllowed = "copyMove"; dragOutStart(e, tab, undefined, name); }}
              onDragEnd={(e) => dragOutEnd(e, tab)}
              onDragOver={(e) => {
                if (e.dataTransfer.types.includes("application/x-sv-tab")) e.preventDefault();
                // L10: a plot dragged by its handle moves to this tab (Ctrl: a copy)
                if (e.dataTransfer.types.includes(PLOT_ID_MIME)) { e.preventDefault(); e.dataTransfer.dropEffect = e.ctrlKey ? "copy" : "move"; e.currentTarget.classList.add("plot-drop"); }
              }}
              onDragLeave={(e) => e.currentTarget.classList.remove("plot-drop")}
              onDrop={(e) => {
                e.currentTarget.classList.remove("plot-drop");
                const pid = e.dataTransfer.getData(PLOT_ID_MIME);
                if (pid) { e.preventDefault(); useApp.setState({ plotDrag: null }); actions.movePlotToTab(pid, tab.id, undefined, e.ctrlKey); return; }
                const id = e.dataTransfer.getData("application/x-sv-tab"); if (id) actions.moveTab(id, i);
              }}
              onContextMenu={(e) => openMenu(e, [
                { cmd: "tab-rename", label: t("renameTab"), run: () => setEditing(tab.id) },
                { cmd: "duptab", label: t("duplicateTab"), run: () => actions.duplicateTab(tab.id) },
                { label: t("saveTemplate") + "…", run: () => { actions.switchTab(tab.id); useApp.setState({ templatesOpen: true, templatesNew: "tab" }); } },
                { label: t("cfSendTab"), run: () => { void sendToConfluence(tab); } },   // CP4
                { label: t("clipTab"), run: () => { void copyForConfluence(tab); } },   // CP1
                { cmd: "rdtab", label: t("rdAddToReport"), run: () => addToReport(tab) },   // RE1
                // LY4: every line of one recording in this tab as the same signal of another
                ...(() => { const it = insteadItem(tab.plots); return it ? [{ label: "", run: () => {}, sep: true }, it] : []; })(),
                { label: "", run: () => {}, sep: true },
                { cmd: "closetab", label: t("closeTab"), run: () => actions.closeTab(tab.id) },
                { label: t("closeOthers"), run: () => actions.closeOtherTabs(tab.id), disabled: ws.tabs.length < 2 },
              ])}
              className={`tab${tab.id === ws.activeTab ? " active" : ""}${plotDrag ? " plot-drop-ok" : ""}`}
              onClick={() => actions.switchTab(tab.id)}
              onDoubleClick={() => setEditing(tab.id)}
              // middle click closes the tab. On mousedown/up, not auxclick: on Windows (Edge / WebView2) a
              // middle press over the scrollable tab strip starts autoscroll and no auxclick follows
              onMouseDown={(e) => { if (e.button === 1) e.preventDefault(); }}
              onMouseUp={(e) => { if (e.button === 1) { e.preventDefault(); actions.closeTab(tab.id); } }}
              onKeyDown={(e) => { if (e.key === "Enter") actions.switchTab(tab.id); if (e.key === "F2") setEditing(tab.id); }}>
              {editing === tab.id ? (
                <input autoFocus defaultValue={tab.name} placeholder={name} onClick={(e) => e.stopPropagation()}
                  onBlur={(e) => { actions.renameTab(tab.id, e.target.value.trim()); setEditing(null); }}
                  onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") setEditing(null); }} />
              ) : <span title={[checkHint(tab, t), owner && fileLabel(runs, owner.id)].filter(Boolean).join("\n") || undefined}>{name}{owner && <span className="tab-file"><bdi>{shortFile(fileLabel(runs, owner.id))}</bdi></span>}</span>}
              <span className="x" role="button" aria-label={t("closeTab")} title={t("closeTab")}
                onClick={(e) => { e.stopPropagation(); actions.closeTab(tab.id); }}><Icon.X width={12} height={12} /></span>
            </div>
          );
        })}
      </div>
        {overflow && (
          <button className="iconbtn tabs-all" aria-haspopup="menu" onClick={allTabsMenu}
            title={t("allTabs", { n: ws.tabs.length })} aria-label={t("allTabs", { n: ws.tabs.length })}>
            <Icon.Chevron width={14} height={14} /><span className="tabs-count">{ws.tabs.length}</span>
          </button>
        )}
        <span className="add-view">
          <button className="iconbtn" onClick={actions.addTab} title={t("addTab")} aria-label={t("addTab")}
            onContextMenu={viewsMenu}><Icon.Plus /></button>
          <button className={`iconbtn more-tabs${moreN ? " has" : ""}`} aria-haspopup="menu" onClick={viewsMenu}
            title={moreN ? `${t("viewsMenu")}\n${moreLabel}` : t("viewsMenu")} aria-label={moreN ? moreLabel : t("viewsMenu")}>
            <Icon.Chevron width={12} height={12} />{moreN > 0 && <span className="more-count">{t("moreViewsBadge", { n: moreN })}</span>}
          </button>
        </span>
      </nav>
  );
}
