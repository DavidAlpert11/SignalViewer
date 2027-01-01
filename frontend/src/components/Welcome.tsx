/* The welcome screen with no file open: what the app is for, open files, the examples (A3: moved
   out of App.tsx with the examples' labels). SX11 (owner, 2026-12-13): examples in front - a gallery filtered by area
   takes the main column (FD-1: the ways into Sweeps are one line under it); where you left off is a compact list beside it. */
import { forgetEditing } from "../reportLook";
import { marked } from "../i18n/drawn";
import { unfold } from "../fewer";
import { useEffect, useState } from "react";
import { api, type ExampleId, type ExampleOpen, type Template } from "../api";
import { useApp } from "../store";
import { translate, useT, type TKey } from "../i18n";
import { Icon } from "../icons";
import { addDataExts } from "../values";
import { applyState, confirmReplaceWork, openLastWork, openPaths, startRetarget } from "../files";
import { requestStudy } from "../sweeps/studyOpen";
import { requestAreaExample } from "../areaExample";
import { summarizeFolder } from "../folderSummary";
import { startDemoGuide } from "../demoGuide";
import { preloadMap } from "../mapPreload";
import { openLayoutExample, studyOpened, sweepAnswered } from "../templateExample";
import { EXAMPLE_AREAS_ORDER, galleryIds, type ExampleArea } from "../exampleTasks";
import { startTour } from "./Tour";
import { CAPABILITIES } from "../capabilities";

export const EXAMPLE_LABEL = { ardupilot: "exampleArdupilot", bench: "exampleBench", servoStep: "exampleServoStep", simVsFlight: "exampleSimVsFlight", gncEndToEnd: "exampleGnc", bridgeInspection: "exampleBridge", ballistics: "exampleBallistics", investigate: "exampleInvestigate", engineMap: "exampleEngineMap", serialLink: "exampleSerialLink", gpsNmea: "exampleGpsNmea", canBus: "exampleCanBus", reportDemo: "exampleReportDemo", sweepTable: "exampleSweepTable", sweepAssumptions: "exampleSweepAssumptions", folderOfFlights: "exampleFolderOfFlights", smartSweepDemo: "exampleSmartSweepDemo", runEnvelope: "exampleRunEnvelope", homework: "exampleHomework", gncSplit: "exampleGncSplit", paramChange: "exampleParamChange", navFault: "exampleNavFault" } as const satisfies Record<ExampleId, string>;
const EXAMPLE_DESC = { ardupilot: "exampleArdupilotDesc", bench: "exampleBenchDesc", servoStep: "exampleServoStepDesc", simVsFlight: "exampleSimVsFlightDesc", gncEndToEnd: "exampleGncDesc", bridgeInspection: "exampleBridgeDesc", ballistics: "exampleBallisticsDesc", investigate: "exampleInvestigateDesc", engineMap: "exampleEngineMapDesc", serialLink: "exampleSerialLinkDesc", gpsNmea: "exampleGpsNmeaDesc", canBus: "exampleCanBusDesc", reportDemo: "exampleReportDemoDesc", sweepTable: "exampleSweepTableDesc", sweepAssumptions: "exampleSweepAssumptionsDesc", folderOfFlights: "exampleFolderOfFlightsDesc", smartSweepDemo: "exampleSmartSweepDemoDesc", runEnvelope: "exampleRunEnvelopeDesc", homework: "exampleHomeworkDesc", gncSplit: "exampleGncSplitDesc", paramChange: "exampleParamChangeDesc", navFault: "exampleNavFaultDesc" } as const satisfies Record<ExampleId, string>;
const EXAMPLE_ICON = { ardupilot: Icon.Globe, bench: Icon.Analysis, servoStep: Icon.Analysis, simVsFlight: Icon.Compare, gncEndToEnd: Icon.Globe, bridgeInspection: Icon.Globe, ballistics: Icon.Globe, investigate: Icon.Search, engineMap: Icon.Analysis, serialLink: Icon.Log, gpsNmea: Icon.Globe, canBus: Icon.Log, reportDemo: Icon.Report, sweepTable: Icon.Table, sweepAssumptions: Icon.Compare, folderOfFlights: Icon.Table, smartSweepDemo: Icon.Reload, runEnvelope: Icon.Reload, homework: Icon.Analysis, gncSplit: Icon.Globe, paramChange: Icon.Search, navFault: Icon.Search } satisfies Record<ExampleId, unknown>;

/** UR18: the examples that open on a map (their map's code is fetched as the pointer reaches the card) */
const MAP_EXAMPLES = new Set<ExampleId>(["ardupilot", "ballistics", "gpsNmea", "canBus"]);

type Example = { id: ExampleId; paths: string[]; open?: ExampleOpen; templates?: Template[] };

/** An example opened as a new user would: recordings with their layout (or their suggested view), a study in Sweeps. */
export function openExample(example: Example): void {
  // UAT2: an example opens beside the files already open, as File ▸ Open does - said once it is there, with the way
  // to see it alone
  const before = useApp.getState().runs.filter((r) => r.format !== "derived" && r.format !== "group").length;
  if (before && (!example.open || example.open === "layout")) {
    const st = useApp.getState();
    st.toast({ kind: "info", key: "example-beside", ms: 9000, text: translate(st.lang, "openedBesideNote", { n: before }) });
  }
  useApp.setState({ startOpen: false, demoGuide: null });
  if (MAP_EXAMPLES.has(example.id)) preloadMap();          // UR18: the map's code on its way while the files open
  // the packages write the example's recordings on first use (a second or two): its paths once they are there
  void api.prepareExample(example.id).then(openPrepared,
    (e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }));
}

/** the example's runs, in the order of its files - those just opened, or the ones that were open already */
function opened(paths: string[], ids: string[] | undefined): string[] {
  if (ids?.length === paths.length) return ids;
  const runs = useApp.getState().runs;
  return paths.map((p) => runs.find((r) => r.path === p)?.id).filter((x): x is string => !!x);
}

function openPrepared(ex: Example): void {
  const last = ex.paths[ex.paths.length - 1];
  // a Sweeps example's line comes once its study (its table, with its answer) is on screen
  if (ex.open === "study") { requestStudy(last, ex.id === "smartSweepDemo"); void studyOpened().then((ok) => { if (ok) void startDemoGuide(ex.id, []); }); }
  else if (ex.open === "sweep") { requestAreaExample("sweeps", last); void sweepAnswered(last).then((ok) => { if (ok) void startDemoGuide(ex.id, []); }); }   // its .svsweep: the table and its question
  // FL1: a folder of recordings (its measures.json beside them) summed up, a row per recording in Sweeps
  else if (ex.open === "summary") void summarizeFolder(ex.paths[0].replace(/[\\/][^\\/]*$/, "")).then((ok) => { if (ok) void startDemoGuide(ex.id, []); });
  // the recordings opened with the example's own template (its tabs, the map's objects, the written report)
  else if (ex.open === "layout") void openLayoutExample(ex.id, ex.paths, ex.templates ?? []).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }));
  // RV5: once its view is open, the demo's line of what to do next (when it has one)
  else void openPaths(ex.paths, undefined, { autoView: true }).then((ids) => startDemoGuide(ex.id, opened(ex.paths, ids)));
}

/** W1: an example as a card with its picture (made by tools/make_readme_media.py --only examples, one per
 *  theme, language-neutral); a missing picture leaves the card as it was - the icon, the title, the line. */
function ExampleCard({ ex }: { ex: Example }) {
  const t = useT();
  const theme = useApp((s) => s.theme);
  const [broken, setBroken] = useState<string | null>(null);
  const src = `examples/${ex.id}.${theme}.webp`;
  const Ico = EXAMPLE_ICON[ex.id];
  const open = () => openExample(ex);
  const pic = broken !== src;
  const altKey = `exampleAlt_${ex.id}` as TKey;        // the six of Start here say what their picture shows
  const alt = t(altKey);
  // owner, 2026-12-14 ("an example card with no picture"): every card shows its picture; one whose picture did not
  // load keeps its icon in the picture's place (one height per row) - never an empty frame
  if (!pic) return (
    <button className="ex-card tile" data-example={ex.id} onClick={open}
      onPointerEnter={MAP_EXAMPLES.has(ex.id) ? preloadMap : undefined} onFocus={MAP_EXAMPLES.has(ex.id) ? preloadMap : undefined}>
      <span className="ex-pic ex-tile" aria-hidden="true"><Ico width={34} height={34} /></span>
      <span className="ex-text"><span className="ex-title">{t(EXAMPLE_LABEL[ex.id])}</span>
        <span className="ex-desc">{t(EXAMPLE_DESC[ex.id])}</span></span>
    </button>
  );
  return (
    <button className="ex-card pic" data-example={ex.id} onClick={open}
      onPointerEnter={MAP_EXAMPLES.has(ex.id) ? preloadMap : undefined} onFocus={MAP_EXAMPLES.has(ex.id) ? preloadMap : undefined}>
      <span className="ex-pic"><img src={src} alt={alt === altKey ? t(EXAMPLE_LABEL[ex.id]) : alt} loading="lazy" decoding="async"
        width={480} height={270} onError={() => setBroken(src)} /></span>
      <span className="ex-text"><span className="ex-title">{t(EXAMPLE_LABEL[ex.id])}</span>
        <span className="ex-desc">{t(EXAMPLE_DESC[ex.id])}</span></span>
    </button>
  );
}


type Filter = ExampleArea | "featured" | "all";
const FILTER_LABEL: Record<Filter, TKey> = { featured: "exAreaFeatured", all: "exAreaAll", flight: "exAreaFlight", signals: "exAreaSignals",
  messages: "exAreaMessages", sweeps: "exAreaSweeps", reports: "exAreaReports" };
const FILTERS: Filter[] = ["featured", "all", ...EXAMPLE_AREAS_ORDER];
const RECENT_SHOWN = 5;

/** SX8 / SX11: the guided cases of *Run from the app* under the gallery's Sweeps filter - sweeps/cases.ts, fetched with
 *  the filter (the Sweeps code stays out of the first screen); a click opens the case fresh with its checklist. */
type CasesMod = typeof import("../sweeps/cases");
function SweepCases() {
  const t = useT();
  const [mod, setMod] = useState<CasesMod | null>(null);
  useEffect(() => { void import("../sweeps/cases").then(setMod).catch(() => setMod(null)); }, []);
  if (!mod) return null;
  const open = (id: Parameters<CasesMod["openCase"]>[0]) => {
    useApp.setState({ startOpen: false });
    void mod.openCase(id).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }));
  };
  return (
    <div className="ex-cases" role="group" aria-labelledby="wh-cases">
      <h3 id="wh-cases" className="eyebrow">{t("whCasesTitle")}</h3>
      {mod.CASE_GROUPS.map((g) => (
        <div key={g} className="ex-cases-row">
          <span className="ex-cases-group">{t(`csGroup_${g}` as TKey)}</span>
          {mod.CASES.filter((c) => c.group === g).map((c) => (
            <button key={c.id} className="ex-filter ex-case" data-case={c.id} title={t(`csD_${c.id}` as TKey)}
              onClick={() => open(c.id)}>{t(`csT_${c.id}` as TKey)}</button>
          ))}
        </div>
      ))}
    </div>
  );
}

/** SX11: the ways into Sweeps (its own welcome's three columns), each a click that does its first step. The
 *  Sweeps code is fetched on the click (the area is lazy). */
type SweepsPath = "continue" | "have" | "run";
async function startSweeps(path: SweepsPath, t: ReturnType<typeof useT>): Promise<void> {
  const notifyErr = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message ?? e) });
  try {
    if (path === "continue") {
      // the last studies when there are (asked before the area restores anything), else the area's own welcome
      const { lastStudies } = await import("../sweeps/state");
      const names = await lastStudies();
      useApp.setState({ startOpen: false, area: "sweeps" });
      if (names.length) await (await import("../sweeps/reopen")).reopenLastStudies();
    } else if (path === "have") {
      useApp.setState({ startOpen: false, area: "sweeps" });
      await (await import("../sweeps/fileMenu")).openResults(t);
    } else {
      // the start screen, where a line that works is pasted - over a study that is open too
      (await import("../sweeps/studyStore")).chooseNewStudy();
      useApp.setState({ startOpen: false, area: "sweeps" });
    }
  } catch (e) { notifyErr(e); }
}

export default function Welcome() {
  const t = useT();
  const items = useApp((s) => s.recent);
  useEffect(() => { api.recent().then((r) => useApp.setState({ recent: r.items })).catch(() => {}); }, []);
  // T09: ready examples (a drone flight; three car runs to compare) - a first look in one click
  const [examples, setExamples] = useState<Example[]>([]);
  useEffect(() => { api.examples().then(setExamples).catch(() => setExamples([])); }, []);
  // T60: files of the user's own readers can be chosen and dropped like the built-in types
  useEffect(() => { api.readers().then((r) => addDataExts(r.readers.flatMap((x) => x.extensions))).catch(() => {}); }, []);
  const [filter, setFilter] = useState<Filter>("featured");
  const [allRecent, setAllRecent] = useState(false);
  // SX11: files and sessions in one list, newest first (the server's order) - five, the rest behind "More"
  // (the server lists the files, then the sessions: sorted here by when each was opened, so a session just saved is on top)
  const recent = items.filter((x) => x.kind === "file" || x.kind === "session")
    .map((x, i) => ({ x, i })).sort((a, b) => (Number(b.x.time) || 0) - (Number(a.x.time) || 0) || a.i - b.i).map((o) => o.x);
  const shownRecent = allRecent ? recent : recent.slice(0, RECENT_SHOWN);
  const openRecent = async (x: (typeof items)[number]) => {
    if (!x.exists) return;
    if (x.kind === "session" && !(await confirmReplaceWork())) return;
    useApp.setState({ startOpen: false });
    if (x.kind === "file") openPaths([x.path]);
    else {
      try { const r = await api.loadSession(x.path); await applyState(r.state, { announce: true }); forgetEditing(); useApp.setState({ sessionPath: x.path }); }
      catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    }
  };
  const forget = async (path: string) => useApp.setState({ recent: (await api.forgetRecent(path)).items });
  const hasRuns = useApp((s) => s.runs.length > 0);
  const lastWork = useApp((s) => s.lastWork);
  const lastNames = lastWork ? lastWork.files.slice(0, 3).join(", ") + (lastWork.files.length > 3 ? ", …" : "") : "";
  const have = examples.map((x) => x.id);
  const shown = galleryIds(filter, have).map((id) => examples.find((ex) => ex.id === id)).filter((ex): ex is Example => !!ex);
  // FD-1: Continue only when Sweeps has a study to continue (its autosave) - never on a first start
  const [sweepsLeft, setSweepsLeft] = useState(false);
  const [goOn, setGoOn] = useState("");
  useEffect(() => { let off = false; void import("../sweeps/state").then((m) => m.lastStudyName()).then((n) => { if (!off) setGoOn(n); }).catch(() => {}); return () => { off = true; }; }, []);
  useEffect(() => {
    let off = false;
    void import("../sweeps/api").then((m) => m.sweepApi.autosave()).then((r) => {
      const d = r.state as { studyFile?: string; studies?: unknown[] } | null;
      if (!off) setSweepsLeft(!!d && (!!d.studyFile || (d.studies?.length ?? 0) > 0));
    }).catch(() => {});
    return () => { off = true; };
  }, []);
  const paths = ([
    { id: "continue", title: "wlContinue", hint: "whContinueHint" },
    { id: "have", title: "nsHave", hint: "whHaveHint" },
    { id: "run", title: "ssRunTitle", hint: "whRunHint" },
  ] satisfies { id: SweepsPath; title: TKey; hint: TKey }[]).filter((p) => p.id !== "continue" || sweepsLeft);
  return (
    <div className="welcome welcome-top">
      {hasRuns && <button className="btn outline welcome-back" onClick={() => useApp.setState({ startOpen: false })}>
        <span aria-hidden="true">{"←"}</span> {t("startBack")}</button>}
      <div className={`welcome-card welcome-home${examples.length ? " with-examples" : ""}`}>
        <header className="welcome-head">
          <svg className="trace" viewBox="0 0 220 64" aria-hidden="true">
            <path d="M0 40 C 18 40, 22 14, 40 14 S 62 54, 80 54 S 102 22, 120 22 S 142 46, 160 46 S 190 30, 220 30"
              fill="none" stroke="var(--muted)" strokeWidth="2" strokeLinecap="round" />
            <line x1="132" y1="2" x2="132" y2="62" stroke="var(--amber)" strokeWidth="1.6" />
            <rect x="133" y="2" width="34" height="13" fill="var(--amber)" />
          </svg>
          <div className="welcome-head-text">
            <h1>{t("dropTitle")}</h1>
            <p className="tagline">{t("welcomeTagline")}</p>
            <p className="welcome-formats">{t("dropHint")}</p>
          </div>
          {/* UR5: the side panel is closed on an empty start - the tour's "Open files" step points here (the panel's, once open) */}
          <button className="btn primary lg" onClick={() => useApp.setState({ browserOpen: true })} data-tour={hasRuns ? undefined : "open"}>
            <Icon.Folder /> {t("openFiles")}
          </button>
        </header>
        <div className="welcome-cols">
          <div className="welcome-main">
            {examples.length > 0 && (
              <section className="welcome-examples" aria-labelledby="wh-examples">
                <div className="examples-head">
                  <h2 id="wh-examples" className="examples-title eyebrow">{t("examplesTitle")}</h2>
                  {/* the gallery by area: the six to start with, all of them, or one area's */}
                  <div className="ex-filters" role="group" aria-label={t("exAreaLabel")}>
                    {/* H: the areas of the gallery come with *All* - six cards do not need seven filters */}
                    {(filter === "featured" ? FILTERS.slice(0, 2) : FILTERS).map((f) => {
                      const n = galleryIds(f, have).length;
                      return n > 0 && (
                        <button key={f} className={`ex-filter${filter === f ? " on" : ""}`} data-area={f} aria-pressed={filter === f}
                          onClick={() => setFilter(f)}>{t(FILTER_LABEL[f])}{f !== "featured" && <span className="ex-filter-n"> {n}</span>}</button>
                      );
                    })}
                  </div>
                </div>
                <div className="examples-line" data-filter={filter}>
                  {shown.map((ex) => <ExampleCard key={ex.id} ex={ex} />)}
                </div>
                {filter === "sweeps" && <SweepCases />}
                {filter !== "featured" && <p className="hint examples-more">{t("examplesMore")}</p>}
              </section>
            )}
            {/* FD-1: the examples come first. Under them, one line into Sweeps (its own welcome has the three ways as
                cards; Continue only when a study was left there) and how to name what you log */}
            <div className="welcome-also">
              <div className="welcome-sweeps" role="group" aria-labelledby="wh-sweeps">
                <span id="wh-sweeps" className="welcome-sweeps-lead">{t("whSweepsTitle")}</span>
                {paths.map((p) => (
                  <button key={p.id} className="linklike sweeps-path" data-path={p.id} title={t(p.hint)} onClick={() => { void startSweeps(p.id, t); }}>{t(p.title)}</button>
                ))}
              </div>
              {/* H: the ways in that need no file - they left the rail and the top row for here (and File ▾, Ctrl+K) */}
              <div className="welcome-sweeps welcome-live" role="group" aria-labelledby="wh-live">
                <span id="wh-live" className="welcome-sweeps-lead">{t("whLiveTitle")}</span>
                <button className="linklike live-path" title={t("whLiveLinkHint")} onClick={() => useApp.setState({ startOpen: false, liveMenuOpen: true })}>{t("whLiveLink")}</button>
                <button className="linklike messages-path" title={t("whMessagesHint")} onClick={() => { unfold("messages"); useApp.setState({ startOpen: false, panel: "messages", panelChosen: true }); }}>{t("msgPanel")}</button>
              </div>
              <button className="linklike know-naming" title={t("capNamingDesc")} onClick={() => useApp.setState({ namingOpen: true })}>{t("capNamingTitle")}</button>
            </div>
          </div>
          <aside className="welcome-side">
            {/* people test 17: the app opened with no word of the study one was in */}
            {goOn && (
              <div className="last-work go-on">
                <button className="btn primary sw-go-on" onClick={() => { void startSweeps("continue", t); }}><Icon.Open /> {t("ssGoOnWith", { name: marked`\u2068${goOn}\u2069` })}</button>
                <span className="hint">{t("areaSweeps")}</span>
              </div>
            )}
            {/* 1.40: the app starts empty - the last work is one click away */}
            {lastWork && (
              <div className="last-work">
                <h3 className="eyebrow">{t("lastWorkTitle")}</h3>
                <button className="btn outline last-work-open" onClick={openLastWork} title={lastWork.files.join("\n")}>
                  <Icon.Open /> {t("lastWorkOpen")}
                </button>
                <span className="hint last-work-names">{t(lastWork.files.length === 1 ? "lastWorkOne" : "lastWorkFiles", { n: lastWork.files.length, names: lastNames })}</span>
              </div>
            )}
            {recent.length > 0 && (
              <div className="recent">
                <div className="recent-col">
                  <h3 className="eyebrow">{t("recentTitle")}</h3>
                  {shownRecent.map((x) => (
                    <div key={x.path} className={`recent-row${x.exists ? "" : " gone"}`} data-kind={x.kind}>
                      <button className="recent-open" disabled={!x.exists} onClick={() => openRecent(x)} title={x.path}>
                        {x.kind === "session" ? <Icon.Open /> : <Icon.File />}<span className="recent-name">{x.name}</span>
                        <span className="recent-folder">{x.exists ? x.folder : t("notFound")}</span>
                      </button>
                      {x.kind === "session" && x.exists && (
                        <button className="iconbtn sm" onClick={() => startRetarget(x.path)} aria-label={t("withNewFiles")} title={t("withNewFiles")}><Icon.Replace /></button>
                      )}
                      <button className="iconbtn sm" onClick={() => forget(x.path)} aria-label={t("forget")} title={t("forget")}><Icon.X /></button>
                    </div>
                  ))}
                  {recent.length > RECENT_SHOWN && (
                    <button className="linklike recent-more" aria-expanded={allRecent} onClick={() => setAllRecent(!allRecent)}>
                      {allRecent ? t("recentLess") : t("recentMore", { n: recent.length - RECENT_SHOWN })}</button>
                  )}
                </div>
              </div>
            )}
            {/* owner, 2026-12-08: "many abilities, not clear how a user gets to know them" - the map of what it can
                do, as a card beside the work (not only in Help); naming the signals is under the examples (FD-1) */}
            <div className="know" role="group" aria-label={t("capKnow")}>
              <button className="know-card know-caps" onClick={() => useApp.setState({ capsOpen: true })}>
                <span className="know-ico" aria-hidden="true"><Icon.Search /></span>
                <span className="know-text"><span className="know-head">{t("capCardTitle")}</span>
                  <span className="know-desc">{t("capCardDesc", { n: CAPABILITIES.length })}</span></span>
              </button>
              <span className="know-links">
                <button className="linklike know-tour" onClick={startTour}>{t("capTourLink")}</button>
                <button className="linklike know-guide" onClick={() => useApp.setState({ guideOpen: true })}>{t("capGuideLink")}</button>
              </span>
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
}
