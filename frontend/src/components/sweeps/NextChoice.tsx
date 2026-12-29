/* EV5 (owner, 2026-12-12): how the next round is chosen - the next part of the envelope (pool + take n first /
   spread), near the best (the next-sets engine's kinds), my optimizer (ask / tell: a command with {{state}} and
   {{out}}; snapped to the envelope unless said otherwise), or a new envelope by hand (asked when the round is sent,
   kept in the round's record) - and when *Run until a stop condition* stops. Each the study file's own `next` keys,
   edited through editStudy (one Undo). */
import { fmtInt, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { branches, pathLabel } from "../../sweeps/options";
import { beyondSpace, handStudy, joinCommand, paramNames, setEnvelope, setNext, spaceText, widenSpace } from "../../sweeps/setup";
import { MANY_RUNS, usePool } from "../../sweeps/pool";
import type { RoundTable, GeneticSettings, RoundPick, StopRules, Strategy } from "../../sweeps/studyTypes";
import { confirmAsk } from "../Overlays";
import { Field } from "./Field";
import { FieldHelp } from "./FieldHelp";
import { isAround } from "../../sweeps/around";
import { chooseWay, type Way } from "../../sweeps/nextWay";
import { stopSaid } from "../../sweeps/loopAct";

/** The plan line's ways, the one to take when not sure first. *genetic* is Advanced's: listed only while the study uses it. */
const CHOICES: Strategy[] = ["near", "pool", "left", "external", "manual", "genetic"];
const num = (v: string): number | null => (v.trim() === "" || !Number.isFinite(+v) ? null : +v);

/** What chooses the next round - one list (the plan line; before round 1 in Advanced). typed (D1): values were typed since
 *  the last round - *the values I typed* is a choice too, and the one taken unless another is chosen. left: the combinations
 *  typed that have not run, and their runs (null: not known). */
export function StrategySelect({ typed, around, left }: { typed?: { on: boolean } | null; around?: boolean; left?: RoundTable["left"] }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const on: Strategy = useStudyPanel((x) => x.study?.next?.strategy) ?? "near";
  const star = useStudyPanel((x) => isAround(x.study)) && !!around;
  // around one combination that is not the best (*Look closer around ✓*): said so, and ★ is a choice beside it
  const whose = useStudyPanel((x) => isAround(x.study) && x.study!.next!.around!.of !== "best");
  const choose = (v: string) => editStudy((s) => chooseWay(s, v as Way, !!typed));
  return (
    <select className="lp-strategy" value={typed?.on ? "typed" : star ? "around" : on} aria-label={t("lpChosenBy")} title={typed?.on ? undefined : t(`lpByHint_${on}`)} onChange={(e) => choose(e.target.value)}>
      {CHOICES.filter((c) => (c !== "left" || on === "left" || !!left?.sets) && (c !== "genetic" || on === "genetic")).map((c) => <option key={c} value={c}>{c === "left" && left?.sets ? !left.all ? t("rvLeftSome", { n: fmtInt(left.sets, lang), of: fmtInt(left.rest.sets, lang) }) : t("rvByLeft", { sets: fmtInt(left.rest.sets, lang), runs: fmtInt(left.rest.runs, lang) }) : t(`lpBy_${c}`)}</option>)}
      {typed && <option value="typed">{t("rxTyped")}</option>}
      {around && (whose ? <><option value="around">{t("rvByAroundThis")}</option><option value="star">{t("rvByAround")}</option></> : <option value="around">{t("rvByAround")}</option>)}
    </select>
  );
}

/** Of *the next of the values typed*: the first ones, or spread over them. */
export function PoolHow() {
  const t = useT();
  const next = useStudyPanel((x) => x.study?.next) ?? {};
  const pick = next.pick ?? null;
  return (
    <select className="lp-take-how" value={pick?.how === "spread" ? "spread" : "first"} aria-label={t("lpTake")}
      onChange={(e) => editStudy((x) => setNext(x, { pick: { how: e.target.value as "first" | "spread", n: pick?.n ?? next.batch ?? 20 } }))}>
      <option value="first">{t("tkFirst")}</option><option value="spread">{t("tkSpread")}</option></select>
  );
}

/** How many combinations a round takes: `next.pick.n` for the next of the values typed, else `next.batch`. */
/** said: the word after the number (the "?" goes after it). */
export function RoundSize({ said }: { said: string }) {
  const t = useT();
  const next = useStudyPanel((x) => x.study?.next) ?? {};
  const pool = next.strategy === "pool", pick = next.pick ?? null;
  const n = (pool ? pick?.n : null) ?? next.batch ?? 20;
  const write = (v: number) => editStudy((x) => setNext(x, pool ? { pick: { how: pick?.how === "spread" ? "spread" : "first", n: v } } : { batch: v }));
  return (
    <>
      <Field num value={String(n)} label={t("lpTakeHowMany")} className={`lp-size${pool ? " lp-take-n" : ""}`}
        onDone={(v) => write(Math.max(1, Math.round(num(v) ?? n)))} />
      <span>{said}</span>
      <FieldHelp field="round_size" onPut={(v) => write(Number(v))} />
    </>
  );
}

/** What the chosen way needs. Under the bar only what must be filled for it (a list of values, a command, genetic's
 *  numbers); all: with what the way is and the design choices' branches (Advanced). */
export default function NextChoice({ all }: { all?: boolean }) {
  const t = useT();
  const next = useStudyPanel((x) => x.study?.next) ?? {};
  const on: Strategy = next.strategy ?? "near";
  const gen = next.genetic ?? {};
  // EV6: empty = the default (shown as the placeholder); whole numbers, a share of 0..1 for the mutation
  const genField = (k: keyof GeneticSettings, label: TKey, ph: string, fix: (v: number) => number) => (
    <label className="su-row">{t(label)}
      <Field num value={gen[k] != null ? String(gen[k]) : ""} label={t(label)} className={`lp-gen-${k}`} ph={ph}
        onDone={(v) => { const x = num(v); editStudy((s) => setNext(s, { genetic: { [k]: x === null ? null : fix(x) } })); }} /></label>);
  if (!all && (on === "near" || on === "pool" || on === "left" || on === "genetic")) return null;     // (genetic's numbers are Advanced's)
  return (
    <div className="lp-choice" data-strategy={on}>
      <p className="card-meta lp-choice-hint">{t(`lpByHint_${on}`)}</p>
      {on === "genetic" && <div className="lp-genetic">
        {genField("population", "lpGenPopulation", String(next.batch ?? 20), (x) => Math.max(2, Math.round(x)))}
        {genField("mutation", "lpGenMutation", "0.3", (x) => Math.min(1, Math.max(0, x)))}
        {genField("elite", "lpGenElite", "2", (x) => Math.max(0, Math.round(x)))}
        {genField("seed", "lpGenSeed", "0", (x) => Math.round(x))}
      </div>}
      {on === "manual" && <HandEnvelope />}
      {on === "external" && <>
        <label className="su-wide">{t("lpOptimizer")}
          <Field num value={joinCommand(next.external?.command ?? [])} label={t("lpOptimizer")} className="lp-optimizer"
            ph={t("lpOptimizerPh")} onDone={(v) => editStudy((x) => setNext(x, { command: v }))} /></label>
        <label className="su-check"><input type="checkbox" className="lp-snap" checked={next.external?.snap !== false}
          onChange={(e) => editStudy((x) => setNext(x, { snap: e.target.checked }))} /> {t("lpSnap")}</label>
      </>}
    </div>
  );
}

/** EV5: when rounds after rounds stop - said in words in the plan line, opened to change it (SM-E19: it was six
 *  fields in a column). */
export function StopWhen({ only }: { /** SWP-5: a number of rounds or runs was said - these alone stop it sooner */ only?: (keyof StopRules)[] }) {
  const t = useT();
  const all = useStudyPanel((x) => x.study?.next?.stop);
  const stop = only && all ? Object.fromEntries(only.flatMap((k) => (all[k] != null ? [[k, all[k]]] : []))) as StopRules : all;
  const stopField = (k: keyof StopRules, label: TKey, cls: string) => (!only || only.includes(k)) && (
    <div className="su-row"><span className="lp-stop-name">{t(label)}{k === "target" && <FieldHelp field="stop_target" />}</span>
      <Field num value={stop?.[k] != null ? String(stop[k]) : ""} label={t(label)} className={cls} ph={t("suNone")}
        onDone={(v) => editStudy((x) => setNext(x, { stop: { [k]: num(v) } }))} /></div>);
  return (
    <details className="lp-stop-when">
      <summary title={t("lpStopWhen")}>{t("plStop")} <span className="lp-stop-said">{only && !Object.keys(stop ?? {}).length ? t("suNone") : stopSaid(t, stop)}</span>{!only && stop?.max_rounds == null && stop?.max_runs == null && stop?.hours == null
        && <span className="lp-stop-cap"> · {t("lpSaidCap", { n: 30 })}</span>} <span aria-hidden="true">▾</span></summary>
      <div className="lp-stop-body">
        <div className="lp-stop-fields">
          {stopField("max_rounds", "lpStopRounds", "lp-stop-rounds")}
          {stopField("max_runs", "lpStopRuns", "lp-stop-runs")}
          {stopField("converge_pct", "lpStopPct", "lp-stop-pct")}
          {stopField("converge_rounds", "lpStopPctRounds", "lp-stop-pct-rounds")}
          {stopField("target", "lpStopTarget", "lp-stop-target")}
          {stopField("hours", "lpStopHours", "lp-stop-hours")}
        </div>
        <p className="card-meta">{t(only || stop ? "lpStopFirst" : "lpStopDefault")}</p>
      </div>
    </details>
  );
}

/** SX2: a new envelope by hand - this round's own values, edited here (not in a prompt when the round is sent), filled
 *  from the space as placeholders; a value beyond the space asks to widen the space first (Columns), so the round and
 *  the space never disagree. Saved as `next.manual` (one Undo); the server runs it (svcore/loop.py propose). */
function HandEnvelope() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((x) => x.study)!;
  const path = useStudyPanel((x) => x.path);
  const hand = study.next?.manual ?? {};
  const pick: RoundPick = hand.pick ?? { how: "all" };
  const { pool } = usePool(handStudy(study), path, pick);
  const took = pool?.pick;
  const write = async (name: string, text: string) => {
    const space = spaceText(study, name);
    if (text.trim() && beyondSpace(space, text)) {
      const ok = await confirmAsk(t("lpWidenTitle"), t("lpWidenText", { name, text: text.trim(), space }), t("lpWidenOk"));
      if (!ok) return;
      editStudy((x) => setNext(setEnvelope(x, name, widenSpace(space, text)), { hand: { envelope: { [name]: text } } }));
      return;
    }
    editStudy((x) => setNext(x, { hand: { envelope: { [name]: text } } }));
  };
  const setPick = (p: RoundPick) => editStudy((x) => setNext(x, { hand: { pick: p } }));
  return (
    <div className="lp-hand" aria-label={t("lpHandTitle")}>
      <span className="su-row"><b>{t("lpHandTitle")}</b>
        {!!hand.envelope && <button className="linklike lp-hand-reset" onClick={() => editStudy((x) => setNext(x, { hand: { envelope: Object.fromEntries(paramNames(x).map((n) => [n, ""])) } }))}>{t("lpHandReset")}</button>}</span>
      <p className="card-meta">{t("lpHandHint")}</p>
      <table className="lp-hand-table"><tbody>
        {paramNames(study).map((n) => (
          <tr key={n} data-col={n}>
            <th scope="row"><bdi dir="ltr">{n}</bdi></th>
            <td><Field num value={hand.envelope?.[n] ?? ""} label={`${t("lpHandTitle")}: ${n}`} ph={spaceText(study, n)} className="lp-hand-in"
              onDone={(v) => { void write(n, v); }} /></td>
          </tr>))}
      </tbody></table>
      <div className="su-row">{t("lpTake")}
        <div className="seg lp-hand-how" role="group" aria-label={t("lpTake")}>
          {(["all", "first", "spread"] as const).map((h) => <button key={h} data-how={h} className={pick.how === h ? "on" : ""} aria-pressed={pick.how === h}
            onClick={() => setPick(h === "all" ? { how: "all" } : { how: h, n: pick.n ?? study.next?.batch ?? 20 })}>{t(h === "all" ? "lpTakeAll" : h === "first" ? "tkFirst" : "tkSpread")}</button>)}
        </div>
        {pick.how !== "all" && <Field num value={String(pick.n ?? study.next?.batch ?? 20)} label={t("lpTakeHowMany")} className="lp-hand-n"
          onDone={(v) => setPick({ ...pick, n: Math.max(1, Math.round(Number(v) || 20)) })} />}
      </div>
      {took && <p className={`card-meta lp-hand-count${took.runs > MANY_RUNS ? " sw-warn" : ""}`} data-runs={took.runs}>
        {t("lpHandRound", { runs: fmtInt(took.runs, lang), sets: fmtInt(took.sets, lang), combos: fmtInt(pool?.combos ?? 1, lang) })}</p>}
    </div>
  );
}

/** SX3: the branches of the design choices - each one's runs in the last round, stopped / run again by hand, and the
 *  rule that stops a branch that keeps losing (`next.branches`, `next.branch_rule`; svcore/branches.py). */
export function Branches() {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  if (!study?.options) return null;
  const next = study.next ?? {};
  const last = (study.history ?? []).at(-1) as { branches?: Record<string, number> } | undefined;
  const rule = next.branch_rule ?? {};
  return (
    <details className="lp-branches" open>
      <summary>{t("lpBranches")}</summary>
      <p className="card-meta">{t("lpBranchesHint")}</p>
      <ul className="lp-branch-list">
        {branches(study.options).map((p) => {
          const label = pathLabel(p), st = next.branches?.[label];
          return (
            <li key={label} data-branch={label} className={st?.stopped ? "stopped" : ""}>
              <bdi dir="ltr">{label}</bdi>
              {last?.branches?.[label] !== undefined && <span className="card-meta">{t("lpBranchLast", { n: last.branches[label] })}</span>}
              {st?.stopped && <span className="sw-warn-txt" title={st.why}>{t("lpBranchStopped")}</span>}
              <button className="btn outline lp-branch-toggle" onClick={() => editStudy((x) => setNext(x, { branch: { label, stopped: !st?.stopped } }))}>
                {t(st?.stopped ? "lpBranchStart" : "lpBranchStop")}</button>
            </li>
          );
        })}
      </ul>
      <div className="su-row lp-branch-rule">{t("lpBranchRule")}
        <Field num value={rule.pct != null ? String(rule.pct) : ""} label={t("lpBranchRule")} className="lp-branch-pct" ph={t("suNone")}
          onDone={(v) => editStudy((x) => setNext(x, { branchRule: { pct: num(v) } }))} /> {t("lpBranchRulePct")}
        <Field num value={rule.rounds != null ? String(rule.rounds) : ""} label={t("lpBranchRuleRounds")} className="lp-branch-rounds" ph="3"
          onDone={(v) => editStudy((x) => setNext(x, { branchRule: { rounds: num(v) } }))} /> {t("lpBranchRuleRounds")}
      </div>
    </details>
  );
}
