/* COH-5 (owner, 2026-12-01: one way to make a report): the Sweeps area's answer goes into the one report document as
   the part `[[sweep]]` (TR8: `[[sweep NAME]]`, a table by its name) - the report (top row) makes the page, PDF and Word of it, beside the rest of the
   work. Before, Sweeps made reports of its own (a table's: a dialog; a study file's: an HTML page).

   What only the page knows is sent with the part, in the report's language - the question and the process as
   sentences, the columns' names, the table as on screen, the figures on screen; the server makes the numbers and the
   figures from the table's answer (backend/app/reportparts_sweep.py, with app/sweep_report.py) or from the study file
   (svcore/sweeps_common.py). With a study file open, the part is the study's; else the active table's. */
import { onStudy } from "./keptStudies";
import { appendToDoc, defaultDocText, docBody, docOf, docText, matchSweepName, metaOf, placePiece, registerSweepSource } from "../reportDoc";
import { translate, type TFn } from "../i18n";
import { actions, pickPath, useApp } from "../store";
import { sweepApi } from "./api";
import { say } from "./notify";
import { hasFilter } from "./filters";
import { filterParts, setKeep } from "./tabs";
import { filterText, fmtValue } from "./scales";
import { acrossOf, sweepsIdle, useSweeps, wireQuestion, type Study } from "./state";
import { heldOf, judgeText, noScenario } from "./coverage";
import { reopenLastStudies } from "./reopen";
import { activeColumns, activeParams, colLabel, showKeyOf, showWord, mapAxes, mapList, mapSpec, scopeKey, scopeMask, setColumns, shownAxes, tableColumns, tableRows } from "./view";
import { KINDS } from "./next";
import { journalLine, reportJournal } from "./journal";
import { splitColumn, splitRows } from "./split";
import type { MapSpec } from "./model";
import { goalName } from "../components/sweeps/GoalsStep";
import { deskOf } from "../components/sweeps/Desk";
import { contourReport } from "./contour";
import { conclusionQuestion } from "./conclusion";
import { bossPicture } from "./bossParts";
import { countedOf, leftOutTables, namedOf } from "./readyTables";

type Lang = "en" | "he";

/** The question, as sentences. */
function questionLines(t: TFn, s: Study): string[] {
  const q = s.question;
  const out = [`${t("swRoleParam")}: ${activeParams(s).join(", ")}`];
  const holds = new Set(activeColumns(s, "hold"));
  for (const h of s.columns.filter((c) => holds.has(c.name)))
    out.push(`${t("swRoleHold")} - ${h.name}: ${(q.holdValues[h.name]?.length ? q.holdValues[h.name] : h.values ?? []).join(", ")}`);
  if (q.removed.length) out.push(t("swRepRemoved", { list: q.removed.join(", ") }));
  q.goals.forEach((g, i) => {
    const where = (c: (typeof g.conditions)[number]) => (c.mode === "all" ? (noScenario(s) ? "" : t("swInAll")) : c.mode === "atLeast" ? `${t("swAtLeast")} ${c.k}`
      : c.mode === "share" ? `${t("swShare").replace("…", String(c.pct ?? 100))}`
      : `${t("swOnlyIn")} ${Object.entries(c.where ?? {}).map(([k, v]) => `${k} ${v.join(", ")}`).join("; ")}`);
    const conds = g.conditions.map((c) => `${c.column} ${c.op} ${c.value}${where(c) ? ` (${where(c)})` : ""}`).join(g.combine === "or" ? ` ${t("swOr")} ` : ` ${t("swAnd")} `);
    const opt = g.optimize.map((o) => `${o.direction === "max" ? t("swMaximize") : t("swMinimize")} ${o.column}`).join(", ")
      + (g.optimize.length && g.judge && g.judge !== "worst" && judgeText(t, s, g.judge) ? ` · ${t("swJudgeBy")}: ${judgeText(t, s, g.judge)}` : "");
    out.push(`${goalName(t, g, i)}${i === q.active ? ` (${t("swRepShownGoal")})` : ""}: ${[conds, opt].filter(Boolean).join(" - ") || t("swGoalEmpty")}`);
  });
  const robust = Object.entries(q.robust ?? {});
  if (robust.length) out.push(t("swRepRobust", { list: robust.map(([c, tol]) => `${c} ± ${tol.value}${tol.mode === "pct" ? "%" : tol.mode === "steps" ? ` ${t("swTolSteps")}` : ""}`).join(", ") }));
  for (const d of q.derived) out.push(`ƒ ${d.name} = ${d.kind === "row" ? d.expr : `${d.op}(${d.column})`}`);
  out.push(`${t("swOutputsPerSet")} ${q.outputAgg}`);
  return out;
}

/** How the answer on screen was reached: tables merged, runs left out, filters, keep / exclude, re-run list. */
function processLines(t: TFn, s: Study): string[] {
  const v = s.view, out: string[] = [];
  const counted = countedOf(s), missing = leftOutTables(s);
  if (counted.length > 1) out.push(t("swRepMerged", { list: counted.join(" + ") }));
  if (missing) out.push(t("rhTablesOut", { list: missing }));
  if (s.question.exclude.length) out.push(t("swLeftOutN", { n: s.question.exclude.length }));
  const cols = setColumns(s);
  if (v.scope.key === scopeKey(s))
    v.scope.steps.forEach((st, i) => out.push(`${t(st.kind === "keep" ? "swRepKept" : "swRepExcluded", { i: i + 1, n: st.sets.length })} (${t("tpAsFiltered")})`));
  const runs = filterParts(s).runs, runCols = new Map((s.answer?.runs?.columns ?? []).map((c) => [c.name, c]));
  for (const [name, f] of Object.entries(v.filters)) {
    if (!hasFilter(f)) continue;
    // FT9: a filter made in All runs keeps runs (its sets: those with a run that passes)
    const per = name in runs;
    out.push(t(per ? "swRepFilterRuns" : "swRepFilter", { c: colLabel(t, s, name), what: filterText(f, (per ? runCols : cols).get(name) ?? cols.get(name)) }) + ` (${t("tpAsFiltered")})`);
  }
  const k = showKeyOf(s);
  if (k !== "all") out.push(t("swRepShown", { what: showWord(t, s) }));
  if (v.tableSort && setColumns(s).has(v.tableSort.column))
    out.push(t(v.tableSort.desc ? "swRepSortedDesc" : "swRepSorted", { c: colLabel(t, s, v.tableSort.column) }));
  if (v.rerun.length) out.push(t("swRepRerun", { n: v.rerun.length }));
  const nx = v.next?.result;
  if (nx) {
    const by = Object.entries(nx.suggestions.reduce<Record<string, number>>((m, x) => ({ ...m, [x.kind]: (m[x.kind] ?? 0) + 1 }), {}))
      .map(([k, n]) => `${t(KINDS.find((x) => x.k === k)?.title ?? "swNextGaps")} ${n}`).join(", ");
    out.push(t("swRepNext", { n: nx.suggestions.length, by }) + (nx.focus ? ` - ${t("swExploredOnly", { list: nx.focus.join(", ") })}` : ""));
  }
  if (v.next?.exported) out.push(t("swRepNextExported", { path: v.next.exported }));
  if (!out.length) out.push(t("swRepNothing"));
  return out;
}

/** The maps, point plots and contours of the report: those on screen - the Charts' panes (a points or bubble
 *  pane is a point plot; WP-D2: a contour pane with the slice it holds), then next runs' maps; the same pair once. */
function reportFigures(study: Study): { maps: MapSpec[]; scatters: { x: string; y: string }[]; contours: NonNullable<ReturnType<typeof contourReport>>[] } {
  const setCols = new Set(study.answer?.sets.map((c) => c.name) ?? []);
  const desk = deskOf(study), panes = desk.panes.filter((p) => p.inReport !== false);
  const scatters = panes.filter((p) => (p.kind === "scatter" || p.kind === "bubble") && setCols.has(p.x ?? "") && setCols.has(p.y ?? ""))
    .map((p) => ({ x: p.x!, y: p.y! }));
  const contours = panes.filter((p) => p.kind === "contour").map((p) => contourReport(study, p))
    .filter((c): c is NonNullable<typeof c> => !!c && setCols.has(c.x) && setCols.has(c.y) && setCols.has(c.z));
  const seen = new Set<string>(), maps: MapSpec[] = [];
  for (const m of [...panes.filter((p) => p.kind === "map").map((p) => mapSpec(study, p)), ...mapList(study)]) {
    const k = [m.x, m.y].sort().join("|");
    if (m.x && m.y && !seen.has(k)) { seen.add(k); maps.push(m); }
  }
  return { maps, scatters, contours };
}

/** The columns' names on screen and the report's headings - also for the answer's CSV. */
function reportLabels(t: TFn, study: Study): Record<string, string> {
  const labels: Record<string, string> = Object.fromEntries([...setColumns(study).keys()].map((n) => [n, colLabel(t, study, n)]));
  return Object.assign(labels, { "#answer": t("swRepAnswer"), "#best": t("swBestSets"), "#plot": t("swCenterLines"),
    "#mapTitle": t("swCenterMap"), "#mapAt": t("swMapAt"),
    "#mapShareKey": t("swMapByShare"), "#mapGoalKey": study.question.goal ? t("swMapByGoal", { c: study.question.goal.column }) : "", "#what": "", "#value": "",
    "#provenance": t("swRepProvenance"), "#itTitle": t("swRepIterations"), "#itHolding": t("swRepItHolding"), "#itBest": t("swRepItBest"),
    "#pointsTitle": t("swCenterScatter"), "#contourTitle": t("swRepContour", { x: "{x}", y: "{y}", z: "{z}" }),
    "#contourBest": t("swContourBest"), "#contourEdge": t("swContourEdge"), "#contourHeld": t("swContourHeld", { list: "{list}" }), "#contourAll": t("swContourAllSets"), "#pointsFailed": t("swPointsFailed", { cols: "{cols}", why: "{why}" }), "#holdsKey": t("swHolds"), "#others": t("swOthers"), "#hl": t("swRepHl", { name: study.name, h: "{h}", n: "{n}" }) });
}

// Split by: each value's answer asks the server (async); the part is made synchronously, so the last answer is kept
let split: { key: string; lang: Lang; section: { title: string; items: string[] } } | null = null;
const splitKey = (s: Study) => `${s.tableId}|${JSON.stringify(wireQuestion(s))}`;
async function refreshSplit(s: Study, lang: Lang): Promise<void> {
  const col = splitColumn(s);
  if (!col) { split = null; return; }
  const t: TFn = (k, v) => translate(lang, k, v);
  try {
    const rows = await splitRows(s);
    split = { key: splitKey(s), lang, section: { title: t("swRepSplit", { c: col }), items: rows.map((r) => t("swRepSplitLine", {
      v: r.value === null ? t("swAllTogether") : `${col} = ${r.value}`, h: r.holding, n: r.sets,
      b: r.best === null || !Number.isFinite(r.best) ? "–" : fmtValue(r.best), s: r.set || "–" })) } };
  } catch { split = null; /* the part without it */ }
}

/* The one picture of Results opens the part (owner, 2026-12-24: the main thing first). It is drawn here, as on the page for the
   boss; the conclusion asks the server, so - as Split by - the last one drawn is kept. */
const leads: Partial<Record<Lang, { key: string; png: string; caption: string }>> = {};      // one for each language: a part is kept in both
const drawing = new Set<string>();
const decisionOf = (s: Study) => { const { assume, prefer, chosen } = conclusionQuestion(s); return { assume, prefer, chosen }; };
const leadKey = (s: Study, lang: Lang): string => `${lang}|${s.tableId}|${JSON.stringify(conclusionQuestion(s))}`;
async function refreshLead(s: Study, lang: Lang): Promise<void> {
  const key = leadKey(s, lang);
  if (leads[lang]?.key === key || drawing.has(key) || !s.answer || !s.question.goal) return;
  drawing.add(key);
  const t: TFn = (k, v) => translate(lang, k, v);
  try {
    const c = await sweepApi.conclusion(s.tableId, conclusionQuestion(s)), p = await bossPicture(t, s, c);
    if (p) leads[lang] = { key, ...p };
  } catch { /* the part without it */ } finally { drawing.delete(key); }
}

/** The active table's part: what sweep_report.py needs, as the Sweeps report sent it. */
function tablePart(study: Study, lang: Lang): Record<string, unknown> | null {
  const a = study.answer;
  if (!a) return null;
  void refreshLead(study, lang);                              // (for the next time it is read, when it is not this one)
  const t: TFn = (k, v) => translate(lang, k, v);
  const figs = reportFigures(study);
  const setCols = new Set(a.sets.map((c) => c.name));
  // the sets on screen: after the filters and the keep / exclude steps
  const n = a.sets[0]?.values.length ?? 0, kept = setKeep(study).mask, scope = scopeMask(study);
  const shown: number[] = [];
  for (let i = 0; i < n; i++) if (kept[i] && (!scope || scope[i])) shown.push(i);
  const journal = reportJournal(study.log, !study.view.journalAll, study.view.journalStart);
  const sections = [
    { title: t("swQuestion"), items: questionLines(t, study) },
    { title: t("swRepProcess"), items: processLines(t, study) },
    ...(study.iterations.length > 1 ? [{ title: t("swRepIterations"), items: study.iterations.map((it) =>
      t("swRepIteration", { n: it.n, label: it.label, holding: it.holding, sets: it.sets, best: it.best === null ? "–" : fmtValue(it.best) })) }] : []),
    // the journal as chosen in Results' journal fold: the final story or everything, hidden lines out (S20)
    ...(journal.length ? [{ title: t("swRepJournal"), items: journal.map((e) => journalLine(t, e)) }] : []),
    ...(split && split.key === splitKey(study) && split.lang === lang ? [split.section] : []),
  ];
  const map = mapAxes(study);
  // the ranking, as Results' table: what is only filtered in Data's plot changes no table (its picture says it is filtered)
  const rows = tableRows(study, true), filtered = shown.length < n;
  return {
    id: study.tableId, question: wireQuestion(study), decision: decisionOf(study), picture: leads[lang]?.key === leadKey(study, lang) ? { png: leads[lang].png, caption: leads[lang].caption } : null, title: namedOf(study), subtitle: [countedOf(study).join(" + "), leftOutTables(study) && t("rhTablesOut", { list: leftOutTables(study) })].filter(Boolean).join(" · "), sections, labels: { ...reportLabels(t, study), ...(filtered ? { "#plot": `${t("swCenterLines")} (${t("tpAsFiltered")})` } : {}) },
    ready: !study.studyTable,
    summary: [[t("swRuns"), a.counts.rows], [t("swSets"), a.counts.sets], ...(noScenario(study) ? [] : [[t("swCombos"), a.counts.combos]]),
      [t("swRepHolding"), `${heldOf(study)} / ${a.counts.sets}`], ...(noScenario(study) ? [] : [[t("swMissing"), a.counts.sets - a.counts.complete]]), [t("swRepShownNow"), rows.length]],
    // the table as on screen (S04): its columns, its sets in its order (only those that hold, sorted)
    columns: ["#rank", ...tableColumns(study), "#holds"], rows, axes: shownAxes(study), shown: filtered ? shown : null, top: 25,
    include: { plot: true, map: figs.maps.length > 0, points: figs.scatters.length > 0, contour: figs.contours.length > 0, table: true, provenance: true, iterations: true },
    scatters: figs.scatters, contours: figs.contours, style: study.view.style ?? null, colorBy: study.view.colorBy && setCols.has(study.view.colorBy) ? study.view.colorBy : null,
    iterations: study.iterations.length > 1 ? study.iterations : null, mapX: map.x ?? null, mapY: map.y ?? null, maps: figs.maps,
    // TR1: Across a column, as set in its tab (the report's own words for it are the server's, in the report's language)
    across: acrossOf(study),
  };
}

/** The study file's part: the study as it is now (unsaved edits too) and its report's words. */
function studyPart(lang: Lang): Record<string, unknown> | null {
  const c = useSweeps.getState().common;
  if (!c.study) return null;
  const t: TFn = (k, v) => translate(lang, k, v);
  const keys = ["title", "setup", "param", "step", "constraints", "tables", "table", "goal", "limits", "over", "answer", "holds",
    "noAnswer", "fails", "notRun", "more", "rounds", "noRounds", "round", "date", "runs"] as const;
  const labels: Record<string, string> = Object.fromEntries(keys.map((k) => [k, t(`sr${k[0].toUpperCase()}${k.slice(1)}` as never)]));
  labels.done = t("srDoneRuns");
  labels.holds = t("srHolds", { n: "{n}", of: "{of}" });
  labels.more = t("srMore", { n: "{n}" });
  labels["#hl"] = t("swRepHl", { name: c.study.name || "", h: "{h}", n: "{n}" });
  // MC: the best against the runner-up in the report's language (sweeps_common.report_html)
  for (const [k, key] of [["mcBetter", "srMcBetter"], ["mcCannotTell", "srMcCannotTell"], ["mcTooFew", "srMcTooFew"]] as const)
    labels[k] = t(key, { n: "{n}", stat: "{stat}", lo: "{lo}", hi: "{hi}" });
  return { study: c.study, study_path: c.path || undefined, labels };
}

/** ... with no ending of a file */
const titled = (name: string): string => name.replace(/\.[^.\s]{1,8}$/, "");
const studyOpen = () => { const c = useSweeps.getState().common; return c.open && !!c.study && !c.demo; };
/** ... and it is what is on screen, not a table beside it (J1) */
const studyShown = () => studyOpen() && onStudy(useSweeps.getState());
const active = () => { const st = useSweeps.getState(); return st.studies[st.active]; };
function partName(): string {
  if (studyShown()) return useSweeps.getState().common.study?.name || useSweeps.getState().common.path.split(/[\\/]/).pop() || "";
  const s = active();
  return s?.answer ? s.name.replace(/\.[^.]+$/, "") : "";
}

/** SF-1: a table's part as it was when it was put in a report - a study that works on another of its tables since then
 *  still has it, so `[[sweep design_B]]` stays design_B's answer. */
const kept = new Map<string, Partial<Record<Lang, Record<string, unknown>>>>();
function keep(s: Study, lang: Lang): Record<string, unknown> | null {
  const part = tablePart(s, lang);
  if (part) kept.set(s.tableId, { ...kept.get(s.tableId), [lang]: part });
  return part;
}

/** What a name stands for: the study file (`i` -1), an open study's table worked on, or (`table`) another of its tables. */
interface Named { name: string; i: number; table?: string }
/** TR8: the study file's name, then every open table's - what [[sweep NAME]] is matched against; then (SF-1) a study's
 *  own name and its tables put in a report before, where no table worked on has that name. */
function openNames(): Named[] {
  const st = useSweeps.getState();
  const out: Named[] = [...(studyOpen() ? [{ name: st.common.study?.name || st.common.path.split(/[\\/]/).pop() || "", i: -1 }] : []),
    ...st.studies.map((s, i) => ({ name: s.name, i }))];
  const add = (x: Named) => { if (matchSweepName(out.map((n) => n.name), x.name) < 0 && !out.some((n) => matchSweepName([n.name], x.name) === 0)) out.push(x); };
  st.studies.forEach((s, i) => {
    if (s.savedAs) add({ name: s.savedAs, i });
    for (const tb of s.tables) if (tb.id !== s.tableId && kept.has(tb.id)) add({ name: tb.name, i, table: tb.id });
  });
  return out;
}
/** TR8: what is open under this name, or null. */
function byName(name: string): Named | null {
  const names = openNames(), active = useSweeps.getState().active;
  const k = matchSweepName(names.map((n) => n.name), name, names.findIndex((n) => n.i === active && !n.table));
  return k < 0 ? null : names[k];
}
/** The part of what a name stands for. */
function partOfName(x: Named, lang: Lang): Record<string, unknown> | null {
  if (x.i < 0) return studyPart(lang);
  if (x.table) { const k = kept.get(x.table); return k?.[lang] ?? k?.en ?? k?.he ?? null; }
  return keep(useSweeps.getState().studies[x.i], lang);
}

/** SM-E18: a study file with its table open - the table's own part too (its verdict, margins, figures and journal),
 *  so the study's report is not thinner than a table's. */
function ofStudy(lang: Lang): { table?: Record<string, unknown> } {
  const s = active();
  const part = s?.studyTable && s.answer ? tablePart(s, lang) : null;
  return part ? { table: part } : {};
}

registerSweepSource({
  name: partName,
  data: (lang, name) => {
    if (name) {
      const x = byName(name);
      if (x === null) return null;
      const part = partOfName(x, lang);
      return part ? (x.i < 0 ? { study: part, ...ofStudy(lang) } : { table: part }) : null;
    }
    const s = active();
    const part = studyShown() ? studyPart(lang) : s ? keep(s, lang) : null;
    return part ? (studyShown() ? { study: part, ...ofStudy(lang) } : { table: part }) : null;
  },
  title: (name) => {
    const x = name ? byName(name) : studyShown() ? { name: partName(), i: -1 } : null, s = name ? x && x.i >= 0 && !("table" in x && x.table) ? useSweeps.getState().studies[x.i] : null : studyShown() ? null : active();
    return titled(s ? namedOf(s) : x?.name ?? "");
  },
  has: (name) => byName(name) !== null,
  names: () => openNames().map((n) => n.name.replace(/\.[^.\s]{1,8}$/, "")),
  // nothing open (a reload, a session opened before the area was visited): the last studies, then their answers
  ready: async () => {
    const st = useSweeps.getState();
    if (st.studies.length || st.common.open) return;          // as on screen
    await reopenLastStudies();                                // once per start (reopenLast); each study evaluated
    const until = Date.now() + 20000;
    while (Date.now() < until && !sweepsIdle()) await new Promise((r) => window.setTimeout(r, 100));
  },
  made: (path) => { if (active()) useSweeps.getState().journal("report", { path }); },
});

/** Sweeps' *Report…*: the answer into the report document (once - it follows what is on screen), and the report
 *  (Report, in the top row) shows it - the page, PDF or Word are made there; closing it comes back here (TR7). */
export async function putInReport(): Promise<void> {
  const app = useApp.getState();
  const lang = metaOf(app.ws, app.lang).lang as Lang;
  const s = active();
  if (!studyShown() && s) await refreshSplit(s, lang);
  if (s) await refreshLead(s, lang);
  // TR8: by the table's name, so another table chosen in Sweeps later does not change it (a name the reference
  // cannot hold, or two tables of one name: the active one, as before); a document that has it - or an older plain
  // [[sweep]] - is only shown
  const text = docText(app.ws, app.lang), name = partName();
  const pinned = !!name && !/[[\]|\n]/.test(name) && !/^across\b/i.test(name)
    && openNames().filter((n) => matchSweepName([n.name], name) === 0).length === 1;
  if (s?.answer) { keep(s, "en"); keep(s, "he"); }          // SF-1: this table's, whatever is worked on when the report is read
  const called = !studyShown() && s ? titled(namedOf(s)) : name;              // (the heading: what is counted, not "merged (3 tables)")
  const ref = pinned ? `[[sweep ${name}]]` : "[[sweep]]";
  const has = pinned ? new RegExp(`\\[\\[\\s*sweep\\s+${name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*(\\||\\]\\])`, "i").test(text) : false;
  if (!has && !/\[\[\s*sweep\s*(\||\]\])/i.test(text)) {
    // SM-E20: a report nobody wrote yet (no text, no title) is the study's report - titled by its name, not "Report", and opening with its decision (no *process in brief* above it)
    const fresh = !!name && !app.ws.report?.doc?.text && !metaOf(app.ws, app.lang).title.trim();
    app.commit((ws) => {
      if (!fresh) {
        appendToDoc(ws, app.lang, `${called ? `## ${called}\n\n` : ""}${ref}`);
        if (ws.report?.doc && !ws.report.doc.own) ws.report.doc = docOf(ws, ws.report.doc.text, called);
        return ws;
      }
      ws.report = { ...metaOf(ws, app.lang), doc: docOf(ws, placePiece(defaultDocText(ws, app.lang).replace(/^# .*$/m, () => `# ${called}`).replace(/^\[\[process\]\]\n+/m, ""), ref), called) };
      return ws;
    });
  }
  actions.openReport();
}

/** TR5 (owner, 2026-12-04: "why is the writing not in the report's usual place?"): Across a column into the report
 *  document as the writer's own text - its headings and notes as words to edit there, each part a live
 *  `[[sweep across KEY]]` made again from the table open in Sweeps. Once: a document that has them is only shown. */
export async function putAcrossInReport(): Promise<void> {
  const app = useApp.getState();
  const lang = metaOf(app.ws, app.lang).lang as Lang;
  const s = active();
  const spec = s ? acrossOf(s) : null;
  if (!s || !spec) return;
  if (!/\[\[\s*sweep\s+across\b/i.test(docText(app.ws, app.lang))) {
    const q = wireQuestion({ ...s, view: { ...s.view, splitValue: null } });
    const r = await sweepApi.acrossSkeleton(s.tableId, q, spec, lang);
    app.commit((ws) => appendToDoc(ws, app.lang, r.text.trim()));
  }
  actions.openReport();
}

/** The answer table as CSV (it was a format of the Sweeps report): every parameter set, in the table's order. */
export async function exportAnswer(): Promise<void> {
  const s = active();
  if (!s?.answer) return;
  const t: TFn = (k, v) => translate(useApp.getState().lang, k, v);
  const p = await pickPath({ mode: "save", title: t("swExportAnswer"), exts: [".csv"], defaultName: s.name.replace(/\.[^.]+$/, "") + "_answer.csv" });
  if (!p) return;
  say(writeAnswer(s, p).then((r) => t("swSaved", { path: r.path })));
}

/** The answer's CSV at `p` - File ▾ and the Export dialog (TB5). */
export async function writeAnswer(s: Study, p: string): Promise<{ path: string }> {
  const t: TFn = (k, v) => translate(useApp.getState().lang, k, v);
  const r = await sweepApi.report(s.tableId, wireQuestion(s), { format: "csv", path: p, lang: useApp.getState().lang, labels: reportLabels(t, s), rows: tableRows(s, true) });
  useSweeps.getState().journal("export", { path: r.path });
  return r;
}

/** TB5: the study's report part alone - its answer, best sets, maps and point plots - as a report body for Confluence
 *  (the same part *Report…* puts in the report document, sent without the rest of it). */
export async function sweepReportBody(s: Study): Promise<{ body: Record<string, unknown>; title: string }> {
  const app = useApp.getState();
  const lang = metaOf(app.ws, app.lang).lang as Lang;
  if (!studyOpen()) await refreshSplit(s, lang);
  const title = partName() || s.name.replace(/\.[^.]+$/, "");
  const { body } = await docBody("html", "", `# ${title}\n\n[[sweep]]`);
  return { body, title };
}
