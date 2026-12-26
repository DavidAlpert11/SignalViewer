/* What was checked, on top of Results and Data (T, T2.7, top_of_results.md). Row A, one closed line: what was looked for, what it was
   judged on, how much was tried; opened: the values, the scenarios, the assumptions, the limits. Row B: what it is computed on -
   the pills of two rounds or tables and more never leave the page; else only while something is left out or is not as it
   should be. */
import { joined, marked } from "../../i18n/drawn";
import { fmtInt, useT, type TFn, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { limitSaid, noStop, said, val, type Conclusion } from "../../sweeps/conclusion";
import { heldOf, leftOutText, missedText, noScenario, partOf } from "../../sweeps/coverage";
import { tightest } from "../../sweeps/limits";
import { goFlow } from "../../sweeps/goFlow";
import { lacking, runMissing, missingWords, runsFromApp } from "../../sweeps/missing";
import { setScreen, useScreen } from "../../sweeps/screen";
import { useSweeps, type Study } from "../../sweeps/state";
import { togetherOf } from "../../sweeps/readyTables";
import type { useStrip } from "../../sweeps/strip";
import type { StripAnswer } from "../../sweeps/stripApi";
import { activeColumns, setColumns } from "../../sweeps/view";
import { goalName } from "./GoalsStep";
import NotNumbersNote from "./NotNumbersNote";
import Strip from "./Strip";
import { cutsOf } from "../../sweeps/strip";
import { saveStudyDialog } from "./StudyPanel";

const SHOWN_LIMITS = 3;

/** "Smallest miss in the worst wind, with payload 100, at most 28" - said here once, for every number under it. */
function lookedFor(t: TFn, s: Study, c: Conclusion | null): string {
  const q = s.question, objs = q.objectives.length ? q.objectives : q.goal ? [q.goal] : [];
  const goals = objs.map((o) => t(o.direction === "max" ? "rvLarge" : "rvSmall", { c: marked`\u2068${o.column === "#score" ? t("cc_score") : o.column}\u2069` }));
  const said_ = tightest(q.conditions, q.combine === "or");
  const asked = (s.answer?.conditions ?? []).map((x, i) => ({ x, d: q.conditions[i] })).filter(({ d }) => !d || said_.includes(d));
  const on = c?.judged_on, many = on?.scenarios.filter((x) => x.n > 1) ?? [], alone = partOf(s);
  const how = !on || !many.length || alone || !goals.length ? "" : on.judge === "worst" && many.length === 1 ? ` ${t("rhInWorst", { h: marked`\u2068${many[0].column}\u2069` })}` : ` ${t(`cc_judge_${on.judge}` as TKey)}`;
  const fixed = (on?.assumed ?? []).filter((x) => x.value !== null).map((x) => `${x.column} ${val(x.value)}`).join(", ");
  const again = goals.length && on?.repeats ? [on.judge === "worst" ? t(on.repeats.each ? "rhRepeatsWorst" : "rhRepeatsUpto", { n: on.repeats.n }) : t(on.repeats.each ? "rhRepeats" : "rhRepeatsSome", { n: on.repeats.n, how: t(`cc_judge_${on.judge}` as TKey) })] : [];
  // (the goal's own limit is said without its name only where it comes first: after another's it would read as that one's)
  const limits = asked.map(({ x, d }, i) => limitSaid(t, d, x.label, i === 0 && !fixed && !again.length && !!d && objs.length === 1 && d.column === objs[0].column));
  const shown = limits.length > SHOWN_LIMITS ? [...limits.slice(0, SHOWN_LIMITS), t("rvMoreLimits", { n: limits.length - SHOWN_LIMITS })] : limits;
  return joined([...(goals.length ? [goals.join(", ") + how, ...again] : [t("rvNoGoal")]), ...(fixed ? [t("bpWith", { list: marked`\u2068${fixed}\u2069` })] : []), ...shown], ", ");
}
function tried(t: TFn, lang: "en" | "he", s: Study, c: Conclusion | null, strip: StripAnswer | null): string {
  const on = c?.counted?.sent != null ? { sent: c.counted.sent, back: c.counted.back ?? 0, have: c.counted.have ?? undefined } : strip?.computed_on, n = (v: number) => fmtInt(v, lang);
  // (the count the headline has: a run whose combination has its result from another round is not missing)
  const have = on?.have ?? on?.back;
  if (on?.sent !== undefined && have !== undefined && have < on.sent) return t("rvBackOf", { n: n(have), of: n(on.sent) });
  const k = c?.tried.n ?? s.answer?.counts.sets ?? 0, of = c?.tried.of;
  // (what was tried beside the values typed is counted too: the list has them all)
  const short = c?.tried.short ? marked`; ${noStop(said(t, c.tried.short))}` : "";
  if ((c?.tried.more ?? 0) > 0 && c?.tried.said) return marked`${noStop(said(t, c.tried.said))}${short}`;
  return (of && of > k ? t("rhTriedOf", { n: n(k), of: n(of) }) : of === k ? t("rhTriedAll", { n: n(k) }) : t("rhTriedN", { n: n(k) })) + short;
}

interface On { study: Study; c: Conclusion | null; strip: ReturnType<typeof useStrip>; place: "data" | "results"; /** what may not be missed and the strip does not know (the head's) */ notes?: string[]; /** the warnings the headline tells by itself */ told?: string[] }
const stateOf = ({ study, strip }: On, chosen: "all" | "strip" | "closed" | undefined) => {
  const s = strip.s, alone = s?.kind === "tables" && study.tables.filter((x) => !x.merged).length > 1 && !togetherOf(study);
  // (one of several tables is worked on by itself: the way back to all of them is in sight)
  return { all: chosen === "all", pills: alone || (s?.chips.length ?? 0) > 1 };
};

/** Row A. */
export function CheckedLine(on: On) {
  const { study, c, strip } = on, a = study.answer;
  const t = useT(), lang = useApp((x) => x.lang), { all } = stateOf(on, useScreen(study.tableId).checked);
  const line = a ? joined([c?.counted?.table ? marked`\u2068${c.counted.table}\u2069` : "", lookedFor(t, study, c), tried(t, lang, study, c, strip.s)].filter(Boolean), " · ") : t("rvRead", { n: fmtInt(study.rows, lang) });
  return <button className="ck-line" data-testid="sw-checked" aria-expanded={all} title={`${t("rvCheckedTip")}\n${line}`} onClick={() => setScreen(study.tableId, { checked: all ? "closed" : "all" })}><span>{line}</span> {all ? "▴" : "▾"}</button>;
}

/** What row A opens, and row B. */
export function CheckedBody(on: On) {
  const { study, c, strip, place, notes = [], told = [] } = on, a = study.answer, s = strip.s;
  const t = useT(), st = useSweeps.getState();
  const chosen = useScreen(study.tableId).checked, { all, pills } = stateOf(on, chosen);
  const amber = notes.length > 0 || !!s && (s.warnings.some((w) => !told.includes(w.code)) || cutsOf(s, study).length > 0 || !!s.computed_on.fixed) || (!told.includes("lacking") && !!a && !partOf(study) && lacking(a.counts) > 0);
  return (
    <div className={`ck${all ? " open" : ""}`} data-open={all ? "all" : pills || amber ? "strip" : "closed"}>
      {all && a && <Values study={study} c={c} />}
      {all && a && (
        <div className="sw-answer" aria-live="polite">
          {study.question.conditions.length ? <span className="sw-answer-n">{heldOf(study).toLocaleString()} <span>{t("swOfSetsHold", { n: a.counts.sets.toLocaleString() })}{!!a.counts.unknown && <> · {t("swNotKnown", { k: a.counts.unknown.toLocaleString() })}</>}</span></span>
            : <span className="sw-no-goal hint" data-testid="sw-no-goal" data-n={a.counts.sets}>{t("swNoGoalYet", { n: a.counts.sets.toLocaleString() })}</span>}
          {c?.tried.said && <span className="hint">{said(t, c.tried.said)}</span>}
          {partOf(study) ? <span className="hint sw-missed-line">{missedText(t, study)}</span> : !noScenario(study) && <span className="hint">{t("swCombosEach", { n: a.counts.combos })}</span>}
          {leftOutText(t, study).map((x) => <span key={x} className="hint sw-left-out">{x}</span>)}
          {!partOf(study) && !!a.counts.failed && <span className="hint sw-failed-sets">{t("swFailedSets", { n: a.counts.failed.toLocaleString() })}
            {runsFromApp() && <>{" "}<button className="linklike sw-run-again" title={t("swRunAgainHint")} onClick={() => { void runMissing(study, t, () => saveStudyDialog(t), null, true); }}>{t("swRunAgain")}</button></>}</span>}
          {study.question.goals.length > 1 && <label>{t("rvGoalWhich")} <select className="sw-goal-pick" value={study.question.active} onChange={(e) => st.setActiveGoal(Number(e.target.value))}>
            {study.question.goals.map((g, i) => <option key={i} value={i}>{goalName(t, g, i)}</option>)}</select></label>}
          <button className="linklike sw-goal-edit" onClick={() => goFlow("columns")}>{t("rvGoalEdit")}</button>
        </div>
      )}
      <NotNumbersNote study={study} />
      {(all || pills || amber || chosen === "strip") && <div className="ck-strip"><Strip study={study} place={place} got={strip} notes={notes} told={told} lacking={told.includes("lacking") ? null : <Lacking study={study} named={said(t, c?.head?.notes.find((x) => x.code === "h_part_set"))} />} /></div>}
    </div>
  );
}

/** What each column was: chosen, must hold in all, assumed - with its values. */
function Values({ study, c }: { study: Study; c: Conclusion | null }) {
  const t = useT();
  const cols = setColumns(study), assumed = c?.judged_on.assumed ?? [], at = new Set(assumed.map((x) => x.column));
  const inputs = study.answer!.sets.filter((x) => x.group === "param").map((x) => {
    const u = x.kind === "cat" ? x.labels ?? [] : [...new Set(cols.get(x.name)!.values)].filter(Number.isFinite).sort((p, q) => p - q).map(val);
    return { name: x.name, text: u.length > 6 && x.kind !== "cat" ? t("rvValues", { lo: u[0], hi: u[u.length - 1], n: u.length }) : u.slice(0, 12).join(", ") + (u.length > 12 ? " …" : "") };
  });
  const holds = activeColumns(study, "hold").filter((h) => !at.has(h)).map((h) => {
    const v = c?.judged_on.scenarios.find((x) => x.column === h)?.values ?? study.columns.find((x) => x.name === h)?.values ?? [];
    return { name: h, text: v.slice(0, 12).map(val).join(", ") + (v.length > 12 ? " …" : "") };
  });
  const row = (title: string, xs: { name: string; text: string }[]) => xs.length > 0 && <div className="ck-row"><span className="hint">{title}</span><span>{xs.map((x) => <bdi key={x.name} dir="ltr"><b>{x.name}</b> {x.text}</bdi>)}</span></div>;
  return (
    <div className="ck-values">
      {row(t("rvYouChose"), inputs)}{row(t("rvEveryOne"), holds)}
      {row(t("rvAssumed"), assumed.map((x) => ({ name: x.column, text: x.value === null ? x.values.map(val).join(", ") : `${val(x.value)} (${x.values.map(val).join(", ")})` })))}
      {row(t("rvLimits"), study.answer!.conditions.map((x) => ({ name: x.label, text: "" })))}
    </div>
  );
}

/** Combinations that ran in some of the scenarios only: they are not judged - said on the page, with the way to complete them. */
export function Lacking({ study, named }: { study: Study; /** the only one that lacks a scenario, and which: the head's words */ named?: string }) {
  const t = useT(), n = study.answer ? lacking(study.answer.counts) : 0;
  if (!n || partOf(study)) return null;
  return <span className="hint sw-incomplete">{named ? `${named}.` : t(study.answer!.counts.where ? (n === 1 ? "rvPartWhere1" : "rvPartWhere") : n === 1 ? "swIncompleteOne" : "swIncomplete", { n: n.toLocaleString() })}{" "}
    <button className="linklike sw-run-missing" title={t("scRunMissingHint")} onClick={() => { void runMissing(study, t, () => saveStudyDialog(t)); }}>{missingWords(t)}</button></span>;
}
