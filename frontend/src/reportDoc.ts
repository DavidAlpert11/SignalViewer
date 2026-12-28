/* RE1 (owner, 2026-11-18): the report as a document the user writes - Markdown, with the session's plots, tabs
   and values in it:
     [[Attitude.Roll]]          a plot (tab name or tab2, then plot title or plot1); [[Attitude]] the whole tab
     [[Roll | 10..60, no table]] options after |: a time window, "no table", "table only"; a map: "landscape" (else the drawing)
     [[notes]] [[findings]] [[investigation]] [[process]] [[verdict]]
     {{ max(Roll) }}  {{ rms(Roll - RollDes, when="Auto") :.2f }}  {{ peak = max(Roll) }} then {{ peak * 2 }}
   Signals are written by name, as in formulas (formulaRefs.ts) - so the text reads well and the same report
   works on the next recording; they are resolved here to stable ids "<runId>/<name>" for the server, which
   computes every value on all the data (backend/svcore/docfields.py) and draws the page / PDF / Word
   (backend/app/reportdoc.py). What cannot be found is said in place, never left out without a word. */
import { dropPrompts, stripMdComments } from "./editText";
import type { RunInfo } from "./api";
import { actions, activeTab, clone, colorLines, gridCells, DEFAULT_LINE_WIDTH, nameColour, onTimeAxis, rangeKey, shownPlot, signalName, styledSignal, useApp, type Plot, type PlotSignal, type ReportDoc, type ReportMeta, type Tab, type Workspace } from "./store";
import { labelsOf } from "./values";
import { lineLook, setpointsIn } from "./desired";
import { translate, type TKey } from "./i18n";
import { pageLabel, pagePlot, pagePlots, plotSpec } from "./plotSpec";
import { refFor, resolveFormula } from "./formulaRefs";
import { processSection } from "./reportProcess";
import { investigationSections } from "./investigation";
import { replayInfo } from "./replay";
import { usedAssets } from "./reportPaste";
import { reportBase } from "./mapBase";
import { isMapPlot, recordingOf as runOfId } from "./mapObjects";

type Lang = "en" | "he";
const REPORT_DEFAULT: ReportMeta = { title: "", intro: "", summary: "", lang: "he", theme: "light", scope: "tab" };
/** the statistics a value can take, and the other functions of a value (svcore/docfields.py) */
export const DOC_STATS = ["max", "min", "mean", "rms", "std", "range", "first", "final", "samples", "duration", "tmax", "tmin", "absmax", "integral"] as const;
const DOC_FUNCS = [...DOC_STATS, "at", "stretches", "holds", "abs", "sqrt", "round", "floor", "ceil", "log10", "log", "exp"];
export const SPECIALS = ["notes", "findings", "investigation", "process", "verdict"] as const;
/** RE2: the ready-made parts - each finds what it needs in the open files by the signals' names and writes its
 *  sentence, tables and plots on the server (backend/app/reportparts.py). `[[tracking]]`, `[[tracking roll | tol 2]]`. */
export const PARTS = ["toc", "requirements", "overview", "health", "runs", "tracking", "navigation", "states", "stretches", "trajectory", "moments", "differences", "messages", "sweep", "chain", "summary", "answer", "bottomline", "verdicts", "coverage", "quality", "method", "profile", "regression", "fidelity", "campaign", "comparison", "parted", "changed", "gaps"] as const;

/** COH-5: what the Sweeps area puts in `[[sweep]]` - registered by the area when it loads (sweeps/reportPart.ts), so
 *  the report does not pull the area into the main bundle. `data` is what only the page knows, in the report's
 *  language (the server makes the numbers and figures: app/reportparts_sweep.py); `made` is told a saved report.
 *  TR8: `[[sweep NAME]]` is the open table (or study file) of that name - `data(lang, name)`, `has`, `names` (the
 *  editor's suggestions); `ready` opens the last studies when nothing is open and waits for their answers. */
interface SweepSource {
  data: (lang: Lang, name?: string) => Record<string, unknown> | null; name: () => string; made: (path: string) => void;
  /** what the heading over it says now: the tables that are counted */ title: (name?: string) => string;
  has: (name: string) => boolean; names: () => string[]; ready: () => Promise<void>;
  /** the user wrote a conclusion beside the page for the boss: the part says it */ concluded: () => boolean;
}
let sweepSource: SweepSource | null = null;
export const registerSweepSource = (s: SweepSource | null) => { sweepSource = s; };
export const sweepForReport = (): SweepSource | null => sweepSource;

/** TR8: `[[sweep NAME across KEY]]` -> the table's name and what the server reads (`across KEY`); no name = the
 *  active table, as before. 1.50: `why COLUMN > 3` the same way. Exported for the tests. */
export function sweepRef(arg: string): { name: string; arg: string } {
  const a = arg.trim();
  if (!a || /^(across|why|auto)\b/i.test(a)) return { name: "", arg: a };
  const m = /^(.*?)\s+((?:across|why|auto)\b.*)$/i.exec(a);
  return m ? { name: m[1].trim(), arg: m[2].trim() } : { name: a, arg: "" };
}

/** TR8: which of these names a reference means - the same letters in any case, its extension optional; of several
 *  (two tables of one name) the one `prefer`red (the active table) if it is one of them, else the first exact one;
 *  -1 when none (or several without the extension and none preferred). Exported for the tests. */
export function matchSweepName(names: string[], want: string, prefer = -1): number {
  const w = want.trim().toLowerCase(), bare = (n: string) => n.trim().toLowerCase().replace(/\.[^.\s]{1,8}$/, "");
  if (!w) return -1;
  const exact = names.flatMap((n, i) => (n.trim().toLowerCase() === w ? [i] : []));
  const loose = exact.length ? exact : names.flatMap((n, i) => (bare(n) === bare(w) ? [i] : []));
  if (loose.includes(prefer)) return prefer;
  return exact.length ? exact[0] : loose.length === 1 ? loose[0] : -1;
}

/** TR8: a report that has `[[sweep` needs the Sweeps area's part (a lazy chunk) and its studies - after a reload or a
 *  session opened before Sweeps was visited nothing would be open there. Loaded once; the last studies opened again
 *  as the area's own start page does (reopenLast); their answers awaited. */
async function sweepsForReport(text: string): Promise<void> {
  if (!/\[\[\s*sweep\b/i.test(text)) return;
  if (!sweepSource) { try { await import("./sweeps/reportPart"); } catch { return; } }
  try { await sweepSource?.ready(); } catch { /* the part then says nothing is open */ }
}
const MARK = (n: number) => `\u27e6${n}\u27e7`;

export const metaOf = (ws: Workspace, lang: Lang): ReportMeta => ({ ...REPORT_DEFAULT, lang, ...(ws.report ?? {}) });

/** How a tab is written in a reference: its name when it is unique and simple, else tab<n>. */
export function tabRef(ws: Workspace, tab: Tab): string {
  const i = ws.tabs.indexOf(tab);
  const n = (tab.name ?? "").trim();
  const same = ws.tabs.filter((t) => (t.name ?? "").trim().toLowerCase() === n.toLowerCase()).length;
  const reserved = [...SPECIALS, ...PARTS, "plot"] as readonly string[];
  return n && same === 1 && !/[[\]|.]/.test(n) && !reserved.includes(n.toLowerCase().split(/\s+/)[0]) && !/^tab\s*\d+$/i.test(n) ? n : `tab${i + 1}`;
}

/** [[tab.plot]] for a plot: its title when it is unique in its tab, else plot<n>. */
export function plotRef(ws: Workspace, tab: Tab, pi: number): string {
  const p = tab.plots[pi];
  const n = (p?.title ?? "").trim();
  const same = tab.plots.filter((x) => (x.title ?? "").trim().toLowerCase() === n.toLowerCase()).length;
  const name = n && same === 1 && !/[[\]|]/.test(n) && !/^plot\s*\d+$/i.test(n) ? n : `plot${pi + 1}`;
  return `${tabRef(ws, tab)}.${name}`;
}

/** The document an old session's report becomes (the Report panel's form, 1.30 and earlier): the same parts in
 *  the same order - so a report made before RE1 opens as the same report, now editable as text. */
export function defaultDocText(ws: Workspace, lang: Lang): string {
  const meta = metaOf(ws, lang);
  const t = (k: TKey) => translate(meta.lang, k);
  const st = useApp.getState();
  const hasInvestigation = (ws.notes ?? []).some((n) => n.status) || (ws.conditions ?? []).length > 0 || st.journal.length > 0;
  const tabs = meta.scope === "all" ? ws.tabs : [activeTab(ws)].filter(Boolean) as Tab[];
  const out: string[] = [];
  out.push(`# ${meta.title.trim() || t("report")}`);
  if (meta.intro.trim()) out.push(meta.intro.trim());
  out.push("[[process]]");
  if (meta.verdict && meta.includeVerdict !== false) out.push("[[verdict]]");
  if (hasInvestigation && meta.investigation !== false) out.push("[[investigation]]");
  for (const tab of tabs) if (pagePlots(tab).some((x) => x.include && !x.p.excludeFromReport)) out.push(`[[${tabRef(ws, tab)}]]`);
  out.push(`## ${t("summary")}`);
  out.push(meta.summary.trim() || t("rdSummaryHint"));
  if ((ws.notes ?? []).some((n) => !n.status)) out.push("[[notes]]");
  return out.join("\n\n") + "\n";
}

/** The text of the session's report: what the user wrote, else the default made from the old form. */
export const docText = (ws: Workspace, lang: Lang): string => {
  const d = ws.report?.doc;
  if (!d) return defaultDocText(ws, lang);
  const now = d.own ? sweepTitle(d.text) : "";
  return d.own && now && now !== d.own ? d.text.replace(headingOf(d.own), (_m, h: string) => `${h} ${now}`) : d.text;
};
const headingOf = (title: string) => new RegExp(`^(#{1,2}) ${title.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}[ \\t]*$`, "m");
/** The title of the first sweep a text shows, as its table is counted now ("": it is not open). */
const sweepTitle = (text: string): string => { const m = /\[\[\s*sweep(?:\s+([^\]|]*?))?\s*(?:\||\]\])/i.exec(text); return m ? sweepSource?.title(m[1]?.trim() || undefined) ?? "" : ""; };
/** The report's text as it is kept - every way that writes it comes here. The app's own heading stays the app's while nobody
 *  typed over it; a report that begins now is about the recordings open now, one already written keeps its own (WA-4). */
export function docOf(ws: Workspace, text: string, own = ws.report?.doc?.own): ReportDoc {
  const mine = own && [sweepTitle(text), own].find((x) => x && headingOf(x).test(text));
  const doc = ws.report?.doc;
  const about = doc?.text.trim() && doc.about ? doc.about : aboutOf(useApp.getState().runs);
  const made = doc?.made && doc.made.key === textKey(text) ? { made: doc.made } : {};
  return { v: 1, text, ...(about.length && text.trim() ? { about } : {}), ...(mine ? { own: mine } : {}), ...made };
}
/** A short mark of a text: is it still the one the app wrote? */
export function textKey(text: string): string {
  let h = 5381;
  for (let i = 0; i < text.length; i++) h = ((h * 33) ^ text.charCodeAt(i)) >>> 0;
  return `${text.length}.${h.toString(36)}`;
}
/** The ready report a report still is, word for word (null: it was written in, or by hand). */
export const madeAs = (ws: Workspace): string | null => { const d = ws.report?.doc; return d?.made && d.made.key === textKey(d.text) ? d.made.id : null; };

/** WA-4: the recordings a report's parts read: those it was written about (by path, else by name) that are open - every
 *  open recording for a report that names none, or when none of its own is open (`missing`: those of its own not open;
 *  `others`: the open ones it is not about). */
export function reportRuns(ws: Workspace, all: RunInfo[]): { runs: RunInfo[]; others: RunInfo[]; missing: string[] } {
  const open = all.filter((r) => r.format !== "derived"), about = ws.report?.doc?.about;
  if (!about?.length) return { runs: open, others: [], missing: [] };
  // the parts of one split file share a path, so path and name together come first; a recording answers for one line only
  const left = new Set(open), got = new Map<(typeof about)[number], RunInfo>();
  for (const same of [(a: RunInfo, b: { path: string; name: string }) => a.path === b.path && a.name === b.name,
    (a: RunInfo, b: { path: string; name: string }) => a.path === b.path, (a: RunInfo, b: { path: string; name: string }) => a.name === b.name])
    for (const a of about) {
      const r = got.has(a) ? undefined : open.find((x) => left.has(x) && same(x, a));
      if (r) { got.set(a, r); left.delete(r); }
    }
  const ids = new Set([...got.values()].map((r) => r.id));
  const runs = open.filter((r) => ids.has(r.id));
  if (!runs.length) return { runs: open, others: [], missing: [] };
  return { runs, others: open.filter((r) => !ids.has(r.id)), missing: about.filter((a) => !got.has(a)).map((a) => a.name) };
}
export const aboutOf = (runs: RunInfo[]) => runs.filter((r) => r.format !== "derived").map((r) => ({ path: r.path, name: r.name }));

/** A report the app made of studies' parts, where nobody wrote a word: headings, [[sweep …]] and the prompts only. */
export const onlyMade = (d: ReportDoc | undefined): boolean => !!d?.own && /\[\[\s*sweep\b/i.test(d.text)
  && !dropPrompts(d.text, reportPrompts(), () => false, false).split("\n").some((l) => l.trim() && !/^#{1,6} /.test(l) && !/^\[\[\s*sweep\b[^\]]*\]\]$/i.test(l.trim()));

/** Add a piece at the end of the report (a plot's "Add to report", Compare's verdict) - inside a commit. */
export function appendToDoc(ws: Workspace, lang: Lang, piece: string): Workspace {
  ws.report = { ...metaOf(ws, lang), doc: docOf(ws, placePiece(docText(ws, lang), piece)) };
  return ws;
}

/** FINB: where every *Add to report* puts its piece - before the document's closing Summary / Conclusions heading
 *  when its last heading is one (where a reader expects the results: above the conclusions), else at the end
 *  (LaTeX: before \end{document}). */
const CLOSING = ["summary", "conclusion", "conclusions", "summary and conclusions", "conclusions and recommendations",
  "סיכום", "מסקנות", "סיכום ומסקנות", "מסקנות והמלצות"];
const isClosing = (title: string): boolean => {
  const k = title.trim().toLowerCase().replace(/^[\d.)\s]+/, "").replace(/[.:]+$/, "");
  const words = [...CLOSING, translate("en", "summary").toLowerCase(), translate("he", "summary"), "מסקנה"];
  return words.some((w) => k === w || k.startsWith(`${w} `));
};
/** The headings of a document, outside its code. */
function headings(text: string): { at: number; end: number; title: string }[] {
  const code = codeRanges(text), out: { at: number; end: number; title: string }[] = [];
  const re = isLatexDoc(text) ? /^[ \t]*\\(?:section|chapter)\*?\{([^}\n]*)\}/gm : /^#{1,6}[ \t]+(.+?)[ \t#]*$/gm;
  for (let m = re.exec(text); m; m = re.exec(text)) if (!code.some(([a, b]) => m!.index >= a && m!.index < b)) out.push({ at: m.index, end: m.index + m[0].length, title: m[1] });
  return out;
}
/** SF-1: the conclusion typed in the document - the first line of its own words under a Summary / Conclusion heading
 *  ("" when there is none, or only the line that asks for one): *What was done* said "not written yet" beside it. */
export function conclusionOf(text: string): string {
  const hs = headings(text), hints = [translate("en", "rdSummaryHint"), translate("he", "rdSummaryHint")];
  for (let i = hs.length - 1; i >= 0; i--) {
    if (!isClosing(hs[i].title)) continue;
    const line = text.slice(hs[i].end, hs[i + 1]?.at).replace(/\\end\{document\}[\s\S]*/, "").split("\n").map((x) => x.trim())
      .find((x) => x && !hints.includes(x) && !/^(\[\[[^\]]*\]\]\s*)+$/.test(x));
    if (line) return line.replace(/^[-*]\s+/, "").replace(/\*\*/g, "");
  }
  return "";
}
export function placePiece(doc: string, piece: string): string {
  const text = doc.replace(/\s*$/, "");
  const latex = isLatexDoc(text);
  const last = headings(text).pop() ?? null;
  const end = latex ? text.search(/^[ \t]*\\end\{document\}/m) : -1;
  const at = last && isClosing(last.title) ? last.at : end >= 0 ? end : -1;
  if (at < 0) return `${text}\n\n${piece}\n`;
  return `${text.slice(0, at).replace(/\s*$/, "")}\n\n${piece}\n\n${text.slice(at)}\n`;
}

// ------------------------------------------------------------------------------------------------ resolve

interface DocItem { kind: "value" | "plots" | "notes" | "sections" | "error" | "special" | "part" | "done"; [k: string]: unknown }
interface Prepared { text: string; items: DocItem[]; problems: string[]; plots: number }

function findTab(ws: Workspace, name: string): Tab | undefined {
  const n = name.trim().toLowerCase();
  const m = /^tab\s*(\d+)$/.exec(n);
  return ws.tabs.find((t) => (t.name ?? "").trim().toLowerCase() === n) ?? (m ? ws.tabs[+m[1] - 1] : undefined);
}

function findPlot(tab: Tab, name: string, plotLabel: string): number {
  const n = name.trim().toLowerCase();
  const m = /^plot\s*(\d+)$/.exec(n);
  let i = tab.plots.findIndex((p) => (p.title ?? "").trim().toLowerCase() === n);
  if (i < 0 && m && +m[1] >= 1 && +m[1] <= tab.plots.length) i = +m[1] - 1;
  if (i < 0) i = tab.plots.findIndex((_p, k) => plotLabel.replace("{n}", String(k + 1)).toLowerCase() === n);   // "Plot 2" as shown
  return i;
}

/** TR8: what `[[sweep …]]` sends - the named table's part (else the active one's), and only `across KEY` as its arg. */
function sweepItem(rest: string, lang: Lang): { sweep: Record<string, unknown> | null; arg: string } {
  const r = sweepRef(rest);
  return { sweep: sweepSource?.data(lang, r.name || undefined) ?? null, arg: r.arg };
}

/** A map in a report stands on the report's ground (mapBase.reportBase), not on the one the app shows. */
function onReportGround(spec: ReturnType<typeof plotSpec>, landscape: boolean): ReturnType<typeof plotSpec> {
  return "geo" in spec && spec.geo ? { ...spec, geo: { ...spec.geo, base: reportBase(landscape) } } as ReturnType<typeof plotSpec> : spec;
}

/** [[...]] -> what to draw. Exported for the tests. */
interface Special { kind: "special"; special: string; opts: string[] }
export function resolveRef(ws: Workspace, raw: string, lang: Lang): DocItem | Special {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const [target, ...rest] = raw.split("|");
  const opts = rest.join("|").split(",").map((x) => x.trim().toLowerCase()).filter(Boolean);
  const name = target.trim();
  if ((SPECIALS as readonly string[]).includes(name.toLowerCase())) return { kind: "special", special: name.toLowerCase(), opts };
  const head = name.split(/\s+/)[0].toLowerCase();
  // a tab named like a part takes its place only when written as the tab is: with a tab "Requirements" on screen
  // [[requirements]] is still the part (EX: two examples' reports showed plots where their verdict was promised)
  const shadow = findTab(ws, name);
  if ((PARTS as readonly string[]).includes(head) && !(shadow && (shadow.name ?? "").trim() === name)) {
    const sw = head === "sweep" ? sweepRef(name.slice(head.length)).name : "";
    if (sw && !sweepSource?.has(sw)) return { kind: "error", error: t("rdSweepNotOpen", { name: sw }), src: raw };
    // the options keep their case (a reference object's or a file's name)
    const raw2 = rest.join("|").split(",").map((x) => x.trim()).filter((x) => x && x.toLowerCase() !== "landscape");
    const st = useApp.getState();
    const runs = reportRuns(ws, st.runs).runs.map((r) => r.id);
    return { kind: "part", part: head, arg: name.slice(head.length).trim(), opts: raw2, runs, src: raw,
      mapBase: reportBase(opts.includes("landscape")),
      ...(head === "trajectory" ? { appMaps: mapsShown(ws, runs, lang, opts.includes("landscape")) } : {}),
      ...(head === "messages" && ws.messageStreams?.length ? { streams: ws.messageStreams } : {}),
      ...(head === "sweep" ? sweepItem(name.slice(head.length).trim(), lang) : {}) };
  }
  if (head === "plot" && name.length > 5 && !findTab(ws, name)) return plotRefItem(name.slice(5).trim(), opts, raw, lang);
  const plotLabel = translate(lang, "plotTitle", { n: "{n}" });
  let tab = findTab(ws, name), pi: number | null = null;
  if (!tab) {                                         // tab.plot: the first dot that splits into a tab and its plot
    for (let k = name.indexOf("."); k > 0; k = name.indexOf(".", k + 1)) {
      const tb = findTab(ws, name.slice(0, k));
      if (!tb) continue;
      const i = findPlot(tb, name.slice(k + 1), plotLabel);
      if (i >= 0) { tab = tb; pi = i; break; }
      return { kind: "error", error: t("rdNoPlot", { plot: name.slice(k + 1).trim(), tab: name.slice(0, k).trim() }), src: raw };
    }
  }
  if (!tab) return { kind: "error", error: t("rdNoTab", { name }), src: raw };
  let range: [number, number] | null | undefined;
  let table: "only" | "none" | undefined, landscape = false;
  for (const o of opts) {
    const m = /^(-?[\d.]+)\s*(?:\.\.|–|-|to)\s*(-?[\d.]+)\s*s?$/.exec(o);
    if (m && isFinite(+m[1]) && isFinite(+m[2]) && +m[2] > +m[1]) range = [+m[1], +m[2]];
    else if (o === "all") range = null;
    else if (o === "no table" || o === "notable") table = "none";
    else if (o === "table" || o === "table only") table = "only";
    else if (o === "landscape") landscape = true;
    else return { kind: "error", error: t("rdBadOption", { opt: o }), src: raw };
  }
  const chosen = pi === null ? pagePlots(tab).filter((x) => x.include && !x.p.excludeFromReport) : [{ p: tab.plots[pi], pi, ...pagePlot(tab.plots[pi]) }];
  if (pi !== null && !chosen[0].include) return { kind: "error", error: `${chosen[0].p.title || plotLabel.replace("{n}", String(pi + 1))}: ${t(chosen[0].why!)}`, src: raw };
  if (!chosen.length) return { kind: "error", error: t("rdEmptyTab", { name }), src: raw };
  const plots = chosen.map(({ p, pi: i }) => ({ ...onReportGround(plotSpec(tab!, p, i, plotLabel, lang), landscape), ...(range !== undefined ? { range } : {}) }));
  // RP5 (owner, 2026-12-10: "the plots as in the tab itself, 2 by 2 or 2 by 3"): a whole tab keeps its grid
  // LY4: a plot that spans cells takes them on the page too (its row, column and spans, per cell)
  const gc = gridCells(tab).cells;
  const spans = chosen.map((c) => { const x = gc.find((y) => y.i === c.pi); return [x?.rs ?? 1, x?.cs ?? 1]; });
  const grid = pi === null && tab.cols > 1 && chosen.length > 1
    ? { grid: { rows: tab.rows, cols: tab.cols, ...(tab.colSizes ? { colSizes: tab.colSizes } : {}), cells: chosen.map((c) => c.pi),
      ...(spans.some(([r, c]) => r > 1 || c > 1) ? { spans } : {}) } } : {};
  return { kind: "plots", plots, ...(table ? { table } : {}), ...grid, tab: tab.name || `${translate(lang, "tab")} ${ws.tabs.indexOf(tab) + 1}`, src: raw };
}

/** RE2: `[[plot Roll, RollDes | 10..60]]` - a plot made in the text from signal names, in no tab: what the
 *  ready-made parts write when expanded, and a quick plot without building a tab. A name in several open files is
 *  drawn from each (a comparison); `{file:name}` one file's; `plot xy Lon, Lat` an X-Y. */
function plotRefItem(body: string, opts: string[], raw: string, lang: Lang): DocItem {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const runs = useApp.getState().runs.filter((r) => r.format !== "derived");
  let xy = false;
  if (/^xy\s/i.test(body)) { xy = true; body = body.slice(3).trim(); }
  const noUnit = (n: string) => n.replace(/ \[[^\]]*\]$/, "").toLowerCase();
  const ids: string[] = [];
  for (let name of body.split(",").map((x) => x.trim()).filter(Boolean)) {
    let pool = runs;
    const m = /^\{([^:}]+):([^}]+)\}$/.exec(name);
    if (m) { pool = runs.filter((r) => r.name === m[1].trim() || r.id === m[1].trim()); name = m[2].trim(); }
    else name = name.replace(/^\{|\}$/g, "");
    let hits = pool.flatMap((r) => r.signals.filter((s) => s.name === name).map((s) => s.id));
    if (!hits.length) hits = pool.flatMap((r) => r.signals.filter((s) => noUnit(s.name) === noUnit(name)).map((s) => s.id));
    if (!hits.length) return { kind: "error", error: t("rdNoSignal", { name }), src: raw };
    ids.push(...hits.filter((h) => !ids.includes(h)));
  }
  if (!ids.length || (xy && ids.length < 2)) return { kind: "error", error: t("rdPlotEmpty"), src: raw };
  let range: [number, number] | null = null;
  let table: "only" | "none" | undefined;
  for (const o of opts) {
    const w = /^(-?[\d.]+)\s*(?:\.\.|–|-|to)\s*(-?[\d.]+)\s*s?$/.exec(o), a = /^around\s+(-?[\d.]+)\s*s?$/.exec(o);
    if (w && +w[2] > +w[1]) range = [+w[1], +w[2]];
    else if (a) range = [+a[1] - 10, +a[1] + 10];
    else if (o === "no table" || o === "notable") table = "none";
    else if (o === "table" || o === "table only") table = "only";
    else if (o !== "all") return { kind: "error", error: t("rdBadOption", { opt: o }), src: raw };
  }
  const st = useApp.getState();
  const isState = (id: string) => !!st.runs.flatMap((r) => r.signals).find((s) => s.id === id)?.labels;
  // MR1: each line as the tab draws it (its colour, width and style there); a signal on no plot as the colour rule gives it
  const ys = xy ? ids.slice(1) : ids;
  const shownAs = (id: string): PlotSignal | undefined => [activeTab(st.ws), ...st.ws.tabs].flatMap((tb) => tb.plots).flatMap((p) => p.signals).find((s) => s.sig === id && !s.state);
  const ruled = { id: "", title: "", signals: ys.map((id) => styledSignal(id, nameColour(st.ws, id))) };
  colorLines(ruled, st.runs, clone(st.ws));
  const sp = setpointsIn(ruled.signals);
  const lines = ys.map((id, k) => {
    const s = shownAs(id) ?? ruled.signals[k], lk = lineLook(s, sp);
    return { id, label: id.startsWith("derived/") ? pageLabel(st.runs, id) : signalName(st.runs, id), color: s.color, width: s.width ?? DEFAULT_LINE_WIDTH, scale: 1, offset: 0, state: isState(id), tOffset: 0,
      ...(lk.dashed && !xy ? { style: lk.style } : {}) };
  });
  const title = (xy ? ids.slice(1) : ids).map((id) => signalName(st.runs, id, false)).filter((v, i, a) => a.indexOf(v) === i).join(", ");
  const plot = { title, caption: "", mode: xy ? "xy" : "time", range, signals: lines,
    ...(xy ? { xSignal: ids[0], xLabel: signalName(st.runs, ids[0], false) } : {}) };
  return { kind: "plots", plots: [plot], ...(table ? { table } : {}), tab: "", src: raw };
}

const FMT = /\s:\s*([<>^=]?[+\- ]?#?0?\d*[,_]?(?:\.\d+)?[bcdeEfFgGnosxX%]?)\s*$/;

/** {{...}} -> a value for the server: the formula with v0, v1... and the signals' ids. Exported for the tests. */
export function resolveValue(ws: Workspace, raw: string, vars: string[], lang: Lang): DocItem & { assign?: string } {
  const t = (k: string, p?: Record<string, string | number>) => translate(lang, k as TKey, p);
  let body = raw.trim(), fmt = "", assign: string | undefined;
  const f = FMT.exec(body);
  if (f && f[1] && !/[{}]/.test(f[1])) { fmt = f[1]; body = body.slice(0, f.index).trim(); }
  const a = /^([A-Za-z_\u0590-\u05FF][\w\u0590-\u05FF]*)\s*=(?!=)\s*([\s\S]+)$/.exec(body);
  if (a) { assign = a[1]; body = a[2]; }
  // quoted names (a condition's) and when= are not signals: masked while the names are resolved
  const strings: string[] = [];
  const masked = body.replace(/"([^"]*)"|'([^']*)'/g, (_w, d: string | undefined, s: string | undefined) => {
    strings.push(d ?? s ?? ""); return `\uE000${strings.length - 1}\uE000`;
  }).replace(/\bwhen\s*=/g, "\uE001");
  const res = resolveFormula(masked, useApp.getState().runs, t, { funcs: DOC_FUNCS, names: vars, noSignalOk: true, unitless: true });
  const back = (s: string) => s.replace(/\uE001/g, "when=").replace(/\uE000(\d+)\uE000/g, (_w, k: string) => JSON.stringify(strings[+k]));
  const conds: Record<string, unknown> = {};
  for (const name of strings) {
    const c = (ws.conditions ?? []).find((x) => x.name === name);
    if (!c) continue;
    conds[name] = c.combine ? { error: t("rdCombined", { name }) } : { text: c.text, exit: c.exit ?? "", minDur: c.minDur ?? 0, mergeGap: c.mergeGap ?? 0 };
  }
  const names = Object.fromEntries(res.sources.map((id, k) => [`v${k}`, signalName(useApp.getState().runs, id, false)]));
  if (res.error) return { kind: "value", error: res.error, src: raw, ...(assign ? { assign } : {}) };
  return { kind: "value", expr: back(res.expr), sources: res.sources, conds, names, fmt, src: raw, ...(assign ? { assign } : {}) };
}

/** RE3: a report written in LaTeX - its first line that is not a comment is \documentclass (app/reportlatex.py). */
export const isLatexDoc = (text: string) => /^\s*(%[^\n]*\n\s*)*\\documentclass/.test(text);

/** Code (``` blocks and `spans`) is shown as written: no references in it. In LaTeX: verbatim, \verb and comments. */
function codeRanges(text: string): [number, number][] {
  const out: [number, number][] = [];
  const re = isLatexDoc(text)
    ? /\\begin\{(verbatim|lstlisting|minted)\*?\}[\s\S]*?\\end\{\1\*?\}|\\verb(.)[^\n]*?\2|(?<!\\)%[^\n]*/g
    : /^(```|~~~)[^\n]*\n[\s\S]*?(^\1[^\n]*$|$(?![\s\S]))|`[^`\n]+`/gm;
  for (let m = re.exec(text); m; m = re.exec(text)) out.push([m.index, m.index + m[0].length]);
  return out;
}

/** The heading with nothing under it but "Write the conclusion here.", taken out: the conclusion was written elsewhere (K6). */
export const withoutEmptySummary = (text: string): string => (["en", "he"] as const).reduce((x, l) =>
  x.replace(new RegExp(`(^|\\n)#{1,6} [^\\n]*\\n+${translate(l, "rdSummaryHint").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}[ \\t]*(?=\\n|$)`, "g"), "$1"), text);

/** R48-C2: the ready reports' prompts, in both languages (a report may change language after it was made). */
const PROMPT_KEYS = ["rdSummaryHint", "rpIntro", "rpIntroFull", "rpIntroSweeps", "rpIntroCombined"] as const;
const reportPrompts = (): string[] => (["en", "he"] as const).flatMap((l) => PROMPT_KEYS.map((k) => translate(l, k)));

/** The app's own map of each recording a part is about - what the person sees and chose there (its layer, camera, Tools, the
 *  objects and their models): the part draws that one, and its own only where the app has none. The active tab's first. */
function mapsShown(ws: Workspace, runs: string[], lang: Lang, landscape: boolean): Record<string, ReturnType<typeof plotSpec>> {
  const out: Record<string, ReturnType<typeof plotSpec>> = {};
  const all = useApp.getState().runs, tabs = [...ws.tabs].sort((a, b) => Number(b.id === ws.activeTab) - Number(a.id === ws.activeTab));
  for (const tab of tabs) tab.plots.forEach((p, i) => {
    if (!isMapPlot(p) || !p.objects?.length) return;
    const of = new Set(p.objects.map((o) => runOfId(o.lat, all)).filter(Boolean));
    if (of.size !== 1) return;                           // several recordings on one map: not the map of one of them
    const rid = [...of][0]!;
    if (runs.includes(rid) && !out[rid]) out[rid] = onReportGround(plotSpec(tab, p, i, translate(lang, "plotTitle", { n: "{n}" }), lang), landscape);
  });
  return out;
}

/** The text with every [[...]] / {{...}} replaced by a marker, and what each stands for. A prompt the
 *  writer did not replace is not printed, in the preview neither: it shows the page that will be sent. */
export async function prepareDoc(ws: Workspace, text: string, lang: Lang): Promise<Prepared> {
  const meta = metaOf(ws, lang);
  const items: DocItem[] = [];
  const problems: string[] = [];
  const vars: string[] = [];
  // RE4: Markdown comments (<!-- -->, Ctrl+/ in the editor) are left out before anything is read - their references too
  if (!isLatexDoc(text)) { const c0 = codeRanges(text); text = stripMdComments(text, (i) => c0.some(([a, b]) => i >= a && i < b)); }
  await sweepsForReport(text);
  // the study has a conclusion of its own, which its part says: nobody is asked to write one (K6)
  if (/\[\[\s*sweep\b/i.test(text) && sweepSource?.concluded()) text = withoutEmptySummary(text);
  { const c1 = codeRanges(text); text = dropPrompts(text, reportPrompts(), (i) => c1.some(([a, b]) => i >= a && i < b)); }
  const code = codeRanges(text);
  const inCode = (i: number) => code.some(([a, b]) => i >= a && i < b);
  const specials: { k: number; name: string; opts: string[] }[] = [];
  const st = useApp.getState();
  // [[ a reference ]]: a single ] inside is part of it (1.50: a signal's name - [[runs max VIBE[0].Clip]])
  // {{ the value }}: its opening pair is the last of a run of braces - in LaTeX \textbf{{{ max(Roll) }}} is bold
  const out = text.replace(/\[\[((?:[^\]\n]|\](?!\](?!\])))+)\]\]|\{\{(?!\{)([\s\S]+?)\}\}/g, (whole, ref: string | undefined, value: string | undefined, at: number) => {
    if (inCode(at)) return whole;
    const k = items.length;
    if (ref !== undefined) {
      const r = resolveRef(ws, ref, meta.lang);
      if (r.kind === "special") { const sp = r as Special; specials.push({ k, name: sp.special, opts: sp.opts }); items.push({ kind: "error", error: "" }); }
      else items.push(r as DocItem);
    } else {
      const v = resolveValue(ws, value!, vars, meta.lang);
      if (v.assign) vars.push(v.assign);
      items.push(v);
    }
    if (items[k].error) problems.push(`${whole.slice(0, 60)}: ${items[k].error as string}`);
    return MARK(k);
  });
  // the generated parts, as the Report panel made them
  const tr = (key: TKey) => translate(meta.lang, key);
  // the process in brief names the tabs the report shows, each once
  const shown: { name: string; plots: { title?: string }[] }[] = [];
  for (const x of items.filter((i) => i.kind === "plots")) {
    const same = shown.find((s) => s.name === x.tab);
    if (same) same.plots.push(...(x.plots as { title?: string }[])); else shown.push({ name: x.tab as string, plots: [...(x.plots as { title?: string }[])] });
  }
  const hasInvestigation = (ws.notes ?? []).some((n) => n.status) || (ws.conditions ?? []).length > 0 || st.journal.length > 0;
  for (const { k, name } of specials) {
    if (name === "notes") items[k] = { kind: "notes", notes: (ws.notes ?? []).filter((n) => !n.status).map((n) => ({ t: n.t, ...(n.t2 !== undefined ? { t2: n.t2 } : {}), text: n.text })) };
    else if (name === "findings") items[k] = { kind: "notes", notes: (ws.notes ?? []).filter((n) => n.status && n.status !== "rejected")
      .map((n) => ({ t: n.t, ...(n.t2 !== undefined ? { t2: n.t2 } : {}), text: `${n.text} (${tr(`fs_${n.status}` as TKey)})` })) };
    else if (name === "process") items[k] = { kind: "sections", sections: [processSection(meta.lang, { ...meta, summary: conclusionOf(text) || meta.summary }, shown, !!meta.verdict && meta.includeVerdict !== false, hasInvestigation)] };
    else if (name === "investigation") items[k] = { kind: "sections", sections: await investigationSections(meta.lang) };
    else if (name === "verdict") items[k] = meta.verdict ? { kind: "sections", sections: [{ title: meta.verdict.title, items: meta.verdict.summary, table: { head: meta.verdict.head, rows: meta.verdict.rows } }] }
      : { kind: "error", error: tr("rdNoVerdict") };
    if (items[k].error) problems.push(`[[${name}]]: ${items[k].error as string}`);
  }
  return { text: out, items, problems, plots: items.filter((x) => x.kind === "plots").reduce((n, x) => n + (x.plots as unknown[]).length, 0) };
}

/** The body the server takes (preview, the job of a file). */
export async function docBody(format: "html" | "pdf" | "docx" | "tex" | "texpdf" | "deck" | "pptx" | "md", path: string, typed?: string) {
  const st = useApp.getState();
  const meta = metaOf(st.ws, st.lang);
  const text = typed ?? docText(st.ws, st.lang);     // the preview: the text being typed, before it is committed
  const p = await prepareDoc(st.ws, text, meta.lang);
  const tr = (k: TKey) => translate(meta.lang, k);
  const title = /^#\s+(.+)$/m.exec(text)?.[1]?.trim() || meta.title;
  return {
    body: { path, format, title, lang: meta.lang, theme: meta.theme, text: p.text, items: p.items,
      notes: (st.ws.notes ?? []).filter((n) => n.status !== "rejected").map((n) => ({ t: n.t, ...(n.t2 !== undefined ? { t2: n.t2 } : {}), text: n.text })),
      assets: usedAssets(text, meta.assets),
      ...(meta.brand ? { brand: meta.brand } : {}),
      words: { calloutNOTE: tr("rdNote"), calloutTIP: tr("rdTip"), calloutWARNING: tr("rdWarning"), calloutIMPORTANT: tr("rdImportant"), calloutFINDING: tr("rdFinding") },
      ...(format === "html" && p.plots ? { replay: replayInfo(meta.lang, false) } : {}) },
    prepared: p,
  };
}

/** A plot's / tab's "Add to report" (and Ctrl+K): its reference at the end of the report, said with a way to it. */
export function addToReport(tab: Tab, pi?: number) {
  const st = useApp.getState();
  const ref = `[[${pi === undefined ? tabRef(st.ws, tab) : plotRef(st.ws, tab, pi)}]]`;
  st.commit((w) => appendToDoc(w, st.lang, ref));
  st.toast({ kind: "info", text: translate(st.lang, "rdAdded", { ref }), action: { label: translate(st.lang, "report"), run: () => actions.openReport() } });
}

/** A piece of text at the end of the report (a result said in words: a delay, …), said with a way to the report. */
export function addTextToReport(piece: string) {
  const st = useApp.getState();
  st.commit((w) => appendToDoc(w, st.lang, piece));
  st.toast({ kind: "info", text: translate(st.lang, "rdAddedText"), action: { label: translate(st.lang, "report"), run: () => actions.openReport() } });
}

/** RP (1.58): the Inspector's numbers as a table of the report - between the two cursors (each line's value at T1 and
 *  T2, Δ, min, max, mean, RMS; ΔT and 1/ΔT in its heading), at the one cursor (the values), or over the window shown
 *  (no cursor). Written as {{ }} values - computed on every sample when the report is made, the same numbers as the
 *  Inspector's (the cursor's reading: at(); a line's scale / offset and time offset as drawn) and still right when
 *  the report is made again on another recording. Null when the plots in the Inspector's scope have no line. */
export function cursorNumbersText(lang: Lang): string | null {
  const st = useApp.getState();
  const tab = activeTab(st.ws);
  if (!tab) return null;
  const tr = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const plots = (st.inspectorScope === "all" ? tab.plots : tab.plots.slice(tab.active, tab.active + 1)).filter((p) => p.signals.length && onTimeAxis(p));
  const runs = st.runs, c = st.cursor;
  const lines = plots.flatMap((p) => shownPlot(p, runs, st.hiddenRecs).signals.filter((s) => !s.state && !labelsOf(runs, s.sig)).map((s) => ({ p, s })));
  if (!lines.length) return null;
  const n = (v: number) => String(+v.toPrecision(7));
  const dual = c.on && c.dual && c.t1 !== null && c.t2 !== null;
  const one = c.on && !dual && c.t1 !== null;
  const a = dual ? Math.min(c.t1!, c.t2!) : one ? c.t1! : null, b = dual ? Math.max(c.t1!, c.t2!) : null;
  const plotName = (p: Plot) => p.title || tr("plotTitle", { n: tab.plots.indexOf(p) + 1 });
  const where = `${tab.name || `${tr("tab")} ${st.ws.tabs.indexOf(tab) + 1}`} · ${plots.map(plotName).join(", ")}`;
  const cell = (x: string) => x.replace(/\|/g, "/");
  const rows = lines.map(({ p, s }) => {
    let ref = refFor(runs, s.sig);
    if (s.scale !== 1 || s.offset) ref = `(${ref} * ${n(s.scale)} + ${n(s.offset)})`;
    const off = s.tOffset ?? 0;
    const win = (x: number, y: number) => `${ref}, ${n(x - off)}, ${n(y - off)}`;
    const range = dual ? win(a!, b!) : (() => { const r = st.ranges[rangeKey(tab, p)]; return r ? win(r[0], r[1]) : ref; })();
    const name = cell(s.label || pageLabel(runs, s.sig)) + (plots.length > 1 ? ` (${cell(plotName(p))})` : "");
    if (one) return `| ${name} | {{ at(${ref}, ${n(a! - off)}) }} |`;
    const stats = ["min", "max", "mean", "rms"].map((f) => `{{ ${f}(${range}) }}`).join(" | ");
    if (!dual) return `| ${name} | ${stats} |`;
    const v1 = `at(${ref}, ${n(a! - off)})`, v2 = `at(${ref}, ${n(b! - off)})`;
    return `| ${name} | {{ ${v1} }} | {{ ${v2} }} | {{ ${v2} - ${v1} }} | ${stats} |`;
  });
  const head = one ? [tr("rdColSignal"), "T"] : [tr("rdColSignal"), ...(dual ? ["T1", "T2", "Δ"] : []), tr("rdColMin"), tr("rdColMax"), tr("rdColMean"), "RMS"];
  const title = dual ? tr("rdCursorBetween", { where, t1: n(a!), t2: n(b!), dt: n(b! - a!), f: String(+(1 / (b! - a!)).toPrecision(4)) })
    : one ? tr("rdCursorAt", { where, t: n(a!) }) : tr("rdCursorShown", { where });
  return `${title}\n\n| ${head.join(" | ")} |\n|${head.map(() => "---").join("|")}|\n${rows.join("\n")}`;
}

/** The Inspector's numbers to the report (its button and Ctrl+K). */
export function addCursorNumbersToReport() {
  const st = useApp.getState();
  const text = cursorNumbersText(metaOf(st.ws, st.lang).lang);
  if (!text) { st.toast({ kind: "error", text: translate(st.lang, "rdCursorNoLines") }); return; }
  st.commit((w) => appendToDoc(w, st.lang, text));
  st.toast({ kind: "info", text: translate(st.lang, "rdAddedNumbers"), action: { label: translate(st.lang, "report"), run: () => actions.openReport() } });
}

/** RP (1.58): the open Report screen's save (it registers itself), for Ctrl+K's "Save the report as PDF / Word / HTML":
 *  the report is opened, then saved as its own button saves it (the problems asked about, the file picker, the job). */
export const reportSaver: { make?: (format: "html" | "pdf" | "docx") => void } = {};
export function saveReportAs(format: "html" | "pdf" | "docx") {
  actions.openReport();
  let n = 0;
  const go = () => { if (reportSaver.make) reportSaver.make(format); else if (n++ < 50) window.setTimeout(go, 100); };
  go();
}
