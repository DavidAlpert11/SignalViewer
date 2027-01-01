/* The top of Results, printed (W9, docs/dev/reviews/sf/top_of_results.md): the state, the mark, the headline, at most two lines, which
   action comes first and the picture's title are the server's (`head`, svcore/sweep/headline.py) - decided once for the page, the page for
   the boss, the report and the command line. Here they are only laid out; and what an assumption does to one combination in words,
   for the cards and *Choose*. */
import { joined, marked } from "../../i18n/drawn";
import type { ReactNode } from "react";
import type { TFn } from "../../i18n";
import { bestIndex } from "../../sweeps/best";
import { conclusionQuestion, partsSaid, said, setSaid, val, type Conclusion } from "../../sweeps/conclusion";
import { leftOutText } from "../../sweeps/coverage";
import type { Concluded, ConclusionHead, LimitLeft, MeasuredAt } from "../../sweeps/model";
import { tableOf } from "../../sweeps/readyTables";
import { labelOf } from "../../sweeps/scales";
import type { Study } from "../../sweeps/state";
import { asksOfText } from "../../sweeps/view";
import type { Mark } from "./AnswerFrame";

export type State = ConclusionHead["state"] | "wait";
export interface Head { state: State; mark: Mark; tone?: "warn"; title: ReactNode; /** at most two */ lines: ReactNode[]; /** worth knowing, not deciding: at the side */ more: string[]; /** may not be missed whatever the state, and the strip does not say it */ notes: string[]; main: ConclusionHead["main"] }

const iso = (v: string) => marked`\u2068${v}\u2069`;
/** "the limit" of a single one, else "the limits": which of two words */
const one = (s: Study): boolean => s.question.conditions.length === 1;
/** "over the limit" where the limits are all the most it may be, else "outside" */
const overWord = (t: TFn, s: Study): string => { const up = s.question.conditions.every((x) => x.op.startsWith("<") && !x.in); return t(up ? (one(s) ? "rhWordOver1" : "rhWordOver") : one(s) ? "rhWordOut1" : "rhWordOut"); };

interface Own { goal: number | null; assume?: Concluded[]; limits?: LimitLeft[]; measured?: MeasuredAt | null; short?: Concluded | null }
const among = (x: Concluded): string => { const v = x.args.among; return Array.isArray(v) ? (v as (string | number)[]).map(val).join(", ") : val(v); };
/** what it is when an assumption turns out otherwise: "over the limit if payload is 120 (36.59)", or that it stays within */
export const assumeWords = (t: TFn, s: Study, p: Own): string[] => (p.assume ?? []).map((x) => {
  const v = { c: iso(String(x.args.column)), v: iso(among(x)), then: iso(val(x.args.then)) };
  if (x.code === "own_breaks_by") return t("rhOverBy", { ...v, items: joined((x.args.items as Concluded[]).map((y) => said(t, y)), ", ") });
  return x.code === "own_breaks" ? t("rhOver", { ...v, over: overWord(t, s) }) : x.code === "own_holds" ? t("rhAlso", v) : x.code === "own_gives" ? t("rhGives", v) : "";
}).filter(Boolean);
const MARKS: Record<NonNullable<ConclusionHead["mark"]>, Mark> = { star: "ok", none: "circle", luck: "luck", chosen: "check" };
/** The mark a line begins with: whose it is. A place that is not the best is circled as in the picture. */
function lineMark(mark: ConclusionHead["lines"][number]["mark"]): ReactNode {
  if (mark === null) return null;
  if (typeof mark === "number") return <span className="fr-num">{mark}</span>;
  return mark === "none" ? <span className="fr-star open" aria-hidden="true">○</span> : mark === "chosen" ? <span className="fr-star check">✓</span> : <span className={`fr-star ${mark === "luck" ? "luck" : "ok"}`}>★</span>;
}
/** What the strip says in its own line, with its way out: not told twice. */
const IN_STRIP = /^h_(program|missing|unmatched_round|part)/;

/** `run`: the button that runs the neighbours nobody ran yet, put at the line that counts them. */
export function headOf(t: TFn, s: Study, c: Conclusion | null, error: string, run?: ReactNode): Head {
  const a = s.answer!, h = c?.head;
  if (!h) {
    // while the answer's conclusion is worked out: the one it is about, without a mark - the chosen one once there is one, never another in its place for a moment
    const i = bestIndex(s), params = a.sets.filter((x) => x.group === "param"), kept = conclusionQuestion(s).chosen;
    const about = kept && params.some((x) => x.name in kept.set) ? Object.fromEntries(params.filter((x) => x.name in kept.set).map((x) => [x.name, kept.set[x.name]])) : i < 0 ? null : Object.fromEntries(params.map((x) => [x.name, labelOf(x, x.values[i])]));
    return { state: "wait", mark: about ? "wait" : null, more: [], notes: [], main: null, title: about ? <bdi>{setSaid(about, kept?.table)}</bdi> : t("rvWait"), lines: [error || "\u00a0", "\u00a0"] };
  }
  const counted = h.lines.findIndex((x) => x.parts.some((y) => y.code.startsWith("sure")));
  const from = h.title_set === null ? "" : tableOf(s, h.title_set), told = new Set([h.title.text, ...h.lines.flatMap((x) => x.parts.map((y) => y.text)), ...h.notes.map((x) => x.text)]);
  const line = (x: ConclusionHead["lines"][number], k: number): ReactNode => {
    const first = x.parts[0]?.code === "h_set" ? x.parts[0] : null, rest = first ? x.parts.slice(1) : x.parts, near = x.parts.some((y) => /^h_(beside|unknown)/.test(y.code));
    return <span key={k} className={first ? "rv-both" : undefined} data-place={x.mark ?? undefined} title={near ? t("rhBesideTip") : undefined}>{lineMark(x.parts[0]?.code.startsWith("h_star") ? null : x.mark)}{first && <><b><bdi>{said(t, first)}</bdi></b>{rest.length > 0 && " · "}</>}{partsSaid(t, rest, !first)}{k === counted && run}</span>;
  };
  return { state: h.state, mark: h.title.code === "h_set" && h.mark ? MARKS[h.mark] : null, tone: h.tone ?? undefined, main: h.main, title: <>{h.title.code !== "h_set" ? partsSaid(t, [h.title], true) : <bdi>{partsSaid(t, [h.title])}</bdi>}{from && <span className="fr-from"> <bdi>{from}</bdi></span>}</>, lines: h.lines.map(line),
    notes: h.notes.filter((x) => !IN_STRIP.test(x.code)).map((x) => partsSaid(t, [x], true)),
    more: [...(c.noticed ?? []).filter((x) => x.code !== "n_asked" && (!x.code.startsWith("n_text") || !asksOfText(s))).map((x) => said(t, x)), ...c.said.filter((x) => !told.has(x.text)).map((x) => said(t, x)), ...(c.other_tables ?? []).map((x) => (x.said ? said(t, x.said) : "")).filter(Boolean), ...leftOutText(t, s)] };
}
