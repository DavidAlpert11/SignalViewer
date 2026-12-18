/* RE2 (owner, 2026-11-19): the report's ready-made parts as a library - categories of parts (commanded vs actual,
   navigation, the scenario, comparing files, what to look at), each part one click into the text, and ready
   reports made of them: the app looks at what the open files have (backend/app/reportparts.py scan) and proposes
   the parts that fit; the user edits the result like any text. The user's own reports are kept as report
   templates (the app's settings: they belong to the user, not to one session) and as part of a session template
   (templates.ts: `report`). Nothing here knows a log format. */
import { api, type ReportScan } from "./api";
import { actions, useApp } from "./store";
import { getPrefValue, setPref } from "./prefs";
import { translate, type TKey } from "./i18n";
import { sweepForReport } from "./reportDoc";
import { looksLikeRuns } from "./recGroups";

type Lang = "en" | "he";
interface PartEntry { label: string; insert: string; title?: string }
interface PartCategory { id: "requirements" | "chain" | "tracking" | "navigation" | "scenario" | "compare" | "messages" | "sweep" | "profile" | "summary"; title: string; found: string; empty?: string; parts: PartEntry[] }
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
  flights?: string[] }

export { mapProfile } from "./mapProfile";       // TM4: kept where the library's readers import it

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
/** IV7: [[changed]]'s moment to start from - the second quarter of the recording (the user moves it to the moment). */
function changedSpan(span?: [number, number]): string {
  const [a, b] = span && span[1] > span[0] ? span : [0, 10];
  const at = (k: number) => +(a + (b - a) * k).toPrecision(3);
  return `from ${at(0.25)}, to ${at(0.5)}`;
}

/** The library's categories for what was found. A category with nothing found says so and has no parts. */
export function partCategories(scan: ReportScan, lang: Lang, choice: Choice = {}): PartCategory[] {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const refOpt = choice.reference && choice.reference !== scan.reference ? ` | ref ${choice.reference}` : "";
  const pairs = [...new Map(scan.pairs.map((p) => [p.measured, p])).values()];
  const out: PartCategory[] = [
    // CC15: each run against its checks file - the verification's table and a plot of each failure
    { id: "requirements", title: t("rpCatReq"), found: t("rpFoundChecks", { n: scan.checks ?? 0 }), empty: scan.checks ? undefined : t("rpNoChecks"),
      parts: scan.checks ? [
        { label: t("rpReqAll"), insert: "[[requirements]]", title: t("rpReqHint") },
        { label: t("rpReqTable"), insert: "[[requirements | table]]" },
      ] : [] },
    { id: "tracking", title: t("rpCatTracking"), found: t("rpFoundPairs", { n: scan.pairs.length }), empty: scan.pairs.length ? undefined : t("rpNoPairs"),
      parts: scan.pairs.length ? [
        { label: t("rpTrackAll"), insert: "[[tracking]]" },
        { label: t("rpTrackTable"), insert: "[[tracking | table]]" },
        { label: t("rpTrackTol"), insert: "[[tracking | tol 2, outside 1%]]", title: t("rpTrackTolHint") },
        ...pairs.map((p) => ({ label: `${p.measured} ← ${p.setpoint}`, insert: `[[tracking ${p.measured.replace(/ \[[^\]]*\]$/, "")} | top 1]]` })),
      ] : [] },
    { id: "navigation", title: t("rpCatNav"), found: t("rpFoundObjects", { n: scan.objects.length }), empty: scan.objects.length >= 2 ? undefined : t("rpNoObjects"),
      parts: scan.objects.length >= 2 ? [
        { label: t("rpNavAll"), insert: `[[navigation${refOpt}]]` },
        { label: t("rpNavPos"), insert: `[[navigation${refOpt ? refOpt + ", position" : " | position"}]]` },
        { label: t("rpNavVel"), insert: `[[navigation${refOpt ? refOpt + ", velocity" : " | velocity"}]]` },
        { label: t("rpNavAtt"), insert: `[[navigation${refOpt ? refOpt + ", attitude" : " | attitude"}]]` },
        { label: t("rpNavTable"), insert: `[[navigation${refOpt ? refOpt + ", table" : " | table"}]]` },
      ] : [] },
    { id: "scenario", title: t("rpCatScenario"), found: t("rpFoundScenario", { s: scan.states.length, t: scan.tracks }),
      parts: [
        { label: t("rpOverview"), insert: "[[overview]]", title: t("rpOverviewHint") },
        ...(scan.states.length ? [{ label: t("rpStatesAll"), insert: "[[states]]" }] : []),
        ...[...new Set(scan.states.map((s) => s.name))].map((n) => ({ label: t("rpStatesOne", { name: n }), insert: `[[states ${n}]]` })),
        ...(choice.conditions ?? []).filter((c) => c.text.trim()).map((c) => ({ label: t("rpStretchesOne", { name: c.name }), insert: `[[stretches ${c.text}]]`, title: t("rpStretchesHint") })),
        { label: t("rpStretches"), insert: "[[stretches {Signal} > 0; Signal]]", title: t("rpStretchesHint") },
        ...(scan.tracks ? [{ label: t("rpTrajectory"), insert: "[[trajectory]]" }, { label: t("rpTrajectory3d"), insert: "[[trajectory | 3d]]", title: t("rpTrajectory3dHint") }] : []),
        { label: t("rpMoments"), insert: "[[moments]]", title: t("rpMomentsHint") },
        // IV7: What changed between two moments, computed again at every build (the moment: edit from / to)
        ...(scan.files.length ? [{ label: t("rpChanged"), insert: `[[changed ${partName(scan.files[0].name)} | ${changedSpan(scan.files[0].span)}]]`, title: t("rpChangedHint") }] : []),
      ] },
    { id: "compare", title: t("rpCatCompare"), found: t("rpFoundFiles", { n: scan.files.length }), empty: scan.files.length >= 2 ? undefined : t("rpNoFiles"),
      parts: scan.files.length >= 2 ? [
        { label: t("rpDiffMain"), insert: `[[differences${diffOptions(scan, choice)}]]`, title: t("rpDiffHint") },
        { label: t("rpDiffTable"), insert: `[[differences${diffOptions(scan, choice, "table")}]]` },
        // 1.50: several runs - side by side, and what sets the different ones apart (backend/app/reportparts_runs.py)
        { label: t("rpRunsAll"), insert: "[[runs]]", title: t("rpRunsAllHint") },
        ...(scan.files.length >= 5 ? [{ label: t("rpRunsWhy"), insert: "[[runs why]]", title: t("rpRunsWhyHint") }] : []),
        // IV7: where two runs parted (A = the first, B = the second unless named), computed again at every build
        { label: t("rpParted"), insert: `[[parted${partedNames(scan)}]]`, title: t("rpPartedHint") },
        { label: t("rpPartedTable"), insert: `[[parted${partedNames(scan)} | table]]` },
        // follow-up C: the other parts that compare files, each its own question (docs/reports.md: which to use)
        { label: t("rpComparison"), insert: `[[comparison${choice.base && choice.base !== (scan.base ?? scan.files[0]?.name) ? ` | base ${choice.base}` : ""}]]`, title: t("rpComparisonHint") },
        ...(scan.files.length === 2 ? [{ label: t("rpFidelity"), insert: "[[fidelity]]", title: t("rpFidelityHint") }] : []),
        { label: t("rpCampaign"), insert: "[[campaign]]", title: t("rpCampaignHint") },
        ...(scan.files.length >= 3 ? [{ label: t("rpRunsAsk"), insert: `[[runs max ${(scan.pairs[0]?.measured ?? "Signal").replace(/ \[[^\]]*\]$/, "")}]]`, title: t("rpRunsAskHint") }] : []),
      ] : [] },
    { id: "messages", title: t("rpCatMessages"), found: t("rpFoundStreams", { n: (scan.streams ?? []).length }),
      empty: (scan.streams ?? []).length ? undefined : t("rpNoStreams"),
      parts: (scan.streams ?? []).length ? [
        { label: t("rpMsgAll"), insert: "[[messages]]", title: t("rpMsgHint") },
        { label: t("rpMsgTable"), insert: "[[messages | table]]" },
        ...(scan.streams ?? []).map((s) => ({ label: `${s.name} (${s.count})`, insert: `[[messages ${s.name}]]` })),
      ] : [] },
    // N16: the guidance-navigation-control chain end to end - every stage, one stage, the final table
    { id: "chain", title: t("rpCatChain"), found: t("rpFoundChain", { n: (scan.chain ?? []).length }), empty: (scan.chain ?? []).length ? undefined : t("rpNoChain"),
      parts: (scan.chain ?? []).length ? [
        { label: t("rpChainAll"), insert: "[[chain]]", title: t("rpChainHint") },
        { label: t("rpChainMethod"), insert: "[[chain method]]", title: t("rpChainMethodHint") },
        { label: t("rpChainTable"), insert: "[[chain table]]" },
        { label: t("rpChainStrip"), insert: "[[chain strip]]" },              // RP4: the stages in one line, each linked
        ...CHAIN_STAGES.filter((s) => s !== "mission" || scan.site).map((s) => ({ label: t(`gncStage_${s}` as TKey), insert: `[[chain ${s}]]` })),
        // IN4: the first recording (the model's simulation) against the next (the test) - every measure both have
        ...((scan.chain ?? []).length > 1 ? [{ label: t("rpChainFidelity"), insert: "[[chain fidelity]]", title: t("rpChainFidelityHint") }] : []),
        // IN7: the vehicle's physics fitted from the recording; with a simulation first, the factor on each parameter
        { label: t("rpChainIdentify"), insert: "[[chain identify]]", title: t("rpChainIdentifyHint") },
        // GN7: every frequency sweep - its response point by point, bandwidth, delay, margins, resonances
        { label: t("rpChainResponse"), insert: "[[chain response]]", title: t("rpChainResponseHint") },
        // INS1: the IMU integrated alone (no GPS) against each navigation solution - how fast dead reckoning drifts
        { label: t("rpChainImu"), insert: "[[chain imu]]", title: t("rpChainImuHint") },
      ] : [] },
    // COH-5: the Sweeps area's answer (a table's, or a study file's) - what is open there now
    { id: "sweep", title: t("rpCatSweep"), found: choice.sweep ? t("rpFoundSweep", { name: choice.sweep }) : "", empty: choice.sweep ? undefined : t("rpNoSweep"),
      parts: choice.sweep ? [
        { label: t("rpSweepAll"), insert: "[[sweep]]", title: t("rpSweepHint") },
        { label: t("rpSweepAuto"), insert: "[[sweep auto]]", title: t("rpSweepAutoHint") },
        { label: t("rpSweepTable"), insert: "[[sweep | table]]" },
        { label: t("rpSweepWhy"), insert: "[[sweep why COLUMN]]", title: t("rpSweepWhyHint") },
      ] : [] },
    // TM4: the vehicle profile - its limits judge the recording (backend/svcore/profiles.py); the guessed one marked
    { id: "profile", title: t("rpCatProfile"), found: scan.profile ? t("rpFoundProfile", { k: t(`obj_${scan.profile}` as TKey) }) : "",
      parts: PROFILE_KINDS.map((k) => ({ label: (k === "generic" ? t("rpProfileGeneric") : t(`obj_${k}` as TKey)) + (k === scan.profile ? " ✓" : ""),
        insert: `[[profile ${k}]]`, title: t("rpProfileHint") })) },
    // TM3: the verification skeleton - the opening and the tables read from one verdict model (reportparts_verdicts.py)
    { id: "summary", title: t("rpCatSummary"), found: "", parts: [{ label: t("rpBottomline"), insert: "[[bottomline]]", title: t("rpBottomlineHint") },
      { label: t("rpVerdicts"), insert: "[[verdicts]]", title: t("rpVerdictsHint") },
      { label: t("rpCoverage"), insert: "[[coverage]]", title: t("rpCoverageHint") },
      { label: t("rpQuality"), insert: "[[quality]]", title: t("rpQualityHint") },
      { label: t("rpMethod"), insert: "[[method]]", title: t("rpMethodHint") },
      { label: t("rpRegression"), insert: "[[regression report.results.json]]", title: t("rpRegressionHint") },
      { label: t("rpAnswer"), insert: "[[answer]]", title: t("rpAnswerHint") },
      { label: t("rpSummary"), insert: "[[summary]]", title: t("rpSummaryHint") },
      { label: t("rpHealth"), insert: "[[health]]", title: t("rpHealthHint") },
      { label: t("rpToc"), insert: "[[toc]]", title: t("rpTocHint") }] },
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

/** A whole report put into the editor: it replaces a report nobody wrote yet; else it goes in at the caret
 *  without its title (a report has one title). */
export function readyInsert(text: string, untouched: boolean): { replace: boolean; text: string } {
  return untouched ? { replace: true, text } : { replace: false, text: text.replace(/^#\s+[^\n]*\n+/, "") };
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

/** The Report screen with the automatic report of the open files (the report demo example; a report already
 *  written is kept - the screen only opens). One Undo step. */
export async function openAutoReport(id = "auto"): Promise<void> {
  const scan = await api.reportParts(undefined, useApp.getState().ws.messageStreams);
  const st0 = useApp.getState();
  const lang = st0.ws.report?.lang ?? st0.lang;
  const list = await readyReports(scan, lang, { sweeps: sweepForReport()?.names() ?? [] }, (st0.ws.notes ?? []).length > 0);
  const st = useApp.getState();
  if (!st.ws.report?.doc) {
    const text = (list.find((r) => r.id === id) ?? list[0]).text;
    st.commit((w) => { w.report = { title: "", intro: "", summary: "", lang, theme: "light", scope: "tab", ...(w.report ?? {}), doc: { v: 1, text } }; return w; });
  }
  actions.openReport();
}

/** A report's file name from its title: no character a file system refuses, no "…", and never cut inside a word or an
 *  open bracket ("Verification report - 6 runs (s01_cohen.csv … s06_friedman.c.pdf" - lecturer's review 3.5). */
export function fileBase(title: string, max = 60): string {
  let b = title.replace(/[\\/:*?"<>|]+/g, "_").replace(/\s*…\s*/g, " - ").replace(/\s+/g, " ").trim();
  if (b.length > max) {
    const cut = b.slice(0, max);
    const open = cut.lastIndexOf("(");
    b = (open > 0 && cut.indexOf(")", open) < 0 ? cut.slice(0, open) : cut.slice(0, Math.max(cut.lastIndexOf(" "), 1))).replace(/[\s\-–·,]+$/, "");
  }
  return b;
}
