/* RE2 (owner, 2026-11-19): the report's ready-made parts as a library - categories of parts (commanded vs actual,
   navigation, the scenario, comparing files, what to look at), each part one click into the text, and ready
   reports made of them: the app looks at what the open files have (backend/app/reportparts.py scan) and proposes
   the parts that fit; the user edits the result like any text. The user's own reports are kept as report
   templates (the app's settings: they belong to the user, not to one session) and as part of a session template
   (templates.ts: `report`). Nothing here knows a log format. */
import { api, type ReportScan, type RunInfo } from "./api";
import { actions, pickPath, useApp } from "./store";
import { getPrefValue, setPref } from "./prefs";
import { translate, type TKey } from "./i18n";
import { readReport } from "./reportLook";
import { aboutOf, reportRuns, sweepForReport, docOf, textKey } from "./reportDoc";
import { mapKinds, mapProfile } from "./mapProfile";
import { looksLikeRuns } from "./recGroups";

type Lang = "en" | "he";
interface PartEntry { label: string; insert: string; title?: string }
interface PartCategory { id: "requirements" | "chain" | "tracking" | "navigation" | "scenario" | "compare" | "messages" | "sweep" | "session" | "summary"; title: string; found: string; empty?: string; parts: PartEntry[] }
/** `sweep`: what is open in Sweeps, by its name (COH-5: [[sweep]]), or nothing; `sweeps`: every table open there
 *  (RT1: the Sweeps and the combined ready reports write a section for each) */
export interface Choice { reference?: string; base?: string; sweep?: string | null; sweeps?: string[];
  /** REV-S1: the session's named conditions - each a [[stretches]] in the library */
  conditions?: { name: string; text: string }[];
  /** TR18: [[differences]] - how many signals on top, and from what % of a signal's range a change counts */
  top?: number; small?: number;
  /** TM4: the profile the map's objects choose (a kind set other than the default) - judged against its limits */
  profile?: string;
  /** RG8: the flights *Flight end to end* checks (of the recordings with the chain; none ticked off: every one) */
  flights?: string[];
  /** RP-1: what the session has to put in a report ([[verdict]], [[process]], [[investigation]] are offered only then) */
  session?: { verdict?: boolean; process?: boolean; investigation?: boolean } }

/** RP-1: [[navigation]] compares the objects of ONE recording - two files with a GPS each need a reference named
 *  (backend/app/autoreport.py two_in_one) */
export function twoInOne(scan: ReportScan): boolean {
  const per = new Map<string, number>();
  for (const o of scan.objects) per.set(o.file ?? "", (per.get(o.file ?? "") ?? 0) + 1);
  return Math.max(0, ...per.values()) >= 2;
}

export { mapProfile };       // TM4: kept where the library's readers import it

export const PROFILE_KINDS = ["generic", "aircraft", "uav", "drone", "missile", "ship", "vehicle"] as const;

/** TR18: [[differences]]'s own defaults (backend/app/reportparts.py differences): top 6, the same under 2 % */
const DIFF_TOP = 6, DIFF_SMALL = 2;

/** TR18 (owner, 2026-12-07): [[differences]]'s options from the choice - the baseline when another than the guessed
 *  one, how many signals and the change tolerance when other than the part's own; `more` after them (table). */
function diffOptions(scan: ReportScan, choice: Choice, ...more: string[]): string {
  const o: string[] = [];
  if (choice.base && choice.base !== (scan.base ?? scan.files[0]?.name)) o.push(`base ${choice.base}`);
  if (choice.top && choice.top !== DIFF_TOP) o.push(`top ${Math.round(choice.top)}`);
  if (choice.small != null && Number.isFinite(choice.small) && choice.small !== DIFF_SMALL) o.push(`small ${+choice.small.toFixed(3)}%`);
  o.push(...more);
  return o.length ? ` | ${o.join(", ")}` : "";
}

/** IV7: a recording's name as a part's argument: quoted when it has a space. */
const partName = (n: string) => (/\s/.test(n) ? `"${n}"` : n);
/** IV7: [[parted]] alone takes the first two files; with more open, the two are named. */
const partedNames = (scan: ReportScan) => (scan.files.length > 2 ? ` ${partName(scan.files[0].name)} ${partName(scan.files[1].name)}` : "");
/** The library's categories for what was found. A category with nothing found says so and has no parts (the screen
 *  names those in one line). RP-1 (owner, 2026-12-22: keep only what is needed): one entry per part - a part's options
 *  (`| table`, `| tol 2`, position / velocity / attitude) and the rarely used parts are in the `?` help, typed; a part
 *  that needs something (criteria, tolerances, three runs) is offered only then. Every name still reads when typed. */
export function partCategories(scan: ReportScan, lang: Lang, choice: Choice = {}): PartCategory[] {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  // two files with one object each: the comparison is across the files, so the reference is always named
  const across = scan.objects.length >= 2 && !twoInOne(scan);
  const refName = choice.reference ?? (across ? scan.reference ?? undefined : undefined);
  const refOpt = refName && (across || refName !== scan.reference) ? ` | ref ${refName}` : "";
  const pairs = [...new Map(scan.pairs.map((p) => [p.measured, p])).values()];
  const n = scan.files.length;
  const criteria = !!scan.checks || !!choice.profile;      // something declared: a checks file, a chosen profile
  const sess = choice.session ?? {};
  const out: PartCategory[] = [
    // TM3: the opening and the tables read from one verdict model (reportparts_verdicts.py); the automatic check first
    { id: "summary", title: t("rpCatVerify"), found: "", parts: [
      { label: t("rpBottomline"), insert: "[[bottomline]]", title: t("rpBottomlineHint") },
      { label: t("rpHealth"), insert: "[[health]]", title: t("rpHealthHint") },
      { label: t("rpVerdicts"), insert: "[[verdicts]]", title: t("rpVerdictsHint") },
      ...(criteria ? [{ label: t("rpCoverage"), insert: "[[coverage]]", title: t("rpCoverageHint") }] : []),
      { label: t("rpQuality"), insert: "[[quality]]", title: t("rpQualityHint") },
      { label: t("rpMethod"), insert: "[[method]]", title: t("rpMethodHint") },
      // TM4: the vehicle profile - one entry; which kind is the choice above it (Judge as)
      { label: t("rpProfilePart"), insert: `[[profile${choice.profile ? " " + choice.profile : ""}]]`, title: t("rpProfileHint") }] },
    // CC15: each run against its checks file - the verification's table and a plot of each failure
    { id: "requirements", title: t("rpCatReq"), found: t("rpFoundChecks", { n: scan.checks ?? 0 }), empty: scan.checks ? undefined : t("rpNoChecks"),
      parts: scan.checks ? [
        { label: t("rpReqAll"), insert: "[[requirements]]", title: t("rpReqHint") },
        { label: t("rpReqTable"), insert: "[[requirements | table]]" },
      ] : [] },
    { id: "tracking", title: t("rpCatTracking"), found: t("rpFoundPairs", { n: scan.pairs.length }), empty: scan.pairs.length ? undefined : t("rpNoPairs"),
      parts: scan.pairs.length ? [
        { label: t("rpTrackAll"), insert: "[[tracking]]" },
        ...pairs.map((p) => ({ label: `${p.measured} ← ${p.setpoint}`, insert: `[[tracking ${p.measured.replace(/ \[[^\]]*\]$/, "")} | top 1]]` })),
      ] : [] },
    { id: "navigation", title: t("rpCatNav"), found: t("rpFoundObjects", { n: scan.objects.length }), empty: scan.objects.length >= 2 ? undefined : t("rpNoObjects"),
      parts: scan.objects.length >= 2 ? [{ label: t("rpNavAll"), insert: `[[navigation${refOpt}]]` }] : [] },
    { id: "scenario", title: t("rpCatScenario"), found: t("rpFoundScenario", { s: scan.states.length, t: scan.tracks }),
      parts: [
        { label: t("rpOverview"), insert: "[[overview]]", title: t("rpOverviewHint") },
        ...(scan.states.length ? [{ label: t("rpStatesAll"), insert: "[[states]]" }] : []),
        ...[...new Set(scan.states.map((s) => s.name))].map((n_) => ({ label: t("rpStatesOne", { name: n_ }), insert: `[[states ${n_}]]` })),
        ...(choice.conditions ?? []).filter((c) => c.text.trim()).map((c) => ({ label: t("rpStretchesOne", { name: c.name }), insert: `[[stretches ${c.text}]]`, title: t("rpStretchesHint") })),
        { label: t("rpStretches"), insert: "[[stretches {Signal} > 0; Signal]]", title: t("rpStretchesHint") },
        ...(scan.tracks ? [{ label: t("rpTrajectory"), insert: "[[trajectory]]" }, { label: t("rpTrajectory3d"), insert: "[[trajectory | 3d]]", title: t("rpTrajectory3dHint") }] : []),
        { label: t("rpGaps"), insert: "[[gaps]]", title: t("rpGapsHint") },
        { label: t("rpMoments"), insert: "[[moments]]", title: t("rpMomentsHint") },
      ] },
    { id: "compare", title: t("rpCatCompare"), found: t("rpFoundFiles", { n }), empty: n >= 2 ? undefined : t("rpNoFiles"),
      parts: n >= 2 ? [
        { label: t("rpDiffMain"), insert: `[[differences${diffOptions(scan, choice)}]]`, title: t("rpDiffHint") },
        // IV7: where two runs parted (A = the first, B = the second unless named), computed again at every build
        { label: t("rpParted"), insert: `[[parted${partedNames(scan)}]]`, title: t("rpPartedHint") },
        // which verdicts changed between the runs: there are verdicts only with criteria
        ...(criteria ? [{ label: t("rpComparison"), insert: `[[comparison${choice.base && choice.base !== (scan.base ?? scan.files[0]?.name) ? ` | base ${choice.base}` : ""}]]`, title: t("rpComparisonHint") }] : []),
        // TM6: a model against its test - judged against the tolerances file beside them
        ...(n === 2 && scan.tolerances ? [{ label: t("rpFidelity"), insert: "[[fidelity]]", title: t("rpFidelityHint") }] : []),
        // 1.50: several runs - side by side, across them, and what sets the different ones apart (three runs or more)
        ...(n >= 3 ? [{ label: t("rpRunsAll"), insert: "[[runs]]", title: t("rpRunsAllHint") },
          { label: t("rpCampaign"), insert: "[[campaign]]", title: t("rpCampaignHint") }] : []),
        ...(n >= 5 ? [{ label: t("rpRunsWhy"), insert: "[[runs why]]", title: t("rpRunsWhyHint") }] : []),
      ] : [] },
    { id: "messages", title: t("rpCatMessages"), found: t("rpFoundStreams", { n: (scan.streams ?? []).length }),
      empty: (scan.streams ?? []).length ? undefined : t("rpNoStreams"),
      parts: (scan.streams ?? []).length ? [
        { label: t("rpMsgAll"), insert: "[[messages]]", title: t("rpMsgHint") },
        { label: t("rpMsgTable"), insert: "[[messages | table]]" },
        ...(scan.streams ?? []).map((s) => ({ label: `${s.name} (${s.count})`, insert: `[[messages ${s.name}]]` })),
      ] : [] },
    // N16: the guidance-navigation-control chain end to end - every stage, the final table, one stage (the strip, the
    // method, the response, the IMU alone, the fit and the fidelity come with the ready report *Flight end to end*)
    { id: "chain", title: t("rpCatChain"), found: t("rpFoundChain", { n: (scan.chain ?? []).length }), empty: (scan.chain ?? []).length ? undefined : t("rpNoChain"),
      parts: (scan.chain ?? []).length ? [
        { label: t("rpChainAll"), insert: "[[chain]]", title: t("rpChainHint") },
        { label: t("rpChainTable"), insert: "[[chain table]]" },
        ...CHAIN_STAGES.filter((s) => s !== "mission" || scan.site).map((s) => ({ label: t(`gncStage_${s}` as TKey), insert: `[[chain ${s}]]` })),
      ] : [] },
    // COH-5: the Sweeps area's answer (a table's, or a study file's) - what is open there now
    { id: "sweep", title: t("rpCatSweep"), found: choice.sweep ? t("rpFoundSweep", { name: choice.sweep }) : "", empty: choice.sweep ? undefined : t("rpNoSweep"),
      parts: choice.sweep ? [
        { label: t("rpSweepAll"), insert: "[[sweep]]", title: t("rpSweepHint") },
        { label: t("rpSweepAuto"), insert: "[[sweep auto]]", title: t("rpSweepAutoHint") },
        { label: t("rpSweepTable"), insert: "[[sweep | table]]" },
        { label: t("rpSweepWhy"), insert: "[[sweep why COLUMN]]", title: t("rpSweepWhyHint") },
      ] : [] },
    // what the session itself holds (they were a second list of raw names under the library)
    { id: "session", title: t("rpCatSession"), found: "", parts: [
      { label: t("rpPartNotes"), insert: "[[notes]]", title: t("rpPartNotesHint") },
      { label: t("rpPartFindings"), insert: "[[findings]]", title: t("rpPartFindingsHint") },
      ...(sess.investigation ? [{ label: t("rpPartInvestigation"), insert: "[[investigation]]", title: t("rpPartInvestigationHint") }] : []),
      ...(sess.process ? [{ label: t("rpPartProcess"), insert: "[[process]]", title: t("rpPartProcessHint") }] : []),
      ...(sess.verdict ? [{ label: t("rpPartVerdict"), insert: "[[verdict]]", title: t("rpPartVerdictHint") }] : []),
    ] },
  ];
  return out;
}

/** N16: the chain's stages in order (backend/svcore/chain.py STAGES) */
const CHAIN_STAGES = ["sixdof", "model", "sensors", "navigation", "guidance", "control", "actuators", "mixer", "mission"] as const;

/** A ready report: what fits what was found, with its text. TM0: one builder, the server's (backend/app/autoreport.py
 *  ready_text) - the command line's `report --auto` writes the same text. */
export interface ReadyReport { id: string; label: string; hint: string; text: string }

/** The ready reports for what was found (the automatic one always), each with its text. */
export async function readyReports(scan: ReportScan, lang: Lang, choice: Choice = {}, notes = false): Promise<ReadyReport[]> {
  // the choice the server reads: the differences' options and the navigation's reference, the open Sweeps tables
  // (RG12: the map's profile and the flights ticked too - they were left out on the way)
  const { reference, base, top, small, sweeps, sweep, profile, flights } = choice;
  // two runs of one set-up (the Join question's rule, recGroups.looksLikeRuns): the Comparison report adds where they parted
  const runs = scan.files.length === 2 && looksLikeRuns(useApp.getState().runs, scan.files.map((f) => f.id));
  return (await api.reportReady(scan, lang, { reference, base, top, small, sweeps, sweep, profile, flights, runs }, notes)).reports;
}

// ------------------------------------------------------------------------------------------------ the user's own

export interface MyReport { name: string; text: string; at: number }
const KEY = "sv.reportTemplates";

export const myReports = (): MyReport[] => getPrefValue<MyReport[]>(KEY) ?? [];

/** RT1: told when the user's templates change (an example's step keeps one while the Report's library is open) */
const mineListeners = new Set<() => void>();
export const onMyReports = (f: () => void): (() => void) => { mineListeners.add(f); return () => { mineListeners.delete(f); }; };

/** Keep the report's text under a name (the same name replaces it). */
export function saveMyReport(name: string, text: string): MyReport[] {
  const list = myReports().filter((r) => r.name !== name);
  list.unshift({ name, text, at: Date.now() });
  setPref(KEY, list);
  for (const f of mineListeners) f();
  return list;
}

export function deleteMyReport(name: string): MyReport[] {
  const list = myReports().filter((r) => r.name !== name);
  setPref(KEY, list);
  return list;
}

/** The recordings that were open while a report was written or read here, by name: one of them that is not open any more was closed
 *  (a session that is being opened has files still to come). */
export const wasOpen = new Set<string>();

/** A whole report takes the place of the one that is there - never a second one over it: one Undo, offered where something was
 *  replaced. `runs`: the recordings it is about (else those the report was about); `id`: which ready report it is (absent: a template). */
export function putReady(text: string, lang: Lang, id?: string, runs?: RunInfo[], had = !!useApp.getState().ws.report?.doc?.text.trim()): void {
  const st = useApp.getState();
  if (st.ws.report?.doc?.text === text && !runs) { useApp.setState({ reportWriting: false }); return; }
  useApp.setState({ reportWriting: true, reportPreviewHtml: null });
  for (const r of st.runs) wasOpen.add(r.name);
  st.commit((w) => {
    const doc = docOf(w, text);
    w.report = { title: "", intro: "", summary: "", lang, theme: "light", scope: "tab", ...(w.report ?? {}),
      doc: { ...doc, ...(runs ? { about: aboutOf(runs) } : {}), ...(id ? { made: { id, key: textKey(text) } } : {}) } };
    return w;
  });
  if (had) useApp.getState().toast({ kind: "info", key: "report-put", text: translate(useApp.getState().lang, "rdReplaced"), ms: 9000,
    action: { label: translate(useApp.getState().lang, "undo"), run: () => useApp.getState().undo() } });
}

/** A ready report (by its id) of these recordings, written in the report's place. */
export async function writeReady(id: string, runs?: RunInfo[], had?: boolean): Promise<void> {
  const st0 = useApp.getState(), lang = st0.ws.report?.lang ?? st0.lang;
  useApp.setState({ reportWriting: true, reportPreviewHtml: null });
  try {
  const scan = await reportScan(Date.now, runs);
  const list = await readyReports(scan, lang, { sweeps: sweepForReport()?.names() ?? [], top: st0.diffTop, small: st0.diffSmall, profile: mapProfile(mapKinds(st0.ws.tabs)) }, (st0.ws.notes ?? []).length > 0);
  const r = list.find((x) => x.id === id) ?? list[0];
  if (r) putReady(r.text, lang, r.id, runs, had);
  else useApp.setState({ reportWriting: false });
  } catch (e) {
    useApp.setState({ reportWriting: false });
    throw e;
  }
}

// the user's own parts: any piece of a report kept under a name, offered in the library's *My parts*
export interface MyPart { name: string; text: string; at: number }
const PKEY = "sv.reportMyParts";
export const myParts = (): MyPart[] => getPrefValue<MyPart[]>(PKEY) ?? [];
export function saveMyPart(name: string, text: string): MyPart[] {
  const list = myParts().filter((r) => r.name !== name);
  list.push({ name, text, at: Date.now() });
  setPref(PKEY, list);
  return list;
}
/** REV B1: a colleague's library (a file) added to mine - the same name replaced by theirs; how many came. */
export function mergeLibrary(reports: MyReport[], parts: MyPart[]): { reports: number; parts: number } {
  const r = myReports().filter((x) => !reports.some((y) => y.name === x.name));
  setPref(KEY, [...reports, ...r]);
  const p = myParts().filter((x) => !parts.some((y) => y.name === x.name));
  setPref(PKEY, [...p, ...parts]);
  for (const f of mineListeners) f();
  return { reports: reports.length, parts: parts.length };
}
export function deleteMyPart(name: string): MyPart[] {
  const list = myParts().filter((r) => r.name !== name);
  setPref(PKEY, list);
  return list;
}

// RP-1: my templates' actions are the report's ⚙ menu's (they are about the user's library, not the ready reports) -
// each says what it did; the library's list follows through onMyReports
const say = (kind: "info" | "error", text: string) => useApp.getState().toast({ kind, text });
const tr = (k: TKey, p?: Record<string, string | number>) => translate(useApp.getState().lang, k, p);

/** Keep the report's text as my report template, under a name asked for. */
export async function saveMineAsk(text: string): Promise<void> {
  const { prompt } = await import("./components/Overlays");
  const name = (await prompt(tr("rpSaveMine"), tr("rpSaveMineAsk"), ""))?.trim();
  if (!name) return;
  saveMyReport(name, text);
  say("info", tr("rpSavedMine", { name }));
}

/** REV B1: my templates and parts to a file (to send a colleague)... */
export async function exportLibrary(): Promise<void> {
  const mine = myReports(), own = myParts();
  if (!mine.length && !own.length) { say("error", tr("rpLibEmpty")); return; }
  const path = await pickPath({ mode: "save", title: tr("rpLibExport"), exts: [".json"], defaultName: "report_library.json" });
  if (!path) return;
  try {
    const r = await api.exportReportLibrary(path, mine, own);
    say("info", tr("rpLibExported", { n: r.reports, m: r.parts, path: r.path }));
  } catch (e) { say("error", String((e as Error).message)); }
}

/** ... and back: a colleague's file added to mine. */
export async function importLibrary(): Promise<void> {
  const path = await pickPath({ mode: "open", title: tr("rpLibImport"), exts: [".json"] });
  if (!path) return;
  try {
    const r = await api.importReportLibrary(path);
    const n = mergeLibrary(r.reports, r.parts);
    say("info", tr("rpLibImported", { n: n.reports, m: n.parts }));
  } catch (e) { say("error", String((e as Error).message)); }
}

/** PF-1: what the report's parts find in the open files - ONE question for everyone who asks at the same moment
 *  (the automatic report, then the Report screen it opens and its library: the scan of a big file ran twice, half a
 *  minute each), and the answer kept for a few seconds for the same files (their versions: a refresh, a file opened
 *  or closed, other streams ask again). A failed question is not kept. */
export const SCAN_KEEP_MS = 10_000;
let scanHeld: { key: string; at: number; p: Promise<ReportScan> } | null = null;
export function scanKey(runs: { id: string; version?: string; names?: unknown }[], streams: unknown): string {
  return JSON.stringify([runs.map((r) => [r.id, r.version ?? "", r.names ?? null]), streams ?? null]);
}
export function reportScan(now: () => number = Date.now, only?: RunInfo[]): Promise<ReportScan> {
  const st = useApp.getState();
  // WA-4: the report's own recordings; a report not written yet: every open one
  const own = reportRuns(st.ws, st.runs), runs = only ?? own.runs;
  const others = st.runs.filter((r) => r.format !== "derived" && !runs.some((x) => x.id === r.id));
  const key = scanKey(runs, st.ws.messageStreams);
  if (scanHeld && scanHeld.key === key && (!scanHeld.at || now() - scanHeld.at < SCAN_KEEP_MS)) return scanHeld.p;
  const held = { key, at: 0, p: api.reportParts(others.length ? runs.map((r) => r.id) : undefined, st.ws.messageStreams) };
  held.p.then(() => { held.at = now(); }, () => { if (scanHeld === held) scanHeld = null; });
  scanHeld = held;
  return held.p;
}

/** The Report screen with the automatic report of the open files - in the place of one already there (one Undo step). */
export async function openAutoReport(id = "auto"): Promise<void> {
  const st = useApp.getState();
  readReport();
  actions.openReport();
  await writeReady(id, st.runs.filter((r) => r.format !== "derived"));
}

/** A report's file name from its title: no character a file system refuses, no "…", and never cut inside a word or an
 *  open bracket ("Verification report - 6 runs (s01_cohen.csv … s06_friedman.c.pdf" - lecturer's review 3.5). */
export function fileBase(title: string, max = 60): string {
  let b = title.replace(/\.(?:csv|tsv|txt|tab|dat|log|bin|tlog|ulg|mat|h5|hdf5|parquet|mcap|nmea|xlsx?|json)(?=[\s,;)]|$)/gi, "").replace(/[\\/:*?"<>|]+/g, "_").replace(/\s*…\s*/g, " - ").replace(/\s+/g, " ").trim();
  if (b.length > max) {
    const cut = b.slice(0, max);
    const open = cut.lastIndexOf("(");
    b = (open > 0 && cut.indexOf(")", open) < 0 ? cut.slice(0, open) : cut.slice(0, Math.max(cut.lastIndexOf(" "), 1))).replace(/[\s\-–·,]+$/, "");
  }
  return b;
}
