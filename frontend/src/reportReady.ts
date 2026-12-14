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

type Lang = "en" | "he";
export interface PartEntry { label: string; insert: string; title?: string }
export interface PartCategory { id: "requirements" | "chain" | "tracking" | "navigation" | "scenario" | "compare" | "messages" | "sweep" | "summary"; title: string; found: string; empty?: string; parts: PartEntry[] }
/** `sweep`: what is open in Sweeps, by its name (COH-5: [[sweep]]), or nothing; `sweeps`: every table open there
 *  (RT1: the Sweeps and the combined ready reports write a section for each) */
export interface Choice { reference?: string; base?: string; sweep?: string | null; sweeps?: string[];
  /** REV-S1: the session's named conditions - each a [[stretches]] in the library */
  conditions?: { name: string; text: string }[];
  /** TR18: [[differences]] - how many signals on top, and from what % of a signal's range a change counts */
  top?: number; small?: number }

/** TR18: [[differences]]'s own defaults (backend/app/reportparts.py differences): top 6, the same under 2 % */
export const DIFF_TOP = 6, DIFF_SMALL = 2;

/** TR18 (owner, 2026-12-07): [[differences]]'s options from the choice - the baseline when another than the guessed
 *  one, how many signals and the change tolerance when other than the part's own; `more` after them (table). */
export function diffOptions(scan: ReportScan, choice: Choice, ...more: string[]): string {
  const o: string[] = [];
  if (choice.base && choice.base !== (scan.base ?? scan.files[0]?.name)) o.push(`base ${choice.base}`);
  if (choice.top && choice.top !== DIFF_TOP) o.push(`top ${Math.round(choice.top)}`);
  if (choice.small != null && Number.isFinite(choice.small) && choice.small !== DIFF_SMALL) o.push(`small ${+choice.small.toFixed(3)}%`);
  o.push(...more);
  return o.length ? ` | ${o.join(", ")}` : "";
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
        ...(scan.tracks ? [{ label: t("rpTrajectory"), insert: "[[trajectory]]" }] : []),
        { label: t("rpMoments"), insert: "[[moments]]", title: t("rpMomentsHint") },
      ] },
    { id: "compare", title: t("rpCatCompare"), found: t("rpFoundFiles", { n: scan.files.length }), empty: scan.files.length >= 2 ? undefined : t("rpNoFiles"),
      parts: scan.files.length >= 2 ? [
        { label: t("rpDiffMain"), insert: `[[differences${diffOptions(scan, choice)}]]`, title: t("rpDiffHint") },
        { label: t("rpDiffTable"), insert: `[[differences${diffOptions(scan, choice, "table")}]]` },
        // 1.50: several runs - side by side, and what sets the different ones apart (backend/app/reportparts_runs.py)
        { label: t("rpRunsAll"), insert: "[[runs]]", title: t("rpRunsAllHint") },
        ...(scan.files.length >= 5 ? [{ label: t("rpRunsWhy"), insert: "[[runs why]]", title: t("rpRunsWhyHint") }] : []),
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
      ] : [] },
    // COH-5: the Sweeps area's answer (a table's, or a study file's) - what is open there now
    { id: "sweep", title: t("rpCatSweep"), found: choice.sweep ? t("rpFoundSweep", { name: choice.sweep }) : "", empty: choice.sweep ? undefined : t("rpNoSweep"),
      parts: choice.sweep ? [
        { label: t("rpSweepAll"), insert: "[[sweep]]", title: t("rpSweepHint") },
        { label: t("rpSweepAuto"), insert: "[[sweep auto]]", title: t("rpSweepAutoHint") },
        { label: t("rpSweepTable"), insert: "[[sweep | table]]" },
        { label: t("rpSweepWhy"), insert: "[[sweep why COLUMN]]", title: t("rpSweepWhyHint") },
      ] : [] },
    { id: "summary", title: t("rpCatSummary"), found: "", parts: [{ label: t("rpAnswer"), insert: "[[answer]]", title: t("rpAnswerHint") },
      { label: t("rpSummary"), insert: "[[summary]]", title: t("rpSummaryHint") },
      { label: t("rpHealth"), insert: "[[health]]", title: t("rpHealthHint") },
      { label: t("rpToc"), insert: "[[toc]]", title: t("rpTocHint") }] },
  ];
  return out;
}

export type ReadyId = "auto" | "verification" | "chain" | "control" | "navigation" | "compare" | "runs" | "messages" | "fullTest" | "sweeps" | "combined" | "lab";
/** N16: the chain's stages in order (backend/svcore/chain.py STAGES) */
export const CHAIN_STAGES = ["sixdof", "model", "sensors", "navigation", "guidance", "control", "actuators", "mixer", "mission"] as const;

/** The ready reports that fit what was found (the automatic one always). RT1 (owner, 2026-12-06): three templates -
 *  the whole flight / test (every part the recordings have), Sweeps (each open table's answer) and the two together;
 *  `sweeps` = the tables open in Sweeps (Choice.sweeps). */
export function readyReports(scan: ReportScan, lang: Lang, sweeps: string[] = []): { id: ReadyId; label: string; hint: string }[] {
  const t = (k: TKey) => translate(lang, k);
  return [
    { id: "auto" as const, label: t("rpReadyAuto"), hint: t("rpReadyAutoHint") },
    ...(scan.checks ? [{ id: "verification" as const, label: t("rpReadyVerify"), hint: t("rpReadyVerifyHint") }] : []),
    ...((scan.chain ?? []).length ? [{ id: "chain" as const, label: t("rpReadyChain"), hint: t("rpReadyChainHint") }] : []),
    ...(scan.pairs.length ? [{ id: "control" as const, label: t("rpReadyControl"), hint: t("rpReadyControlHint") }] : []),
    ...(scan.objects.length >= 2 ? [{ id: "navigation" as const, label: t("rpReadyNav"), hint: t("rpReadyNavHint") }] : []),
    ...((scan.streams ?? []).length ? [{ id: "messages" as const, label: t("rpReadyMessages"), hint: t("rpReadyMessagesHint") }] : []),
    ...(scan.files.length >= 2 ? [{ id: "compare" as const, label: t("rpReadyCompare"), hint: t("rpReadyCompareHint") }] : []),
    ...(scan.files.length >= 3 ? [{ id: "runs" as const, label: t("rpReadyRuns"), hint: t("rpReadyRunsHint") }] : []),
    ...(scan.files.length ? [{ id: "fullTest" as const, label: t("rpReadyFull"), hint: t("rpReadyFullHint") }] : []),
    ...(scan.files.length ? [{ id: "lab" as const, label: t("rpReadyLab"), hint: t("rpReadyLabHint") }] : []),
    ...(sweeps.length ? [{ id: "sweeps" as const, label: t("rpReadySweeps"), hint: t("rpReadySweepsHint") }] : []),
    ...(scan.files.length && sweeps.length ? [{ id: "combined" as const, label: t("rpReadyCombined"), hint: t("rpReadyCombinedHint") }] : []),
  ];
}

/** A ready report's text: a title, what to look at, then the parts that fit, each under its heading, and a place
 *  for the conclusion. Only parts that have something to find are written. */
export function readyText(id: ReadyId, scan: ReportScan, lang: Lang, choice: Choice = {}, notes = false): string {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  if (id === "fullTest" || id === "sweeps" || id === "combined") return templateText(id, scan, lang, choice, notes);
  if (id === "chain") return chainText(scan, lang, notes);
  if (id === "lab") return labText(scan, lang);
  const ref = choice.reference && choice.reference !== scan.reference ? ` | ref ${choice.reference}` : "";
  const base = diffOptions(scan, choice);
  // beyond three files the title says how many and the first and the last, not every name
  const names = scan.files.map((f) => f.name);
  const files = names.length > 3 ? t("rpFilesMany", { n: names.length, first: names[0], last: names[names.length - 1] }) : names.join(", ");
  const has = { pairs: scan.pairs.length > 0, nav: scan.objects.length >= 2, states: scan.states.length > 0, tracks: scan.tracks > 0, many: scan.files.length >= 2,
    streams: (scan.streams ?? []).length > 0 };
  const want = {
    verification: { scenario: false, tracking: has.pairs, nav: false, compare: false, messages: false },
    auto: { scenario: true, tracking: has.pairs, nav: has.nav, compare: has.many && !has.streams, messages: has.streams },
    control: { scenario: has.states, tracking: true, nav: false, compare: has.many, messages: false },
    navigation: { scenario: has.tracks, tracking: false, nav: true, compare: false, messages: false },
    compare: { scenario: false, tracking: false, nav: false, compare: true, messages: false },
    runs: { scenario: false, tracking: false, nav: false, compare: true, messages: false },
    messages: { scenario: false, tracking: false, nav: false, compare: false, messages: true },
  }[id];
  const title = { verification: "rpTitleVerify", auto: "rpTitleAuto", control: "rpTitleControl", navigation: "rpTitleNav", compare: "rpTitleCompare", runs: "rpTitleRuns", messages: "rpTitleMessages" }[id] as TKey;
  const out = [`# ${t(title)}${files ? ` - ${files}` : ""}`, t("rpIntro"), "[[answer]]", "[[summary]]"];      // AR 1: the answer first
  // AR 4: the tables open in Sweeps read by themselves, after the answer (as the command line's --sweep: autoreport.auto_text)
  if (id === "auto" && choice.sweeps?.length) out.push(`## ${t("rpHTuning")}`, ...autoSweepLines(choice.sweeps));
  if (id === "compare") out.push(`## ${t("rpHCompare")}`, `[[differences${base}]]`);
  if (id === "verification") out.push(`## ${t("rpHReq")}`, "[[requirements]]", `## ${t("rpHRecording")}`, "[[overview | table]]");
  // 1.50: the automatic report is everything found - the requirements first when a checks file is beside a
  // recording (the verdict), the recording, then what the app's own check found in it (any file)
  if (id === "auto" && scan.checks) out.push(`## ${t("rpHReq")}`, "[[requirements]]");
  if (id === "auto") out.push(`## ${t("rpHRecording")}`, "[[overview]]", `## ${t("rpHHealth")}`, "[[health | quiet]]");
  if (want.scenario) {
    out.push(`## ${t("rpHScenario")}`);
    if (has.states) out.push("[[states]]");
    if (has.tracks) out.push("[[trajectory]]");
    out.push(`### ${t("rpHMoments")}`, id === "auto" ? "[[moments | quiet]]" : "[[moments]]");
  }
  if (want.messages && has.streams) out.push(`## ${t("rpHMessages")}`, "[[messages]]");
  if (want.tracking && has.pairs) out.push(`## ${t("rpHTracking")}`, "[[tracking]]");
  if (want.nav && has.nav) out.push(`## ${t("rpHNav")}`, `[[navigation${ref}]]`);
  // ... and the chain's final table when two of its stages or more are recorded (the whole of it: *End to end*)
  if (id === "auto" && (scan.chain ?? []).length) out.push(`## ${t("rpHChainTable")}`, t("rpChainGlance"), "[[chain table]]");
  // 1.50: three runs or more - side by side; from five, what sets the different ones apart (found by the part itself:
  // with fewer runs any number splits them by chance)
  if ((id === "auto" || id === "runs") && scan.files.length >= 3) out.push(`## ${t("rpHRuns")}`, "[[runs]]", ...(scan.files.length >= 5 ? [`## ${t("rpHRunsWhy")}`, "[[runs why]]"] : []));
  if (want.compare && id !== "compare" && has.many) out.push(`## ${t("rpHCompare")}`, `[[differences${base}]]`);
  if (notes) out.push(`## ${t("rpHNotes")}`, "[[notes]]");
  // CC15: how to judge the same files again, outside the app (CI) - the same verdict
  if (id === "verification") out.push(`## ${t("rpHReproduce")}`, t("rpReproduce"), "```\nsignalviewer-cli check " + checkArgs(scan.files) + "\n```");
  out.push(`## ${t("rpHConclusion")}`, t("rdSummaryHint"));
  return out.join("\n\n") + "\n";
}

/** Lecturer review 4 - a lab sheet: the question, an empty *Your answer*, the requirements judged on the student's own
 *  file and the response against its command. The lecturer writes the question and saves it (*Save as my report*, or
 *  with a template's layout); the student opens it on a run and exports one PDF to hand in. */
function labText(scan: ReportScan, lang: Lang): string {
  const t = (k: TKey) => translate(lang, k);
  const out = [`# ${t("rpTitleLab")}`, `**${t("rpLabQ")}** ${t("rpLabQText")}`, `## ${t("rpHLabAnswer")}`, t("rpLabAnswerText"),
    `## ${t("rpHReq")}`, "[[requirements]]"];
  if (scan.pairs.length) out.push(`## ${t("rpHTracking")}`, "[[tracking]]");
  out.push(`## ${t("rpHRecording")}`, "[[overview | table]]", `## ${t("rpHConclusion")}`, t("rdSummaryHint"));
  return out.join("\n\n") + "\n";
}

/** N16 (owner, 2026-12-08: "an orderly end-to-end report with a table at the end: which part has errors or
 *  limitations"): a section per stage of the chain, the scenario before them, the final table after. */
function chainText(scan: ReportScan, lang: Lang, notes: boolean): string {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const out = [`# ${t("rpTitleChain")}${scan.chain?.length ? ` - ${scan.chain.join(", ")}` : ""}`, t("rpIntroChain"), "[[answer]]", "[[chain strip]]", "[[summary]]",
    `## ${t("rpChainMethod")}`, "[[chain method]]"];       // IN8: what is checked and how, before any result
  if (scan.states.length || scan.tracks) {
    out.push(`## ${t("rpHScenario")}`);
    if (scan.states.length) out.push("[[states]]");
    if (scan.tracks) out.push("[[trajectory]]");
  }
  // IN1: the mission only where a site file says what it was; IN4: the model against reality with two recordings
  for (const s of CHAIN_STAGES) if (s !== "mission" || scan.site) out.push(`## ${t(`gncStage_${s}` as TKey)}`, `[[chain ${s}]]`);
  if ((scan.chain?.length ?? 0) > 1) out.push(`## ${t("rpChainFidelity")}`, "[[chain fidelity]]", `## ${t("rpChainIdentify")}`, "[[chain identify]]");
  out.push(`## ${t("rpHChainTable")}`, "[[chain table]]");
  out.push(`## ${t("rpHMarked")}`, t("rpMarkedHint"), "[[findings]]");      // N16c: the events marked as findings
  if (notes) out.push(`## ${t("rpHNotes")}`, "[[notes]]");
  out.push(`## ${t("rpHConclusion")}`, t("rdSummaryHint"));
  return out.join("\n\n") + "\n";
}

/** AR 4: `[[sweep auto]]` - the open table read with no question; a section per table when several are open. */
export function autoSweepLines(names: string[]): string[] {
  const usable = names.filter((n) => n && !/[[\]|\n]/.test(n));
  if (usable.length <= 1) return ["[[sweep auto]]"];
  return usable.flatMap((n) => [`### ${n}`, `[[sweep ${n} auto]]`]);
}

/** RT1: Sweeps' answer - plain [[sweep]] (the active table: a template kept from it works with any table) when one
 *  table is open, else a section per table by its name ([[sweep NAME]], TR8). `sub`: the tables' headings' level. */
export function sweepLines(names: string[], sub = "###"): string[] {
  const usable = names.filter((n) => n && !/[[\]|\n]/.test(n));
  if (usable.length <= 1) return ["[[sweep]]"];
  return usable.flatMap((n) => [`${sub} ${n}`, `[[sweep ${n}]]`]);
}

/** RT1: the three templates. Every part is generic - the data comes from what is open when the report is made (a
 *  part with nothing to find says so in its place), so a template kept from them works with the next flight too. */
function templateText(id: "fullTest" | "sweeps" | "combined", scan: ReportScan, lang: Lang, choice: Choice, notes: boolean): string {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const ref = choice.reference && choice.reference !== scan.reference ? ` | ref ${choice.reference}` : "";
  const base = diffOptions(scan, choice);
  const sweeps = choice.sweeps ?? (choice.sweep ? [choice.sweep] : []);
  const title = { fullTest: "rpTitleFull", sweeps: "rpTitleSweeps", combined: "rpTitleCombined" }[id] as TKey;
  const out = [`# ${t(title)}`, t(id === "sweeps" ? "rpIntroSweeps" : id === "combined" ? "rpIntroCombined" : "rpIntroFull"), "[[answer]]"];
  if (id !== "sweeps") out.push("[[summary]]");
  if (id !== "fullTest") out.push(`## ${t(id === "combined" ? "rpHTuning" : "rpHSweeps")}`, ...sweepLines(sweeps));
  if (id !== "sweeps") {
    out.push(`## ${t("rpHRecording")}`, "[[overview]]");
    if (scan.checks) out.push(`## ${t("rpHReq")}`, "[[requirements]]");
    out.push(`## ${t("rpHHealth")}`, "[[health]]");
    out.push(`## ${t("rpHScenario")}`);
    if (scan.states.length) out.push("[[states]]");
    if (scan.tracks) out.push("[[trajectory]]");
    out.push(`### ${t("rpHMoments")}`, "[[moments]]");
    if (scan.pairs.length) out.push(`## ${t("rpHTracking")}`, "[[tracking]]");
    if (scan.objects.length >= 2) out.push(`## ${t("rpHNav")}`, `[[navigation${ref}]]`);
    if ((scan.chain ?? []).length) out.push(`## ${t("rpTitleChain")}`, "[[chain]]");
    if ((scan.streams ?? []).length) out.push(`## ${t("rpHMessages")}`, "[[messages]]");
    if (scan.files.length >= 2) out.push(`## ${t("rpHCompare")}`, `[[differences${base}]]`);
  }
  if (notes) out.push(`## ${t("rpHNotes")}`, "[[notes]]");
  if (id !== "sweeps" && scan.checks) out.push(`## ${t("rpHReproduce")}`, t("rpReproduce"), "```\nsignalviewer-cli check " + checkArgs(scan.files) + "\n```");
  out.push(`## ${t("rpHConclusion")}`, t("rdSummaryHint"));
  return out.join("\n\n") + "\n";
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
export async function openAutoReport(id: ReadyId = "auto"): Promise<void> {
  const scan = await api.reportParts(undefined, useApp.getState().ws.messageStreams);
  const st = useApp.getState();
  const lang = st.ws.report?.lang ?? st.lang;
  if (!st.ws.report?.doc) {
    const text = readyText(id, scan, lang, { sweeps: sweepForReport()?.names() ?? [] }, (st.ws.notes ?? []).length > 0);
    st.commit((w) => { w.report = { title: "", intro: "", summary: "", lang, theme: "light", scope: "tab", ...(w.report ?? {}), doc: { v: 1, text } }; return w; });
  }
  actions.openReport();
}

/** "How to reproduce": the files by name (the load order changed from one run to the next - lecturer's review 3.4),
 *  a name with a space quoted. */
export function checkArgs(files: { name: string }[]): string {
  const names = files.map((f) => f.name).sort((a, b) => a.localeCompare(b, "en", { numeric: true }));
  return names.map((n) => (/[\s"'&|<>()]/.test(n) ? `"${n}"` : n)).join(" ") || "<files>";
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
