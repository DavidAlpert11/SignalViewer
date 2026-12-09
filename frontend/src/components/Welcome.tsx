/* The welcome screen with no file open: what the app is for, open files, the examples (A3: moved
   out of App.tsx with the examples' labels). */
import { useEffect, useState } from "react";
import { api, type ExampleId, type Template } from "../api";
import { useApp } from "../store";
import { useT, type TKey } from "../i18n";
import { Icon } from "../icons";
import { addDataExts } from "../values";
import { applyState, confirmReplaceWork, openLastWork, openPaths, startRetarget } from "../files";
import { requestStudy } from "../sweeps/studyOpen";
import { requestAreaExample } from "../areaExample";
import { summarizeFolder } from "../folderSummary";
import { DEMOS, startDemoGuide } from "../demoGuide";
import { preloadMap } from "../mapPreload";
import { openLayoutExample, openTemplateExample } from "../templateExample";
import { startTour } from "./Tour";
import { CAPABILITIES } from "../capabilities";

export const EXAMPLE_LABEL = { servoStep: "exampleServoStep", processPlant: "exampleProcessPlant", monteCarlo: "exampleMonteCarlo", cruiseSimVsTest: "exampleCruise", flight: "exampleFlight", twoFlights: "exampleTwoFlights", car: "exampleCar", bench: "exampleBench", ardupilot: "exampleArdupilot", simVsFlight: "exampleSimVsFlight", investigate: "exampleInvestigate", folderOfFlights: "exampleFolderOfFlights", commonGains: "exampleCommonGains", smartSweepDemo: "exampleSmartSweepDemo", sweepTable: "exampleSweepTable", sweepAcross: "exampleSweepAcross", sweepAssumptions: "exampleSweepAssumptions", reportDemo: "exampleReportDemo", serialLink: "exampleSerialLink", linkStructure: "exampleLinkStructure", channel: "exampleChannel", gpsNmea: "exampleGpsNmea", automations: "exampleAutomations", gncEndToEnd: "exampleGnc", bridgeInspection: "exampleBridge", engineMap: "exampleEngineMap", reportFullTemplate: "exampleReportFull", reportSweepsTemplate: "exampleReportSweeps", reportCombinedTemplate: "exampleReportCombined", ballistics: "exampleBallistics", canBus: "exampleCanBus" } as const satisfies Record<ExampleId, string>;
const EXAMPLE_DESC = { servoStep: "exampleServoStepDesc", processPlant: "exampleProcessPlantDesc", monteCarlo: "exampleMonteCarloDesc", cruiseSimVsTest: "exampleCruiseDesc", flight: "exampleFlightDesc", twoFlights: "exampleTwoFlightsDesc", car: "exampleCarDesc", bench: "exampleBenchDesc", ardupilot: "exampleArdupilotDesc", simVsFlight: "exampleSimVsFlightDesc", investigate: "exampleInvestigateDesc", folderOfFlights: "exampleFolderOfFlightsDesc", commonGains: "exampleCommonGainsDesc", smartSweepDemo: "exampleSmartSweepDemoDesc", sweepTable: "exampleSweepTableDesc", sweepAcross: "exampleSweepAcrossDesc", sweepAssumptions: "exampleSweepAssumptionsDesc", reportDemo: "exampleReportDemoDesc", serialLink: "exampleSerialLinkDesc", linkStructure: "exampleLinkStructureDesc", channel: "exampleChannelDesc", gpsNmea: "exampleGpsNmeaDesc", automations: "exampleAutomationsDesc", gncEndToEnd: "exampleGncDesc", bridgeInspection: "exampleBridgeDesc", engineMap: "exampleEngineMapDesc", reportFullTemplate: "exampleReportFullDesc", reportSweepsTemplate: "exampleReportSweepsDesc", reportCombinedTemplate: "exampleReportCombinedDesc", ballistics: "exampleBallisticsDesc", canBus: "exampleCanBusDesc" } as const satisfies Record<ExampleId, string>;
const EXAMPLE_ICON = { servoStep: Icon.Analysis, processPlant: Icon.Analysis, monteCarlo: Icon.Table, cruiseSimVsTest: Icon.Compare, flight: Icon.Globe, twoFlights: Icon.Compare, car: Icon.Table, bench: Icon.Analysis, ardupilot: Icon.Log, simVsFlight: Icon.Analysis, investigate: Icon.Search, folderOfFlights: Icon.Table, commonGains: Icon.Merge, smartSweepDemo: Icon.Reload, sweepTable: Icon.Table, sweepAcross: Icon.Compare, sweepAssumptions: Icon.Compare, reportDemo: Icon.Report, serialLink: Icon.Log, linkStructure: Icon.Table, channel: Icon.Compare, gpsNmea: Icon.Globe, automations: Icon.Search, gncEndToEnd: Icon.Globe, bridgeInspection: Icon.Globe, engineMap: Icon.Analysis, reportFullTemplate: Icon.Report, reportSweepsTemplate: Icon.Report, reportCombinedTemplate: Icon.Report, ballistics: Icon.Globe, canBus: Icon.Log } satisfies Record<ExampleId, unknown>;

/** FR11 / CC16 (owner, 2026-11-26: simulations and tests of any kind - ArduPilot is one example, not the centre): six
 *  cards, generic first - verify a simulation, a model against its test, many runs, find what went wrong, a
 *  simulation converging on the PC (Sweeps), a flight log; every example is in Help -> Examples, grouped by task (EXAMPLE_TASKS). */
export const FEATURED: ExampleId[] = ["servoStep", "cruiseSimVsTest", "monteCarlo", "investigate", "smartSweepDemo", "ardupilot"];


/** UR18: the examples that open on a map (their map's code is fetched as the pointer reaches the card) */
const MAP_EXAMPLES = new Set<ExampleId>(["flight", "twoFlights", "ardupilot", "simVsFlight", "gpsNmea", "ballistics"]);

type Example = { id: ExampleId; paths: string[]; open?: "study" | "sweep" | "summary" | "report" | "messages" | "structure" | "map" | "checks" | "template" | "layout";
  templates?: Template[] };

/** An example opened as a new user would: recordings with their suggested view, a study in Sweeps. */
export function openExample(example: Example): void {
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
  if (ex.open === "study") requestStudy(ex.paths[ex.paths.length - 1], ex.id === "smartSweepDemo");
  else if (ex.open === "sweep") requestAreaExample("sweeps", ex.paths[ex.paths.length - 1]);   // its .svsweep: the table and its question
  // FL1: a folder of recordings (its measures.json beside them) summed up, a row per recording in Sweeps
  else if (ex.open === "summary") void summarizeFolder(ex.paths[0].replace(/[\\/][^\\/]*$/, "")).then((ok) => { if (ok) void startDemoGuide(ex.id, []); });
  // owner, 2026-11-23: the report, the serial link, its structures and the NMEA open as they are - the demo's steps
  // (demoGuide.ts) build the result in front of the user
  else if (ex.open === "report") void openPaths(ex.paths, undefined, { autoView: true }).then((ids) => startDemoGuide(ex.id, opened(ex.paths, ids)));
  else if (ex.open === "messages" || ex.open === "structure" || ex.open === "map") {
    const paths = ex.open === "structure" ? ex.paths.slice(0, 1) : ex.paths;
    void openPaths(paths, undefined, { noStart: true }).then((ids) => startDemoGuide(ex.id, opened(paths, ids)));
  }
  // RT1: a report template's example - its recordings and / or its Sweeps table opened, the template written from them
  else if (ex.open === "template") void openTemplateExample(ex.id, ex.paths).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }));
  // a lecture: the recordings opened with the example's own template (its tabs, the map's objects, the written report)
  else if (ex.open === "layout") void openLayoutExample(ex.id, ex.paths, ex.templates ?? []).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }));
  // CC16: a simulation and its requirements file beside it - opened with Checks on its verdict
  else if (ex.open === "checks") void openPaths(ex.paths.slice(0, 1), undefined, { autoView: true }).then((ids) => {
    const id = opened(ex.paths.slice(0, 1), ids)[0];
    if (id) useApp.setState({ panel: "log", checksRun: id });
    void startDemoGuide(ex.id, id ? [id] : []);
  });
  // RV5: once its view is open, the demo's own setup and its line of what to do next
  else void openPaths(ex.paths, undefined, { autoView: !DEMOS[ex.id]?.ownView }).then((ids) => startDemoGuide(ex.id, opened(ex.paths, ids)));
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
  return (
    <button className={`ex-card${pic ? " pic" : ""}`} data-example={ex.id} onClick={open}
      onPointerEnter={MAP_EXAMPLES.has(ex.id) ? preloadMap : undefined} onFocus={MAP_EXAMPLES.has(ex.id) ? preloadMap : undefined}>
      {pic ? (
        <span className="ex-pic"><img src={src} alt={t(`exampleAlt_${ex.id}` as TKey)} loading="lazy" decoding="async"
          width={480} height={270} onError={() => setBroken(src)} /></span>
      ) : <Ico width={18} height={18} />}
      <span className="ex-text"><span className="ex-title">{t(EXAMPLE_LABEL[ex.id])}</span>
        <span className="ex-desc">{t(EXAMPLE_DESC[ex.id])}</span></span>
    </button>
  );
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
  const files = items.filter((x) => x.kind === "file").slice(0, 6);
  const sessions = items.filter((x) => x.kind === "session").slice(0, 4);
  const openRecent = async (x: (typeof items)[number]) => {
    if (!x.exists) return;
    if (x.kind === "session" && !(await confirmReplaceWork())) return;
    useApp.setState({ startOpen: false });
    if (x.kind === "file") openPaths([x.path]);
    else {
      try { const r = await api.loadSession(x.path); await applyState(r.state, { announce: true }); useApp.setState({ sessionPath: x.path }); }
      catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    }
  };
  const forget = async (path: string) => useApp.setState({ recent: (await api.forgetRecent(path)).items });
  const list = (title: string, xs: typeof items, icon: React.ReactNode) => xs.length > 0 && (
    <div className="recent-col">
      <h3 className="eyebrow">{title}</h3>
      {xs.map((x) => (
        <div key={x.path} className={`recent-row${x.exists ? "" : " gone"}`}>
          <button className="recent-open" disabled={!x.exists} onClick={() => openRecent(x)} title={x.path}>
            {icon}<span className="recent-name">{x.name}</span><span className="recent-folder">{x.exists ? x.folder : t("notFound")}</span>
          </button>
          {x.kind === "session" && x.exists && (
            <button className="iconbtn sm" onClick={() => startRetarget(x.path)} aria-label={t("withNewFiles")} title={t("withNewFiles")}><Icon.Replace /></button>
          )}
          <button className="iconbtn sm" onClick={() => forget(x.path)} aria-label={t("forget")} title={t("forget")}><Icon.X /></button>
        </div>
      ))}
    </div>
  );
  const hasRuns = useApp((s) => s.runs.length > 0);
  const lastWork = useApp((s) => s.lastWork);
  const lastNames = lastWork ? lastWork.files.slice(0, 3).join(", ") + (lastWork.files.length > 3 ? ", …" : "") : "";
  return (
    <div className="welcome">
      {hasRuns && <button className="btn outline welcome-back" onClick={() => useApp.setState({ startOpen: false })}>
        <span aria-hidden="true">{"\u2190"}</span> {t("startBack")}</button>}
      <div className={`welcome-card${examples.length ? " with-examples" : ""}`}>
        <svg className="trace" viewBox="0 0 220 64" aria-hidden="true">
          <path d="M0 40 C 18 40, 22 14, 40 14 S 62 54, 80 54 S 102 22, 120 22 S 142 46, 160 46 S 190 30, 220 30"
            fill="none" stroke="var(--muted)" strokeWidth="2" strokeLinecap="round" />
          <line x1="132" y1="2" x2="132" y2="62" stroke="var(--amber)" strokeWidth="1.6" />
          <rect x="133" y="2" width="34" height="13" fill="var(--amber)" />
        </svg>
        <h1>{t("dropTitle")}</h1>
        <p className="tagline">{t("welcomeTagline")}</p>
        <p>{t("dropHint")}</p>
        {/* UR5: the side panel is closed on an empty start - the tour's "Open files" step points here (the panel's, once open) */}
        <button className="btn primary lg" onClick={() => useApp.setState({ browserOpen: true })} data-tour={hasRuns ? undefined : "open"}>
          <Icon.Folder /> {t("openFiles")}
        </button>
        {/* 1.40: the app starts empty - the last work is one click away, first */}
        {lastWork && (
          <div className="last-work">
            <h3 className="eyebrow">{t("lastWorkTitle")}</h3>
            <button className="btn outline last-work-open" onClick={openLastWork} title={lastWork.files.join("\n")}>
              <Icon.Open /> {t("lastWorkOpen")}
              <span className="muted"> · {t(lastWork.files.length === 1 ? "lastWorkOne" : "lastWorkFiles", { n: lastWork.files.length, names: lastNames })}</span>
            </button>
          </div>
        )}
        {/* D11: where you left off comes before the examples - a returning user's first need */}
        {(files.length > 0 || sessions.length > 0) && (
          <div className="recent">
            {list(t("recentFiles"), files, <Icon.File />)}
            {list(t("recentSessions"), sessions, <Icon.Open />)}
          </div>
        )}
        {/* owner, 2026-12-08: "many abilities, not clear how a user gets to know them" - preparing a recording and
            the map of what it can do, as cards beside the work (not only in Help) */}
        <div className="know" role="group" aria-label={t("capKnow")}>
          <button className="know-card know-naming" onClick={() => useApp.setState({ namingOpen: true })}>
            <span className="know-ico" aria-hidden="true"><Icon.Table /></span>
            <span className="know-text"><span className="know-head">{t("capNamingTitle")}</span><span className="know-desc">{t("capNamingDesc")}</span></span>
          </button>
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
        {examples.length > 0 && (
          <>
            {/* cards, not a line of links: the line did not wrap and its last example (the
                Investigate one) ran off the screen below 1920 px */}
            <h2 className="examples-title eyebrow">{t("startFromExample")}</h2>
            {/* CC9 / CC16: one grid of six, generic first (no second level of groups to read) */}
            <div className="examples-line">
              {FEATURED.map((id) => examples.find((ex) => ex.id === id)).filter((ex): ex is Example => !!ex)
                .map((ex) => <ExampleCard key={ex.id} ex={ex} />)}
            </div>
            <p className="hint examples-more">{t("examplesMore")}</p>
          </>
        )}
      </div>
    </div>
  );
}
