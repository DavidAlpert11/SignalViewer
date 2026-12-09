/* RE1 (owner, 2026-11-18): the report as a document the user writes - Markdown, with the session's plots, tabs
   and values in it:
     [[Attitude.Roll]]          a plot (tab name or tab2, then plot title or plot1); [[Attitude]] the whole tab
     [[Roll | 10..60, no table]] options after |: a time window, "no table", "table only"
     [[notes]] [[findings]] [[investigation]] [[process]] [[verdict]] [[health]]
     {{ max(Roll) }}  {{ rms(Roll - RollDes, when="Auto") :.2f }}  {{ peak = max(Roll) }} then {{ peak * 2 }}
   Signals are written by name, as in formulas (formulaRefs.ts) - so the text reads well and the same report
   works on the next recording; they are resolved here to stable ids "<runId>/<name>" for the server, which
   computes every value on all the data (backend/svcore/docfields.py) and draws the page / PDF / Word
   (backend/app/reportdoc.py). What cannot be found is said in place, never left out without a word. */
import { dropPrompts, stripMdComments } from "./editText";
import { actions, activeTab, signalName, TRACE_COLORS, useApp, type ReportMeta, type Tab, type Workspace } from "./store";
import { translate, type TKey } from "./i18n";
import { pagePlot, pagePlots, plotSpec } from "./plotSpec";
import { resolveFormula } from "./formulaRefs";
import { processSection } from "./reportProcess";
import { investigationSections } from "./investigation";
import { replayInfo } from "./replay";
import { usedAssets } from "./reportPaste";
import { effectiveBase } from "./mapBase";
import { findingText } from "./components/HealthRow";
import { api, type HealthFinding } from "./api";

type Lang = "en" | "he";
export const REPORT_DEFAULT: ReportMeta = { title: "", intro: "", summary: "", lang: "he", theme: "light", scope: "tab" };
/** the statistics a value can take, and the other functions of a value (svcore/docfields.py) */
export const DOC_STATS = ["max", "min", "mean", "rms", "std", "range", "first", "final", "samples", "duration", "tmax", "tmin", "absmax", "integral"] as const;
const DOC_FUNCS = [...DOC_STATS, "stretches", "holds", "abs", "sqrt", "round", "floor", "ceil", "log10", "log", "exp"];
export const SPECIALS = ["notes", "findings", "investigation", "process", "verdict", "health"] as const;
/** RE2: the ready-made parts - each finds what it needs in the open files by the signals' names and writes its
 *  sentence, tables and plots on the server (backend/app/reportparts.py). `[[tracking]]`, `[[tracking roll | tol 2]]`. */
export const PARTS = ["toc", "requirements", "overview", "tracking", "navigation", "states", "trajectory", "moments", "differences", "messages", "sweep", "chain", "summary"] as const;
export type PartName = typeof PARTS[number];

/** COH-5: what the Sweeps area puts in `[[sweep]]` - registered by the area when it loads (sweeps/reportPart.ts), so
 *  the report does not pull the area into the main bundle. `data` is what only the page knows, in the report's
 *  language (the server makes the numbers and figures: app/reportparts_sweep.py); `made` is told a saved report.
 *  TR8: `[[sweep NAME]]` is the open table (or study file) of that name - `data(lang, name)`, `has`, `names` (the
 *  editor's suggestions); `ready` opens the last studies when nothing is open and waits for their answers. */
export interface SweepSource {
  data: (lang: Lang, name?: string) => Record<string, unknown> | null; name: () => string; made: (path: string) => void;
  has: (name: string) => boolean; names: () => string[]; ready: () => Promise<void>;
}
let sweepSource: SweepSource | null = null;
export const registerSweepSource = (s: SweepSource | null) => { sweepSource = s; };
export const sweepForReport = (): SweepSource | null => sweepSource;

/** TR8: `[[sweep NAME across KEY]]` -> the table's name and what the server reads (`across KEY`); no name = the
 *  active table, as before. Exported for the tests. */
export function sweepRef(arg: string): { name: string; arg: string } {
  const a = arg.trim();
  if (!a || /^across\b/i.test(a)) return { name: "", arg: a };
  const m = /^(.*?)\s+(across\b.*)$/i.exec(a);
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
export async function sweepsForReport(text: string): Promise<void> {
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
export const docText = (ws: Workspace, lang: Lang) => ws.report?.doc?.text ?? defaultDocText(ws, lang);

/** Add a piece at the end of the report (a plot's "Add to report", Compare's verdict) - inside a commit. */
export function appendToDoc(ws: Workspace, lang: Lang, piece: string): Workspace {
  const text = docText(ws, lang).replace(/\s*$/, "");
  ws.report = { ...metaOf(ws, lang), doc: { v: 1, text: `${text}\n\n${piece}\n` } };
  return ws;
}

// ------------------------------------------------------------------------------------------------ resolve

export interface DocItem { kind: "value" | "plots" | "notes" | "sections" | "error" | "special" | "part" | "done"; [k: string]: unknown }
export interface Prepared { text: string; items: DocItem[]; problems: string[]; plots: number }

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

/** [[...]] -> what to draw. Exported for the tests. */
export interface Special { kind: "special"; special: string; opts: string[] }
export function resolveRef(ws: Workspace, raw: string, lang: Lang): DocItem | Special {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const [target, ...rest] = raw.split("|");
  const opts = rest.join("|").split(",").map((x) => x.trim().toLowerCase()).filter(Boolean);
  const name = target.trim();
  if ((SPECIALS as readonly string[]).includes(name.toLowerCase())) return { kind: "special", special: name.toLowerCase(), opts };
  const head = name.split(/\s+/)[0].toLowerCase();
  if ((PARTS as readonly string[]).includes(head) && !findTab(ws, name)) {
    const sw = head === "sweep" ? sweepRef(name.slice(head.length)).name : "";
    if (sw && !sweepSource?.has(sw)) return { kind: "error", error: t("rdSweepNotOpen", { name: sw }), src: raw };
    // the options keep their case (a reference object's or a file's name)
    const raw2 = rest.join("|").split(",").map((x) => x.trim()).filter(Boolean);
    const st = useApp.getState();
    const runs = st.runs.filter((r) => r.format !== "derived").map((r) => r.id);
    // the map layer the app shows: a part's map is drawn on it (from the tiles kept), as a plot's map is
    return { kind: "part", part: head, arg: name.slice(head.length).trim(), opts: raw2, runs, src: raw,
      mapBase: effectiveBase(st.geoBase, st.offlineOnly || st.offlineForced),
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
  let table: "only" | "none" | undefined;
  for (const o of opts) {
    const m = /^(-?[\d.]+)\s*(?:\.\.|–|-|to)\s*(-?[\d.]+)\s*s?$/.exec(o);
    if (m && isFinite(+m[1]) && isFinite(+m[2]) && +m[2] > +m[1]) range = [+m[1], +m[2]];
    else if (o === "all") range = null;
    else if (o === "no table" || o === "notable") table = "none";
    else if (o === "table" || o === "table only") table = "only";
    else return { kind: "error", error: t("rdBadOption", { opt: o }), src: raw };
  }
  const chosen = pi === null ? pagePlots(tab).filter((x) => x.include && !x.p.excludeFromReport) : [{ p: tab.plots[pi], pi, ...pagePlot(tab.plots[pi]) }];
  if (pi !== null && !chosen[0].include) return { kind: "error", error: `${chosen[0].p.title || plotLabel.replace("{n}", String(pi + 1))}: ${t(chosen[0].why!)}`, src: raw };
  if (!chosen.length) return { kind: "error", error: t("rdEmptyTab", { name }), src: raw };
  const plots = chosen.map(({ p, pi: i }) => ({ ...plotSpec(tab!, p, i, plotLabel), ...(range !== undefined ? { range } : {}) }));
  return { kind: "plots", plots, ...(table ? { table } : {}), tab: tab.name || `${translate(lang, "tab")} ${ws.tabs.indexOf(tab) + 1}`, src: raw };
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
  const lines = (xy ? ids.slice(1) : ids).map((id, k) => ({ id, label: signalName(st.runs, id), color: TRACE_COLORS[k % TRACE_COLORS.length],
    width: 1.5, scale: 1, offset: 0, state: isState(id), tOffset: 0 }));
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
  const res = resolveFormula(masked, useApp.getState().runs, t, { funcs: DOC_FUNCS, names: vars, noSignalOk: true });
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

/** R48-C2: the ready reports' prompts, in both languages (a report may change language after it was made). */
const PROMPT_KEYS = ["rdSummaryHint", "rpIntro", "rpIntroFull", "rpIntroSweeps", "rpIntroCombined"] as const;
export const reportPrompts = (): string[] => (["en", "he"] as const).flatMap((l) => PROMPT_KEYS.map((k) => translate(l, k)));

export interface HealthPart { md: string; sections: { title: string; text?: string; table?: { head: string[]; rows: string[][] } }[];
  highlights: { level: "fail" | "warn"; score: number; text: string }[] }
const cell = (x: string) => x.replace(/\|/g, "\\|").replace(/\n/g, " ");
const sec1 = (v: number) => (Math.round(v * 10) / 10).toFixed(1);

/** [[health]] from each file's findings (pure: the tests give it findings). A file's line - how many problems and
 *  warnings - then a row per finding: its level, the sentence the Checks panel shows, when. `only`: one file open -
 *  its name is not repeated. Problems and warnings go to What to look at; a pair's tracking and steps do not (the
 *  [[tracking]] part says them with its numbers). */
export function healthText(files: { name: string; findings: HealthFinding[] }[], lang: Lang): HealthPart {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const md: string[] = [], sections: HealthPart["sections"] = [], highlights: HealthPart["highlights"] = [];
  const mark = { error: "✖", warning: "⚠", ok: "✓" } as const;
  for (const f of files) {
    const e = f.findings.filter((x) => x.level === "error").length, w = f.findings.filter((x) => x.level === "warning").length;
    const verdict = !f.findings.length ? t("healthNone") : e + w ? t("healthSummary", { e, w }) : t("healthAllOk");
    const rows = f.findings.map((x) => {
      const more = x.spans.length > 1 ? ` (+${x.spans.length - 1})` : "";
      const when = x.t !== null && x.t !== undefined ? sec1(x.t) : x.spans.length && x.spans[0][1] > x.spans[0][0] ? `${sec1(x.spans[0][0])} – ${sec1(x.spans[0][1])}${more}` : x.spans.length ? sec1(x.spans[0][0]) : "—";
      return [mark[x.level], findingText(t, x), when];
    });
    const head = ["", t("rpHealthFinding"), t("rpHealthWhen")];
    md.push(`**${f.name}** - ${verdict}`);
    if (rows.length) md.push([`| ${head.join(" | ")} |`, "|---|---|---|", ...rows.map((r) => `| ${r.map(cell).join(" | ")} |`)].join("\n"));
    sections.push({ title: f.name, text: verdict, ...(rows.length ? { table: { head, rows } } : {}) });
    for (const x of f.findings) {
      if (x.level === "ok" || ["tracking", "stepResponse", "stepNoSettle"].includes(x.code)) continue;
      highlights.push({ level: x.level === "error" ? "fail" : "warn", score: x.level === "error" ? 8 : 2.2,
        text: `${files.length > 1 ? `${f.name}: ` : ""}${findingText(t, x)}` });
    }
  }
  if (!files.length) md.push(`*${t("rpHealthNoFile")}*`);
  return { md: md.join("\n\n"), sections, highlights };
}

async function healthPart(lang: Lang): Promise<HealthPart> {
  const runs = useApp.getState().runs.filter((r) => r.format !== "derived");
  const files: { name: string; findings: HealthFinding[] }[] = [];
  for (const r of runs) {
    let findings: HealthFinding[] = [];
    try { findings = (await api.runHealth(r.id))?.findings ?? []; } catch { /* a file closed meanwhile: nothing to say of it */ }
    files.push({ name: r.name, findings });
  }
  return healthText(files, lang);
}

/** The text with every [[...]] / {{...}} replaced by a marker, and what each stands for. `preview`: a prompt the
 *  writer did not replace stays, dim (R48-C2); in what is saved it is left out. */
export async function prepareDoc(ws: Workspace, text: string, lang: Lang, preview = false): Promise<Prepared> {
  const meta = metaOf(ws, lang);
  const items: DocItem[] = [];
  const problems: string[] = [];
  const vars: string[] = [];
  // RE4: Markdown comments (<!-- -->, Ctrl+/ in the editor) are left out before anything is read - their references too
  if (!isLatexDoc(text)) { const c0 = codeRanges(text); text = stripMdComments(text, (i) => c0.some(([a, b]) => i >= a && i < b)); }
  { const c1 = codeRanges(text); text = dropPrompts(text, reportPrompts(), (i) => c1.some(([a, b]) => i >= a && i < b), preview && !isLatexDoc(text)); }
  const code = codeRanges(text);
  const inCode = (i: number) => code.some(([a, b]) => i >= a && i < b);
  await sweepsForReport(text);
  const specials: { k: number; name: string; opts: string[] }[] = [];
  const st = useApp.getState();
  // {{ the value }}: its opening pair is the last of a run of braces - in LaTeX \textbf{{{ max(Roll) }}} is bold
  let out = text.replace(/\[\[([^\]\n]+)\]\]|\{\{(?!\{)([\s\S]+?)\}\}/g, (whole, ref: string | undefined, value: string | undefined, at: number) => {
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
    else if (name === "process") items[k] = { kind: "sections", sections: [processSection(meta.lang, meta, shown, !!meta.verdict && meta.includeVerdict !== false, hasInvestigation)] };
    else if (name === "investigation") items[k] = { kind: "sections", sections: await investigationSections(meta.lang) };
    else if (name === "verdict") items[k] = meta.verdict ? { kind: "sections", sections: [{ title: meta.verdict.title, items: meta.verdict.summary, table: { head: meta.verdict.head, rows: meta.verdict.rows } }] }
      : { kind: "error", error: tr("rdNoVerdict") };
    else if (name === "health") {
      // 1.50: the automatic check of each open file (Checks: a flight log's health, any file's own, the user's rules),
      // in the report's words. In Markdown it is written as text in place (a table per file, drawn by every output);
      // in a LaTeX report as sections. What it found goes to [[summary]] with it (`highlights`, expand_all).
      const h = await healthPart(meta.lang);
      if (isLatexDoc(text)) items[k] = { kind: "sections", sections: h.sections, highlights: h.highlights };
      else { items[k] = { kind: "done", highlights: h.highlights }; out = out.replace(MARK(k), () => `\n\n${h.md}\n\n`); }
    }
    if (items[k].error) problems.push(`[[${name}]]: ${items[k].error as string}`);
  }
  return { text: out, items, problems, plots: items.filter((x) => x.kind === "plots").reduce((n, x) => n + (x.plots as unknown[]).length, 0) };
}

/** The body the server takes (preview, the job of a file). */
export async function docBody(format: "html" | "pdf" | "docx" | "tex" | "texpdf", path: string, typed?: string, preview = false) {
  const st = useApp.getState();
  const meta = metaOf(st.ws, st.lang);
  const text = typed ?? docText(st.ws, st.lang);     // the preview: the text being typed, before it is committed
  const p = await prepareDoc(st.ws, text, meta.lang, preview);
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
