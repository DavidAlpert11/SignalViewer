/* *Page for the boss*: one page whose first screen is the question in words, what it was computed on, the answer (or one per
   scenario, C4), how sure it is, the first ten and my conclusion; under it the report's own part of the answer. Written as
   the report's text, so it is shown, saved and printed as the report is. */
import type { TFn } from "../i18n";
import { bestIndex } from "./best";
import { leftOutText, missedText, noStar, partOf, scenarioText, setText as params } from "./coverage";
import { activeColumns, activeParams } from "./view";
import { wireQuestion, type Study } from "./state";
import { sentenceText, setText, stem, valueText } from "./stripText";
import { sureLines } from "./sureText";
import { stripApi, type BestTable, type StripAnswer, type Sure } from "./stripApi";
import { compared, togetherOf } from "./readyTables";

const FIRST = 10;
export interface BossFacts { strip: StripAnswer; sure: Sure | null; best: BestTable | null }
export async function bossFacts(study: Study): Promise<BossFacts> {
  const q = wireQuestion(study), some = bestIndex(study) >= 0 && !partOf(study);
  const [strip, sure, best] = await Promise.all([stripApi.strip(study.tableId, q, study.name), some ? stripApi.sure(study.tableId, q) : null,
    some ? stripApi.best({ id: study.tableId, question: q, which: "top", n: FIRST }) : null]);
  return { strip, sure, best };
}
const cell = (v: unknown): string => String(v ?? "").replace(/\|/g, "\\|").replace(/\n/g, " ");
const table = (head: string[], rows: string[][]): string => [head, head.map(() => "---"), ...rows].map((r) => `| ${r.map(cell).join(" | ")} |`).join("\n");

/** a set's values, and the table it is from (the source column is no input of anybody's) */
function withTable(v: Record<string, unknown>, src?: string): string {
  const { [src ?? ""]: from, ...rest } = v;
  return params(rest) + (from ? ` (${stem(String(from))})` : "");
}

/** The question as a person asks it. */
export function bossQuestion(t: TFn, study: Study): string {
  const src = togetherOf(study)?.source;
  const names = `\u2068${activeParams(study).filter((c) => c !== src).join(" + ")}\u2069`, o = study.question.objectives, g = study.question.goal;
  if (!g) return t("tpBossAskHold", { names });
  if (o.length > 1) return t("tpBossAskBest", { names, goal: `\u2068${o.map((x) => x.column).join(", ")}\u2069` });
  return t(g.direction === "min" ? "tpBossAsk" : "tpBossAskMax", { names, goal: `\u2068${g.column}\u2069` });
}

export function bossText(t: TFn, study: Study, f: BossFacts, conclusion: string): string {
  const a = study.answer!, part = partOf(study), holds = activeColumns(study, "hold"), src = togetherOf(study)?.source;
  const out = [`# ${bossQuestion(t, study)}`];
  const ask = [a.conditions.length ? t("tpBossLimits", { list: a.conditions.map((c) => `\u2066${c.label}\u2069`).join(", ") }) : "", holds.length && !part ? t("tpBossIn", { names: `\u2068${holds.join(", ")}\u2069` }) : ""].filter(Boolean);
  if (ask.length) out.push(ask.join(" "));
  out.push(sentenceText(t, f.strip.computed_on, f.strip.many));
  out.push(`## ${t("tpBossAnswer")}`);
  if (part) {
    out.push(missedText(t, study));
    out.push(table([part.holds.join(" + "), t("tpDtHold"), ...(part.goal ? [part.goal, ""] : [])], part.each.map((x) => [scenarioText(x.at), `${x.holding} / ${x.sets}`,
      ...(part.goal ? [x.best ? `★ ${valueText(x.best.goal)}` : "–", x.best ? withTable(x.best.params, src) : ""] : [])])));
    if (part.by_table && part.goal) out.push(table([t("tpDtTable"), t("tpDtHold"), part.goal, ""], part.by_table.map((x) => [stem(x.table), `${x.holding} / ${x.sets}`, x.best ? valueText(x.best.goal) : "–",
      x.best ? `${params(x.best.params)} · ${scenarioText(x.best.at ?? {})}` : ""])));
  } else if (f.sure?.best) {
    const { [src ?? ""]: from, ...values } = f.sure.best.values;
    if (noStar(study)) out.push(t("tpBossNotAll"));
    out.push(`**${noStar(study) ? "" : "★ "}${t("tpBossBest", { set: setText(values), goal: `\u2068${f.sure.column === "#score" ? t("swScoreOne") : f.sure.column}\u2069`, v: `\u2068${valueText(f.sure.best.goal)}\u2069` })}**${from ? ` (\u2068${stem(String(from))}\u2069)` : ""}`);
    // the best of each table beside it, when they are compared
    if (compared(study) && f.strip.chips.length) out.push(f.strip.chips.filter((c) => c.counted && c.best).map((c) => `\u2068${stem(c.name ?? "")}\u2069 ${valueText(c.best!.goal)}`).join(" · "));
    out.push(...leftOutText(t, study));
    out.push(`**${t("tpSure")}:** ${sureLines(t, f.sure).join(" ")}`);
  } else out.push(t("tpBossNone"));
  if (f.best?.rows.length) {
    const own: Record<string, string> = { rank: "#", rounds: t("tpDtRound"), scenarios: t("tpBossRan"), score: t("swScoreOne"), _source: t("tpDtTable") };
    const at = f.best.columns.map((c, i) => ({ ...c, i })).filter((c) => c.group !== "command");
    out.push(`## ${t("tpBossTen", { n: f.best.rows.length })}`);
    out.push(table(at.map((c) => (c.group === "input" || c.group === "output" ? c.name : own[c.name] ?? c.name)), f.best.rows.map((r) => at.map((c) => {
      const v = r[c.i];
      return typeof v === "number" ? valueText(v) : c.name === "scenarios" ? String(v ?? "").replace(" of ", " / ") : c.group === "source" ? stem(String(v ?? "")) : String(v ?? "");
    }))));
  }
  if (conclusion.trim()) out.push(`## ${t("tpBossMine")}`, conclusion.trim());
  out.push(`## ${t("tpBossMore")}`, "[[sweep]]");
  return out.join("\n\n");
}
