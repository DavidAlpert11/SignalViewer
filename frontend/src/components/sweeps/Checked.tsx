/* What was checked, on top of Results and Data (T, T2.7): one closed line - what was looked for and how much was tried. Opened:
   the values, the scenarios, the assumptions, the limits, and what it is computed on (the strip, rules L - O). While a round
   is not counted, a run is missing, or several tables are compared, what it is computed on is in sight by itself. */
import { fmtInt, useT, type TFn } from "../../i18n";
import { useApp } from "../../store";
import { limitSaid, triedSaid, val, type Conclusion } from "../../sweeps/conclusion";
import { heldOf, leftOutText, missedText, noScenario, partOf } from "../../sweeps/coverage";
import { goFlow } from "../../sweeps/goFlow";
import { lacking, runMissing, runsFromApp } from "../../sweeps/missing";
import { setScreen, useScreen } from "../../sweeps/screen";
import { assumptionsOf, useSweeps, type Study } from "../../sweeps/state";
import { togetherOf } from "../../sweeps/readyTables";
import type { useStrip } from "../../sweeps/strip";
import type { StripAnswer } from "../../sweeps/stripApi";
import { activeColumns, setColumns } from "../../sweeps/view";
import { goalName } from "./GoalsStep";
import Strip from "./Strip";
import { saveStudyDialog } from "./StudyPanel";

const SHOWN_LIMITS = 3;

/** "smallest miss, at most 30" */
function lookedFor(t: TFn, s: Study): string {
  const q = s.question, objs = q.objectives.length ? q.objectives : q.goal ? [q.goal] : [];
  const goals = objs.map((o) => t(o.direction === "max" ? "rvLarge" : "rvSmall", { c: `\u2068${o.column}\u2069` }));
  const limits = (s.answer?.conditions ?? []).map((c, i) => {
    const d = q.conditions[i];
    return limitSaid(t, d, c.label, !!d && objs.length === 1 && d.column === objs[0].column);
  });
  const shown = limits.length > SHOWN_LIMITS ? [...limits.slice(0, SHOWN_LIMITS), t("rvMoreLimits", { n: limits.length - SHOWN_LIMITS })] : limits;
  return [...(goals.length ? goals : [t("rvNoGoal")]), ...shown].join(", ");
}
function tried(t: TFn, lang: "en" | "he", s: Study, c: Conclusion | null, strip: StripAnswer | null): string {
  const on = strip?.computed_on, n = (v: number) => fmtInt(v, lang);
  if (on?.sent !== undefined && on.back !== undefined && on.back < on.sent) return t("rvBackOf", { n: n(on.back), of: n(on.sent) });
  return c ? triedSaid(t, c, n) : t("rvTriedN", { n: n(s.answer?.counts.sets ?? 0) });
}

export default function Checked({ study, c, strip, place }: { study: Study; c: Conclusion | null; strip: ReturnType<typeof useStrip>; place: "data" | "results" }) {
  const t = useT(), lang = useApp((x) => x.lang);
  const st = useSweeps.getState(), a = study.answer, s = strip.s;
  const chosen = useScreen(study.tableId).checked;
  // (runs that did not come back are Results' own answer: said there once, with *Why?*)
  // all of it counted and back, and one table: nothing to see until it is asked for
  const assumed = new Set([...assumptionsOf(study), ...(c?.judged_on.assumed.map((x) => x.column) ?? [])]);      // (an assumption's other values are no cut of anybody's)
  const cuts = s?.computed_on.cut.filter((x) => !(x.code === "values" && Object.keys(x.columns ?? {}).every((k) => assumed.has(k)))) ?? [];
  // one of several tables is worked on by itself: the way back to all of them is in sight
  const alone = s?.kind === "tables" && study.tables.filter((x) => !x.merged).length > 1 && !togetherOf(study);
  const quiet = !alone && (!s || (s.all_counted && !s.warnings.some((w) => !(place === "results" && w.code === "runs_missing")) && s.chips.length + (s.one ? 1 : 0) < (s.kind === "tables" ? 2 : Infinity) && !cuts.length && !s.computed_on.fixed && !(place === "data" && s.computed_on.sent && (s.computed_on.back ?? 0) < s.computed_on.sent)));
  const open = chosen ?? (quiet ? "closed" : "strip"), all = open === "all";
  // the pills of two rounds or tables never leave the page (people test 3: "the rounds are gone")
  const pills = (s?.chips.length ?? 0) > 1;
  const line = a ? `${t("rvLooked")} ${lookedFor(t, study)} · ${tried(t, lang, study, c, s)}` : t("rvRead", { n: fmtInt(study.rows, lang) });
  return (
    <div className={`ck${all ? " open" : ""}`} data-open={open}>
      <button className="ck-line" data-testid="sw-checked" aria-expanded={all} title={t("rvCheckedTip")} onClick={() => setScreen(study.tableId, { checked: all ? "closed" : "all" })}>{line} {all ? "▴" : "▾"}</button>
      {all && a && <Values study={study} c={c} />}
      {(all || open === "strip" || pills) && <div className="ck-strip" onClickCapture={() => { if (!chosen) setScreen(study.tableId, { checked: "strip" }); }}><Strip study={study} place={place} got={strip} /></div>}
      {all && a && (
        <div className="sw-answer" aria-live="polite">
          {study.question.conditions.length ? <span className="sw-answer-n">{heldOf(study).toLocaleString()} <span>{t("swOfSetsHold", { n: a.counts.sets.toLocaleString() })}</span></span>
            : <span className="sw-no-goal hint" data-testid="sw-no-goal" data-n={a.counts.sets}>{t("swNoGoalYet", { n: a.counts.sets.toLocaleString() })}</span>}
          {partOf(study) ? <span className="hint sw-missed-line">{missedText(t, study)}</span> : !noScenario(study) && <span className="hint">{t("swCombosEach", { n: a.counts.combos })}</span>}
          {leftOutText(t, study).map((x) => <span key={x} className="hint sw-left-out">{x}</span>)}
          {!partOf(study) && !!a.counts.failed && <span className="hint sw-failed-sets">{t("swFailedSets", { n: a.counts.failed.toLocaleString() })}
            {runsFromApp() && <>{" "}<button className="linklike sw-run-again" title={t("swRunAgainHint")} onClick={() => { void runMissing(study, t, () => saveStudyDialog(t), null, true); }}>{t("swRunAgain")}</button></>}</span>}
          {place === "data" && <Lacking study={study} />}
          {study.question.goals.length > 1 && <label>{t("rvGoalWhich")} <select className="sw-goal-pick" value={study.question.active} onChange={(e) => st.setActiveGoal(Number(e.target.value))}>
            {study.question.goals.map((g, i) => <option key={i} value={i}>{goalName(t, g, i)}</option>)}</select></label>}
          <button className="linklike sw-goal-edit" onClick={() => goFlow("columns")}>{t("rvGoalEdit")}</button>
        </div>
      )}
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
export function Lacking({ study }: { study: Study }) {
  const t = useT(), n = study.answer ? lacking(study.answer.counts) : 0;
  if (!n || partOf(study)) return null;
  return <span className="hint sw-incomplete">{t(study.answer!.counts.where ? (n === 1 ? "rvPartWhere1" : "rvPartWhere") : n === 1 ? "swIncompleteOne" : "swIncomplete", { n: n.toLocaleString() })}{" "}
    <button className="linklike sw-run-missing" title={t("scRunMissingHint")} onClick={() => { void runMissing(study, t, () => saveStudyDialog(t)); }}>{t("scRunMissing")}</button></span>;
}
