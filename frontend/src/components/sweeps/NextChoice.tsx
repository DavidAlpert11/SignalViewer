/* EV5 (owner, 2026-12-12): how the next round is chosen - the next part of the envelope (pool + take n first /
   spread), near the best (the next-sets engine's kinds), my optimizer (ask / tell: a command with {{state}} and
   {{out}}; snapped to the envelope unless said otherwise), or a new envelope by hand (asked when the round is sent,
   kept in the round's record) - and when *Run until a stop condition* stops. Each the study file's own `next` keys,
   edited through editStudy (one Undo). */
import { TryIt } from "./CaseChecklist";
import { fmtInt, useT, type TFn, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { branches, pathLabel } from "../../sweeps/options";
import { beyondSpace, handStudy, joinCommand, paramNames, setEnvelope, setNext, spaceText, widenSpace } from "../../sweeps/setup";
import { MANY_RUNS, usePool } from "../../sweeps/pool";
import type { GeneticSettings, RoundPick, StopRules, Strategy } from "../../sweeps/studyTypes";
import { confirmAsk } from "../Overlays";
import { Field } from "./Field";

const CHOICES: Strategy[] = ["pool", "near", "genetic", "external", "manual"];
const num = (v: string): number | null => (v.trim() === "" || !Number.isFinite(+v) ? null : +v);

// SX9: each way of choosing the next round, its guided example
const BY_CASE = { pool: "next_pool", near: "next_near", genetic: "next_genetic", external: "next_optimizer", manual: "next_manual" } as const;

export default function NextChoice() {
  const t = useT();
  const next = useStudyPanel((x) => x.study?.next) ?? {};
  const on: Strategy = next.strategy ?? "near";
  const pick = next.pick ?? null;
  const gen = next.genetic ?? {};
  // EV6: empty = the default (shown as the placeholder); whole numbers, a share of 0..1 for the mutation
  const genField = (k: keyof GeneticSettings, label: TKey, ph: string, fix: (v: number) => number) => (
    <label className="su-row">{t(label)}
      <Field num value={gen[k] != null ? String(gen[k]) : ""} label={t(label)} className={`lp-gen-${k}`} ph={ph}
        onDone={(v) => { const x = num(v); editStudy((s) => setNext(s, { genetic: { [k]: x === null ? null : fix(x) } })); }} /></label>);
  return (
    <div className="lp-choice" data-strategy={on}>
      <div className="su-row">{t("lpChosenBy")}
        <div className="seg lp-strategy" role="group" aria-label={t("lpChosenBy")}>
          {CHOICES.map((c) => <button key={c} data-strategy={c} className={on === c ? "on" : ""} aria-pressed={on === c}
            onClick={() => editStudy((x) => setNext(x, { strategy: c }))}>{t(`lpBy_${c}`)}</button>)}
        </div></div>
      <p className="card-meta lp-choice-hint">{t(`lpByHint_${on}`)} <TryIt id={BY_CASE[on]} /></p>
      {on === "pool" && <div className="su-row">{t("lpTake")}
        <Field num value={String(pick?.n ?? next.batch ?? 20)} label={t("lpTake")} className="lp-take-n"
          onDone={(v) => editStudy((x) => setNext(x, { pick: { how: pick?.how === "spread" ? "spread" : "first", n: Math.max(1, Math.round(num(v) ?? 20)) } }))} />
        <div className="seg lp-take-how" role="group" aria-label={t("lpTake")}>
          {(["first", "spread"] as const).map((h) => <button key={h} data-how={h} className={(pick?.how ?? "first") === h ? "on" : ""}
            aria-pressed={(pick?.how ?? "first") === h} onClick={() => editStudy((x) => setNext(x, { pick: { how: h, n: pick?.n ?? next.batch ?? 20 } }))}>{t(h === "first" ? "tkFirst" : "tkSpread")}</button>)}
        </div></div>}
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
      <Branches />
    </div>
  );
}

/** What the stop rules say, in a few words (the closed line of *Stop when*). */
export function stopSaid(t: TFn, stop: StopRules | null | undefined): string {
  const s = stop ?? {};
  const said = [s.max_rounds != null ? t("lpSaidRounds", { n: s.max_rounds }) : "", s.max_runs != null ? t("lpSaidRuns", { n: s.max_runs }) : "",
    s.converge_pct != null ? t("lpSaidPct", { p: s.converge_pct, n: s.converge_rounds ?? 2 }) : "", s.target != null ? t("lpSaidTarget", { v: s.target }) : "",
    s.hours != null ? t("lpSaidHours", { n: s.hours }) : ""].filter(Boolean);
  return said.length ? said.join(t("lpSaidOr")) : t("lpSaidDefault");
}

/** EV5: when *Run until a stop condition* stops - one line that says it, opened to change it (SM-E19: it was six
 *  fields in a column). */
export function StopWhen() {
  const t = useT();
  const stop = useStudyPanel((x) => x.study?.next?.stop);
  const stopField = (k: keyof StopRules, label: TKey, cls: string) => (
    <label className="su-row">{t(label)}
      <Field num value={stop?.[k] != null ? String(stop[k]) : ""} label={t(label)} className={cls} ph={t("suNone")}
        onDone={(v) => editStudy((x) => setNext(x, { stop: { [k]: num(v) } }))} /></label>);
  return (
    <details className="lp-stop-when">
      <summary>{t("lpStopWhen")}: <span className="lp-stop-said">{stopSaid(t, stop)}</span></summary>
      <div className="lp-stop-fields">
        {stopField("max_rounds", "lpStopRounds", "lp-stop-rounds")}
        {stopField("max_runs", "lpStopRuns", "lp-stop-runs")}
        {stopField("converge_pct", "lpStopPct", "lp-stop-pct")}
        {stopField("converge_rounds", "lpStopPctRounds", "lp-stop-pct-rounds")}
        {stopField("target", "lpStopTarget", "lp-stop-target")}
        {stopField("hours", "lpStopHours", "lp-stop-hours")}
      </div>
      <p className="card-meta">{t(stop ? "lpStopFirst" : "lpStopDefault")}</p>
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
function Branches() {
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
