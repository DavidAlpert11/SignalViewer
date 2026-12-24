/* *Page for the boss* (T): the decision and its why - or "no recommendation yet" -, the value against the limit, why it can be
   trusted, what would change it, what next, the picture; how it was done is under it. One set of facts, the ones on screen,
   written twice: as a page of its own (screen, print, HTML) and as the report's text (PDF, Word). */
import { closerWay } from "./around";
import type { TFn } from "../i18n";
import { bestIndex } from "./best";
import { judgedOn, limitSaid, partsSaid, said, setSaid, triedSaid, val, type Conclusion, type SetValues } from "./conclusion";
import { partOf, scenarioText, withTable } from "./coverage";
import { drawPicture, type Draw } from "./picture";
import { pictureOf } from "./pictureOf";
import { tableOf, togetherOf } from "./readyTables";
import { tablesTable, whoTable, type Small } from "./smallTable";
import { recordingsOf } from "./record";
import { wireQuestion, type Study } from "./state";
import { stripApi, type BestTable, type StripAnswer } from "./stripApi";
import { sentenceText, stem, valueText } from "./stripText";
import { useStudyPanel } from "./studyStore";
import type { Study as StudyFile } from "./studyTypes";
import { activeColumns, activeParams, setColumns } from "./view";

const FIRST = 10;
export interface BossFacts { strip: StripAnswer; best: BestTable | null }
export async function bossFacts(study: Study): Promise<BossFacts> {
  const q = wireQuestion(study), some = bestIndex(study) >= 0 && !partOf(study);
  const [strip, best] = await Promise.all([stripApi.strip(study.tableId, q, study.name), some ? stripApi.best({ id: study.tableId, question: q, which: "top", n: FIRST }) : null]);
  return { strip, best };
}

interface Section { title: string; text: string[]; warn?: boolean }
export interface BossParts {
  by: string; question: string; title: string; decided: boolean; lead: string; mine: string;
  number: { text: string; what: string; allowed: string; ok: boolean | null } | null;
  /** every other limit with this one's own value and how far it is (R9) */
  limits: { text: string; near: boolean }[];
  sections: Section[];
  svg: ((d: Omit<Draw, "ink" | "words">) => string) | null; caption: string;
  /** a row per scenario, where no combination ran in every one (C4) */
  each: Grid | null;
  /** who gives what at each value of what is assumed, or each table at each scenario (W: the table people looked for) */
  small: Small | null;
  /** "over the limit", for a page with no colours */
  over: string;
  /** only when it was asked for */
  how: { text: string[]; first: (Grid & { title: string }) | null } | null;
}
interface Grid { head: string[]; rows: string[][] }

/** The page's own inks: light, whatever the screen's theme. */
const INK: Record<string, string> = { ok: "#1a7a43", "ok-soft": "rgba(31,138,76,.10)", muted: "#5a6979", line: "#dde3ea", panel: "#ffffff", ink: "#1d2a37", "ink-strong": "#0f1822", warn: "#855d00", "warn-soft": "rgba(191,135,0,.10)" };

/** The question as a person asks it. */
export function bossQuestion(t: TFn, study: Study): string {
  const src = togetherOf(study)?.source;
  const names = `\u2068${activeParams(study).filter((c) => c !== src).join(" + ")}\u2069`, o = study.question.objectives, g = study.question.goal;
  if (!g) return t("tpBossAskHold", { names });
  if (o.length > 1) return t("tpBossAskBest", { names, goal: `\u2068${o.map((x) => x.column).join(", ")}\u2069` });
  return t(g.direction === "min" ? "tpBossAsk" : "tpBossAskMax", { names, goal: `\u2068${g.column}\u2069` });
}

const same = (a: SetValues, b: SetValues): boolean => Object.keys(b).every((k) => a[k] === b[k]);

export function bossParts(t: TFn, lang: "en" | "he", study: Study, c: Conclusion | null, f: BossFacts, o: { name: string; mine: string; file: StudyFile | null; how: boolean; /** the study file's name */ path?: string; when?: Date }): BossParts {
  const a = study.answer!, part = partOf(study), on = f.strip.computed_on, goal = study.question.goal?.column ?? "", label = goal === "#score" ? t("cc_score") : goal;
  const d = c?.chosen ?? null, best = c?.best ?? null, n = (v: number) => v.toLocaleString(lang === "he" ? "he-IL" : "en-US"), limits = a.conditions.map((x) => `\u2066${x.label}\u2069`).join(", ");
  const from = d?.now ? tableOf(study, d.now.set) : best ? tableOf(study, best.set) : "", of = (v: SetValues) => setSaid(v) + (from ? ` (\u2068${from}\u2069)` : "");
  const at = d ? d.now : null, set = (d?.set ?? best?.values ?? null) as SetValues | null, value = d ? at?.goal ?? d.goal : best?.goal ?? null, holds = d ? at?.holds ?? null : c?.places[0]?.holds ?? null;
  const its = d ? d.now : c?.places[0] ?? null, col = study.question.goal?.column;
  const k = set && c ? c.places.findIndex((p) => same(p.values as SetValues, set)) : -1;
  // (rows read are no reason to trust anything: said of runs that were sent)
  const back = on.sent === undefined ? "" : (on.back ?? 0) === on.sent ? t("bpBack", { n: n(on.sent) }) : t("bpBackSome", { n: n(on.back ?? 0), of: n(on.sent) });
  const tried = c && c.tried.of ? triedSaid(t, c, n) + "." : "";
  // what would change it: each assumption's values where the chosen one breaks a limit, and who holds there
  const change: string[] = [];
  // (of the chosen one the server says it whole: what breaks it, or that all beside it was run and holds)
  if (d?.changes?.state) change.push(...d.changes.said.map((x) => (x.code === "change_no_steps" ? t("bpNoSteps") : said(t, x))));
  else if (c && k >= 0) for (const x of c.assumptions) for (const v of x.values) {
    const p = v.places[k];
    if (!p?.run || p.holds !== false) continue;
    const other = v.places.findIndex((y, i) => i !== k && y.run && y.holds === true), op = other >= 0 ? c.places[other] : null;
    change.push(t("bpIf", { c: x.column, v: val(v.value), goal: label, then: val(p.goal) }) + (op ? ` ${t("bpThen", { set: setSaid(op.values), v: val(v.places[other].goal) })}${op.stands === "single" ? t("rvNothingBeside") : ""}.` : ""));
  }
  if (d?.said && d.said.code !== "chosen_stands") change.unshift(said(t, d.said));
  // G4, W9: the same head as Results - undecided: all of it; decided: what the best is beside the chosen one; and what may not be missed
  const head = c?.head ?? null, heads = (head?.lines ?? []).map((x) => `${x.mark === "none" ? "○ " : typeof x.mark === "number" ? `${x.mark} ` : x.mark === "star" && x.parts[0]?.code === "h_set" ? "★ " : ""}${partsSaid(t, x.parts, true)}`);
  const notes = (head?.notes ?? []).map((x) => partsSaid(t, [x], true));
  const recorded = recordingsOf(o.file).some((r) => set && same(r.values, set) && r.files?.length);
  const next = !d ? [t("bpNextChoose")] : [recorded ? t("bpNextRecorded") : o.file?.launcher?.submit?.length ? t("bpNextRecord") : ""].filter(Boolean);
  const near = c && d && at?.is !== 1 ? d.next : closerWay(c?.next);
  if (near && !near.error && near.runs > 0) next.push(t("bpNextCloser", { n: n(near.runs), mark: d && at?.is !== 1 ? "✓" : "★" }));
  const breaks = d?.changes?.state ? d.changes.state !== "none" && d.changes.state !== "unknown" : change.length > 0;
  const p = c && !part ? pictureOf(t, study, c, { k: "main" }, true) : null, input = p?.input ?? "";
  const cols = setColumns(study), src = togetherOf(study)?.source;
  const own: Record<string, string> = { rank: "#", rounds: t("tpDtRound"), scenarios: t("tpBossRan"), score: t("swScoreOne"), _source: t("tpDtTable") };
  const shown = (f.best?.columns ?? []).map((x, i) => ({ ...x, i })).filter((x) => x.group !== "command"), cmd = (f.best?.columns ?? []).findIndex((x) => x.group === "command");
  const values = a.sets.filter((x) => x.group === "param" && x.name !== src).map((x) => { const u = x.kind === "cat" ? x.labels ?? [] : [...new Set(cols.get(x.name)!.values)].filter(Number.isFinite).sort((q, w) => q - w).map(val); return `\u2066${x.name}: ${u.length > 8 ? `${u[0]} … ${u[u.length - 1]} (${u.length})` : u.join(", ")}\u2069`; });
  const hold = activeColumns(study, "hold");
  return {
    by: [study.studyTable ? o.file?.name || o.path || stem(study.name) : stem(study.name), (o.when ?? new Date()).toLocaleDateString(lang === "he" ? "he-IL" : "en-GB", { day: "numeric", month: "long", year: "numeric" }), o.name.trim() || t("bpBy")].map((x) => `\u2068${x}\u2069`).join(" · "),
    question: bossQuestion(t, study), decided: !!d, mine: o.mine.trim(),
    title: d ? t("bpChose", { set: of(d.set as SetValues) }) : t("bpNotYet"),
    lead: d ? d.why : head ? [`${head.title_set === null ? "" : head.mark === "none" ? "○ " : head.mark === "star" || head.mark === "luck" ? "★ " : ""}${partsSaid(t, [head.title], true)}${head.title_set !== null && from ? ` (\u2068${from}\u2069)` : ""}`, ...heads].join("\n") : "",
    number: value !== null && value !== undefined && goal && (d || !part) ? { text: val(value), what: its?.measured?.said ? `\u2068${label}\u2069. ${said(t, its.measured.said)}` : c ? judgedOn(t, c, label) : `\u2068${label}\u2069`, allowed: limits ? t("bpAllowed", { list: a.conditions.map((x, i) => limitSaid(t, study.question.conditions[i], x.label, study.question.conditions[i]?.column === goal)).join(", ") }) : "", ok: holds } : null,
    limits: [...notes.map((text) => ({ text, near: true })), ...(d && heads[1] ? [{ text: heads[1], near: d.said?.code !== "chosen_stands" }] : []), ...(its?.limits ?? []).filter((x) => x.said && (x.near || x.column !== col)).map((x) => ({ text: said(t, x.said), near: x.near }))],
    sections: [
      { title: t("bpTrust"), text: [back, tried.charAt(0).toUpperCase() + tried.slice(1), d ? said(t, at?.said) : said(t, c?.places[0]?.said), ...(d && at?.is !== 1 ? [] : c?.said ?? []).map((x) => said(t, x)), said(t, d?.why_not?.said)].filter(Boolean) },
      { title: t("bpMind"), text: (c?.facts ?? []).filter((x) => x.code.startsWith("unequal")).map((x) => said(t, x)) },
      { title: t("bpChange"), warn: breaks, text: change.length ? change : c?.assumptions.length ? [t("bpNothingChanges")] : [] },
      { title: t("bpNext"), text: next },
    ].filter((x) => x.text.length > 0),
    small: c ? (part ? tablesTable(t, c) : whoTable(t, c, label, undefined, true)) : null, over: t(a.conditions.length === 1 ? "rhWordOver1" : "rhWordOver"),
    svg: p ? (s) => drawPicture(p.picture, { ...s, ink: (x) => INK[x] ?? x, words: { limit: t("rvLimitLine"), lost: t("rvLost") } }) : null,
    caption: p?.picture.kind === "xy" ? (input && study.question.objectives.length < 2 ? t("bpCaption", { c: input }) : t(a.conditions.length ? "bpCaptionPlain" : "rvEach")) : "",
    each: part ? { head: [part.holds.join(" + "), ...(limits ? [t("tpDtHold")] : []), ...(part.goal ? [part.goal, ""] : [])], rows: part.each.map((x) => [scenarioText(x.at), ...(limits ? [`${x.holding} / ${x.sets}`] : []), ...(part.goal ? [x.best ? `★ ${valueText(x.best.goal)}` : "–", x.best ? withTable(x.best.params, study) : ""] : [])]) } : null,
    how: !o.how ? null : {
      text: [sentenceText(t, on, f.strip.many), ...values, ...(hold.length && !part ? [t("tpBossIn", { names: `\u2068${hold.join(", ")}\u2069` })] : []), ...(limits ? [t("tpBossLimits", { list: limits })] : []), ...(cmd >= 0 && f.best?.rows[0]?.[cmd] ? [`\u2066${f.best.rows[0][cmd]}\u2069`] : [])],
      first: f.best?.rows.length ? { title: t("tpBossTen", { n: f.best.rows.length }), head: shown.map((x) => (x.group === "input" || x.group === "output" ? x.name : own[x.name] ?? x.name)),
        rows: f.best.rows.map((r) => shown.map((x) => { const v = r[x.i]; return typeof v === "number" ? valueText(v) : x.name === "scenarios" ? String(v ?? "").replace(" of ", " / ") : x.group === "source" ? stem(String(v ?? "")) : String(v ?? ""); })) } : null,
    },
  };
}

const esc = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const grid = (g: Grid): string => `<table><thead><tr>${g.head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${g.rows.map((r) => `<tr>${r.map((x) => `<td><bdi>${esc(x)}</bdi></td>`).join("")}</tr>`).join("")}</tbody></table>`;
const CSS = `*{box-sizing:border-box}html{background:#eef1f6}body{margin:0;font:400 13px/1.5 "IBM Plex Sans","IBM Plex Sans Hebrew",system-ui,"Segoe UI",Arial,sans-serif;color:#1d2a37}
main{width:min(900px,100%);min-height:100vh;margin:0 auto;background:#fff;padding:36px 56px;border-inline:1px solid #dde3ea}
h1{font-size:24px;line-height:1.25;font-weight:600;color:#0f1822;margin:10px 0 0}h1.not{color:#5a6979}h2{font-size:13px;font-weight:600;color:#0f1822;margin:0}
.by,.cap{color:#5a6979;margin:0}.lead{font-size:15px;margin:6px 0 0}.mine{margin:6px 0 0;white-space:pre-line}
.num{display:flex;align-items:center;gap:16px;margin:20px 0}.num b{font-size:52px;line-height:1;font-weight:600;color:#0f1822}.num b.ok{color:#1a7a43}.num b.bad{color:#855d00}.num span{font-size:15px}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:28px;margin-top:20px}.three section{border-top:2px solid #c3ccd6;padding-top:10px}.three .warn{border-color:#855d00}.three p{margin:4px 0}
figure{margin:22px 0 0;direction:ltr}figure svg{display:block;width:100%;height:auto}figcaption{color:#5a6979;margin-top:4px}
details{margin-top:14px}summary{cursor:pointer;color:#0f1822}details p{margin:6px 0}
.lim{margin:0 0 6px;padding:0;list-style:none}.lim .near{color:#855d00;font-weight:600}
.small{margin-top:18px}.small table{width:auto;margin:4px 0 0}.small td,.small th{padding-inline-end:36px}.small tbody th{color:#0f1822;font-weight:400}.small small{color:#5a6979;margin-inline-start:6px;white-space:nowrap}.small .bad{color:#a3271f;font-weight:600}
table{border-collapse:collapse;margin:10px 0;width:100%}th,td{text-align:start;padding:5px 10px 5px 0;border-bottom:1px solid #dde3ea}th{color:#5a6979;font-weight:500}td{font-variant-numeric:tabular-nums}
@media(max-width:700px){main{padding:20px}.three{grid-template-columns:1fr}}@page{size:A4;margin:12mm 14mm}@media print{html{background:#fff}body{font-size:12px}main{border:0;padding:0;width:auto;min-height:0}h1{font-size:21px}.num{margin:12px 0}.num b{font-size:40px}.three{margin-top:12px;gap:20px}figure{margin-top:14px;break-inside:avoid}figure svg{max-height:80mm}.small{margin-top:12px}tr{break-inside:avoid}}`;

const smallHtml = (x: Small): string => `<div class="small"><h2>${esc(x.title)}</h2><table><thead><tr><th><bdi>${esc(x.corner)}</bdi></th>${x.head.map((h) => `<th><bdi>${esc(h.text)}</bdi>${h.note ? `<small>${esc(h.note)}</small>` : ""}</th>`).join("")}</tr></thead><tbody>${
  x.rows.map((r) => `<tr><th>${esc([r.mark, r.name].filter(Boolean).join(" "))}</th>${r.cells.map((q) => `<td${q.ok === false ? ' class="bad"' : ""}><bdi>${esc(q.text)}</bdi>${q.note ? `<small>${esc(q.note)}</small>` : ""}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
/** The page itself: one file, no script but the print message of the app's window. */
export function bossHtml(p: BossParts, lang: "en" | "he", how: string): string {
  const he = lang === "he", sec = (s: Section) => `<section${s.warn ? ' class="warn"' : ""}><h2>${esc(s.title)}</h2><p>${esc(s.text.join(" "))}</p></section>`;
  return `<!doctype html><html lang="${lang}" dir="${he ? "rtl" : "ltr"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>${esc(p.title.replace(/[\u2066-\u2069]/g, ""))}</title><style>${CSS}</style></head><body><main>
<p class="by">${esc(p.by)}</p><h1${p.decided ? "" : ' class="not"'}>${esc(p.title)}</h1>${p.lead ? `<p class="lead">${p.lead.split("\n").map(esc).join("<br>")}</p>` : ""}${p.mine ? `<p class="mine">${esc(p.mine)}</p>` : ""}
${p.number ? `<div class="num"><b class="${p.number.ok === true ? "ok" : p.number.ok === false ? "bad" : ""}"><bdi>${esc(p.number.text)}</bdi></b><span>${esc(p.number.what)}${p.number.allowed ? `<br>${esc(p.number.allowed)}` : ""}</span></div>` : ""}
${p.limits.length ? `<ul class="lim">${p.limits.map((x) => `<li${x.near ? ' class="near"' : ""}>${esc(x.text)}</li>`).join("")}</ul>` : ""}${p.each ? grid(p.each) : ""}${p.sections.length ? `<div class="three" style="grid-template-columns:repeat(${p.sections.length},1fr)">${p.sections.map(sec).join("")}</div>` : ""}
${p.small ? smallHtml(p.small) : ""}
${p.svg ? `<figure>${p.svg({ w: 788, h: 300 })}<figcaption dir="${he ? "rtl" : "ltr"}">${esc(p.caption)}</figcaption></figure>` : ""}
${p.how ? `<details open><summary>${esc(how)}</summary><p>${esc(p.question)}</p>${p.how.text.map((x) => `<p>${esc(x)}</p>`).join("")}${p.how.first ? `<h2>${esc(p.how.first.title)}</h2>${grid(p.how.first)}` : ""}</details>` : ""}
</main></body></html>`;
}

const cell = (v: string): string => v.replace(/\|/g, "\\|").replace(/\n/g, " ");
const mdGrid = (g: Grid): string => [g.head, g.head.map(() => "---"), ...g.rows].map((r) => `| ${r.map(cell).join(" | ")} |`).join("\n");
/** The same as the report's text, for PDF and Word; `png`: the picture. */
export function bossMarkdown(p: BossParts, png: string, how: string): string {
  return [`# ${p.title}`, /[\u0590-\u05ff]/.test(p.title) ? p.by.replaceAll(" · ", "\u200f · \u200f") : p.by, p.lead.replace(/\n/g, "\n\n"), p.mine, p.number ? `**${p.number.text}** ${p.number.what}${p.number.allowed ? ` ${p.number.allowed}` : ""}` : "", p.limits.map((x) => (x.near ? `**${x.text}**` : x.text)).join(" "), p.each ? mdGrid(p.each) : "",
    // (a paragraph each, its name in bold: side by side in a table they came out tiny)
    ...p.sections.map((s) => `**${s.title}.** ${s.text.join(" ")}`),
    p.small ? `**${p.small.title}**` : "", p.small ? mdGrid({ head: [p.small.corner, ...p.small.head.map((h) => [h.text, h.note && `(${h.note})`].filter(Boolean).join(" "))], rows: p.small.rows.map((r) => [[r.mark, r.name].filter(Boolean).join(" "), ...r.cells.map((q) => [q.ok === false ? `**${q.text} (${p.over})**` : q.text, q.note].filter(Boolean).join(" · "))]) }) : "", png ? `![${p.caption}](${png})` : "", png ? p.caption : "", ...(p.how ? [`## ${how}`, p.question, ...p.how.text, p.how.first ? `### ${p.how.first.title}` : "", p.how.first ? mdGrid(p.how.first) : ""] : [])].filter(Boolean).join("\n\n");
}

/** The picture alone, for the report. */
export async function bossPicture(t: TFn, s: Study, c: Conclusion): Promise<{ png: string; caption: string } | null> {
  const p = partOf(s) ? null : pictureOf(t, s, c, { k: "main" }, true);
  if (!p) return null;
  const caption = p.input && s.question.objectives.length < 2 ? t("bpCaption", { c: p.input }) : t(s.answer!.conditions.length ? "bpCaptionPlain" : "rvEach");
  return { caption, png: await pngOf(drawPicture(p.picture, { w: 788, h: 300, ink: (x) => INK[x] ?? x, words: { limit: t("rvLimitLine"), lost: t("rvLost") } }), 788, 300) };
}

/** An SVG as a PNG, twice its size: what PDF and Word can hold. */
export async function pngOf(svg: string, w: number, h: number): Promise<string> {
  const img = new Image();
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  await img.decode();
  const c = document.createElement("canvas");
  c.width = w * 2; c.height = h * 2;
  const g = c.getContext("2d")!;
  g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
  return c.toDataURL("image/png");
}

/** What the page told, to know that a saved one is from before: the choice and its reason, the answer, the recordings. */
export const pageKey = (s: Study, c: Conclusion | null): { key: string; recorded: number } => ({ key: JSON.stringify([c?.chosen?.set, c?.chosen?.why, s.answer?.counts.rows, s.answer?.counts.holding, c?.best?.values, wireQuestion(s).goal, wireQuestion(s).conditions]),
  recorded: s.studyTable ? recordingsOf(useStudyPanel.getState().study).filter((x) => x.files?.length).length : 0 });
