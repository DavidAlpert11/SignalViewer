/* The welcome screen with no file open: what the app is for, open files, the examples (A3: moved
   out of App.tsx with the examples' labels). */
import { useEffect, useState } from "react";
import { api, type ExampleId, type ExampleOpen, type Template } from "../api";
import { useApp } from "../store";
import { useT, type TKey } from "../i18n";
import { Icon } from "../icons";
import { addDataExts } from "../values";
import { applyState, confirmReplaceWork, openLastWork, openPaths, startRetarget } from "../files";
import { requestStudy } from "../sweeps/studyOpen";
import { requestAreaExample } from "../areaExample";
import { summarizeFolder } from "../folderSummary";
import { startDemoGuide } from "../demoGuide";
import { preloadMap } from "../mapPreload";
import { openLayoutExample, studyOpened, sweepAnswered } from "../templateExample";
import { FEATURED } from "../exampleTasks";
import { startTour } from "./Tour";
import { CAPABILITIES } from "../capabilities";

export const EXAMPLE_LABEL = { ardupilot: "exampleArdupilot", bench: "exampleBench", servoStep: "exampleServoStep", simVsFlight: "exampleSimVsFlight", gncEndToEnd: "exampleGnc", bridgeInspection: "exampleBridge", ballistics: "exampleBallistics", investigate: "exampleInvestigate", engineMap: "exampleEngineMap", serialLink: "exampleSerialLink", gpsNmea: "exampleGpsNmea", canBus: "exampleCanBus", reportDemo: "exampleReportDemo", sweepTable: "exampleSweepTable", sweepAssumptions: "exampleSweepAssumptions", folderOfFlights: "exampleFolderOfFlights", smartSweepDemo: "exampleSmartSweepDemo", runEnvelope: "exampleRunEnvelope" } as const satisfies Record<ExampleId, string>;
const EXAMPLE_DESC = { ardupilot: "exampleArdupilotDesc", bench: "exampleBenchDesc", servoStep: "exampleServoStepDesc", simVsFlight: "exampleSimVsFlightDesc", gncEndToEnd: "exampleGncDesc", bridgeInspection: "exampleBridgeDesc", ballistics: "exampleBallisticsDesc", investigate: "exampleInvestigateDesc", engineMap: "exampleEngineMapDesc", serialLink: "exampleSerialLinkDesc", gpsNmea: "exampleGpsNmeaDesc", canBus: "exampleCanBusDesc", reportDemo: "exampleReportDemoDesc", sweepTable: "exampleSweepTableDesc", sweepAssumptions: "exampleSweepAssumptionsDesc", folderOfFlights: "exampleFolderOfFlightsDesc", smartSweepDemo: "exampleSmartSweepDemoDesc", runEnvelope: "exampleRunEnvelopeDesc" } as const satisfies Record<ExampleId, string>;
const EXAMPLE_ICON = { ardupilot: Icon.Globe, bench: Icon.Analysis, servoStep: Icon.Analysis, simVsFlight: Icon.Compare, gncEndToEnd: Icon.Globe, bridgeInspection: Icon.Globe, ballistics: Icon.Globe, investigate: Icon.Search, engineMap: Icon.Analysis, serialLink: Icon.Log, gpsNmea: Icon.Globe, canBus: Icon.Log, reportDemo: Icon.Report, sweepTable: Icon.Table, sweepAssumptions: Icon.Compare, folderOfFlights: Icon.Table, smartSweepDemo: Icon.Reload, runEnvelope: Icon.Reload } satisfies Record<ExampleId, unknown>;

/** UR18: the examples that open on a map (their map's code is fetched as the pointer reaches the card) */
const MAP_EXAMPLES = new Set<ExampleId>(["ardupilot", "ballistics", "gpsNmea", "canBus"]);

type Example = { id: ExampleId; paths: string[]; open?: ExampleOpen; templates?: Template[] };

/** An example opened as a new user would: recordings with their layout (or their suggested view), a study in Sweeps. */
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
