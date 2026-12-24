/* The top of Results by its state (docs/dev/reviews/sf/top_of_results.md): the headline and at most two lines, each saying one
   thing once - what the value is and what breaks it, then how it stands. Every fact is the combination's own, from the server
   (rule W7); here they are only put in one line each. What does not decide goes to the side (`more`). */
import type { ReactNode } from "react";
import { fmtInt, type TFn } from "../../i18n";
import { bestIndex } from "../../sweeps/best";
import { said, setSaid, val, type Conclusion, type ConclusionPlace } from "../../sweeps/conclusion";
import { heldOf, leftOutText, partOf } from "../../sweeps/coverage";
import type { Concluded, LimitLeft, MeasuredAt } from "../../sweeps/model";
import { tableOf } from "../../sweeps/readyTables";
import { labelOf } from "../../sweeps/scales";
import type { Study } from "../../sweeps/state";
import type { FailedRound, NeverSent } from "../../sweeps/studyTypes";
import type { StripAnswer } from "../../sweeps/stripApi";
import type { Mark } from "./AnswerFrame";

export type State = Conclusion["state"] | "wait" | "unproven";
export interface Head { state: State; mark: Mark; tone?: "warn"; title: ReactNode; /** at most two */ lines: ReactNode[]; /** worth knowing, not deciding: at the side */ more: string[] }

export const neverSent = (s: Study) => s.answer?.warnings?.find((w): w is typeof w & NeverSent => w.code === "never_sent" && !(w as { star?: boolean }).star);
export const goalWord = (t: TFn, s: Study): string => (s.question.goal?.column === "#score" ? t("cc_score") : s.question.goal?.column ?? "");
const iso = (v: string) => `\u2068${v}\u2069`;
const plain = (v: string) => v.replace(/[.\s]+$/, "");
/** "the limit" of a single one, else "the limits": which of two words */
const one = (s: Study): boolean => s.question.conditions.length === 1;

/** "over the limit" where the limits are all the most it may be, else "outside" */
const overWord = (t: TFn, s: Study): string => { const up = s.question.conditions.every((x) => x.op.startsWith("<") && !x.in); return t(up ? (one(s) ? "rhWordOver1" : "rhWordOver") : one(s) ? "rhWordOut1" : "rhWordOut"); };

interface Own { goal: number | null; assume?: Concluded[]; limits?: LimitLeft[]; measured?: MeasuredAt | null; stands?: ConclusionPlace["stands"]; beside?: ConclusionPlace["beside"] }
const among = (x: Concluded): string => { const v = x.args.among; return Array.isArray(v) ? (v as (string | number)[]).map(val).join(", ") : val(v); };
/** what it is when an assumption turns out otherwise: "over the limit if payload is 120 (36.59)", or that it stays within */
export const assumeWords = (t: TFn, s: Study, p: Own): string[] => (p.assume ?? []).map((x) => {
  const v = { c: iso(String(x.args.column)), v: iso(among(x)), then: iso(val(x.args.then)) };
  return x.code === "own_breaks" ? t("rhOver", { ...v, over: overWord(t, s) }) : x.code === "own_holds" ? t("rhAlso", v) : x.code === "own_gives" ? t("rhGives", v) : "";
}).filter(Boolean);
const nearWords = (t: TFn, p: Own): string[] => (p.limits ?? []).filter((x) => x.near && x.said).map((x) => plain(said(t, x.said)));
/** "3 of 5 beside it meet the limit" - of what was run there */
export function besideWords(t: TFn, s: Study, p: Own): string {
  const b = p.beside;
  if (!p.stands || !b || !b.all) return "";
  const v = { hold: b.hold, run: b.run, all: b.all };
  return p.stands === "unknown" ? t(b.run && b.hold === b.run ? (one(s) ? "rhNotKnownAll1" : "rhNotKnownAll") : one(s) ? "rhNotKnown1" : "rhNotKnown", v) : t(one(s) ? "rhBeside1" : "rhBeside", v);
}
const join = (xs: (string | false | null | undefined)[]): string => xs.filter(Boolean).join(" · ");
const tip = (t: TFn, text: string): ReactNode => (text ? <span title={t("rhBesideTip")}>{text}</span> : "");

export function headOf(t: TFn, lang: "en" | "he", s: Study, c: Conclusion | null, strip: StripAnswer | null, failed: FailedRound | null, error: string): Head {
  const a = s.answer!, q = s.question, n = (v: number) => fmtInt(v, lang), g = iso(goalWord(t, s)), limits = q.conditions.length > 0;
  const set = (v: Record<string, unknown>, at?: number) => <><bdi>{setSaid(v)}</bdi>{at !== undefined && tableOf(s, at) && <span className="fr-from"> <bdi>{tableOf(s, at)}</bdi></span>}</>;
  const more = [...(c?.said ?? []).map((x) => said(t, x)), ...(c?.other_tables ?? []).map((x) => (x.said ? said(t, x.said) : "")).filter(Boolean), ...leftOutText(t, s)], facts = c?.facts ?? [];
  const d = c?.chosen;
  if (d?.now && (partOf(s) || d.now.set !== c!.best?.set)) {
    const now = d.now;
    return { state: partOf(s) ? "by_scenario" : c!.state, mark: "check", title: set(d.set, now.set), more,
      lines: [tip(t, join([`${g} ${iso(val(now.goal))}`, now.measured?.said && plain(said(t, now.measured.said)), ...assumeWords(t, s, now), ...nearWords(t, now), besideWords(t, s, now)]))] };
  }
  if (!q.goal) return { state: "no_goal", mark: null, more, title: limits ? t("rvNoGoalHold", { n: n(heldOf(s)), of: n(a.counts.sets) }) : t("sfNoGoalYet"), lines: [limits ? t("rvNoGoalLead") : ""] };
  if (partOf(s)) {
    const m = partOf(s)!, h = m.holds.join(" + "), all = m.each.reduce((k, x) => k + x.sets, 0) === m.sets, max = q.goal?.direction === "max", got = m.each.filter((x) => typeof x.best?.goal === "number");
    // a few scenarios by their values; more: from the lowest to the highest
    const at = (x: (typeof m.each)[number]) => iso(Object.values(x.at).map(val).join(", ")), low = got.length > 3;
    const list = got.map((x, i) => t(i ? "rhAt" : "rhAtFirst", { v: iso(val(x.best!.goal)), h: iso(h), at: at(x) })).join(", "), v = got.map((x) => x.best!.goal!);
    const title = !got.length ? t(all ? "rvByScenario" : "rvByScenarioSome", { h: iso(h) })
      : t(max ? (limits ? "rhEachMax" : "rhEach1Max") : limits ? "rhEach" : "rhEach1", { g, list: low ? t("rhRange", { lo: iso(val(Math.min(...v))), hi: iso(val(Math.max(...v))), h: iso(h) }) : list });
    const unequal = facts.filter((x) => x.code.startsWith("unequal")).map((x) => plain(said(t, x)));
    return { state: "by_scenario", mark: null, title, more, lines: [got.length ? t(all ? "rhOnlyOne" : "rhNotAll", { h: iso(h) }) : "",
      <span key="t" className="sw-missed-line">{join([limits && t(one(s) ? "rhWhere1" : "rhWhere", { k: n(m.holding), n: n(m.sets) }), ...unequal])}</span>] };
  }
  if (!c) {
    const i = bestIndex(s);
    return { state: "wait", mark: i < 0 ? null : "wait", more: [], title: i < 0 ? t("rvWait") : set(Object.fromEntries(a.sets.filter((x) => x.group === "param").map((x) => [x.name, labelOf(x, x.values[i])]))), lines: [error || "\u00a0", "\u00a0"] };
  }
  const place = c.places[0], never = neverSent(s), judged = c.best ? `${g} ${iso(val(c.best.goal))}` : "";
  // V4: a scenario value nobody sent to a combination that may be better - no star, and what completes it
  if (never && c.state !== "none_holds") {
    const at = setSaid(Object.fromEntries(Object.entries(never.values).map(([k, v]) => [k, v.map(val).join(", ")]))), v = { completed: n(never.completed), of: n(never.of), values: at };
    if (!never.completed || !c.best) return { state: "unproven", mark: null, tone: "warn", title: t("rvNeverNone", v), lines: [], more };
    return { state: "unproven", mark: "circle", title: set(c.best.values, c.best.set), lines: [join([judged, ...(place ? assumeWords(t, s, place) : [])]), t(never.proves ? "rvNeverBest" : "rvNeverSome", v)], more };
  }
  if (c.state === "missing") {
    const w = strip?.warnings.find((x) => x.code === "runs_missing"), on = strip?.computed_on, sent = on?.sent ?? w?.sent ?? on?.rows ?? 0;
    const lost = w ? (w.sent ?? 0) - (w.back ?? 0) : on?.sent === undefined ? on?.no_result ?? 0 : sent - (on?.back ?? sent), rows = on?.sent === undefined;
    const all = failed?.at_values, why = failed && failed.reason ? (all?.values.length ? t(all.n !== lost ? "rhSomeAt" : lost === 1 ? "rhOneAt" : "rhAllAt", { n: n(all.n), c: iso(all.column), v: iso(all.values.map(val).join(", ")), reason: iso(plain(failed.reason)) }) : failed.at ? t(failed.at.n === lost ? "rhAllAt" : "rhSomeAt", { n: n(failed.at.n), c: iso(failed.at.column), v: iso(val(failed.at.value)), reason: iso(plain(failed.at.reason)) })
      : t(failed.reasons.length > 1 ? "rhReasons" : "rhReason", { reason: iso(plain(failed.reason)), n: n(failed.reasons[0]?.n ?? failed.n), more: n(failed.reasons.length - 1) })) : "";
    return { state: "missing", mark: null, tone: "warn", more, title: rows ? t("rhNoResult", { n: n(lost), of: n(sent) }) : lost === 1 ? t("rvMissing1", { of: n(sent) }) : lost > 0 ? t("rvMissing", { n: n(lost), of: n(sent) }) : t("rvMissingAny"),
      lines: [join([why && plain(why), !!(failed?.twice || failed?.again) && t("rhAgain")]), c.best ? <><span className="fr-star open" aria-hidden="true">○</span>{t("rhBestBack", { g, v: iso(val(c.best.goal)), set: setSaid(c.best.values) })}</> : t(one(s) ? "rhNoneBack1" : "rhNoneBack")] };
  }
  if (c.state === "none_holds") return { state: "none_holds", mark: null, title: t(one(s) ? "rvNone1" : "rvNone"), lines: [c.closest ? t("rhClosest", { set: setSaid(c.closest.values), breaks: c.closest.breaks.map((x) => t("rhBreaks", { c: iso(x.column), v: iso(val(x.value)) })).join(", ") }) : ""], more };
  if (!c.best || !place) return { state: c.state, mark: null, title: t("rvMissingAny"), lines: [], more };
  if (c.state === "luck") return { state: "luck", mark: "luck", title: set(c.best.values, c.best.set), lines: [join([judged, !limits && t("rhNoLimit"), ...assumeWords(t, s, place), ...nearWords(t, place)]), more[0] ?? ""], more: more.slice(1) };
  if (c.lead && !d) {
    // the lowest is not solid and another place is: both by their names and numbers, the second circled as in the picture
    const { best: b, solid } = c.lead, max = q.goal.direction === "max", col = c.assumptions[0], at = col?.values.find((x) => x.value === col.hurts) ?? col?.values[0];
    const row = (m: ReactNode, p: ConclusionPlace) => {
      const x = at?.places[c.places.findIndex((y) => y.n === p.n)];
      return <span key={p.n} className="rv-both" data-place={p.n} title={t("rhBesideTip")}>{m}<b><bdi>{setSaid(p.values)}</bdi></b> · {join([besideWords(t, s, p),
        x?.run && t(x.holds === false ? "rhIfOver" : "rhIf", { over: overWord(t, s), c: iso(col.column), v: iso(val(at!.value)), then: iso(val(x.goal)) }), ...nearWords(t, p)])}</span>;
    };
    return { state: c.state, mark: null, more, title: t(max ? "rvLeadMax" : "rvLead", { g, v: iso(val(b.goal)), solid: iso(val(solid.goal)) }),
      lines: [row(<span className="fr-star ok">★</span>, b), row(<span className="fr-num">{solid.n}</span>, solid)] };
  }
  const stands = place.stands === "solid" || place.stands === "nearest" || !place.stands ? plain(said(t, place.said)) : place.stands === "unknown" ? besideWords(t, s, place) : join([t(place.stands === "single" ? "rhSingle" : "rhSensitive"), besideWords(t, s, place)]);
  return { state: c.state, mark: "ok", title: set(c.best.values, c.best.set), more,
    lines: [join([judged, !limits && t("rhNoLimit"), ...assumeWords(t, s, place), ...nearWords(t, place)]), tip(t, stands && stands[0].toUpperCase() + stands.slice(1))] };
}
